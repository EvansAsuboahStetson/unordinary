# Verification and quality gates

## Executed

- 34 passing API/domain and actual HTTP server tests: validation, input ranges, discovery constraints, empty results, seed integrity, persistence, parent attribution, pending visibility, deletion, idempotent saves/completion, concurrency, unknown IDs, origin and host restrictions, headers and static files.
- JavaScript syntax (`node --check app/static/app.js`) passed.

## Browser verification

At baseline 6cf1233 the full suite here returned 35 passes and three failures. The time selector used an ambiguous label lookup and the activity detail renderer shadowed browser history. A new detail test also failed before the fix.

After the [J0 changes](JOURNEY.md), Python 3.13 and the installed Chromium headless shell via CHROMIUM_PATH ran all 41 tests successfully. Seven browser cases cover mobile discovery and collection, pending remix isolation, keyboard layout, direct links, missing links, desktop instructions and delayed error recovery. Starlette emitted one AnyIO deprecation warning.

These results are local. CI, Docker, full accessibility, visual review and independent security and safeguarding reviews remain unverified. J1 and J2 are proposals.

## Review checklist (adapted from Software Development plugin)

Review invalid/missing inputs, errors and atomic writes; require tests for success and failure, and passing CI. Escape user text and prevent unsafe HTML; check keyboard/focus/labels; parameterize DB queries; minimize personal data, ensure deletion; authorize every endpoint once networked; prevent races and duplicate writes; protect secrets; assess indexes and pagination; handle errors, awaits and nulls; verify rollback/monitoring/docs. Before production require independent security and privacy review. Do not merge a claimed production release with these outstanding gates.

## Interface revision

The [interface spec](INTERFACE.md) adds two browser tests for category selection, surprise, back navigation, empty states and recovery. Run the full suite with the browser installed. The 41-test result above refers to the earlier navigation revision.

## Video demonstrations

Added eight API test cases using synthetic FFmpeg clips: encoding and metadata/audio removal, byte ranges, pending privacy, adult confirmation, origin validation, upload size and quota, rejection of overlong clips, replacement failure preservation, cascade removal, and persistence. The previous development report recorded 42 backend/HTTP/video passes, but the current revision (including the form upload flow) must be verified separately. CI, browser integration and the updated Docker build have not been verified for this commit.

## Admin moderation

The earlier video/form fix CI run (52446032803) verified JavaScript syntax and 42 backend tests; browser installation failed because ubuntu-latest resolved to Ubuntu 26.04, unsupported by the pinned Playwright. CI now pins Ubuntu 24.04 and adds admin syntax, API and browser regression tests. New cases cover disabled admin, unauthorized/forged role access, session expiration/logout, login throttling, review confirmation, rejection, stale decisions, creator revisions, publication, ancestor visibility, flags and versioned video approval. Browser coverage exercises the administrator requesting changes, creator editing the same draft and moderator publishing. These new checks require verification on the current commit; older results do not certify the new release.

## Experience DNA

The prior local admin moderation commit 02d22b7 passed its GitHub Actions workflow. New regression cases cover source-version capture, stale source rejection, immutable source links, missing/legacy clips, version-specific playback, relevance review, hidden ancestors, additive migration and persistence. Browser coverage exercises source navigation, branching tree, remix attribution and the relevance gate. Verify the new revision in CI; prior results do not certify it.

## Docker startup permissions regression

A local container reported PermissionError on /app/app/main.py after an update. The earlier admin setup could leave umask 077 active in the terminal, allowing future checkout files to be private; copied source could then be unreadable by the non-root runtime user. The Dockerfile normalizes source permissions within the image only, retaining non-root execution and leaving /data and local .env permissions unchanged. A separate CI job builds from intentionally restrictive source permissions, starts the actual image, checks the HTTP health endpoint, verifies UID 10001, confirms source is readable but not writable and /data is writable, and checks the homepage and DNA module. CI must pass before claiming container verification.

## Source-token syntax startup regression

Docker smoke run 52454170574 confirmed the file-permission repair allowed Python imports to proceed, but revealed a SyntaxError in the source-token declarations in domain.py and moderation.py. Both corrupted declarations and duplicated module tails were repaired. CI now compiles Python sources before dependency installation, and the Docker image imports the actual application as its non-root user at build time. Additional regression tests reject malformed source tokens at both submission and moderation boundaries. New test results must be verified separately.

## Household identity and repeat-play journal (v0.5)

The preceding main commit 26d4727 passed its GitHub Actions workflow. New API tests cover unauthenticated access, account provisioning, separate roles, logout/throttling, cross-household isolation, editorial clips, source media, idempotent repeat sessions and legacy migration without invented play dates. Browser coverage exercises provisioning, sign-in, play logging and sign-out. The previous regression suite uses explicit legacy mode; account tests exercise authenticated mode. Verify this phase's CI before merging.

