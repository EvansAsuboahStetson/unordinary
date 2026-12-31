"""Back up an Unordinary SQLite database or restore it into a new file."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys
import tempfile


def copy_verified(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise ValueError("Source database must exist.")
    for suffix in ("", "-wal", "-shm", "-journal"):
        if os.path.lexists(str(destination) + suffix):
            raise FileExistsError("Choose a fresh destination without SQLite sidecar files.")
    with tempfile.TemporaryDirectory(dir=destination.parent) as staging:
        snapshot = Path(staging) / "snapshot.sqlite3"
        snapshot.touch(mode=0o600)
        with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as original:
            with closing(sqlite3.connect(snapshot)) as copy:
                original.backup(copy)
                copy.execute("PRAGMA journal_mode=DELETE")
                if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("Database integrity check failed.")
                if copy.execute("PRAGMA foreign_key_check").fetchone() is not None:
                    raise ValueError("Database contains invalid foreign keys.")
                tables = {row[0] for row in copy.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
                if not {"experience", "saved", "completed"} <= tables:
                    raise ValueError("Source does not contain the Unordinary core tables.")
        # Publish only a verified, closed snapshot. link() refuses concurrent overwrite.
        os.link(snapshot, destination)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("backup", "restore"))
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        copy_verified(args.source, args.destination)
    except (OSError, sqlite3.Error, ValueError) as error:
        print(f"{args.operation} failed: {error}", file=sys.stderr)
        return 1
    print(f"Verified {args.operation} completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
