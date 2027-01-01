# Identity and invitation release gates

Source review of 9938a71 for phases 5.12.3–4. These are proposed acceptance criteria. The reviewed baseline remains a loopback pilot. This review inspected source only and did not access any household records or external identity tenant.

| Beta release blocker | Local baseline at 9938a71 | Required change and acceptance evidence |
| --- | --- | --- |
| Administrator identity and MFA | In app/admin.py, AdminSessions uses one shared password and process-local state. Every successful check returns the same admin actor. Operators cannot be individually revoked or distinguished. | Use named operator identities, a server-maintained role assignment, and an identity-provider policy requiring MFA. Record the operator's internal identifier on privileged actions. Exercise MFA enrollment, recovery, removal of an operator, and denial of access to household-only and password-only sessions in staging. |
| Invite-only access | In app/main.py the landing page redirects a guest, but the catalog, activity details, lineage and discovery endpoints allow guest access. Publishing a reverse proxy alone would expose approved submissions outside the cohort. | Require active pilot membership on all catalog and feature APIs. Allowlist sign-in, invitation entry, callback, recovery, required static assets and minimal health response. Test anonymous, invited but unredeemed, active, and removed household states across HTML and APIs. |
| Verified adult email and recovery | app/household.py provisions a username and password and already implements a 15-minute admin-issued, single-use recovery code. No email identity exists to link automatically. | Let a managed provider verify adult email and handle password recovery. Keep an adult account confirmation. Bind an explicit single-use local invitation to the intended household and verified address, then bind the provider issuer and subject transactionally. Exercise duplicate redemption and concurrent attempts. Expired/replaced invites cannot grant membership. |
| Hosted sessions and rate limits | Cookie security currently depends on the incoming scheme; app/admin.py and app/household.py keep attempt counters in process memory. A multi-replica HTTPS deployment needs consistent enforcement. | Pin the external origin and trusted ingress, enforce secure host-only HttpOnly cookies, appropriate SameSite on each login step, and shared rate enforcement. Verify revocation on all replicas after credential recovery, member removal or admin role removal. Test on a phone behind the staging TLS ingress. |

## Migration boundary

Preserve existing household IDs, ownership references, journal entries, drafts and ancestry. Stage an explicit operator-approved mapping from a verified adult account to a legacy household. A matching display name or email cannot prove ownership of an existing local account. Keep anonymous legacy workspace assignment as a separate, audited decision. Record who authorized the association without logging the invite, email link or identity token. Use synthetic households to rehearse ownership checks and rollback.

For a future redirect-based authorization-code flow, use a maintained provider SDK with state, nonce and PKCE. The local Descope flow exchanges a validated provider session as described below. Pin the provider and exact callback per environment. Validate issuer, audience, signature, token expiry and the provider's verified-email claim before issuing the application's own session. Maintain separate operator and household authorization. Ignore role and tenant identifiers supplied by the browser. The provider-specific MFA assurance signal and recovery behavior must be verified against the chosen tenant configuration. [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html) · [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)

Keep legacy password login, password-reset-code routes and admin-password sessions confined to development once hosted authentication is enabled. A traveling-experience code transfers an activity between admitted households. Only a beta registration invitation can admit someone to the cohort. An active membership check must continue to apply after a successful provider login.

## Phone acceptance flow

Using synthetic accounts, verify that a parent can open an invitation from email, verify the address, reach their own collection, sign out and recover access. Expired invitations should explain how to request a replacement. Recovery must present a generic response to the requester. Verify a rejected or revoked participant sees no private content in another tab after refresh. Exercise a returned invitation link opened in a different browser from the initiating browser and provide a clear restart path. Confirm request logs, traces and analytics omit credentials, callback parameters, family reflections and media.

The development implementation below covers provider-token exchange and administrator MFA enforcement. Verified tenant configuration, self-service invitation redemption, recovery with delivered email, and staging phone tests remain pending. Independent privacy, security and safeguarding release review remains outstanding.

## Local catalog rehearsal

Set `UNORDINARY_PRIVATE_CATALOG=1` when starting the local application or its Compose service. The existing provisioned household session then gates list, search, detail and lineage. Summary, origin, and personal resources retain their existing household checks. The account page, static interface assets and health check stay available to guests. The setting defaults to 0 to preserve the local demo, accepts only 0 or 1, and refuses private catalog mode with household authentication disabled. This increment uses administrator-provisioned local accounts. The optional Descope mode below uses a separate membership roster. Self-service email invitations and hosted deployment still need implementation.

Synthetic TestClient coverage in `tests/test_private_catalog.py` exercises guest, administrator-only, household, wrong-context, signed-out and invalid-configuration states. These tests cover API admission on loopback. Phone verification behind hosted TLS remains outstanding.

## Descope rehearsal on loopback

The development server supports `UNORDINARY_AUTH_PROVIDER=descope`. It exchanges a provider session JWT for an opaque, short-lived, HttpOnly application cookie and admits existing operator-approved adults. Local mode remains the default. Hosted staging and production remain gated independently.

