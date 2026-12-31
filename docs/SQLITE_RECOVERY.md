# SQLite recovery drill before PostgreSQL migration

Run these commands from the repository root on the operator’s machine with a private destination directory on encrypted storage. Snapshots contain household records and can contain video and credentials. Keep them out of source control. Use unique filenames. Run the recovery drill first with synthetic data.

```sh
python3 scripts/sqlite_snapshot.py backup /path/to/source.sqlite3 /private/backup/pilot.sqlite3
python3 scripts/sqlite_snapshot.py restore /private/backup/pilot.sqlite3 /private/rehearsal/restored.sqlite3
```

The backup uses SQLite’s online backup interface to include committed WAL data. Restore creates a fresh, owner-only database, verifies SQLite integrity, foreign keys, and core table presence, and refuses an existing target or any leftover sidecar. Use a filesystem supporting hard links. Keep the destination directory under exclusive operator control. An active SQLite WAL source may need its existing WAL and SHM sidecars or permission for SQLite to initialize shared memory.

Verify the restored copy in an isolated local app instance. Check representative saved activities, household ownership, play history and remix ancestry. Record the snapshot time, restore time and verification outcome without including household content. For a final migration snapshot, stop all writers and keep the original volume intact. Cutover, offsite storage, encryption, retention, scheduling, and a managed PostgreSQL point-in-time restore drill remain separate operations.

## PostgreSQL import rehearsal

Use a new private database and a trusted operator role with permission to create schemas. Run the first drill on synthetic records. The separate `psql` client must be on PATH. Supply the connection using libpq settings (including an explicit `PGDATABASE`); keep credentials out of command arguments. For a hosted test database use TLS with server identity verification. Full snapshots can include video, credential hashes, sessions and reset records. Restrict access and dispose of the rehearsal database under the operator’s retention policy.

```sh
PGDATABASE=unordinary_migration_drill python3 scripts/postgres_rehearsal.py /private/backup/pilot.sqlite3
```

The importer verifies a private temporary snapshot, creates a new schema named `unordinary_rehearsal`, streams typed rows, checks each table count and recreates primary keys, full-column unique constraints and foreign keys in one transaction. It refuses to reuse an existing schema. A client-side conversion failure or server-side data error aborts the import. Choose a fresh disposable database for another drill. No source database is altered by the importer.

The rehearsal schema verifies transfers. For a fresh staging installation, the application instead creates its writable tables from `app/migrations/001_postgres.sql` in the database selected by `DATABASE_URL`. Rehearsal data stays in its own schema. Importing existing households into the running app requires a separate cutover. Production backup scheduling and managed-service recovery require a separate exercise.

The opt-in integration test initializes the full current catalog and an extra synthetic fixture, verifies exact text and binary transfer and a duplicate run's refusal. It requires an empty database supplied via libpq and leaves its schema in that disposable database for inspection.

```sh
PGDATABASE=unordinary_disposable_test UNORDINARY_TEST_PG=1 python -m pytest -q tests/test_postgres_rehearsal.py
```
