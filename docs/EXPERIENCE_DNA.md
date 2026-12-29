# Experience DNA (v0.4)

## Model and lifecycle

Every creation has an immutable parent ID (null for an original). Root and branches are derived from approved lineage, not duplicated. Each saved normalized video receives a new random, stable version ID; replacement never reuses the old identifier. Migration assigns IDs to existing current clips, but does not claim to know which version an older remix used.

For new remixes, a server transaction checks the selected source is visible, validates the optional client source token (a digest of parent ID, text and clip ID), and records source video version ID and a source text digest. Existing API clients can omit the token; the server records the source at submission. Revisions cannot change the recorded source. Household ownership is separate from public attribution; no individual child identity exists.

## Comparison states

- exact_version: recorded source version is still available.
- no_video_at_creation: source had no video when captured; any current clip is a later addition.
- legacy: historical source video is unknown; any current clip is explicitly labeled current.
- version_unavailable: recorded source clip was replaced or removed. Its ID is retained, not the footage.
- source_hidden: the parent is not visible; no parent details or video are returned.

Source text changes are also signaled. Historical video bytes are deliberately not archived; the one-clip storage quota and deletion semantics are unchanged. A versioned playback URL refuses to serve a different version. The local endpoint /api/local/experiences/{id}/origin only exposes visible experiences and their visible direct source. Private video access is household-scoped. Other households see approved text but not private source clips. Moderators may inspect the exact personal editorial recording linked by a remix creator.

## Experience and admin UI

Reinvented from is immediately visible on a remix; the source is navigable. Compare source and reinvention expands to two panes plus source instructions. The nested family tree represents actual branches and highlights the current item. Creation from a source captures its current token; if stale, the form is not submitted. The moderator sees both clips (when present), source instructions, claimed changes and provenance status; approval requires explicit relevance confirmation and a fresh source token in addition to the existing safety/consent checklist. The backend cannot prove a person watched or copied a video. No auto-approval.

## Deferred

Individual creator accounts, notifications, permission-controlled archived videos, historical text snapshots, public access and scalable moderation. Do not deploy this local pilot as a public children's platform.
