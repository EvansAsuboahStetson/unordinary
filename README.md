# Unordinary — Make everyday life a little less ordinary

A mobile-first **household pilot** of a real-world activity discovery and remix platform. The audience for this build is an adult running activities with their household; it is not a public children's social network.

The [five-household pilot guide](docs/PILOT_CORE.md) describes the handoff and week-four targets. The [Render staging guide](docs/POSTGRES_STAGING.md) covers the invite-only phone rehearsal.

## Run locally

Docker Compose is the recommended local development path because it isolates media parsing. For Python 3.13 host development without video uploads, run from this directory:

```sh
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8080
```

Open http://127.0.0.1:8080. The app seeds fifty fictional editorial activities and persists your household's saves, completions and unpublished submissions in `data/unordinary.sqlite3`. Set `UNORDINARY_DB` to select another database path. No external account, API key or service is required.

With Docker Compose installed, run `docker compose up --build` and open the same address. Compose builds a web image without FFmpeg and a separate media worker with no network, database mount or administrator credential. Host-only runs do not process uploaded video unless a trusted operator explicitly starts and configures a worker; in-process encoding is test-only. Docker binds host port 8080 to loopback and forwards to container port 8000. The image runs as a non-root user and normalizes copied application permissions so a restrictive host umask cannot prevent Python imports. If a previous image fails with PermissionError on /app/app/main.py, pull the latest main and rebuild with `docker compose up -d --build --force-recreate`. Verify with `curl -fsS http://127.0.0.1:8080/api/health`. Do not remove the database volume.

**Keep the local Compose deployment on loopback.** The default adult-managed local pilot separates private creator workspaces with household sign-in and ownership checks. The separate admin endpoints require a password-authenticated administrator session. Host/origin checks remain defense-in-depth, not household authentication. The submission screen asks adults not to include identifying information; this is a procedural safeguard, not automated privacy enforcement. Approval publishes to this local workspace only.

## Admin moderation (v0.3)

Configure a strong password once in the repository's local, ignored `.env` file. For the Docker pilot, run from this directory:

```sh
(
  umask 077
  touch .env
  chmod 600 .env
  if ! grep -q '^UNORDINARY_ADMIN_PASSWORD=' .env; then
    printf '\nUNORDINARY_ADMIN_PASSWORD=%s\n' "$(openssl rand -hex 24)" >> .env
  fi
)
docker compose up -d --build
```

Use the password from `.env` to sign in at http://localhost:8080/admin (or use the Admin review link in the footer). Keep that password local; do not share it or commit it. Admin is disabled without a configured password of 16–256 characters. When running without Docker, explicitly export `UNORDINARY_ADMIN_PASSWORD` in the server's environment. Changing the password requires restarting the server; restart invalidates old admin sessions.

Review the original instructions, safety notes and optional video. Approve & publish makes the activity visible in Explore; Request changes returns it with your reason and enables Edit and resubmit in My collection; Reject keeps it hidden; Unpublish hides an approved activity and its descendant remixes. The queue records moderator and creator actions. A reviewed video is locked until its activity is unpublished. Text screening suggestions are basic keyword/contact checks, not AI, video screening or a substitute for human review. See [moderation design](docs/MODERATION.md) for the local-only access model and limitations.

## Household accounts and play journal (v0.5)

After updating, open http://localhost:8080/admin and sign in with your existing administrator password. Under Households, create an adult-managed account with a unique username and a new password of at least 12 characters. For the original owner's account only, check **Assign my existing local workspace** to migrate existing drafts, videos, saved items and tried markers. This is an explicit one-time migration, not a first-login takeover.

Sign in at http://localhost:8080/account with the new household credentials. Approved text and lineage remain discoverable; private clips and creator resources are household-scoped. Administrators may review submitted clips, including an exact personal editorial clip linked to a remix. Other households cannot access those clips.

After actually playing an activity, select Log play session, choose completed or stopped, and optionally add a reflection. My collection shows recent sessions and distinct completed days (UTC). Historical tried markers are preserved without inventing dates.

Household and admin sessions are separate. Passwords are salted and hashed with scrypt. No public registration, child profiles, password recovery or internet deployment is supported. See [household design](docs/HOUSEHOLDS.md).

## Personalized discovery (v0.6)

