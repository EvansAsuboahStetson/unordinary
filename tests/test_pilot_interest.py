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
