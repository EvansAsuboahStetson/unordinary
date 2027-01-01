from fastapi.testclient import TestClient
from app.main import create_app


def test_public_requests_private_export(tmp_path, monkeypatch):
    monkeypatch.setenv("UNORDINARY_ADMIN_PASSWORD", "synthetic-admin-password")
    with TestClient(create_app(tmp_path / "pilot.db")) as c:
        assert c.get("/join").status_code == 200
        assert c.get("/api/admin/pilot-interest.csv").status_code == 401
        for email, adult, expected in [("one@example.org",False,422),("=bad@example.org",True,422),
                                      ("One@example.org",True,200),("one@example.org",True,200)]:
            assert c.post("/api/pilot-interest",json={"email":email,"adult":adult}).status_code == expected
        assert c.post("/api/admin/login",json={"password":"synthetic-admin-password"}).is_success
        assert c.get("/api/admin/pilot-interest.csv").text.count("one@example.org") == 1


def test_interest_quota_leaves_room_for_other_families(tmp_path, monkeypatch):
    from app import pilot
    monkeypatch.setattr(pilot, "INTEREST_PER_NETWORK", 1)
    db = tmp_path / "interest.db"

    def submit(client, email):
        return client.post("/api/pilot-interest", json={"email": email, "adult": True})

    with TestClient(create_app(db), client=("192.0.2.1", 5000)) as first:
        assert submit(first, "one@example.org").status_code == 200
        assert submit(first, "one@example.org").status_code == 200
    with TestClient(create_app(db), client=("192.0.2.1", 5001)) as returning:
        assert submit(returning, "extra@example.org").status_code == 429
    with TestClient(create_app(db), client=("192.0.2.2", 5000)) as second:
        assert submit(second, "two@example.org").status_code == 200
    from app.store import Store
    with Store(db).connection() as conn:
        rows = conn.execute("SELECT email FROM pilot_interest ORDER BY email")
        assert [row["email"] for row in rows] == ["one@example.org", "two@example.org"]


def test_interest_retention_and_admin_removal(tmp_path, monkeypatch):
    from app.store import Store
    monkeypatch.setenv("UNORDINARY_ADMIN_PASSWORD", "synthetic-admin-password")
    db = tmp_path / "interest.db"
    path = "/api/admin/pilot-interest/remove"
    with TestClient(create_app(db)) as client:
        for name in ("old", "remove", "keep"):
            assert client.post("/api/pilot-interest", json={"email": name+"@example.org", "adult": True}).is_success
        with Store(db).connection() as conn:
            conn.execute("UPDATE pilot_interest SET requested_at=? WHERE email=?", ("2020-01-01 00:00:00", "old@example.org"))
        email = {"email": "Remove@example.org"}
        assert client.post(path, json=email).status_code == 401
        assert client.post("/api/admin/login", json={"password":"synthetic-admin-password"}).is_success
        assert client.post(path, json=email).is_success
        rows = client.get("/api/admin/pilot-interest.csv").text.splitlines()
        assert len(rows) == 2 and rows[1].startswith("keep@example.org,")
