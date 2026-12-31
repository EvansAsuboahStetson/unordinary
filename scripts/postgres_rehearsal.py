"""Import a verified SQLite snapshot into a fresh PostgreSQL rehearsal schema."""
import argparse
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile
from contextlib import closing

if __package__:
    from .sqlite_snapshot import copy_verified
else:
    from sqlite_snapshot import copy_verified

SCHEMA = "unordinary_rehearsal"
COLUMN_TYPES = {"INTEGER": "bigint", "TEXT": "text", "BLOB": "bytea", "REAL": "double precision"}


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", value):
        raise ValueError("Unexpected database identifier.")
    return '"' + value + '"'


def copy_value(value, declared_type):
    if value is None:
        return r"\N"
    if declared_type == "BLOB" and isinstance(value, bytes):
        value = r"\x" + value.hex()
    elif declared_type == "INTEGER" and type(value) is int:
        return str(value)
    elif declared_type == "REAL" and type(value) in (int, float):
        return str(value)
    elif declared_type != "TEXT" or not isinstance(value, str):
        raise ValueError("Unexpected SQLite storage class for declared column.")
    if "\x00" in value:
        raise ValueError("PostgreSQL text cannot represent an embedded NUL.")
    return value.replace("\\", "\\\\").replace("\t", r"\t").replace("\r", r"\r").replace("\n", r"\n")


def write_import(connection, stream):
    stream.write("BEGIN;\nSET LOCAL search_path = pg_catalog;\n")
    stream.write(f"CREATE SCHEMA {SCHEMA};\nREVOKE ALL ON SCHEMA {SCHEMA} FROM PUBLIC;\n")
    tables = connection.execute(
        "SELECT name FROM sqlite_schema WHERE type='table' AND name NOT GLOB 'sqlite_*' ORDER BY name"
    )
    foreign_keys = []
    for (name,) in tables:
        table = identifier(name)
        columns = connection.execute(f"PRAGMA table_xinfo({table})").fetchall()
        declarations = []
        for _, col, kind, required, _, _, hidden in columns:
            if hidden or kind not in COLUMN_TYPES:
                raise ValueError("Unsupported SQLite column definition.")
            declarations.append(identifier(col) + " " + COLUMN_TYPES[kind] + (" NOT NULL" if required else ""))
        primary = sorted((row[5], identifier(row[1])) for row in columns if row[5])
        if primary:
            declarations.append("PRIMARY KEY (" + ", ".join(col for _, col in primary) + ")")
        for _, idx_name, unique, origin, partial in connection.execute(f"PRAGMA index_list({table})"):
            if unique and origin != "pk" and not partial:
                names = connection.execute("SELECT name FROM pragma_index_info(?) ORDER BY seqno", (idx_name,))
                declarations.append("UNIQUE (" + ", ".join(identifier(row[0]) for row in names) + ")")
        qualified = f"{SCHEMA}.{table}"
        groups = {}
        for fk in connection.execute(f"PRAGMA foreign_key_list({table})"):
            groups.setdefault(fk[0], []).append(fk)
        for group in groups.values():
            group.sort(key=lambda row: row[1])
            _, _, parent, _, _, on_update, on_delete, _ = group[0]
            actions = {"NO ACTION", "RESTRICT", "CASCADE", "SET NULL", "SET DEFAULT"}
            if on_update not in actions or on_delete not in actions:
                raise ValueError("Unsupported foreign-key action.")
            child_columns = ", ".join(identifier(row[3]) for row in group)
            parent_columns = ", ".join(identifier(row[4]) for row in group)
            foreign_keys.append(f"ALTER TABLE {qualified} ADD FOREIGN KEY ({child_columns}) "
                                f"REFERENCES {SCHEMA}.{identifier(parent)} ({parent_columns}) "
                                f"ON UPDATE {on_update} ON DELETE {on_delete};")

        stream.write(f"CREATE TABLE {qualified} ({', '.join(declarations)});\n")
        stream.write(f"COPY {qualified} FROM STDIN;\n")
        count = 0
        for row in connection.execute(f"SELECT * FROM {table}"):
            stream.write("\t".join(copy_value(value, col[2]) for value, col in zip(row, columns, strict=True)) + "\n")
            count += 1
        stream.write("\\.\n")
        stream.write(f"DO $$ BEGIN IF (SELECT count(*) FROM {qualified}) <> {count} THEN "
                     "RAISE EXCEPTION 'Row count mismatch'; END IF; END $$;\n")
    for constraint in foreign_keys:
        stream.write(constraint + "\n")
    stream.write("COMMIT;\n")


def import_snapshot(source):
    if not os.getenv("PGDATABASE"):
        raise ValueError("Set PGDATABASE explicitly to the private rehearsal database.")
    with tempfile.TemporaryDirectory() as tmp:
        checked = Path(tmp) / "checked.sqlite3"
        copy_verified(source, checked)
        # Disable startup scripts and stop on the first SQL error. Closing the
        # pipe before COMMIT rolls back the entire new schema on local failures.
        with closing(sqlite3.connect(checked.as_uri() + "?mode=ro", uri=True)) as sqlite:
            with subprocess.Popen(
                ["psql", "-X", "-w", "-q", "-v", "ON_ERROR_STOP=1"],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                text=True, encoding="utf-8", env={**os.environ, "PGCLIENTENCODING": "UTF8"},
            ) as target:
                with target.stdin as stream:
                    write_import(sqlite, stream)
                if target.wait():
                    raise RuntimeError("PostgreSQL import failed; check connectivity, privileges, and schema availability.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    try:
        import_snapshot(parser.parse_args().source)
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as error:
        parser.exit(1, f"Rehearsal failed: {error}\n")
    print("Rehearsal import committed; all table counts matched.")
