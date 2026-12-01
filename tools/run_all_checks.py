"""Run the full gate: ruff, pytest, style, records. Usage: uv run python tools/run_all_checks.py"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JOBS = [
    ("ruff", [sys.executable, "-m", "ruff", "check", "."]),
    ("pytest", [sys.executable, "-m", "pytest", "-q"]),
    ("style", [sys.executable, "tools/check_style.py"]),
    ("records", [sys.executable, "tools/check_records.py"]),
]


def main():
    bad = 0
    for name, cmd in JOBS:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        ok = r.returncode == 0
        print(f"{'OK  ' if ok else 'FAIL'} {name}")
        if not ok:
            bad += 1
            print("\n".join("    " + ln for ln in (r.stdout + r.stderr).strip().splitlines()[-15:]))
    print(f"{len(JOBS) - bad}/{len(JOBS)} passed")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
