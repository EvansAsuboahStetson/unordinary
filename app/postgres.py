"""PostgreSQL storage for the pilot. All SQL here comes from application code."""
from contextlib import contextmanager
from pathlib import Path

import psycopg
from fastapi import HTTPException
from psycopg.rows import dict_row


# Shared by all Unordinary processes targeting the same database. The pilot's
# read-check-write transactions require SQLite's single-writer ordering.
WRITE_LOCK = 1869505648
UTC_NOW = """to_char(clock_timestamp() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')"""


class Row(dict):
    """Existing queries use both named columns and positional scalar results."""

    def __getitem__(self, key):
        if isinstance(key, int):
            return tuple(self.values())[key]
        return super().__getitem__(key)


def row_factory(cursor):
    make_row = dict_row(cursor)
    return lambda values: Row(make_row(values))


class Connection:
    def __init__(self, raw):
        self.raw = raw

    def execute(self, sql, params=()):
        # PostgreSQL text cannot store NUL. A bounded user-provided reflection
        # or moderator reason can still contain one after JSON decoding.
        if any(isinstance(value, str) and "\x00" in value for value in params):
            raise HTTPException(422, "Text fields cannot include a null character.")
        statement = sql.strip()
        if statement == "BEGIN IMMEDIATE":
            return self.raw.execute("SELECT pg_advisory_xact_lock(%s)", (WRITE_LOCK,))
        if statement == "BEGIN":
            return self.raw.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        if statement.startswith("INSERT OR IGNORE INTO "):
            statement = statement.replace("INSERT OR IGNORE INTO ", "INSERT INTO ", 1)
            statement += " ON CONFLICT DO NOTHING"
        statement = statement.replace("strftime('%Y-%m-%dT%H:%M:%fZ','now')", UTC_NOW)
        statement = statement.replace("LIMIT -1 OFFSET", "OFFSET")
        statement = statement.replace("j.rowid", "j.insertion_order").replace("p.rowid", "p.insertion_order")
        return self.raw.execute(statement.replace("?", "%s"), params)


@contextmanager
def connection(dsn):
    with psycopg.connect(dsn, row_factory=row_factory, connect_timeout=10,
                         options="-c timezone=UTC") as raw:
        yield Connection(raw)


def initialize(conn):
    conn.execute("BEGIN IMMEDIATE")
    conn.execute("CREATE TABLE IF NOT EXISTS unordinary_schema_version (version INTEGER PRIMARY KEY)")
    versions = [row["version"] for row in conn.execute("SELECT version FROM unordinary_schema_version")]
    if versions == [3]:
        return
    if versions not in ([], [1], [2]):
        raise RuntimeError("Unsupported Unordinary PostgreSQL schema version.")
    migrations = Path(__file__).parent / "migrations"
    if not versions:
        conn.raw.execute((migrations / "001_postgres.sql").read_text())
    if versions != [2]:
        conn.raw.execute((migrations / "002_passport.sql").read_text())
    conn.raw.execute((migrations / "003_visitor_limits.sql").read_text())
    if versions:
        conn.execute("UPDATE unordinary_schema_version SET version=3")
    else:
        conn.execute("INSERT INTO unordinary_schema_version VALUES (3)")
