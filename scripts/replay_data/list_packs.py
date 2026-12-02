"""List Blizzard replay packs per client version with their sizes. Downloads no pack.

Reads BLIZZARD_CLIENT_ID and BLIZZARD_CLIENT_SECRET from the .env file given, inside this
process: the secret never appears on a command line or in output. Writes one line per pack
(version, file name, bytes, url) to the output file.

Run (WSL or Windows, from the repo root):
    uv run --no-project --with requests python scripts/replay_data/list_packs.py \
        .env packs.tsv 4.9.2 4.9.2
The third argument is a comma list of versions to size (HEAD requests); every version after it is
searched, and versions not sized only get a pack count.
"""

import sys
import time
from pathlib import Path

import requests

env = {}
for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
out = Path(sys.argv[2])
size_versions = set(sys.argv[3].split(","))
versions = sys.argv[4:]

API = "https://us.api.blizzard.com"
NS = "s2-client-replays"
r = requests.post(
    "https://us.battle.net/oauth/token",
    params={"grant_type": "client_credentials"},
    auth=requests.auth.HTTPBasicAuth(env["BLIZZARD_CLIENT_ID"], env["BLIZZARD_CLIENT_SECRET"]),
    timeout=30,
)
r.raise_for_status()
H = {"Authorization": "Bearer " + r.json()["access_token"]}


def get(url, params=None):
    p = dict(params or {})
    p["namespace"] = NS
    for attempt in range(4):
        resp = requests.get(url, headers=H, params=p, timeout=60)
        if resp.status_code == 429:
            time.sleep(2 + 2 * attempt)
            continue
        return resp
    return resp


base = get(API + "/data/sc2/archive_url/base_url").json()["base_url"]
rows = []
for v in versions:
    metas, page = [], 1
    while True:
        s = get(
            API + "/data/sc2/search/archive",
            {"client_version": v, "_pageSize": 100, "_page": page},
        )
        if s.status_code != 200:
            print(f"version {v}: search HTTP {s.status_code}")
            break
        j = s.json()
        metas += [x["key"]["href"] for x in j.get("results", [])]
        if j.get("pageCount", 0) <= page:
            break
        page += 1
    if v not in size_versions:
        print(f"version {v}: {len(metas)} packs", flush=True)
        continue
    total = empty = failed = 0
    for m_url in sorted(metas):
        m = get(m_url)
        if m.status_code != 200:
            failed += 1
            continue
        url = requests.compat.urljoin(base, m.json()["path"])
        h = requests.head(url, timeout=60, allow_redirects=True)
        n = int(h.headers.get("Content-Length", 0)) if h.status_code == 200 else -1
        if n < 0:
            failed += 1
        elif n < 1000:
            empty += 1
        else:
            total += n
        rows.append(f"{v}\t{url.split('/')[-1]}\t{n}\t{url}")
        time.sleep(0.05)
    print(
        f"version {v}: {len(metas)} packs, total {total} bytes ({total / 1e9:.2f} GB), "
        f"empty {empty}, failed {failed}",
        flush=True,
    )
out.write_text("\n".join(rows) + "\n", encoding="utf-8")
