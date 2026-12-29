# Architecture and security boundaries

## Local pilot

Browser → same-origin HTTP → FastAPI handlers → Pydantic validation / domain filter → SQLite store. Static files and API are served together. Data is local, no external calls. Python and JavaScript are intentionally lightweight choices for a first runnable slice; the user did not specify a framework or database. Runtime dependencies are pinned directly; transitive dependencies are not yet fully locked.

Tables: experience (unique ID, optional parent FK, payload, change note, editorial/pending status); saved and completed (unique experience FK). Parent creation stays immutable through the public API. Pending submissions are deliberately not published. SQLite uses WAL and unique constraints to make repeat saves/completions idempotent. Queries use parameters; dynamic table names come only from a fixed internal allowlist. Public APIs filter out pending data; the local workspace queue is not access-controlled against other local users. No file uploads, payments, profiles, child chat or location tracking.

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
| GET | /api/workshop | Local household workspace |

## Production migration proposal (not implemented)

Use a modular backend, PostgreSQL migrations, authenticated household IDs, scoped queries, auditable state transitions for moderation, background jobs for relays and idempotency keys for non-idempotent submissions. Validate requests and bound body size and rate; paginate and index discovery; avoid transmitting identifying child content. Integrate consent/withdrawal, retention, deletion/export, protected audit events and a review process before publication. Establish encrypted transport, secrets handling, staging and production isolation, backups and restore exercises, monitoring, dependency audits and rollback plans. Use an independent security review and safeguarding specialist before pilot expansion. Do not treat the local pilot's trusted-host or origin middleware as a production access-control mechanism.
