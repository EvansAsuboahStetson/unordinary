"""Descope identity exchange for the single-process development rehearsal."""
import logging
import os
import re
import secrets
import time
from collections import deque
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from threading import Lock
from typing import Literal

import httpx
import jwt
from descope import AuthException, DescopeClient
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from . import household, ownership, security


class Member(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    subject: str = Field(min_length=1, max_length=160)
    role: Literal["household", "admin"]
    actor: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    adult_confirmed: bool

    @field_validator("adult_confirmed")
    @classmethod
    def confirm_adult(cls, value):
        if not value:
            raise ValueError("An adult account confirmation is required.")
        return value


class Roster(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    issuer: str
    members: list[Member] = Field(max_length=128)


@dataclass(frozen=True)
class Grant:
    role: str
    actor: str
    expires: int


EXCHANGES_PER_MINUTE = 80
COOKIE = {"household": "unordinary_managed_household", "admin": "unordinary_managed_admin"}
PATH = {"household": "/", "admin": "/api"}


def configured_identity(store):
    provider = os.getenv("UNORDINARY_AUTH_PROVIDER", "local")
    if provider == "local":
        return None
    if provider != "descope":
        raise RuntimeError("UNORDINARY_AUTH_PROVIDER must be local or descope.")
    project = os.getenv("DESCOPE_PROJECT_ID", "")
    issuer = os.getenv("DESCOPE_ISSUER", "")
    if not re.fullmatch(r"[A-Za-z0-9]{1,128}", project) or not issuer:
        raise RuntimeError("Configure the Descope project ID and exact token issuer.")
    if issuer not in {project, "https://api.descope.com/" + project,
                      "https://console.descope.com/v1/apps/" + project,
                      "https://api.descope.com/v1/apps/" + project}:
        raise RuntimeError("Unsupported issuer for the Descope cloud rehearsal.")
    flows = [os.getenv(key, "") for key in ("DESCOPE_HOUSEHOLD_FLOW", "DESCOPE_ADMIN_FLOW")]
    if not all(re.fullmatch(r"[A-Za-z0-9_-]{1,128}", flow) for flow in flows):
        raise RuntimeError("Configure both Descope flow IDs.")
    try:
        inline = os.getenv("UNORDINARY_IDENTITY_ROSTER_JSON")
        roster_file = os.getenv("UNORDINARY_IDENTITY_MAP")
        if bool(inline) == bool(roster_file):
            raise RuntimeError("Configure exactly one operator-managed identity roster.")
        roster = Roster.model_validate_json(inline or Path(roster_file).read_bytes())
    except (KeyError, OSError, ValidationError):
        raise RuntimeError("Configure a valid operator-managed identity map.") from None
    if roster.issuer != issuer:
        raise RuntimeError("Identity map issuer does not match the configured issuer.")
    identities = {m.subject: m for m in roster.members}
    if len(identities) != len(roster.members) or len({(m.role, m.actor) for m in roster.members}) != len(identities):
        raise RuntimeError("Each subject and each actor must have a unique identity mapping.")
    if any(os.environ.get(key) for key in ("DESCOPE_MANAGEMENT_KEY", "DESCOPE_AUTH_MANAGEMENT_KEY")):
        raise RuntimeError("Remove Descope management credentials from the web process.")
    if os.environ.get("DESCOPE_PUBLIC_KEY"):
        raise RuntimeError("Remove the static Descope public key override; the rehearsal uses project JWKS.")
    client = DescopeClient(project_id=project, timeout_seconds=5, jwt_validation_leeway=0,
                           base_url="https://api.descope.com")
    return ManagedIdentity(store, project, issuer, flows, identities, client)


class ManagedIdentity:
    def __init__(self, store, project, issuer, flows, identities, client):
        self.store = store
        self.project = project
        self.issuer = issuer
        self.flows = flows
        self.identities = identities
        self.client = client
        self.grants = {}
        self.attempts = {"household": deque(), "admin": deque()}
        self.lock = Lock()

    def provision_roster_households(self):
        """Initialize empty workspaces only for explicitly rostered adult households."""
        with self.store.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            for member in self.identities.values():
                if member.role != "household":
                    continue
                if conn.execute("SELECT 1 FROM household WHERE id=?", (member.actor,)).fetchone():
                    continue
                label = "household-" + sha256(member.actor.encode()).hexdigest()[:12]
                password_hash = household.hash_password(secrets.token_urlsafe(32))
                conn.execute("INSERT INTO household(id,username,password_hash) VALUES(?,?,?)",
                             (member.actor, label, password_hash))
                ownership.security_event(conn, member.actor, "provisioned")

    def config(self):
        return dict(provider="descope", project_id=self.project, household_flow=self.flows[0],
                    admin_flow=self.flows[1])

    def account(self, actor):
        with self.store.connection() as conn:
            row = conn.execute("SELECT id,username FROM household WHERE id=?", (actor,)).fetchone()
            return dict(row) if row else None

    def cookie_key(self, role, request):
        value = request.cookies.get(COOKIE[role], "")
        if not value or len(value) > 128:
            return None
        return sha256(value.encode()).digest()

    def grant(self, role, request):
        key = self.cookie_key(role, request)
        with self.lock:
            grant = self.grants.get(key)
            if grant and grant.role == role and grant.expires > time.time():
                return grant
        return None

    def identify(self, request):
        grant = self.grant("household", request)
        return self.account(grant.actor) if grant else None

    def require(self, request: Request):
        account = self.identify(request)
        if account is None:
            raise HTTPException(401, "Sign in to your household.")
        security.check_context(request, account["id"])
        return account["id"]

    def require_admin(self, request: Request):
        grant = self.grant("admin", request)
        if grant is None:
            raise HTTPException(401, "Sign in as an administrator with MFA.")
        return grant.actor

    def logout(self, role, request, response):
        with self.lock:
            self.grants.pop(self.cookie_key(role, request), None)
        response.delete_cookie(COOKIE[role], path=PATH[role], secure=True, httponly=True, samesite="strict")

    def exchange(self, role, request, response):
        authorization = request.headers.get("authorization", "")
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token or len(token) > 16384:
            raise HTTPException(401, "A Descope session is required.")
        with self.lock:
            now = time.monotonic()
            attempts = self.attempts[role]
            while attempts and attempts[0] <= now - 60:
                attempts.popleft()
            if len(attempts) >= EXCHANGES_PER_MINUTE:
                raise HTTPException(429, "Too many sign-in attempts. Try again in one minute.")
            attempts.append(now)
        try:
            claims = self.client.validate_session(token, audience=self.project)
        except (AuthException, jwt.PyJWTError, ValueError, TypeError, KeyError, httpx.HTTPError) as exc:
            logging.getLogger(__name__).warning("Descope validation failed (%s)", type(exc).__name__)
            raise HTTPException(401, "Unable to validate this Descope session.") from None
        now = int(time.time())
        expires = claims.get("exp")
        if claims.get("iss") != self.issuer:
            logging.getLogger(__name__).warning("Validated session has an unexpected issuer")
        if (claims.get("drn") != "DS" or claims.get("iss") != self.issuer
                or type(expires) is not int or expires <= now
                or not isinstance(claims.get("sub"), str) or claims.get("dsub")):
            raise HTTPException(401, "Invalid Descope session.")
        member = self.identities.get(claims["sub"])
        if (member is None or member.role != role or claims.get("email_verified") is not True
                or not isinstance(claims.get("email"), str) or "@" not in claims["email"]):
            raise HTTPException(403, "This identity has no verified pilot membership for this role.")
        methods = claims.get("amr")
        if role == "admin" and (not isinstance(methods, list) or "mfa" not in methods):
            raise HTTPException(403, "Administrator sign-in requires MFA.")
        result = {"role": "admin"} if role == "admin" else self.account(member.actor)
        if result is None:
            raise HTTPException(403, "This household is unavailable.")
        secret = secrets.token_urlsafe(32)
        end = min(expires, now + 900)
        with self.lock:
            self.grants = {k: v for k, v in self.grants.items() if v.expires > now}
            self.grants.pop(self.cookie_key(role, request), None)
            owned = [k for k, v in self.grants.items() if (v.role, v.actor) == (role, member.actor)]
            for key in owned[:-7]:
                self.grants.pop(key)
            self.grants[sha256(secret.encode()).digest()] = Grant(role, member.actor, end)
        response.set_cookie(COOKIE[role], secret, max_age=end-now, secure=True, httponly=True,
                            samesite="strict", path=PATH[role])
        return result

    def router(self, *, uploads_enabled):
        api = APIRouter()

        @api.post("/api/identity/household/session")
        def household_session(request: Request, response: Response):
            return self.exchange("household", request, response)

        @api.post("/api/identity/admin/session")
        def admin_session(request: Request, response: Response):
            return self.exchange("admin", request, response)

        @api.get("/api/household/session")
        def session(request: Request):
            return {"enabled": True, "household": self.identify(request),
                    "video_uploads_enabled": uploads_enabled}

        @api.post("/api/household/logout")
        def logout(request: Request, response: Response):
            account = self.identify(request)
            if account:
                security.check_context(request, account["id"])
            self.logout("household", request, response)
            return {"logged_out": True}

        return api
