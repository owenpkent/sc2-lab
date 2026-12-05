"""List Blizzard replay packs per client version with their sizes. Downloads no pack.

Reads BLIZZARD_CLIENT_ID and BLIZZARD_CLIENT_SECRET from the .env file given, inside this
process: the secret never appears on a command line or in output. Writes one line per pack
(version, file name, bytes, url) to the output file.

Run (WSL or Windows, from the repo root):
    uv run --no-project --with requests python scripts/replay_data/list_packs.py \
        .env packs.tsv 4.9.2 4.9.2
The third argument is a comma list of versions to size (HEAD requests); every version after it is
searched, and versions not sized only get a pack count. Any failed page, pack lookup or sizing
makes the run incomplete: it exits 1 and leaves an existing output file untouched (the listing is
written to a temporary file and renamed only on full success). URLs on Blizzard's Akamai host are
written as https.
"""

import os
import sys
import tempfile
import time
from pathlib import Path

import requests

API = "https://us.api.blizzard.com"
NS = "s2-client-replays"
HTTP_HOST = "http://blzdistsc2-a.akamaihd.net/"


def https(url):
    return "https://" + url[len("http://"):] if url.startswith(HTTP_HOST) else url


def content_length(resp):
    """Size from a HEAD response; -1 (a sizing failure) unless 200 with a numeric length."""
    if resp.status_code != 200:
        return -1
    try:
        n = int(resp.headers.get("Content-Length", ""))
    except (TypeError, ValueError):
        return -1
    return n if n >= 0 else -1


def parse_env(path):
    env = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def get(url, headers, params=None):
    p = dict(params or {})
    p["namespace"] = NS
    for attempt in range(4):
        resp = requests.get(url, headers=headers, params=p, timeout=60)
        if resp.status_code == 429:
            time.sleep(2 + 2 * attempt)
            continue
        return resp
    return resp


def main(argv):
    env = parse_env(argv[1])
    out = Path(argv[2])
    size_versions = set(argv[3].split(","))
    versions = argv[4:]
    r = requests.post(
        "https://us.battle.net/oauth/token",
        params={"grant_type": "client_credentials"},
        auth=requests.auth.HTTPBasicAuth(env["BLIZZARD_CLIENT_ID"], env["BLIZZARD_CLIENT_SECRET"]),
        timeout=30,
    )
    r.raise_for_status()
    H = {"Authorization": "Bearer " + r.json()["access_token"]}
    b = get(API + "/data/sc2/archive_url/base_url", H)
    if b.status_code != 200:
        print(f"base_url HTTP {b.status_code}: incomplete, output not written")
        return 1
    base = b.json()["base_url"]
    rows = []
    incomplete = 0
    for v in versions:
        metas, page = [], 1
        while True:
            s = get(
                API + "/data/sc2/search/archive",
                H,
                {"client_version": v, "_pageSize": 100, "_page": page},
            )
            if s.status_code != 200:
                print(f"version {v}: search page {page} HTTP {s.status_code}")
                incomplete += 1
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
            m = get(m_url, H)
            if m.status_code != 200:
                failed += 1
                continue
            url = https(requests.compat.urljoin(base, m.json()["path"]))
            h = requests.head(url, timeout=60, allow_redirects=True)
            n = content_length(h)
            if n < 0:
                failed += 1
            elif n < 1000:
                empty += 1
            else:
                total += n
            rows.append(f"{v}\t{url.split('/')[-1]}\t{n}\t{url}")
            time.sleep(0.05)
        incomplete += failed
        print(
            f"version {v}: {len(metas)} packs, total {total} bytes ({total / 1e9:.2f} GB), "
            f"empty {empty}, failed {failed}",
            flush=True,
        )
    if incomplete:
        print(f"INCOMPLETE: {incomplete} failed page(s) or pack(s); {out} not written")
        return 1
    fd, name = tempfile.mkstemp(prefix=out.name + ".", suffix=".partial", dir=out.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(rows) + "\n")
        os.replace(tmp, out)
    finally:
        tmp.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
