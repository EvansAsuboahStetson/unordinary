# Unordinary — Make everyday life a little less ordinary

A working mobile-first **local pilot** of a real-world activity discovery and remix platform. The audience for this build is an adult running activities with their household; it is not a public children's social network.

## Run locally

Requires Python 3.13, FFmpeg (including ffprobe), and a browser. On macOS install FFmpeg with `brew install ffmpeg`, or use Docker which installs it automatically. From this directory:

```sh
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8080
```

Open http://127.0.0.1:8080. The app seeds nine fictional editorial activities and persists your household's saves, completions and unpublished submissions in `data/unordinary.sqlite3`. Set `UNORDINARY_DB` to select another database path. No external account, API key or service is required.

Alternatively, with Docker Compose installed, run `docker compose up --build` and open the same address. Docker binds host port 8080 to loopback and forwards to container port 8000. Docker configuration is provided but was not executed during this build.

**Do not expose this pilot to other users or the public internet.** It intentionally has one shared local workspace and no identity or authorization layer. Host/origin checks are defense-in-depth, not authentication. The submission screen asks adults not to include identifying information; this is a procedural safeguard, not automated privacy enforcement. The review queue has no publishing endpoint or reviewer UI yet.

## What works

- Browse curated games, adventures, creative challenges and traditions.
- Find activities using time, participant count, setting, mood and available materials.
- Read materials, instructions and safety notes, then leave the screen to try an activity.
- Save and mark an activity tried; repeated operations are idempotent.
- Submit an original experience or remix an editorial experience without modifying its original.
- Explore the editorial example of Experience DNA; keep unpublished submissions in a local queue and discard them.
- Open a direct activity URL or display its link (local links are not accessible to people on another device).

## Private video demonstrations (v0.2)

- Open an activity and select **Add private video** under **We tried it**. On a phone, the file chooser may offer camera recording depending on the browser and device.
- Choose an optional video directly in Create or Reinvent before submitting. The experience is saved first, then the clip is processed. The form remains visible after submission as a read-only receipt of the saved details. If the clip fails, the details and selected file stay in the form; Retry video upload updates the same draft. Select Create another experience to clear the form, or View saved experiences to find the saved draft. You can also manage its clip under My collection → Awaiting review → Video demonstration.
- Confirm the adult privacy guidance, choose an MP4, MOV or WebM clip (1–60 seconds, up to 20 MB), and save. Play, replace or remove the clip from the same panel.
- Clips are normalized into silent MP4s, limited to 960 pixels on the longest side, and stored in the existing SQLite volume. No raw source is retained after processing. Source metadata and audio are removed, but visible identifying information is not automatically detected or redacted.
- One local clip per experience; total normalized video content limited to 100 MB. No public sharing, automatic montages, in-app trimming or authenticated multi-household uploads. All local workspace users can access these clips. Do not expose the pilot publicly.

## Tests

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest -q
node --check app/static/app.js
```

For the server/API suite alone: `python -m pytest -q tests/test_api.py tests/test_http.py tests/test_video.py`.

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
