import pytest

from app import main, media_worker


@pytest.mark.parametrize("environment", [None, "development"])
def test_development_starts(monkeypatch, tmp_path, environment):
    if environment is None:
        monkeypatch.delenv("UNORDINARY_ENV", raising=False)
    else:
        monkeypatch.setenv("UNORDINARY_ENV", environment)
    from fastapi.testclient import TestClient
    with TestClient(main.create_app(tmp_path / "test.sqlite3")) as client:
        assert client.get("/api/health").json() == {"status": "ok"}


@pytest.mark.parametrize("environment", ["staging", "production", "", "prod", "Development"])
def test_unsupported_environments_stop_before_side_effects(monkeypatch, environment):
    monkeypatch.setenv("UNORDINARY_ENV", environment)
    monkeypatch.setattr(main, "Store", lambda *args: pytest.fail("database store constructed"))
    monkeypatch.setattr(media_worker, "make_server", lambda: pytest.fail("worker socket opened"))
    with pytest.raises(RuntimeError):
        main.create_app()
    with pytest.raises(RuntimeError):
        media_worker.main()


@pytest.mark.parametrize("setting", [None, "0", "1"])
def test_managed_rehearsal_disables_uploads(monkeypatch, setting):
    from app.environment import video_uploads_enabled

    monkeypatch.setenv("UNORDINARY_AUTH_PROVIDER", "descope")
    if setting is None:
        monkeypatch.delenv("UNORDINARY_VIDEO_UPLOADS", raising=False)
    else:
        monkeypatch.setenv("UNORDINARY_VIDEO_UPLOADS", setting)
    if setting == "1":
        with pytest.raises(RuntimeError, match="video uploads"):
            video_uploads_enabled()
    else:
        assert not video_uploads_enabled()
