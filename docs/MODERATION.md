# Local moderation workflow v0.3

## Scope and roles

The adult creator is a trusted local workspace user. The administrator is a separate password-authenticated role. All admin API endpoints except login require a server-side session. The password is configured outside source control (UNORDINARY_ADMIN_PASSWORD, 16–256 characters); no default. Random opaque session tokens are stored as hashes in process memory, expire after eight hours, and are sent in an HttpOnly SameSite=Strict cookie scoped to /api/admin. Logout invalidates the token, restart invalidates sessions, and five failed logins within one minute throttle further attempts. This is intended for one loopback-only local server, not a production identity system. The creator workspace and local video endpoints are shared and unauthenticated; administrative access does not create multi-household privacy or identity isolation.

## States

- Pending: newly submitted or resubmitted. Not visible in Explore.
- Needs changes: moderator supplies reason; creator can edit and resubmit on the existing ID.
- Rejected: terminal hidden state. Creator may discard the draft where no dependents exist.
- Approved: visible only if every ancestor is visible. A moderator must acknowledge the physical safety, instructions, privacy and video checks before approval.
- Unpublished: hidden after approval is withdrawn. Creator can revise and resubmit, or administrator can reapprove unchanged content after review.

The editorial seeds remain curated and are not editable through this console. Decisions are not allowed outside the state transitions. Non-approval decisions require a reason. The local audit trail records creator submissions/resubmissions and administrator decisions with timestamps. Discarding a draft also removes its local audit events and clip; this is not a production tamper-proof audit log.

## Consistency

Review state is additive to the existing SQLite schema, preserving saved experiences, completions, drafts and videos. Existing drafts start pending. Visible activities use a recursive SQL view, so unpublishing an ancestor hides its descendants without breaking their lineage. Previously approved descendants become visible again if the ancestor is reapproved. The review version changes on every decision, text revision and user-submitted clip mutation. Administrator approvals and creator revisions reject stale versions. Review decisions and media mutations serialize via BEGIN IMMEDIATE; a previously approved or rejected clip cannot be replaced or removed unless an approved activity is unpublished. No automated publishing. Public catalog responses exclude review reasons and pending content.

## Review instructions

Open /admin, sign in, read the entire submission and watch the whole video if present. Use the safety and privacy checklist. Basic text patterns may flag contact information or safety-related words, including benign references; they are suggestions, not reliable detection. Reject or request changes where needed. Do not approve dangerous challenges or identifying information about children. Approved clips remain on this local device and are not publicly distributed.

## Production gates

Verified guardian consent, household account authentication, row/object ownership, separated moderator identities, permission management, MFA, secure session infrastructure, CSRF/rate limits appropriate for an internet-facing deployment, quarantine and sandboxed video processing, actual moderation staffing and escalation, robust privacy/safety assessments, retention/deletion, appeals, audit integrity and independent legal/security review remain necessary. Do not bind this pilot to public interfaces or deploy it as a public child-facing service.

## Reinvention relevance

Remix review displays the actual direct source, claimed changes, source instructions and available clips. Approvals require a separate relevance confirmation and a source token matching the source's current text and clip version. Changes to the source invalidate a stale approval request. Older remixes and removed/replaced source footage have explicit provenance limitations. See [Experience DNA](EXPERIENCE_DNA.md).