## Personalized discovery (v0.6)

Specification and acceptance tests precede implementation in the phase branch history. API tests cover auth and privacy, strict eligibility, no match, invalid metadata/preferences, review gating, cross-origin rejection, persistence, completion ranking and legacy compatibility. Browser cases cover preference editing, persistence, no-match behavior, clearing, responsive widths, Today navigation and suitability filter intersection. CI includes the new tests and syntax checks; verify this revision's actual run before merging. Prior main ca9f5c9 passed CI.

## Local hardening

New synthetic API cases test stale browser context, bounded declared/chunked bodies, credential redaction, scoped quotas, reviewed media withdrawal, stale media writes, versioned browser playback and independent login buckets. Browser cases test account switching and saving preferences while Discover refreshes. Existing test suite and Docker smoke checks remain enabled. The author used Code Review and Vibe Code Security Reviewer; independent review and new CI evidence are outstanding. See LOCAL_HARDENING.md for residual deployment risks.

## Isolated media worker (v0.6.2)

New worker protocol tests cover valid FFmpeg normalization, invalid input, malformed/oversized/truncated output and unavailable worker without fallback, and configurable storage bounds. The separate `isolated-media-smoke` CI job uses a disposable Compose project to verify actual container controls and an authenticated synthetic upload, worker outage preservation, playback and deletion. It deletes only its CI project's volumes. Never use that smoke script against an existing local workspace. Legacy host tests opt into the in-process codec explicitly; Compose does not. Confirm fresh CI on the exact revision before declaring isolation verified.

## Expanded catalog

`tests/test_catalog.py` validates the exact 50 editorial IDs, title uniqueness, category mix, Pydantic payload and suitability contracts, variety thresholds, filter constraints, detail routes, and idempotent nine-to-fifty upgrade while preserving old rows and private drafts. Existing API, live HTTP and browser counts/filter sets are updated for the intentional content expansion. The browser suite includes search, details, saving and opening the reinvention form for a new seed. CI runs the new suite with all previous tests. Verify actual CI results and independent editorial/safeguarding review before readiness.

## Discovery refinement

`node --test tests/test_browse.mjs` covers collection intersections, stable sorting, truthful compact age labels and count formatting. `tests/test_browse.py` checks private summary ownership and approved visibility, unique local SVG assets, and stale context denial. Browser journeys cover quick collection/search/category/sort intersections, in-app Back, bookmark retry and delayed summary handling. Existing tests target the explicit card action instead of the former single button. No prior tests skipped. Full CI and independent review remain required.

## Homecoming (Phase 5)

Household tests exercise the three-household return, creator-only access, terminal state, unused invitation revocation, concurrent return/accept, automatic cap, unread state, private keepsake, final activity play and hidden ancestor. The existing travel browser journey extends into a creator-side Homecoming reveal, comparison and journal at narrow and desktop widths. CI also checks the new Homecoming, creation and travel JavaScript modules. Confirm execution results on the proposed revision; no production or real-family clearance follows from simulated tests.

## Living Experiences (Phase 5.7)

The updated household suite replaces terminal-return assumptions with recurring milestone and continued-travel assertions, tests old-receipt migration, anniversary idempotence and leap-day behavior, private draft detachment, expiry, renewal, pending review protection, invitation reassignment and pagination beyond the former cap. The long-chain test uses synthetic approved fixture history and a real guided approval for the 25th reinvention. The browser test expects the first inspiration notice while the next invitation remains open. Full CI and independent review are still release gates.

## PostgreSQL runtime checks

Start the local cluster as described in [PostgreSQL staging](POSTGRES_STAGING.md). With the same virtual environment and local database connection settings, run:

```sh
UNORDINARY_TEST_POSTGRES_URL="$DATABASE_URL" python -m pytest -q tests/test_postgres_runtime.py
```

The runtime tests create and drop randomly named test databases within the loopback PostgreSQL cluster. They exercise the normal web startup, two-household isolation, denial of admin routes, private journal and bookmark persistence after restart, and underlying PostgreSQL row counts. The ordinary test suite continues to exercise the historical SQLite upgrade paths. To run both suites together, set `UNORDINARY_TEST_POSTGRES_URL` for the full pytest invocation. CI also verifies import and restore against its separate disposable database.

The following matrix also runs the existing catalog, moderation, video, household, draft, travel, Homecoming, and personalization regressions against PostgreSQL. It requires FFmpeg, a loopback-only `UNORDINARY_TEST_POSTGRES_URL` with permission to create databases, and the test dependencies. Each test uses disposable data. Two tests explicitly open a SQLite file and run only in the ordinary suite.

```sh
python -m pytest -q --postgres-feature-matrix tests/test_admin.py tests/test_api.py tests/test_browse.py tests/test_household.py tests/test_personalization.py tests/test_video.py
```
