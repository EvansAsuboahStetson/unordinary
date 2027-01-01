import json
import secrets
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from descope import DescopeClient
from fastapi.testclient import TestClient

from app import household, managed_identity
from app.main import create_app
from app.store import Store


@pytest.fixture
def setup(tmp_path, monkeypatch):
    db = tmp_path / "pilot.sqlite3"
    store = Store(db)
    store.initialize()
    password = secrets.token_urlsafe(18)
    account = household.provision(store, household.Provision(username="rehearsal", password=password,
                                                              adult_confirmed=True))
    roster = tmp_path / "map.json"
    project = "P" + "A" * 27
    issuer = "https://console.descope.com/v1/apps/" + project
    roster.write_text(json.dumps({"issuer": issuer, "members": [
        {"role": "household", "subject": "adult", "actor": account["id"], "adult_confirmed": True},
        {"role": "household", "subject": "other-adult", "actor": "other-home", "adult_confirmed": True},
        {"role": "admin", "subject": "moderator", "actor": "operator-a", "adult_confirmed": True},
    ]}))
    for key, value in {
        "UNORDINARY_AUTH_PROVIDER":"descope", "DESCOPE_PROJECT_ID":project, "DESCOPE_ISSUER":issuer,
        "UNORDINARY_IDENTITY_MAP":str(roster), "DESCOPE_HOUSEHOLD_FLOW":"home-flow",
        "DESCOPE_ADMIN_FLOW":"ops-flow", "UNORDINARY_ADMIN_PASSWORD":password,
    }.items():
        monkeypatch.setenv(key, value)
    private = ec.generate_private_key(ec.SECP256R1())
    key = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(private.public_key()))
    key.update(alg="ES256", kid="test-key")
    monkeypatch.setattr(managed_identity, "DescopeClient", lambda **kwargs: DescopeClient(public_key=key, **kwargs))

    def token(subject="adult", **extra):
        now = int(time.time())
        claims = {"iss": issuer, "aud": project, "sub": subject, "iat": now, "exp":now+300,
                  "drn":"DS", "email":"adult@example.test", "email_verified":True, "amr":["email"], **extra}
        return jwt.encode(claims, private, algorithm="ES256", headers={"kid":"test-key"})

    with TestClient(create_app(db, household_auth=True), base_url="https://localhost") as client:
        yield client, token, password, account, store, roster


def exchange(client, role, token):
    return client.post("/api/identity/" + role + "/session", headers={"Authorization":"Bearer " + token})


def test_household_session_and_legacy_fallback(setup):
    client, token, password, account, store, _ = setup
    assert client.get("/api/identity/config").json()["provider"] == "descope"
    assert client.get("/api/experiences").status_code == 401
    assert client.post("/api/household/login", json={"username":"rehearsal","password":password}).status_code == 404
    assert client.post("/api/household/reset-password", json={}).status_code == 404
    assert client.post("/api/admin/login", json={"password":password}).status_code == 403
    old = secrets.token_urlsafe(32)
    with store.connection() as conn:
        conn.execute("INSERT INTO household_session VALUES(?,?,?)",
                     (household.digest(old), account['id'], int(time.time())+500))
    client.cookies.set(household.COOKIE, old)
    assert client.get("/api/experiences").status_code == 401
    response = exchange(client, "household", token())
    assert response.status_code == 200 and response.json()['id'] == account['id']
    assert "HttpOnly" in response.headers["set-cookie"] and "Secure" in response.headers["set-cookie"]
    assert client.get("/api/household/session").json()["household"]["id"] == account["id"]
    assert client.get("/api/experiences").status_code == 200
    assert client.get("/api/admin/submissions").status_code == 401
    assert exchange(client, "admin", token(amr=["mfa"])).status_code == 403
    assert client.post("/api/household/logout").status_code == 200
    assert client.get("/api/experiences").status_code == 401


@pytest.mark.parametrize('claims,status', [
    ({"email_verified":False},403), ({"email_verified":"true"},403), ({"email":None},403),
    ({"sub":"uninvited"},403), ({"iss":"another-issuer"},401),
    ({"aud":"another-project"},401), ({"exp":1},401), ({"drn":"DR"},401),
    ({"dsub":"delegated-identity"},401), ({"drn":"other", "token_type":"access_token"},401),
])
def test_invalid_or_unmapped_tokens(setup, claims, status):
    client, token, *_ = setup
    assert exchange(client,"household",token(**claims)).status_code == status
    assert client.get("/api/household/session").json()["household"] is None


