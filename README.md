# Unordinary — Make everyday life a little less ordinary

A working mobile-first **local pilot** of a real-world activity discovery and remix platform. The audience for this build is an adult running activities with their household; it is not a public children's social network.

## Run locally

Requires Python 3.13 and a browser. From this directory:

```sh
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. The app seeds nine fictional editorial activities and persists your household's saves, completions and unpublished submissions in `data/unordinary.sqlite3`. Set `UNORDINARY_DB` to select another database path. No external account, API key or service is required.

Alternatively, with Docker Compose installed, run `docker compose up --build` and open the same address. The Docker port is bound to loopback. Docker configuration is provided but was not executed during this build.

**Do not expose this pilot to other users or the public internet.** It intentionally has one shared local workspace and no identity or authorization layer. Host/origin checks are defense-in-depth, not authentication. The submission screen asks adults not to include identifying information; this is a procedural safeguard, not automated privacy enforcement. The review queue has no publishing endpoint or reviewer UI yet.

## What works

- Browse curated games, adventures, creative challenges and traditions.
- Find activities using time, participant count, setting, mood and available materials.
- Read materials, instructions and safety notes, then leave the screen to try an activity.
- Save and mark an activity tried; repeated operations are idempotent.
- Submit an original experience or remix an editorial experience without modifying its original.
- Explore the editorial example of Experience DNA; keep unpublished submissions in a local queue and discard them.
- Open a direct activity URL or display its link (local links are not accessible to people on another device).

## Tests

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest -q
node --check app/static/app.js
```

For the server/API suite alone: `python -m pytest -q tests/test_api.py tests/test_http.py`.

Verification in this environment: **34 tests passed** (API, validation, persistence, concurrency, actual HTTP server); JavaScript syntax check passed. Four Playwright tests were attempted, but the managed browser blocked localhost navigation (`ERR_BLOCKED_BY_ADMINISTRATOR`) before any browser assertions ran. The browser tests remain enabled in CI and are not claimed to have passed. No full WCAG audit, security audit, Docker build or production deployment was performed.

## Engineering notes

- `app/domain.py`: request schemas, validation and discovery rules.
- `app/store.py`: parameterized SQLite persistence, immutable original/remix relationships, transactions and unique constraints.
- `app/main.py`: FastAPI endpoints and static delivery.
- `app/static/`: responsive vanilla HTML/CSS/JS, original SVG illustrations, no frontend package dependencies.
- `tests/`: API/domain, real HTTP and Playwright browser tests.
- `.github/workflows/ci.yml`: CI checks with an installed Chromium browser.
- `docs/`: product scope, design references, architecture, test and release gates.

See [product scope](docs/PRODUCT.md), [architecture](docs/ARCHITECTURE.md), [design](docs/DESIGN.md) and [test plan](docs/TESTING.md). `AGENTS.md` provides implementation rules for future agents.
