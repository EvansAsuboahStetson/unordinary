import secrets

from fastapi.testclient import TestClient
import pytest

from app.main import create_app


def catalog_responses(client, headers=None):
    return [
        client.get('/api/experiences', headers=headers),
        client.post('/api/discover', json={}, headers=headers),
        client.get('/api/experiences/cup-kingdom', headers=headers),
        client.get('/api/experiences/cup-kingdom/lineage', headers=headers),
        client.get('/api/discovery/summary', headers=headers),
    ]


def test_only_household_session_opens_private_catalog(tmp_path, monkeypatch):
    admin_password = secrets.token_urlsafe(24)
    password = secrets.token_urlsafe(18)
    monkeypatch.setenv('UNORDINARY_PRIVATE_CATALOG', '1')
    monkeypatch.setenv('UNORDINARY_ADMIN_PASSWORD', admin_password)
    with TestClient(create_app(tmp_path / 'app.db', household_auth=True)) as client:
        assert all(r.status_code == 401 for r in catalog_responses(client))
        assert client.get('/account').status_code == 200
        assert client.get('/api/health').status_code == 200
        assert client.post('/api/admin/login', json={'password': admin_password}).status_code == 200
        assert all(r.status_code == 401 for r in catalog_responses(client))
        credentials = {'username': 'pilot-adult', 'password': password}
        added = client.post('/api/admin/households', json={**credentials, 'adult_confirmed': True})
        assert added.status_code == 201
        actor = added.json()['id']
        assert client.post('/api/household/login', json=credentials).status_code == 200
        assert all(r.status_code == 200 for r in catalog_responses(client, {
            'Sec-Fetch-Site': 'same-origin', 'X-Household-Context': actor,
        }))
        assert all(r.status_code == 409 for r in catalog_responses(client, {
            'Sec-Fetch-Site': 'same-origin', 'X-Household-Context': 'previous-household',
        }))
        assert client.post('/api/household/logout').status_code == 200
        assert all(r.status_code == 401 for r in catalog_responses(client))


@pytest.mark.parametrize('value,household_auth', [('1',False), ('',True), ('typo',True)])
def test_invalid_catalog_config_fails_before_database_initialization(tmp_path, monkeypatch, value, household_auth):
    monkeypatch.setenv('UNORDINARY_PRIVATE_CATALOG', value)
    path = tmp_path / 'unused.db'
    with pytest.raises(RuntimeError):
        create_app(path, household_auth=household_auth)
    assert not path.exists()


def test_default_still_permits_editorial_catalog(tmp_path, monkeypatch):
    monkeypatch.delenv('UNORDINARY_PRIVATE_CATALOG', raising=False)
    with TestClient(create_app(tmp_path / 'local.db', household_auth=True)) as client:
        assert client.get('/api/experiences').status_code == 200
        assert client.get('/api/discovery/summary').status_code == 401
