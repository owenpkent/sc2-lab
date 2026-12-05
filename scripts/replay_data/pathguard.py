"""Refuse an output path that is also an input (stdlib only; same trap as extract.same_file)."""
import os
from pathlib import Path


def same_file(a, b) -> bool:
    """True when two paths name the same file: identical, resolving to each other, or linked."""
    a, b = Path(a), Path(b)
    if Path(os.path.abspath(a)) == Path(os.path.abspath(b)) or a.resolve() == b.resolve():
        return True
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def refuse_alias(out, *inputs, what="input") -> None:
    """Exit with a message when `out` is the same file as any of `inputs`. Call before reading."""
    for i in inputs:
        if same_file(out, i):
            raise SystemExit(f"output path {out} is the same file as the {what} {i}: abstaining, "
                             "nothing written")
