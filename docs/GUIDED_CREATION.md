# Phase 3.1–3.4 • Guided creation

In the signed-in household pilot, Create offers an original idea, a reinvention and private drafts. Start from any visible experience, including from its detail page. Keep Discover unchanged. The existing legacy editor and returned moderation revisions stay separate.

1. Move through idea, setup, play and review. Offer back, next, live preview, a prompt for each change focus, a final read-through and keyboard navigation. Validate the current step with actionable messages. Preserve optional suitability and the existing video retry path.
2. Autosave incomplete writing after a short pause, on step changes and before in-app navigation. Show saving, saved, retry and conflict states. Drafts are household-only in SQLite. No video, consent, browser storage or public listing. Reopen or explicitly discard from Create. Protect concurrent edits with versions and bound each household to 20 drafts.
3. Offer rules, materials, objective, setting, difficulty and story. Prompt for concrete changes and a written explanation. Reject title-only and note-only changes in the guided path. Actual relevance remains a human judgment.
4. Show the original and proposed values together for changed fields before submission. Keep the original parent and source token fixed. On a stale or missing source, never silently rebase or publish. Preserve the draft on failure.

## API and verification

Authenticated GET /api/household/drafts lists owned drafts. PUT /api/household/drafts/{uuid} saves a bounded form snapshot with version zero for creation or the current version for edits. DELETE takes a version query. POST /api/household/drafts/{uuid}/submit takes a version and validates the stored draft before moving it atomically to pending review with existing ownership, source, limits and audit rules. Reject stale, cross-household, invalid and duplicate operations.

Test creation, reload, discard, ownership, concurrent writes, name-only rejection, source integrity, comparison, pending privacy, navigation and narrow screens. No play-test gate, new moderation policy, Traveling Experiences or Homecoming in this increment.

## Local verification

The full Python suite passed 134 tests with one test client deprecation warning. Two additional tests passed separately for detail entry and discard, and rollback after source video replacement. The comparison browser test passed again after adding backtracking to update the description. Four JavaScript tests and syntax checks passed. Inspection at 320 and 1200 pixels covered the entry screen and a Cup Kingdom comparison.

Author review found that a changed objective could still show the old description. Review now prompts the writer to check unchanged copy. The comparison uses text nodes. Draft reads and writes require the household session and context. Submission checks source identity within the same transaction as ownership, audit and draft removal. Existing submission APIs remain compatible. The guided check compares fields and cannot determine creative quality or real-world safety. Independent reviewer tools were unavailable, so independent review remains outstanding.
