# Phase 5 — Homecoming

## Goal

An original creator can discover what happened when an opt-in Traveling Experience returns. Keep the existing Discover design, household boundaries, moderated handoffs and local-only pilot.

## Acceptance criteria

1. **Return:** after at least one different household contributes an approved reinvention, the current tip's owner may deliberately choose Return to the creator. The route must be visible, have no accepted receiver or pending submission, and match the supplied revision. The action ends the route permanently and revokes any unclaimed invitation in the same transaction. At the existing 12-reinvention cap, approval automatically records the return. Older cap-complete routes are recorded on upgrade without inventing a historical return date. No arbitrary sibling remix counts, self-handoff or invented participation.
2. **Notify:** the original household alone receives an in-app Homecoming notification on Discover and in My collection. No email, push, account names, location or contact details. Persist unread/read status across reloads. Opening the reveal acknowledges it; failures permit retry. Other participants see only the journey-complete status.
3. **Reveal:** an ordered visual story presents the original, each approved handoff and the final experience. Count distinct contributing households including the creator, not recipients who did not contribute or number of people. Label the stop sequence, not invented geography. No private journal notes, videos, actor identifiers, trial details or invitation secrets.
4. **Compare:** show the original and final approved instructions, materials, setting, duration, players, safety and suitability, highlighting changed fields. Data is the currently visible approved text, explicitly labeled, not a historical snapshot. If any ancestor or final activity is hidden, the entire return becomes unavailable. Never cache revoked text in a keepsake.
5. **Keepsake:** a private saved marker on the completed journey persists across reloads. Only the creator can save/remove it. It links to the live, currently visible story; no export, public sharing or independent copied media.
6. **Try again:** creator opens the final experience and uses the existing real-world play journal. The reveal reflects whether the creator has personally logged a completed final-version activity session (not a new verification of play or a new automatic record).

## API

Additive homecoming table keyed by journey ID, with record, seen and saved timestamps. Root ownership checked against the position-zero journey stop AND current experience owner. All reads and writes use the existing household session/context checks; legacy mode cannot use these endpoints.

- POST /api/household/journeys/{id}/return with revision. Atomic terminal transition; stale revision 409, unauthorized 404, no valid evolution 409. Completed routes cannot pass, accept, withdraw, release or attach drafts.
- GET /api/household/homecomings lists visible returned journeys owned by the creator, with counts and unread/saved state. GET /{id} includes the approved ordered story and comparison. POST /{id}/seen acknowledges. PUT or DELETE /{id}/keepsake saves or removes. Write endpoints are idempotent. Hidden returns are omitted from lists and return 404 individually.
- Uses existing journey cap, no new unbounded user content, no external services or database replacement. Existing routes/drafts/play sessions and all 50 activities remain intact.

## Verification and release

Tests cover three distinct households, approval gating, unauthorized and stale actions, invitation revocation, terminal state, auto-cap completion, private notifications and keepsake, hidden ancestry, no leakage and existing journal integration. Browser exercise covers return, reveal, compare, saving and opening final activity at phone widths. No public launch. Code Review and Vibe Code Security Reviewer guide review; independent agent review, CI and adult safeguarding validation remain gates. This feature records adult-reported activity, not verified real-world participation.