def test_mfa_and_named_decision(setup):
    client, token, password, _, store, _ = setup
    assert exchange(client,"admin",token("moderator")).status_code == 403
    assert exchange(client,"admin",token("moderator",amr="mfa")).status_code == 403
    assert exchange(client,"admin",token("moderator",amr=["email","mfa"])).status_code == 200
    assert client.get("/api/admin/session").json() == {"role":"admin"}
    assert client.get("/api/experiences").status_code == 401
    assert client.post("/api/admin/households/reset-code",json={"username":"rehearsal"}).status_code == 403
    assert client.post("/api/admin/households", json={"username":"second","password":password,
                                                      "adult_confirmed":True}).status_code == 403
    assert exchange(client,"household",token()).status_code == 200
    activity = {"title":"Invent a game", "description":"Invent a paper game together.", "category":"game",
                "setting":"indoors", "mood":"playful", "minutes":10, "min_players":2, "max_players":3,
                "materials":["paper"],"steps":["Gather paper.","Play a round."],"safety":"Clear the floor."}
    saved = client.post("/api/experiences",json=activity)
    assert saved.status_code == 201, saved.text
    result = client.post("/api/admin/submissions/"+saved.json()["id"]+"/decision",
                         json={"action":"reject","version":0,"reason":"Needs a clearer ending."})
    assert result.status_code == 200, result.text
    with store.connection() as conn:
        row = conn.execute("SELECT operator_id FROM review_operator JOIN review_event ON event_id=id WHERE experience_id=?",
                           (saved.json()["id"],)).fetchone()
    assert row["operator_id"] == "operator-a"
    assert client.post("/api/admin/logout").status_code == 200
    assert client.get("/api/admin/session").status_code == 401
    assert client.get("/api/experiences").status_code == 200


def test_reject_nonadult_and_ambiguous_mapping(setup):
    _, _, _, _, store, path = setup
    roster = json.loads(path.read_text())
    roster["members"].append(roster["members"][0])
    path.write_text(json.dumps(roster))
    with pytest.raises(RuntimeError, match="unique identity"):
        managed_identity.configured_identity(store)
    roster["members"] = [{**roster["members"][0],"adult_confirmed":False}]
    path.write_text(json.dumps(roster))
    with pytest.raises(RuntimeError, match="valid operator-managed"):
        managed_identity.configured_identity(store)


def test_admin_exchange_rotates_previous_cookie(setup):
    client, token, *_ = setup
    assert exchange(client, "admin", token("moderator", amr=["mfa"])).status_code == 200
    previous = client.cookies.get("unordinary_managed_admin")
    assert exchange(client, "admin", token("moderator", amr=["mfa"])).status_code == 200
    assert client.get("/api/admin/session").status_code == 200
    assert client.get("/api/admin/session", headers={"cookie":"unordinary_managed_admin="+previous}).status_code == 401


@pytest.mark.parametrize("key", ["DESCOPE_PUBLIC_KEY", "DESCOPE_AUTH_MANAGEMENT_KEY", "DESCOPE_MANAGEMENT_KEY"])
def test_reject_sdk_configuration_overrides(setup, monkeypatch, key):
    _, _, _, _, store, _ = setup
    monkeypatch.setenv(key, "synthetic-override")
    with pytest.raises(RuntimeError):
        managed_identity.configured_identity(store)


def test_exchange_budget_precedes_sdk_and_is_separate_by_role(setup, monkeypatch):
    client, token, *_ = setup
    monkeypatch.setattr(managed_identity, "EXCHANGES_PER_MINUTE", 1)
    assert exchange(client, "household", token("uninvited")).status_code == 403
    assert exchange(client, "household", token()).status_code == 429
    assert exchange(client, "admin", token("moderator", amr=["mfa"])).status_code == 200
    with TestClient(client.app, base_url="https://localhost", client=("192.0.2.2", 50000)) as family:
        assert exchange(family, "household", token()).status_code == 200



def test_managed_signin_page_isolates_provider_permissions(setup):
    client, *_ = setup
    for path in ("/identity/household", "/identity/admin"):
        response = client.get(path)
        assert response.status_code == 200
        assert "https://api.descope.com" in response.headers["content-security-policy"]
        assert "https://descopecdn.com/npm/@descope/" in response.headers["content-security-policy"]
    assert client.get("/identity/other").status_code == 404
    for path in ("/account", "/admin", "/static/identity.html", "/api/identity/config", "/identity/other"):
        assert "descope" not in client.get(path).headers["content-security-policy"]