In Discover, Today’s experience offers an editorial activity to signed-in households. Select Personalize to save optional age bands, group size, time (including preparation), setting, available materials, preparation limit, interests and seated-play preference. Recommendations only use eligible approved activities with supplied suitability guidance. Surprise respects both saved preferences and currently visible Explore results. You can edit or clear preferences anytime. No match means no recommendation, not relaxed requirements.

Activity details show suggested age ranges, preparation and practical adaptations; Create accepts optional suitability metadata for moderator review. Explore provides separate optional suitability filters. Existing data and catalog IDs remain intact. Age and accessibility guidance is provisional and requires an adult's judgment; it is not a certification.

See [personalized discovery specification](docs/PERSONALIZED_DISCOVERY.md). Catalog expansion is separate.

## Local security hardening (v0.6.1)

The local pilot now binds browser private API requests to the household initially displayed, bounds small API bodies and upload intake, limits per-household submissions/play records/video storage, and redacts validation input. Owners can withdraw a reviewed clip without changing its approved text; replacement remains locked. Existing account and catalog data are preserved. See [scope and residual risks](docs/LOCAL_HARDENING.md). Households can export and delete their app data. See the staging guide for the remaining pilot release gates.

## Isolated media processing (v0.6.2)

The existing `unordinary-data` Docker volume remains the source of truth, including previously uploaded clips. No migration or deletion is needed. The web service communicates with a restricted non-networked worker via a private Unix-domain socket. If the worker is unavailable, uploads fail without replacing stored clips; viewing and withdrawal continue.

Optional local settings in `.env`:

```dotenv
UNORDINARY_VIDEO_HOUSEHOLD_MIB=100
UNORDINARY_VIDEO_LIBRARY_MIB=1024
```

These are logical stored-byte limits, not a cap on physical SQLite/WAL size. The maximum individual upload remains 20 MiB, normalized clip 12 MiB and duration 60 seconds. Values must be whole MiB in 1–10240; household cannot exceed total. Recreate services to apply settings. Do not delete the existing data volume. Use `docker compose ps` to check both services. See [specification and residual risks](docs/VIDEO_ISOLATION.md).

## Expanded editorial catalog (Phase 2.5)

Fifty built-in activities: 15 games, 14 creative challenges, 12 adventures and 9 traditions. Calm experiences span categories. New entries include setup, suggested age bands, seated-play guidance, safety notes and a replay prompt. They reuse the existing six material choices and local category illustrations. Community submissions remain additional and subject to moderation. On restart, the existing additive seed mechanism inserts new IDs without modifying the original nine or existing household records. See [catalog specification](docs/CATALOG_50.md). Editorial guidance is provisional; adult review and real-world pilot testing are still required.

## Discovery refinement (Phase 2.6)

Explore includes four optional quick collections, compact cards, accurate suggested-age and setup labels, a private quick-save bookmark, and sorting by catalog order, best match, total time or recently added. Collections intersect the existing search, category and submitted constraints; Surprise still respects saved household preferences. Visible direct reinvention counts are derived from the existing approved/editorial visibility view. All 50 editorial experiences have their own locally served vector cover, and community entries use category artwork. Existing household data and Docker configuration remain unchanged. See [specification](docs/DISCOVERY_REFINEMENT.md).

## What works

- Browse curated games, adventures, creative challenges and traditions.
- Find activities using time, participant count, setting, mood and available materials.
- Read materials, instructions and safety notes, then leave the screen to try an activity.
- Save and mark an activity tried; repeated operations are idempotent.
- Submit an original experience or remix an editorial experience without modifying its original.
- Explore Experience DNA across editorial and approved remixes; submit, review, request changes, revise, approve, reject and unpublish local activities.
- Open a direct activity URL or display its link (local links are not accessible to people on another device).

## Private video demonstrations (v0.2)

- Open an activity and select **Add private video** under **We tried it**. On a phone, the file chooser may offer camera recording depending on the browser and device.
- Choose an optional video directly in Create or Reinvent before submitting. The experience is saved first, then the clip is processed. The form remains visible after submission as a read-only receipt of the saved details. If the clip fails, the details and selected file stay in the form; Retry video upload updates the same draft. Select Create another experience to clear the form, or View saved experiences to find the saved draft. You can also manage its clip under My collection → Awaiting review → Video demonstration.
- Confirm the adult privacy guidance, choose an MP4, MOV or WebM clip (1–60 seconds, up to 20 MB), and save. Play, replace or remove the clip from the same panel.
- Clips are normalized into silent MP4s, limited to 960 pixels on the longest side, and stored in the existing SQLite volume. No raw source is retained after processing. Source metadata and audio are removed, but visible identifying information is not automatically detected or redacted.
- One private submitted clip per user-created experience, and one private editorial recording per household and activity; combined local video content limited to 100 MB. No public sharing, automatic montages, in-app trimming or authenticated multi-household uploads. Only the owning household and authorized moderation endpoints can access submitted private clips; personal editorial recordings are household-only except when an exact clip is linked to a remix for review. Do not expose the pilot publicly.

