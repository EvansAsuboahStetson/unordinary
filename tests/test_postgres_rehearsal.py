from io import StringIO
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest

from scripts.postgres_rehearsal import copy_value, import_snapshot, write_import


class RehearsalTest(unittest.TestCase):
    def test_preserves_null_blob_and_literal_copy_metacharacters(self):
        self.assertEqual(copy_value(None, "TEXT"), r"\N")
        self.assertEqual(copy_value(b"\x00\xff", "BLOB"), r"\\x00ff")
        self.assertEqual(copy_value("\\.\n\\N\t", "TEXT"), r"\\.\n\\N\t")
        for value, kind in [("\x00", "TEXT"), (b"x", "TEXT"), ("1", "INTEGER")]:
            with self.assertRaises(ValueError):
                copy_value(value, kind)

    def test_rejects_unsupported_schema_before_commit(self):
        with closing(sqlite3.connect(":memory:")) as conn:
            conn.execute("CREATE TABLE bad(payload NUMERIC)")
            stream = StringIO()
            with self.assertRaises(ValueError):
                write_import(conn, stream)
            self.assertNotIn("COMMIT;", stream.getvalue())

    @unittest.skipUnless(os.getenv("UNORDINARY_TEST_PG") == "1", "requires a disposable PostgreSQL database")
    def test_seeded_import_and_repeat_rejection(self):
        from app.store import Store
        from app import video
        def pg(query):
            return subprocess.check_output(["psql", "-X", "-w", "-At", "-v", "ON_ERROR_STOP=1",
                                            "-c", query], text=True).strip()

        self.assertEqual(pg("SELECT to_regnamespace('unordinary_rehearsal') IS NULL"), "t",
                         "Use a fresh disposable database.")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "synthetic.sqlite3"
            store = Store(path)
            store.initialize()
            video.initialize(store)
            value = "line\n\\.\n\\N\t☃"
            with store.connection() as conn:
                conn.execute("INSERT INTO household(id,username,password_hash) VALUES ('fixture','fixture','test-only')")
                conn.execute("INSERT INTO household_saved VALUES ('fixture','cup-kingdom')")
                conn.execute("INSERT INTO play_session(household_id,id,experience_id,outcome,reflection) "
                             "VALUES ('fixture','play-1','cup-kingdom','completed','synthetic')")
                total = conn.execute("SELECT count(*) FROM experience").fetchone()[0]
                conn.execute("CREATE TABLE migration_fixture(id INTEGER PRIMARY KEY, label TEXT, body BLOB, duration REAL)")
                conn.execute("INSERT INTO migration_fixture VALUES(?,?,?,?)", (17, value, b"\x00\xff", 1.5))
            import_snapshot(path)
            self.assertEqual(pg("SELECT count(*) FROM unordinary_rehearsal.experience"), str(total))
            self.assertEqual(pg("SELECT p.experience_id FROM unordinary_rehearsal.play_session p "
                                "JOIN unordinary_rehearsal.household_saved s USING (household_id,experience_id) "
                                "WHERE p.household_id='fixture' AND p.id='play-1'"), "cup-kingdom")
            self.assertEqual(pg("SELECT encode(convert_to(label,'UTF8'),'hex') || ':' || "
                                "encode(body,'hex') || ':' || duration::text FROM "
                                "unordinary_rehearsal.migration_fixture WHERE id=17"),
                             value.encode().hex() + ":00ff:1.5")
            self.assertEqual(pg("SELECT count(*) > 0 FROM pg_constraint WHERE contype='f' AND "
                                "connamespace='unordinary_rehearsal'::regnamespace"), "t")
            with self.assertRaises((RuntimeError, BrokenPipeError)):
                import_snapshot(path)
            self.assertEqual(pg("SELECT count(*) FROM unordinary_rehearsal.experience"), str(total))