@pytest.mark.parametrize("role", ["household", "admin"])
def test_managed_signin_browser_with_synthetic_flow(setup, role):
    """Drive the real UI and API while stubbing only the third-party component."""
    import os
    import shutil
    from pathlib import Path
    from playwright.sync_api import expect, sync_playwright

    client, token, *_ = setup
    exchanges = []
    external_requests = []
    shim = """export async function loadComponent() {
        customElements.define('descope-wc', class extends HTMLElement {});
    }"""
    def route_request(route):
        request = route.request
        if not request.url.startswith("https://localhost/"):
            external_requests.append(request.url)
            route.abort()
            return
        path = request.url.removeprefix("https://localhost")
        if path == "/static/identity-sdk.js":
            route.fulfill(content_type="text/javascript", body=shim)
            return
        if path == "/api/identity/" + role + "/session":
            exchanges.append((request.method, request.post_data))
        # Let Chromium own cookie acceptance and path scoping across navigations.
        client.cookies.clear()
        response = client.request(request.method, path, headers=request.all_headers(),
                                  content=request.post_data_buffer, follow_redirects=False)
        route.fulfill(status=response.status_code, headers=dict(response.headers), body=response.content)

    with sync_playwright() as playwright:
        executable = os.getenv("CHROMIUM_PATH")
        if not executable and not Path(playwright.chromium.executable_path).is_file():
            executable = shutil.which("chromium")
        browser = playwright.chromium.launch(headless=True, **({"executable_path": executable} if executable else {}))
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.route("**/*", route_request)
            entry = "/admin" if role == "admin" else "/account#reset"
            page.goto("https://localhost" + entry)
            link = page.locator("#managed-admin-login" if role == "admin" else "#managed-login")
            expect(link).to_be_visible()
            expect(page.locator("#login" if role == "admin" else "#recovery")).to_be_hidden()
            link.click()
            flow = page.locator("descope-wc")
            expect(flow).to_have_attribute("flow-id", "ops-flow" if role == "admin" else "home-flow")
            signed = token("moderator", amr=["mfa"]) if role == "admin" else token()
            flow.evaluate("(el,jwt) => el.dispatchEvent(new CustomEvent('success',{detail:{sessionJwt:jwt}}))", signed)
            expect(page).to_have_url("https://localhost/admin" if role == "admin" else "https://localhost/")
            if role == "admin":
                expect(page.locator("#queue")).to_be_visible()
                expect(page.locator("#household-admin")).to_be_hidden()
            else:
                expect(page.locator("#discover")).to_be_visible()
                expect(page.locator("#household-nav .house-name")).to_have_text("Your household")
                page.goto("https://localhost/account")
                expect(page.locator("#account-title")).to_have_text("Your household")
                page.get_by_text("Delete household", exact=True).click()
                expect(page.get_by_label("Type DELETE to confirm")).to_be_visible()
                expect(page.locator("#privacy")).to_contain_text("journeys that depend on them")
            assert exchanges == [("POST", None)]
            assert external_requests == []
            if role == "household":
                # The real loader must refuse modified CDN bytes before any exchange.
                page.route("**/static/identity-sdk.js", lambda r: r.fulfill(
                    content_type="text/javascript", body=client.get("/static/identity-sdk.js").text))
                page.route("https://descopecdn.com/**", lambda r: r.fulfill(
                    content_type="text/javascript", headers={"Access-Control-Allow-Origin":"*"},
                    body="window.modifiedProviderLoaded = true;"))
                page.goto("https://localhost/identity/household")
                expect(page.get_by_role("status")).to_contain_text("could not load")
                assert not page.evaluate("Boolean(window.modifiedProviderLoaded)")
                assert len(exchanges) == 1
        finally:
            browser.close()