## Experience DNA and source comparisons (v0.4)

Approved reinventions link to their direct source under Reinvented from, show What changed, and offer a side-by-side comparison of the source and remix. Expand Compare source and reinvention to watch available clips. The family tree highlights the current creation and shows actual parent-child branches.

New remixes record the source video version and a digest of the source instructions. If a clip is replaced or removed, its original version ID remains associated with the remix, but old media bytes are not retained. Older remixes are labeled as having unknown original video provenance. The source at submission is a recorded relationship, not proof a user watched the clip. Admin review now requires an explicit relevance comparison and rejects stale decisions if the source changes during review. See [Experience DNA](docs/EXPERIENCE_DNA.md).

## Tests

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest -q
node --check app/static/app.js
node --check app/static/video.js
node --check app/static/admin.js
```

For the server/API suite alone: `python -m pytest -q tests/test_api.py tests/test_http.py tests/test_video.py tests/test_admin.py tests/test_household.py`.

Local verification after the [activity journey changes](docs/JOURNEY.md): 43 tests passed including nine browser journeys. JavaScript syntax passed. See [verification limits](docs/TESTING.md) for remaining gates.

## Engineering notes

- `app/domain.py`: request schemas, validation and discovery rules.
- `app/store.py`: parameterized SQLite persistence, immutable original/remix relationships, transactions and unique constraints.
- `app/main.py`: FastAPI endpoints and static delivery.
- `app/static/`: responsive vanilla HTML/CSS/JS, original SVG illustrations, no frontend package dependencies.
- `tests/`: API/domain, real HTTP and Playwright browser tests.
- `.github/workflows/ci.yml`: CI checks with an installed Chromium browser.
- `docs/`: product scope, design references, architecture, test and release gates.

See [product scope](docs/PRODUCT.md), [architecture](docs/ARCHITECTURE.md), [design](docs/DESIGN.md) and [test plan](docs/TESTING.md). `AGENTS.md` provides implementation rules for future agents.

## Living Experiences (Phase 5.7)

Approved traveling reinventions celebrate milestones without ending travel. The creator receives private notifications at 1, 3, 10, 25 and subsequent multiples of 25 reinventions, with request-driven anniversaries after meaningful progress. Each keepsake references the approved version at its own milestone. Pass along unchanged, release a turn, extend once, or recover an expired handoff; unfinished writing is preserved privately and moderation remains protected. Earlier terminal receipts migrate into historical keepsakes. No public identity, private clip or journal data is shared. Back up the local database before updating; downgrading to the older binary after migration is unsupported. See [Living Experiences](docs/LIVING_EXPERIENCES.md).

## Private beta foundation (development rehearsal)

The application still runs on loopback. The beta foundation adds private catalog access, an upload switch, managed sign-in rehearsal, and data recovery tooling. Use a separate Compose project and synthetic records for rehearsals. The existing household database stays in its original volume. The web app also supports the guarded Render staging configuration described below.

- [Environment separation](docs/ARCHITECTURE.md)
- [Descope identity and invitation gates](docs/BETA_AUTH.md)
- [SQLite recovery and PostgreSQL import rehearsal](docs/SQLITE_RECOVERY.md)
- [Video upload control](docs/VIDEO.md)

For managed login, mount a roster readable by the container's application user and use the project ID and flow IDs of a dedicated rehearsal tenant. With those settings exported, validate configuration with `docker compose -p unordinary-identity-rehearsal -f compose.yaml -f compose.identity-rehearsal.yaml config --quiet`. The overlay switches on household authentication and catalog protection and disables media uploads. Local and rehearsal services both default to port 8080; run them at separate times or explicitly change the rehearsal loopback port.

## PostgreSQL phone rehearsal

Use the [PostgreSQL staging guide](docs/POSTGRES_STAGING.md) for the separate local PostgreSQL web runtime and the invite-only Render configuration for operator phone tests. The original SQLite setup remains available for existing local workspaces.
