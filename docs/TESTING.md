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