1. Use a separate Descope development project with an existing email-verifying household flow and a separate named-operator MFA flow. Configure a session JWT template to include the verified user's email and boolean verified-email state, sourced from provider-controlled user properties. Verify that the administrator flow emits `mfa` in the session's `amr` after successful MFA. Recovery belongs to the managed flow. Test its behavior in that project before inviting families. [Descope token claims](https://docs.descope.com/management/token) · [Descope MFA](https://docs.descope.com/mfa-and-step-up/mfa)
2. Configure the web process with `DESCOPE_PROJECT_ID`, `DESCOPE_ISSUER`, `DESCOPE_HOUSEHOLD_FLOW`, `DESCOPE_ADMIN_FLOW`, and `UNORDINARY_IDENTITY_MAP`. The issuer must exactly match the issued session token. This rehearsal supports the Descope cloud project ID or its issuer URL at api.descope.com. The web process uses the official Python SDK to validate a session against project JWKS and audience; it needs no management key. [Descope Python SDK](https://github.com/descope/python-sdk)
3. Place the operator-controlled map outside the checkout, limit access to its operator and web process, and reference its file path. Use the provider's stable subject and the existing internal household ID after confirming the adult's identity and workspace. The operator actor is an internal unique label. The adult confirmation records the operator's attestation. Emails, passwords and provider tokens do not belong in the map. Synthetic example:

```json
{
  "issuer": "https://api.descope.com/PExample",
  "members": [
    {"subject":"UExampleAdult","role":"household","actor":"existing_household_id","adult_confirmed":true},
    {"subject":"UExampleOperator","role":"admin","actor":"operator_01","adult_confirmed":true}
  ]
}
```

4. Start one local application process. In this mode the existing password login and recovery cannot grant access, and catalog APIs require a household session. A managed identity must have the matching issuer, approved subject and designated role. Named administrators must additionally have MFA. The application records their internal operator ID on moderation decisions and their corresponding check events in the same transaction. Administrator-only sessions cannot enter the household catalog.
5. To remove membership, edit the operator map and restart the web service. The map loads at startup and each household request checks the active mapping. Use separate local, disposable data for rehearsal. Household sign-in establishes a seven-day application session in the database. Logout revokes the session. Administrator grants stay in memory and expire by the earlier of the provider session expiry or 15 minutes. Upstream revocation after exchange is not introspected during this interval. Distributed revocation, managed storage, invitations, full read-access audit, coordinated incident response and phone acceptance with a real tenant remain release gates.

Successful SDK verification using locally signed synthetic test sessions is automated in `tests/test_managed_identity.py`. No live Descope tenant setup, email delivery or administrator MFA ceremony is asserted by those tests.

The account and administrator pages offer managed sign-in in Descope mode. Only their dedicated sign-in pages load the provider's web component. The client verifies the pinned CDN bootstrap with SHA-384 subresource integrity, disables SDK token persistence and automatic refresh, and sends the session token directly to the matching application endpoint once. The local password, reset, and provisioning controls are hidden in managed mode. The provider flow owns email verification and recovery. The operator must test its complete verification, recovery and MFA paths on the intended browsers and project.

The rehearsal supports standard email and MFA flows using the default Descope cloud API and Descope-hosted styling. Its login-specific CSP permits Descope's own package directory and named API/content origins. Configured flow UI dependencies can load from that package directory; the bootstrap pin covers the web component entry script. Validate the configured flow against the CSP before launch, particularly if it uses custom fonts, domains or additional authentication methods. [Descope HTML integration](https://docs.descope.com/getting-started/html) · [Descope CSP guidance](https://docs.descope.com/security-best-practices/content-security-policy)

### Prepare a fresh synthetic household in Docker

From the checkout, export the four `DESCOPE_*` settings above plus `UNORDINARY_REHEARSAL_ROSTER` pointing to an operator-controlled JSON file outside the checkout. The Compose overlay maps that file to the container's `UNORDINARY_IDENTITY_MAP`. Initially the JSON can contain the exact issuer and an empty `members` array. Make the file readable by container UID 10001.

Use a fresh Compose project for each new rehearsal. The overlay mounts its separate `rehearsal-data` volume at `/data`. The bootstrap below refuses to modify an existing database and prints only the new internal household ID. Run it from the repository root in the same shell as the environment exports.

```sh
pilot_project="unordinary-identity-$(date +%Y%m%d%H%M%S)"
pilot_compose() {
  docker compose -p "$pilot_project" -f compose.yaml -f compose.identity-rehearsal.yaml "$@"
}
pilot_compose config --quiet
pilot_compose run --rm --no-deps --build -T unordinary python - <<'PYTHON'
import os
import secrets
from pathlib import Path
from app.household import Provision, provision
from app.store import Store

path = Path(os.environ["UNORDINARY_DB"])
if any(Path(str(path) + suffix).exists() for suffix in ("", "-wal", "-shm", "-journal")):
    raise SystemExit("Choose a fresh rehearsal project. An existing database or sidecar is present.")
store = Store(path)
store.initialize()
result = provision(store, Provision(
    username="rehearsal-adult", password=secrets.token_urlsafe(32), adult_confirmed=True,
))
print(result["id"])
PYTHON
```

Enter the printed ID as the household actor in the roster and associate it with the stable subject of the synthetic adult in the dedicated development tenant. Add a separate administrator subject and operator ID as in the sample. With the local loopback port available, run `pilot_compose up --build -d`. Open `http://localhost:8080/account` and `http://localhost:8080/admin` in separate browser profiles. Sign in via each flow, confirm the household collection and moderation queue respectively, and verify household-only and unlisted identities cannot open the queue. This is a single-process development rehearsal. Keep the project name for future `pilot_compose` commands using this volume.
