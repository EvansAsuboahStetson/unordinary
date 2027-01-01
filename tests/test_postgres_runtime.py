"""Exercise the normal application startup against an isolated PostgreSQL database.

Set UNORDINARY_TEST_POSTGRES_URL to a local PostgreSQL URL with CREATEDB.
Each test creates its own randomly named database and removes it on teardown.
"""
import secrets
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def database_url(postgres_database_factory, monkeypatch):
    target = postgres_database_factory()
    monkeypatch.setenv("DATABASE_URL", target)
    return target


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
        invalid = {**play, "id": str(uuid.uuid4()), "reflection": "unavailable\x00text"}
        assert client.post("/api/experiences/cup-kingdom/plays", json=invalid).status_code == 422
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


def test_staging_postgres_managed_household_and_mfa(database_url, monkeypatch):
    import json
    import time

    import jwt
    from cryptography.hazmat.primitives.asymmetric import ec
    from descope import DescopeClient
    from app import managed_identity

    project = "PStagingSynthetic"
    issuer = "https://api.descope.com/v1/apps/" + project
    host = "unordinary-runtime-test.onrender.com"
    origin = "https://" + host
    roster = {"issuer": issuer, "members": [
        {"subject": "adult", "role": "household", "actor": "household_01", "adult_confirmed": True},
        {"subject": "operator", "role": "admin", "actor": "operator_01", "adult_confirmed": True},
    ]}
    monkeypatch.delenv("UNORDINARY_IDENTITY_MAP", raising=False)
    for key, value in {
        "UNORDINARY_ENV": "staging", "RENDER_EXTERNAL_HOSTNAME": host,
        "UNORDINARY_PRIVATE_CATALOG": "1", "UNORDINARY_AUTH_PROVIDER": "descope",
        "UNORDINARY_VIDEO_UPLOADS": "0", "UNORDINARY_HOUSEHOLD_AUTH": "1",
        "DESCOPE_PROJECT_ID": project, "DESCOPE_ISSUER": issuer,
        "DESCOPE_HOUSEHOLD_FLOW": "household-email", "DESCOPE_ADMIN_FLOW": "admin-mfa",
        "UNORDINARY_IDENTITY_ROSTER_JSON": json.dumps(roster),
    }.items():
        monkeypatch.setenv(key, value)

    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(private_key.public_key()))
    public_key.update(alg="ES256", kid="staging-test-key")
    monkeypatch.setattr(managed_identity, "DescopeClient",
                        lambda **options: DescopeClient(public_key=public_key, **options))

    def exchange(client, role, subject, methods, verified=True):
        now = int(time.time())
        claims = {"iss": issuer, "aud": project, "sub": subject, "iat": now, "exp": now + 300,
                  "drn": "DS", "email": "adult@example.test", "email_verified": verified, "amr": methods}
        token = jwt.encode(claims, private_key, algorithm="ES256", headers={"kid": public_key["kid"]})
        return client.post(f"/api/identity/{role}/session",
                           headers={"origin": origin, "authorization": "Bearer " + token})

    with TestClient(create_app(), base_url=origin) as client:
        assert client.get("/api/health").json() == {"status": "ok"}
        assert client.get("/api/experiences").status_code == 401
        assert exchange(client, "household", "adult", ["email"], verified=False).status_code == 403
        assert exchange(client, "household", "uninvited", ["email"]).status_code == 403
        assert exchange(client, "household", "adult", ["email"]).json()["id"] == "household_01"
        assert len(client.get("/api/experiences").json()) == 50
        assert client.get("/api/admin/submissions").status_code == 401
        assert exchange(client, "admin", "adult", ["email", "mfa"]).status_code == 403
        client.cookies.clear()
        assert exchange(client, "admin", "operator", ["email"]).status_code == 403
        assert exchange(client, "admin", "operator", ["email", "mfa"]).status_code == 200
        assert client.get("/api/admin/submissions").json() == []
        assert client.get("/api/experiences").status_code == 401
    with TestClient(create_app(), base_url=origin) as restarted:
        assert exchange(restarted, "household", "adult", ["email"]).json()["id"] == "household_01"
