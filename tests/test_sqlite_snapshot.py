from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from scripts.sqlite_snapshot import copy_verified


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        self.live = root / "input"
        self.snapshot = root / "backup"
        self.restored = root / "restored"

    def test_round_trip_includes_committed_wal(self):
        with closing(sqlite3.connect(self.live)) as conn:
            conn.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE experience(id INTEGER PRIMARY KEY);
                CREATE TABLE saved(id INTEGER REFERENCES experience(id));
                CREATE TABLE completed(id INTEGER REFERENCES experience(id));
                INSERT INTO experience VALUES (5);
                INSERT INTO saved VALUES (5);
            """)
            copy_verified(self.live, self.snapshot)
            conn.execute("DELETE FROM saved")
            conn.commit()
        copy_verified(self.snapshot, self.restored)
        with closing(sqlite3.connect(self.restored)) as conn:
            self.assertEqual(conn.execute("SELECT id FROM saved").fetchall(), [(5,)])
        self.assertEqual(self.restored.stat().st_mode & 0o077, 0)

    def test_reject_missing_unrelated_corrupt_and_invalid_source(self):
        with self.assertRaises(ValueError):
            copy_verified(self.live, self.snapshot)
        self.live.touch()
        with self.assertRaises(ValueError):
            copy_verified(self.live, self.snapshot)
        with closing(sqlite3.connect(self.live)) as conn:
            conn.executescript("""CREATE TABLE experience(id INTEGER PRIMARY KEY);
                CREATE TABLE completed(id INTEGER);
                CREATE TABLE saved(id INTEGER REFERENCES experience(id));
                INSERT INTO saved VALUES (77);""")
        with self.assertRaisesRegex(ValueError, "foreign keys"):
            copy_verified(self.live, self.snapshot)
        self.live.write_bytes(b"not a database")
        with self.assertRaises(sqlite3.DatabaseError):
            copy_verified(self.live, self.snapshot)
        self.assertFalse(self.snapshot.exists())

    def test_refuses_existing_destination_or_sidecar(self):
        self.live.touch()
        for suffix in ("", "-shm", "-wal", "-journal"):
            existing = Path(str(self.snapshot) + suffix)
            existing.write_bytes(b"keep")
            with self.assertRaises(FileExistsError):
                copy_verified(self.live, self.snapshot)
            self.assertEqual(existing.read_bytes(), b"keep")
            existing.unlink()


if __name__ == "__main__":
    unittest.main()