def test_staging_roster_bootstrap_is_retriable_and_scoped(setup, monkeypatch):
    _, _, _, _, store, roster_path = setup
    roster = json.loads(roster_path.read_text())
    roster["members"][0]["actor"] = "new-phone-household"
    monkeypatch.setenv("UNORDINARY_IDENTITY_ROSTER_JSON", json.dumps(roster))
    with pytest.raises(RuntimeError, match="exactly one"):
        managed_identity.configured_identity(store)
    monkeypatch.delenv("UNORDINARY_IDENTITY_MAP")
    managed = managed_identity.configured_identity(store)
    managed.provision_roster_households()
    managed.provision_roster_households()
    assert managed.account("new-phone-household") is not None
    assert managed.account("operator-a") is None
    with store.connection() as conn:
        assert conn.execute("SELECT count(*) FROM household_security_event WHERE household_id=?",
                            ("new-phone-household",)).fetchone()[0] == 1


def test_return_to_typed_rule_after_twenty_minutes(setup, monkeypatch):
    import os
    from types import SimpleNamespace
    from playwright.sync_api import sync_playwright, expect

    client, token, _, first, store, _ = setup
    managed_identity.configured_identity(store).provision_roster_households()
    other_token = token("other-adult")
    assert exchange(client, "household", token()).is_success
    cookie = client.cookies.get(managed_identity.COOKIE["household"])
    now = int(time.time())
    rule = "Give the smallest tower two rolls."

    # Use the real managed app for each browser request. Advance only its grant clock.
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        page = browser.new_page()
        def serve(route):
            req = route.request
            headers = {k:v for k,v in req.headers.items()
                       if k in ("content-type", "x-household-context", "origin")}
            res = client.request(req.method, req.url, headers=headers, content=req.post_data_buffer)
            route.fulfill(status=res.status_code, content_type=res.headers.get("content-type"), body=res.content)
        page.route("https://localhost/**", serve)
        page.goto("https://localhost/?experience=cup-kingdom")
        page.get_by_role("button", name="Did you change a rule?").click()
        field = page.get_by_label("What rule did your kid change?")
        field.fill(rule)
        monkeypatch.setattr(managed_identity, "time", SimpleNamespace(
            time=lambda: now+1200, monotonic=time.monotonic))
        page.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(field).to_have_value(rule)
        assert client.get("/api/household/session").json()["household"]["id"] == first["id"]
        page.get_by_role("button", name="Save our version").click()
        expect(page.get_by_text("You made it your own.")).to_be_visible()
        draft, = client.get("/api/household/drafts").json()
        assert draft["fields"]["change_note"] == rule
        # The DB grant also survives creating a fresh application instance.
        from starlette.requests import Request
        req = Request({"type":"http", "headers":[(b"cookie", (
            managed_identity.COOKIE["household"]+"="+cookie).encode())]})
        assert managed_identity.configured_identity(store).identify(req)["id"] == first["id"]
        monkeypatch.setattr(managed_identity, "time", time)
        page.goto("https://localhost/?experience=cup-kingdom")
        page.get_by_role("button", name="Did you change a rule?").click()
        field.fill("A second unfinished rule.")
        client.cookies.clear()
        page.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(page.get_by_text("Sign in again to continue")).to_be_visible()
        expect(field).to_be_hidden()
        assert exchange(client, "household", token()).is_success
        page.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(field).to_be_visible()
        expect(field).to_have_value("A second unfinished rule.")
        assert exchange(client, "household", other_token).is_success
        page.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(page.get_by_text("Household changed", exact=True)).to_be_visible()
        expect(page.get_by_text(rule, exact=True)).to_be_hidden()
        assert client.get("/api/household/drafts").json() == []
        assert client.put("/api/household/drafts/"+draft["id"], json={
            "version":1, "step":0, "fields":{"title":"Another household"}}).status_code == 404
        browser.close()


def test_deleted_household_stays_removed_after_roster_bootstrap(setup):
    client, token, _, account, store, _ = setup
    assert exchange(client, "household", token()).is_success
    path = "/api/household/data"
    headers = {"X-Household-Context": account["id"]}
    assert client.request("DELETE", path, json={"username":account["username"]}, headers=headers).status_code == 400
    assert client.request("DELETE", path, json={"confirmation":"delete"}, headers=headers).status_code == 400
    assert client.request("DELETE", path, json={"confirmation":"DELETE"}).status_code == 409
    assert client.request("DELETE", path, json={"confirmation":"DELETE"}, headers=headers).is_success
    managed_identity.configured_identity(store).provision_roster_households()
    assert exchange(client, "household", token()).status_code == 403
    assert exchange(client, "household", token("other-adult")).is_success
    assert client.get("/api/household/data").json()["household"]["id"] == "other-home"
