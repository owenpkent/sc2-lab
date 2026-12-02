"""Record gate: banked findings and rendered research pages agree with the files behind them.

1. Every LEARNINGS entry (`### N. FINDING (id, YYYY-MM-DD): ...`) is numbered newest first
   without gaps, names its experiment or sweep id, and links an adversary report for that id
   (`_<id>..._adversary.md`, not a pre-run report) that exists and whose overall verdict is PASS
   or PASS_WITH_FIXES (hard gate 11). A passing report for another experiment does not count.
2. Every page in docs/research/ has a claims file, still matches the sha256 footer `render`
   wrote (so it was not hand-edited), and carries the digest of exactly the claims that are
   verified and entailed in the claims file today, by id and verdict fingerprint. A claim that
   was corrected and re-approved without a re-render therefore fails, even with the same id.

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
ENTRY_ID = re.compile(r"\(([A-Za-z0-9][A-Za-z0-9_\-]*),\s*\d{4}-\d{2}-\d{2}\)")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s#]+)(?:#[^)\s]*)?\)")
TOKEN = r"(?:PASS_WITH_FIXES|PASS|FAIL)\b"
VERDICT = re.compile(rf"^\W*({TOKEN})")
# A second verdict right after the first ("PASS / FAIL", the template's unfilled list, or any
# part of it) is a report that has not chosen: not a pass.
MARKUP = r"[\s*_`]*"  # spaces and emphasis marks around a verdict
ALTERNATIVES = re.compile(rf"^\W*{TOKEN}{MARKUP}(?:/|\||\bor\b){MARKUP}{TOKEN}")
COUNTS = re.compile(
    r"^- Claims: (\d+) extracted, "
    r"(?:(\d+) removed during checking \(([^;)]*)[^)]*\), (\d+) retained: )?"
    r"(\d+) shown, (\d+) excluded",
    re.M,
)
SUFFIX = "_adversary.md"


def entries(text):
    """[(number, body)] for each `### N. ` heading outside a code fence; the body starts with
    the heading line."""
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


def is_pass(verdict_line):
    """True when the line leads with exactly one verdict and it is PASS or PASS_WITH_FIXES.
    The explanation after it may hold anything (a fraction, a path, the word FAIL); a line that
    still lists two verdicts as alternatives has not chosen and does not count."""
    m = VERDICT.match(verdict_line)
    return bool(m) and m.group(1) != "FAIL" and not ALTERNATIVES.match(verdict_line)


def entry_id(body):
    """The experiment or sweep id from the entry heading's `(id, YYYY-MM-DD)`, lower case."""
    m = ENTRY_ID.search(body.splitlines()[0])
    return m.group(1).lower() if m else None


def report_is_for(target, eid):
    """True when an adversary report path belongs to `eid`: `_<eid>_adversary.md` or
    `_<eid>_<slug>_adversary.md`."""
    stem = Path(target).name[1 : -len(SUFFIX)].lower()
    return stem == eid or stem.startswith(eid + "_")


def learnings_problems(text, base):
    """Problems in a LEARNINGS file; `base` is the folder its relative links start from."""
    found = entries(text)
    nums = [n for n, _ in found]
    bad = []
    if nums != list(range(len(nums), 0, -1)):
        bad.append(f"entries are numbered {nums}, not newest first from {len(nums)} down to 1")
    for n, body in found:
        eid = entry_id(body)
        if not eid:
            bad.append(f"#{n} heading does not name its experiment or sweep as (id, YYYY-MM-DD)")
            continue
        reports = [
            t
            for t in LINK.findall(body)
            if Path(t).name.startswith("_") and t.endswith(SUFFIX) and "prerun" not in t.lower()
        ]
        mine = [t for t in reports if report_is_for(t, eid)]
        if not mine:
            other = f" (it links {', '.join(reports)})" if reports else ""
            bad.append(f"#{n} links no adversary report for {eid} (_{eid}..._adversary.md){other}")
        for t in mine:
            path = base / t
            if not path.is_file():
                bad.append(f"#{n} adversary report missing: {t}")
                continue
            v = verdict(path.read_text(encoding="utf-8"))
            if not is_pass(v):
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
    shown = [
        c
        for c in claims
        if c.get("verified")
        and c.get("entailed") == "yes"
        and c.get("entailed_for") == verify.claim_hash(c)
    ]
    # The digest covers each shown claim's id and verdict fingerprint, so a claim that was
    # corrected and re-approved under the same id no longer matches the page it was rendered to.
    if render.page_digest(body) != render.claims_digest(shown):
        bad.append(
            f"{slug}: the page was not rendered from the {len(shown)} claims that are verified "
            "and entailed in the claims file today; run verify, then render"
        )
    m = COUNTS.search(body)
    removed = render.removed_ids(slug, data, claims)
    if removed:
        want = (len(claims) + len(removed), len(removed), len(claims), len(shown),
                len(claims) - len(shown))
    else:
        want = (len(claims), None, None, len(shown), len(claims) - len(shown))
    if m:
        ids = m.group(3)
        got = tuple(None if g is None else int(g) for g in m.group(1, 2, 4, 5, 6))
        if removed and ids is not None and ids.split(", ") != removed:
            bad.append(
                f"{slug}: the page names removed claims {ids}, the claims file "
                f"{', '.join(removed)}; re-render"
            )
    if not m or got != want:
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
