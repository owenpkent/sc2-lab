"""Read-only audit of the research pipeline state for the 2026-12-01 harness review.

Compares each claims file with the document cache, the latest tracked run record, the question
file and the rendered page. Writes nothing. Needs the local cache (data/research.sqlite, which is
gitignored); abstains if it is missing.

Usage (from the repo root):
    uv run python -X utf8 notes/reviews/_evidence/harness_review_2026-12-01_audit.py
"""

import json
import re
import sqlite3
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pipeline"))
from research import fetch, verify  # noqa: E402

CLAIM_ID = re.compile(r"\((c[\w.\-]*?)(?:, preprint)?\)\s*$", re.M)


def audit(slug, docs):
    q = yaml.safe_load((ROOT / f"research/questions/{slug}.yaml").read_text(encoding="utf-8"))
    data = yaml.safe_load((ROOT / f"research/claims/{slug}.yaml").read_text(encoding="utf-8"))
    claims = data["claims"]
    runs = sorted((ROOT / f"research/runs/{slug}").glob("2*.json"))
    rec = json.loads(runs[-1].read_text(encoding="utf-8"))
    recorded = rec.get("docs", {})
    cited = sorted({c["doc_id"] for c in claims})
    shown = [c for c in claims if c.get("verified") and c.get("entailed") == "yes"]
    page = (ROOT / f"docs/research/{slug}.md").read_text(encoding="utf-8")
    page_ids = CLAIM_ID.findall(page)
    allowed = set(q.get("tiers_allowed", []))
    absent = [d for d in cited if d not in recorded]
    both = [d for d in cited if d in recorded and d in docs]
    differ = [d for d in both if recorded[d]["sha256"] != docs[d]["sha256"]]
    kinds = sorted({f"{recorded[d]['kind']} -> {docs[d]['text_kind']}" for d in differ})
    stale = [
        c["id"]
        for c in claims
        if c.get("verified")
        and c["doc_id"] in docs
        and verify.norm(c.get("quote")) not in verify.norm(docs[c["doc_id"]]["text"])
    ]
    off_tier = sorted(
        {
            (c["id"], c["doc_id"], docs[c["doc_id"]]["tier"])
            for c in shown
            if c["doc_id"] in docs and docs[c["doc_id"]]["tier"] not in allowed
        }
    )
    same = sorted(page_ids) == sorted(c["id"] for c in shown)
    print(f"\n== {slug}")
    print(f"claims: {len(claims)}, renderable: {len(shown)}, on the page: {len(page_ids)}")
    print(f"page claim ids equal the renderable set: {same}")
    print(f"latest run record: {runs[-1].stem}, complete: {rec.get('complete')}")
    print(f"cited docs: {len(cited)}")
    print(f"cited docs missing from the cache: {[d for d in cited if d not in docs]}")
    print(f"cited docs absent from the latest run record: {absent}")
    print(f"cited docs whose cache sha256 differs from the run record: {differ}")
    print(f"text kind of those docs, run record -> cache: {kinds}")
    print(f"verified claims whose quote is no longer in the cache: {stale}")
    ids = [c["id"] for c in claims]
    print(f"duplicate claim ids: {sorted({i for i in ids if ids.count(i) > 1})}")
    print(f"tiers_allowed: {sorted(allowed)}")
    print(f"rendered claims from a doc outside tiers_allowed: {off_tier}")
    return len(cited), len(absent), len(differ)


def main():
    if not fetch.DB.exists():
        print("ABSTAIN: data/research.sqlite is missing; nothing audited.")
        return 2
    con = sqlite3.connect(f"file:{fetch.DB.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    docs = {r["id"]: dict(r) for r in con.execute("SELECT * FROM research_docs")}
    print(f"docs in cache: {len(docs)}")
    totals = [0, 0, 0]
    for path in sorted((ROOT / "research/questions").glob("*.yaml")):
        if path.stem != "TEMPLATE":
            totals = [a + b for a, b in zip(totals, audit(path.stem, docs), strict=True)]
    print(
        f"\ntotal cited docs: {totals[0]}, absent from run record: {totals[1]}, "
        f"sha256 differs from run record: {totals[2]}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
