# Architecture and security boundaries

## Local pilot

Browser → same-origin HTTP → FastAPI handlers → Pydantic validation / domain filter → SQLite store. Static files and API are served together. Data is local, no external calls. Python and JavaScript are intentionally lightweight choices for a first runnable slice; the user did not specify a framework or database. Runtime dependencies are pinned directly; transitive dependencies are not yet fully locked.

Tables: experience (unique ID, optional parent FK, payload, change note, editorial/pending status); saved and completed (unique experience FK). Parent creation stays immutable through the public API. A separate review state and version determine whether user-created activities become visible; recursive visibility hides descendants of unpublished ancestors. SQLite uses WAL and unique constraints to make repeat saves/completions idempotent. Queries use parameters; dynamic table names come only from a fixed internal allowlist. The discovery APIs filter out unapproved data. The default local pilot uses authenticated households and ownership checks. Legacy records require explicit administrator assignment. See [household design](HOUSEHOLDS.md). Admin review endpoints use a password-authenticated session and server-side role checks; see [moderation design](MODERATION.md). Video uploads are limited to the local pilot. No payments, profiles, child chat or location tracking.

## Deployment environment

Both the web and media-worker entry points read `UNORDINARY_ENV` before opening the database or creating the worker socket. Existing local runs default to `development` when the variable is absent. Compose forwards the setting to both services. An explicitly blank value, a misspelling, or any other unknown value fails startup. This release also refuses the reserved values `staging` and `production`. The setting expresses operator intent and cannot detect a misconfigured public host. Use only the loopback binding described in the README.

When hosted environments become available, staging and production need separate databases, identity clients, secrets, sessions, and backups. Use synthetic households for staging. Keep the startup guards in place until the hosted controls have been implemented and reviewed.

## API

| Method | Endpoint | Meaning |
|---|---|---|
| GET | /api/health | Liveness |
| GET | /api/experiences | Editorial catalog |
| POST | /api/discover | Filter by constraints |
| GET | /api/experiences/{id} | Editorial detail |
| GET | /api/experiences/{id}/lineage | Editorial family tree |
| POST | /api/experiences | Pending original |
| POST | /api/experiences/{id}/remix | Pending remix |
| PUT / DELETE | /api/experiences/{id}/saved | Save / unsave |
| PUT | /api/experiences/{id}/completed | Mark tried |
| DELETE | /api/submissions/{id} | Discard pending submission |
| PUT | /api/submissions/{id} | Revise and resubmit after a change request or unpublish |
| GET | /api/workshop | Local household workspace |
| GET | /admin | Local moderator UI |
| POST | /api/admin/login, /api/admin/logout | Admin session |
| GET | /api/admin/session, /api/admin/submissions | Authenticated role and review queue |
| POST | /api/admin/submissions/{id}/decision | Versioned review decision |
| GET | /api/admin/submissions/{id}/video | Authenticated, versioned clip playback |

## Production migration proposal (not implemented)

Use a modular backend, PostgreSQL migrations, authenticated household IDs, scoped queries, auditable state transitions for moderation, background jobs for relays and idempotency keys for non-idempotent submissions. Validate requests and bound body size and rate; paginate and index discovery; avoid transmitting identifying child content. Integrate consent/withdrawal, retention, deletion/export, protected audit events and a review process before publication. Establish encrypted transport, secrets handling, staging and production isolation, backups and restore exercises, monitoring, dependency audits and rollback plans. Use an independent security review and safeguarding specialist before pilot expansion. Do not treat the local pilot's trusted-host or origin middleware as a production access-control mechanism.
