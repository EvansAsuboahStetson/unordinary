"""Exercise the normal application startup against an isolated PostgreSQL database.

Set UNORDINARY_TEST_POSTGRES_URL to a local PostgreSQL URL with CREATEDB.
Each test creates its own randomly named database and removes it on teardown.
"""
import os
import secrets
import uuid
from urllib.parse import urlsplit, urlunsplit

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def database_url(monkeypatch):
    source = os.getenv("UNORDINARY_TEST_POSTGRES_URL")
    if not source:
        pytest.skip("set UNORDINARY_TEST_POSTGRES_URL to exercise PostgreSQL")
    import psycopg
    from psycopg import sql

    parsed = urlsplit(source)
    if parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        pytest.fail("PostgreSQL runtime tests require a local disposable cluster")
    database = "unordinary_test_" + uuid.uuid4().hex
    target = urlunsplit(parsed._replace(path="/" + database))
    with psycopg.connect(source, autocommit=True) as maintenance:
        maintenance.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database)))
        try:
            monkeypatch.setenv("DATABASE_URL", target)
            yield target
        finally:
            maintenance.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(database)))


def test_private_household_postgres_persistence(database_url, monkeypatch):
    import psycopg

    admin_password = secrets.token_urlsafe(24)
    password = secrets.token_urlsafe(24)
    monkeypatch.setenv("UNORDINARY_ADMIN_PASSWORD", admin_password)
    monkeypatch.setenv("UNORDINARY_PRIVATE_CATALOG", "1")
    monkeypatch.setenv("UNORDINARY_VIDEO_UPLOADS", "0")
    accounts = [
        {"username": name, "password": password}
        for name in ("runtime-first", "runtime-second")
    ]
    with TestClient(create_app(household_auth=True)) as client:
        assert client.get("/api/experiences").status_code == 401
        assert client.post("/api/admin/login", json={"password": admin_password}).is_success
        for account in accounts:
            assert client.post("/api/admin/households", json={**account, "adult_confirmed": True}).status_code == 201
        client.cookies.clear()
        assert client.post("/api/household/login", json=accounts[0]).is_success
        assert len(client.get("/api/experiences").json()) == 50
        assert client.get("/api/admin/submissions").status_code == 401
        assert client.put("/api/experiences/cup-kingdom/saved").is_success
        play = {"id": str(uuid.uuid4()), "outcome": "completed", "reflection": "Played together."}
        assert client.post("/api/experiences/cup-kingdom/plays", json=play).status_code == 201
        assert client.post("/api/experiences/cup-kingdom/plays", json={**play, "outcome": "stopped"}).status_code == 409
        client.cookies.clear()
        assert client.post("/api/household/login", json=accounts[1]).is_success
        assert client.get("/api/workshop").json()["saved"] == []
        assert client.get("/api/plays").json()["entries"] == []

    with psycopg.connect(database_url) as check:
        assert check.execute("SELECT count(*) FROM household_saved").fetchone() == (1,)
        assert check.execute("SELECT count(*) FROM play_session").fetchone() == (1,)
    with TestClient(create_app(household_auth=True)) as restarted:
        assert restarted.post("/api/household/login", json=accounts[0]).is_success
        assert restarted.get("/api/plays").json()["entries"][0]["reflection"] == "Played together."
        assert restarted.get("/api/workshop").json()["saved"][0]["id"] == "cup-kingdom"
