"""Existing local regression tests deliberately run in the pre-account compatibility mode.

Account tests opt in explicitly and exercise the default account-enabled behavior.
"""
import pytest

@pytest.fixture(scope='session',autouse=True)
def legacy_pilot_for_existing_tests():
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv('UNORDINARY_HOUSEHOLD_AUTH','0')
        patch.delenv('UNORDINARY_MEDIA_SOCKET',raising=False)
        patch.setenv('UNORDINARY_TEST_IN_PROCESS_VIDEO','1')
        patch.delenv('UNORDINARY_VIDEO_HOUSEHOLD_MIB',raising=False)
        patch.delenv('UNORDINARY_VIDEO_LIBRARY_MIB',raising=False)
        yield


def pytest_addoption(parser):
    parser.addoption("--postgres-feature-matrix", action="store_true",
                     help="Run DB-backed feature tests on isolated, local PostgreSQL databases.")


def pytest_configure(config):
    config.addinivalue_line("markers", "sqlite_file: explicitly inspects or upgrades a SQLite file")


@pytest.fixture
def postgres_database_factory():
    import os
    import uuid
    from urllib.parse import urlsplit, urlunsplit
    import psycopg
    from psycopg import sql

    source = os.getenv("UNORDINARY_TEST_POSTGRES_URL")
    if not source:
        pytest.skip("set UNORDINARY_TEST_POSTGRES_URL to exercise PostgreSQL")
    parsed = urlsplit(source)
    if parsed.scheme not in {"postgres", "postgresql"} or parsed.hostname not in {"127.0.0.1", "localhost", "::1"} or parsed.query:
        pytest.fail("PostgreSQL tests require a loopback cluster URL without connection overrides")

    created = []
    with psycopg.connect(source, autocommit=True) as maintenance:
        def create():
            name = "unordinary_test_" + uuid.uuid4().hex
            maintenance.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
            created.append(name)
            return urlunsplit(parsed._replace(path="/" + name))

        try:
            yield create
        finally:
            for name in created:
                maintenance.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


@pytest.fixture(autouse=True)
def postgres_feature_matrix(request, monkeypatch):
    if not request.config.getoption("--postgres-feature-matrix"):
        return
    if request.node.get_closest_marker("sqlite_file"):
        pytest.skip("This test inspects a SQLite file directly")
    from pathlib import Path
    from app.store import Store

    # Preserve the fixtures' one-database-per-path semantics, including app
    # restarts inside a test. The application then uses its normal PG driver.
    databases = {}
    original = Store.__init__

    def init(store, path):
        if isinstance(path, Path):
            if path not in databases:
                databases[path] = request.getfixturevalue("postgres_database_factory")()
            path = databases[path]
        original(store, path)

    monkeypatch.setattr(Store, "__init__", init)
