# Phase 3.5–3.6 • Try it and review it

## Walkthrough and scope
A test household started Cloud library, returned to Create and reinvented Cup Kingdom as The Kingdom Rescue. The shelf showed both drafts at their expected steps. The review screen immediately offered submission, without a practice round. This was a software walkthrough. No family trial is implied.

## Acceptance
- Signed-in guided creation adds Try it between Play and Review. Present a screen-light practice card with materials, setup, steps and safety. Invite the adult to stop if unsafe. Allow leaving and resuming. Require a deliberate adult report of a successful trial before guided submission. Needs changes keeps the draft private. Do not collect names, locations, recordings or participant notes.
- POST /api/household/drafts/{id}/trial accepts a current version and worked or needs_changes. Only the owner may report, and only on complete, valid drafts. Check source freshness. Retain the result across navigation, clear it on edits and refuse stale writes. Older drafts resume untested. Preserve the legacy editor and existing submission API.
- Carry only the focus and reported status into a separate moderator record. Keep trial data out of public experience payloads, DNA and the play journal. Require a new adult confirmation for a guided resubmission. Never present a report as proof of safety.
- Admin review shows trial provenance, claimed focus and observable differences. Screen change notes as well as activity content. Require explicit review of guided testing and any screening flags alongside safety, privacy, media, ancestry and relevance. Preserve version checks, mandatory non-approval reasons and audit history. Existing entries without trial records are clearly labeled. No automatic approvals.
- Verify changed and stale trials, ownership, privacy, return for edits, approval gates, a 320px layout and the full regression suite. Discover remains unchanged.

## Verification

The two pre-update drafts reopened under the same test household. The previous review step opened as an untested practice round. The browser suite exercised desktop and 320px layouts, saving for later, editing, successful reports and disabled approval until the trial is reviewed. API tests covered ownership, stale reports, changed text, screening acknowledgements, retest on revision and public payload privacy. All 138 Python tests and four JavaScript tests passed locally. One existing test-client deprecation warning remains.

Author review identified that the moderator timestamp should reflect the report itself. It now persists from the trial transaction. The guided endpoint checks the submitted version inside the same transaction as publication queue insertion and draft removal. An adult statement cannot verify actual play. Direct API and legacy submissions remain visibly untested to reviewers. Independent code, security and real-family reviews remain outstanding.
