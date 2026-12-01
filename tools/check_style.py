"""Style gate: no em dash (U+2014) in any tracked text file; no broken relative markdown links.

Checks every file git tracks (or would track: untracked and not ignored) that decodes as text.
Prints file:line for each offence and an "N/N passed" summary (files clean / files scanned).
Exit 1 on any offence.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BINARY = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".pptx", ".SC2Replay", ".npz", ".lock"}
SKIP = {".venv", ".git", "_cache", "replays"}
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
EM = chr(0x2014)


def files():
    try:
        out = subprocess.run(
            ["git", "ls-files", "-co", "--exclude-standard"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout.split("\n")
        cand = [ROOT / n for n in out if n]
    except Exception:
        cand = list(ROOT.rglob("*"))
    for p in cand:
        rel = p.relative_to(ROOT)
        if p.is_file() and p.suffix not in BINARY and not SKIP & set(rel.parts):
            yield p


def main():
    bad = []
    nfiles = 0
    for p in files():
        nfiles += 1
        rel = p.relative_to(ROOT).as_posix()
        try:
            lines = p.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            bad.append(f"{rel}:0: not UTF-8")
            continue
        infence = False
        for i, line in enumerate(lines, 1):
            if EM in line:
                bad.append(f"{rel}:{i}: em dash")
            if p.suffix == ".md":
                if line.lstrip().startswith("```"):
                    infence = not infence
                if infence:
                    continue
                for tgt in LINK.findall(line):
                    if tgt.startswith(("http://", "https://", "mailto:", "#")):
                        continue
                    t = tgt.split("#")[0]
                    if t and not (p.parent / t).exists():
                        bad.append(f"{rel}:{i}: broken link {tgt}")
    for b in bad:
        print(b)
    dirty = len({b.split(":")[0] for b in bad})
    print(f"{nfiles - dirty}/{nfiles} passed")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
