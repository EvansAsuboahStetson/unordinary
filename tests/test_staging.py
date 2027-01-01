import json
from unittest.mock import MagicMock

import psycopg

import pytest
from fastapi.testclient import TestClient

from app import main
from app.environment import staging_hostname


@pytest.fixture
def staging(monkeypatch, tmp_path):
    project = "PStaging"
    roster = tmp_path / "roster.json"
    roster.write_text(json.dumps({"issuer": project, "members": []}))
    config = {
        "UNORDINARY_ENV": "staging",
        "RENDER_EXTERNAL_HOSTNAME": "unordinary-staging.onrender.com",
        "DATABASE_URL": "postgresql://db.example.test/staging",
        "UNORDINARY_AUTH_PROVIDER": "descope",
        "UNORDINARY_HOUSEHOLD_AUTH": "1",
        "UNORDINARY_PRIVATE_CATALOG": "1",
        "UNORDINARY_VIDEO_UPLOADS": "0",
        "UNORDINARY_IDENTITY_MAP": str(roster),
        "DESCOPE_PROJECT_ID": project,
        "DESCOPE_ISSUER": project,
        "DESCOPE_HOUSEHOLD_FLOW": "household-email",
        "DESCOPE_ADMIN_FLOW": "admin-mfa",
    }
    for key, value in config.items():
        monkeypatch.setenv(key, value)
    return config


@pytest.mark.parametrize("key,value", [
    ("UNORDINARY_PRIVATE_CATALOG", "0"),
    ("UNORDINARY_AUTH_PROVIDER", "local"),
    ("UNORDINARY_VIDEO_UPLOADS", "1"),
    ("UNORDINARY_HOUSEHOLD_AUTH", "0"),
    ("DATABASE_URL", ""),
    ("DATABASE_URL", "POSTGRESQL://db.example.test/staging"),
    ("DATABASE_URL", "sqlite:///staging.db"),
    ("RENDER_EXTERNAL_HOSTNAME", "*.onrender.com"),
    ("RENDER_EXTERNAL_HOSTNAME", "unordinary-staging.onrender.com.evil.test"),
])
def test_staging_rejects_unsafe_configuration(staging, monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    with pytest.raises(RuntimeError):
        staging_hostname()


def test_render_rejects_implicit_development(monkeypatch):
    monkeypatch.delenv("UNORDINARY_ENV", raising=False)
    monkeypatch.setenv("RENDER", "true")
    with pytest.raises(RuntimeError, match="explicit staging"):
        staging_hostname()


def test_staging_pins_host_origin_and_requires_identity(staging, monkeypatch):
    # Simulate Render's TLS-terminating ingress; the app receives HTTP.
    host = staging["RENDER_EXTERNAL_HOSTNAME"]
    store = MagicMock()
    monkeypatch.setattr(main, "Store", lambda _: store)
    client = TestClient(main.create_app(), base_url="http://" + host)
    assert client.get("/api/identity/config").json()["provider"] == "descope"
    assert client.get("/api/experiences").status_code == 401
    assert client.get("/api/health", headers={"host": "localhost"}).status_code == 400
    health = client.get("/api/health")
    assert health.status_code == 200 and "Strict-Transport-Security" in health.headers
    store.connection.return_value.__enter__.return_value.execute.assert_called_once()
    store.connection.side_effect = psycopg.OperationalError("private connection detail")
    failed = client.get("/api/health")
    assert failed.status_code == 503 and "private" not in failed.text
    for origin in [None, "null", "http://" + host, "https://unrelated.example"]:
        headers = {"origin": origin} if origin is not None else {}
        response = client.post("/api/identity/household/session", headers=headers)
        assert response.status_code == 403
    response = client.post("/api/identity/household/session", headers={"origin": "https://" + host})
    assert response.status_code == 401


def test_render_edge_network_isolation(staging, monkeypatch):
    from starlette.requests import Request
    from fastapi import HTTPException
    from app.visitor_limits import visitor
    monkeypatch.setenv("RENDER", "true")
    def inbound(headers):
        return Request({"type":"http", "client":("10.0.0.5", 443), "headers":headers})
    for address in ("192.0.2.1", "192.0.2.2"):
        assert visitor(inbound([(b"cf-connecting-ip", address.encode())])) == address
    with pytest.raises(HTTPException) as error:
        visitor(inbound([]))
    assert error.value.status_code == 503
