# Phase 2.6 — Discovery refinement

## Goal
Help an adult choose a worthwhile offline activity quickly, not spend more time scrolling. Preserve the current hero, navigation, type, warm palette, original illustrations, existing 50 editorial seeds and household data.

## Acceptance criteria
- Compact Discover cards: shorter visual description (two-line clamp, full text still available in detail), clear duration/group/setting, accurate compact age and setup labels, seated option, explicit Explore action with a full-card hit area. Unknown/noncontiguous age bands are never silently broadened. Bookmark is a separate accessible native button, above the card hit area, with named and pressed states.
- Four optional quick collections: 10 minutes or less (play + known preparation), no materials, outdoor-compatible, calm. Select one or toggle off. Collections intersect current advanced filter results, category and search; no implicit relaxation. They never change saved household preferences. Surprise retains its intersection with eligible household preferences and current results. Clear filters clears collection, search, category, advanced query and sort; the in-app Back to discovery action preserves these.
- Sort by catalog order (default, preserve established order), best match (search title relevance, then existing personalized rank where available), shortest known total time (unknown prep after known), recently added (record timestamp, stable ID tie-break). No fabricated popularity. Result count stays accurate.
- Quick save/remove uses existing household-authenticated, context-bound mutation endpoints. New private browse summary returns only current actor's visible saved IDs and direct visible child counts; no private submissions, session tokens, media, identities or histories. Count editorial/approved direct variations only, exclude unapproved and hidden descendants. Read once per browse/filter refresh, not per card. Failed bookmark loads disable quick-save; failed saves retain confirmed state, announce error and permit retry. Out-of-order reads cannot overwrite an in-flight/completed save. Detail and bookmark stay synchronized; no navigation on bookmark click.
- Create distinct locally hosted thematic SVG covers for all 41 new editorial activities; preserve original nine. Fixed allowlisted slugs only, no arbitrary URL or untrusted SVG injection. Existing community entries use category fallback. No external image API.
- Existing APIs, storage schema, moderation, media isolation, household authentication and discovery eligibility remain intact. New summary endpoint is read-only and uses bound parameters. Keep three columns desktop, existing responsive breakpoints and no horizontal overflow at 320px; keyboard and visible focus for collection/sort/save/open.
- Add JS unit tests for sorting/collections/age compaction, API tests for private summary visibility, browser tests for combined filtering, quick-save and navigation, and static SVG integrity/coverage. Existing regression tests adapt only to new explicit button targets/reset label.

## Implementation
1. Write specification and regression tests.
2. Add pure browse functions and private summary read; integrate compact card, collections, sort, state-safe bookmark handling.
3. Add activity-specific vector covers, styles and documentation.
4. Review with UI UX Designer, Code Review, Vibe Code Security Reviewer; verify exact revision through CI. Keep draft if independent reviewers unavailable. No public deployment.

## Limitations
A 30-second choice is a usability goal, not a measured outcome. Content and accessibility remain subject to adult safeguarding and manual usability review. New covers are lightweight original vector illustrations rather than externally generated images. Catalog scans remain appropriate for this small local pilot; server-side paginated discovery and large-scale ranking remain future work.

## Review and verification record

UI UX Designer component and hierarchy guidance applied. Code Review checklist produced 17 mandatory and 10 recommended checks, with two reviewers advised. Vibe Code Security Reviewer authentication, API misuse, API leakage, web security and remediation guidance applied. The new summary endpoint uses the existing session/context dependency and one read transaction against recursive visibility; no new write route or private content is returned. Static assets use fixed local paths and plain SVG with no scripts or external links. Bookmark updates reuse the existing scoped mutation endpoints; a serial/epoch guard prevents delayed reads from undoing confirmed writes. Full API/browser/CI and accessibility review remain merge gates. Exact Git blobs `94e4a9f32263266323142ad5adba3d025e00590b` and `6feed0f403ba3217bfba5bc3348af95090774f81` were copied into an isolated local directory, hash-verified and executed with Node 22.16: 3 tests passed, 0 failed. The full repository could not be cloned in this environment (DNS unavailable); no claim of browser or complete Python test execution. Independent reviewer agents unavailable; keep draft pending review.
