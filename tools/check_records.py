"""Record gate: banked findings and rendered research pages agree with the files behind them.

1. Every LEARNINGS entry (`### N. ...`) is numbered newest first without gaps and links an
   adversary report (`_<id>_adversary.md`, not a pre-run report) that exists and whose overall
   verdict is PASS or PASS_WITH_FIXES (hard gate 11).
2. Every page in docs/research/ has a claims file, carries the sha256 footer `render` wrote and
   still matches it (so it was not hand-edited), and shows exactly the claims that are verified
   and entailed in the claims file, with the verdict fingerprint current.

Needs no cache, no network and no game. Prints one line per problem and an "N/N passed" summary
(records clean / records checked). Exit 1 on any problem.
"""

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.research import render, verify  # noqa: E402

ENTRY = re.compile(r"^### (\d+)\. ")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s#]+)(?:#[^)\s]*)?\)")
VERDICT = re.compile(r"^\W*(PASS_WITH_FIXES|PASS)\b")
PAGE_ID = re.compile(r"\((c[\w.\-]*?)(?:, preprint)?\)\s*$", re.M)
COUNTS = re.compile(r"^- Claims: (\d+) extracted, (\d+) shown, (\d+) excluded", re.M)


def entries(text):
    """[(number, body)] for each `### N. ` heading outside a code fence."""
    out, infence = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            infence = not infence
            continue
        if infence:
            continue
        m = ENTRY.match(line)
        if m:
            out.append([int(m.group(1)), line])
        elif line.startswith("## "):
            out.append([None, line])  # a section heading ends the entry above it
        elif out:
            out[-1][1] += "\n" + line
    return [(n, body) for n, body in out if n is not None]


def verdict(report_text):
    """First non-empty line under `## Overall verdict`, or ''."""
    lines = report_text.splitlines()
    for i, line in enumerate(lines):
        if line.strip().lower() == "## overall verdict":
            return next((ln.strip() for ln in lines[i + 1 :] if ln.strip()), "")
    return ""


def learnings_problems(text, base):
    """Problems in a LEARNINGS file; `base` is the folder its relative links start from."""
    found = entries(text)
    nums = [n for n, _ in found]
    bad = []
    if nums != list(range(len(nums), 0, -1)):
        bad.append(f"entries are numbered {nums}, not newest first from {len(nums)} down to 1")
    for n, body in found:
        reports = [
            t
            for t in LINK.findall(body)
            if Path(t).name.startswith("_")
            and t.endswith("_adversary.md")
            and "prerun" not in t.lower()
        ]
        if not reports:
            bad.append(f"#{n} links no adversary report (_<id>_adversary.md)")
        for t in reports:
            path = base / t
            if not path.is_file():
                bad.append(f"#{n} adversary report missing: {t}")
                continue
            v = verdict(path.read_text(encoding="utf-8"))
            if "/" in v or "FAIL" in v or not VERDICT.match(v):
                bad.append(f"#{n} adversary report {t} has verdict {v[:40]!r}, not a pass")
    return bad


def page_problems(slug, data, page):
    """Problems in one rendered page against its loaded claims file."""
    bad = []
    body, recorded = render.split_page(page)
    if recorded is None:
        bad.append(f"{slug}: page has no sha256 footer; re-render it")
    elif recorded != render.page_hash(body):
        bad.append(f"{slug}: page does not match its sha256 footer (hand-edited?); re-render it")
    claims = data.get("claims") or []
    shown = sorted(
        c["id"]
        for c in claims
        if c.get("verified")
        and c.get("entailed") == "yes"
        and c.get("entailed_for") == verify.claim_hash(c)
    )
    on_page = sorted(PAGE_ID.findall(body))
    if on_page != shown:
        diff = sorted(set(on_page) ^ set(shown))
        bad.append(
            f"{slug}: page shows {len(on_page)} claims, the claims file has {len(shown)} "
            f"verified and entailed (differing ids: {diff[:8]}); run verify, then render"
        )
    m = COUNTS.search(body)
    want = (len(claims), len(shown), len(claims) - len(shown))
    if not m or tuple(map(int, m.groups())) != want:
        bad.append(f"{slug}: the page's claim counts are not {want}; run verify, then render")
    return bad


def pages_problems(pages_dir, claims_dir):
    """{slug: problems} for every page in `pages_dir`."""
    out = {}
    for path in sorted(pages_dir.glob("*.md")):
        slug = path.stem
        src = claims_dir / f"{slug}.yaml"
        if not src.is_file():
            out[slug] = [f"{slug}: page has no claims file research/claims/{slug}.yaml"]
            continue
        data = yaml.safe_load(src.read_text(encoding="utf-8")) or {}
        out[slug] = page_problems(slug, data, path.read_text(encoding="utf-8"))
    return out


def main():
    learnings = ROOT / "experiments" / "LEARNINGS.md"
    results = {"LEARNINGS": learnings_problems(learnings.read_text(encoding="utf-8"),
                                               learnings.parent)}
    results.update(pages_problems(ROOT / "docs" / "research", ROOT / "research" / "claims"))
    bad = [p for problems in results.values() for p in problems]
    for p in bad:
        print(p)
    clean = sum(not problems for problems in results.values())
    print(f"{clean}/{len(results)} passed")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
