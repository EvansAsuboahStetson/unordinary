# Phase 2.6 — Discovery refinement

## Goal
Help an adult choose a worthwhile offline activity quickly, not spend more time scrolling. Preserve the current hero, navigation, type, warm palette, original illustrations, existing 50 editorial seeds and household data.

## Acceptance criteria
- Compact Discover cards: shorter visual description (two-line clamp, full text still available in detail), clear duration/group/setting, accurate compact age and setup labels, seated option, explicit Explore action with a full-card hit area. Unknown/noncontiguous age bands are never silently broadened. Bookmark is a separate accessible native button, above the card hit area, with named and pressed states.
- Four optional quick collections: 10 minutes or less (play + known preparation), no materials, outdoor-compatible, calm. Select one or toggle off. Collections intersect current advanced filter results, category and search; no implicit relaxation. They never change saved household preferences. Surprise retains its intersection with eligible household preferences and current results. Clear filters clears collection, search, category, advanced query and sort; browser back from details preserves these.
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
