"""What a portal file looks like, without showing any of its values.

    .venv/bin/python -m checks.profile_file data/samples/<file>.xlsx

Prints the kind the app takes it for (sales, stock, po), the header row it chose,
and each column's name, type and how many cells are filled. Never a cell value,
so the output can be shared to fix a reader.
"""
from __future__ import annotations

import sys
from pathlib import Path

from engine import portal_files as PF


def main(paths: list[str]) -> int:
    for p in paths:
        path = Path(p)
        df = PF.read_table(path)
        print(f"\n{path.name}: {len(df):,} rows, {len(df.columns)} columns, read as: {PF.kind_of(df) or 'unknown'}")
        for c in PF.profile(df):
            print(f"  {c['column'][:40]:40}  {c['type']:10}  filled {c['filled']:>7,}  blank {c['blank']:>7,}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]) if sys.argv[1:] else print(__doc__) or 1)
