# Verification and quality gates

## Executed

- 34 passing API/domain and actual HTTP server tests: validation, input ranges, discovery constraints, empty results, seed integrity, persistence, parent attribution, pending visibility, deletion, idempotent saves/completion, concurrency, unknown IDs, origin and host restrictions, headers and static files.
- JavaScript syntax (`node --check app/static/app.js`) passed.

## Written but blocked in this environment

Four Playwright browser journeys: discover/try/save/collection on mobile; remix stays unpublished; desktop keyboard and layout; share/direct link. Local managed Chromium refused navigation with `net::ERR_BLOCKED_BY_ADMINISTRATOR`. No browser checks are skipped in CI. Re-run on a development machine or the supplied GitHub Actions workflow. Browser execution, visual QA, accessibility testing and Docker validation remain release gates.

## Review checklist (adapted from Software Development plugin)

Review invalid/missing inputs, errors and atomic writes; require tests for success and failure, and passing CI. Escape user text and prevent unsafe HTML; check keyboard/focus/labels; parameterize DB queries; minimize personal data, ensure deletion; authorize every endpoint once networked; prevent races and duplicate writes; protect secrets; assess indexes and pagination; handle errors, awaits and nulls; verify rollback/monitoring/docs. Before production require independent security and privacy review. Do not merge a claimed production release with these outstanding gates.
