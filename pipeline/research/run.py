"""Research workflow CLI. See research/README.md.

Usage (from repo root):
    uv run python -X utf8 pipeline/research/run.py \
        <fetch|add|show|find-all|verify|render|status> ...
"""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import yaml  # noqa: E402

from research import fetch, render, verify  # noqa: E402


def status(slug):
    con = fetch.connect()
    docs = fetch.slug_docs(con, slug)
    kinds = {k: sum(d[3] == k for d in docs) for k in sorted({d[3] for d in docs})}
    print(f"docs: {len(docs)} {kinds}")
    runs = sorted((fetch.RUNS / slug).glob("2*.json"))  # dated run records, not cited-docs.json
    if runs:
        rec = json.loads(runs[-1].read_text(encoding="utf-8"))
        done = len(rec.get("seeds", []))
        state = "complete" if rec.get("complete") else f"INCOMPLETE, {done} seeds done"
        print(f"last fetch: {runs[-1].stem} {state}")
    else:
        print("last fetch: none recorded")
    path = verify.CLAIMS / f"{slug}.yaml"
    claims = (
        yaml.safe_load(path.read_text(encoding="utf-8")).get("claims", []) if path.exists() else []
    )
    print(f"claims: {len(claims)}")
    print(f"verified: {sum(bool(c.get('verified')) for c in claims)}")
    print(f"entailed: {sum(c.get('entailed') == 'yes' for c in claims)}")


def main(argv):
    fetch.setup_console()
    ap = argparse.ArgumentParser(prog="run.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch").add_argument("question")
    p = sub.add_parser("add")
    p.add_argument("slug")
    p.add_argument("ref", help="arxiv:<id>, doi:<doi>, a URL, pdf:<path> or supp:<path> with --as")
    p.add_argument(
        "--as",
        dest="as_ref",
        help="identity for pdf: (doi:<doi> or arxiv:<id>); for supp: the cached doc id",
    )
    p = sub.add_parser("show")
    p.add_argument("doc_id")
    p.add_argument("--find")
    p.add_argument("--context", type=int, default=0)
    p.add_argument("--width", type=int, default=300)
    p = sub.add_parser("find-all")
    p.add_argument("term")
    p.add_argument("--slug")
    p.add_argument("--limit", type=int, default=20)
    for name in ("verify", "render", "status"):
        sub.add_parser(name).add_argument("slug")
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        fetch.fetch(a.question)
    elif a.cmd == "add":
        fetch.add(a.slug, a.ref, a.as_ref)
    elif a.cmd == "show":
        fetch.show(a.doc_id, a.find, a.context, a.width)
    elif a.cmd == "find-all":
        fetch.find_all(a.term, a.slug, a.limit)
    elif a.cmd == "verify":
        return verify.verify(a.slug)
    elif a.cmd == "render":
        render.render(a.slug)
    else:
        status(a.slug)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
