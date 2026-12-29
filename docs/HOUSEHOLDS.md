# Phase 1 — Household identity, ownership and repeat play

## Acceptance criteria

- Administrators provision adult accounts with unique usernames and passwords; public registration is disabled.
- Salted scrypt password hashes, hashed opaque session tokens, eight-hour expiry, HttpOnly SameSite=Strict cookies, server-side logout and local login throttling.
- Authenticated private creator resources, saved/tried marks, clip streams and journal entries are household-scoped. Approved activity text and lineage remain discoverable. No cross-household private video sharing.
- Administrator can explicitly assign the original workspace to its correct owner once, preserving draft IDs, lineage, review state, saved/tried markers and clips. No automatic claim. No fabricated historical play dates.
- Explicit completed or stopped play sessions use client UUIDs and idempotent retries; optional bounded reflection. Private journal shows recent 50 sessions, completed count and distinct completed days (UTC).

## Migration and security

Back up the existing volume before adoption. Default account mode is enabled. Legacy compatibility flag is for isolated old tests/workspaces only and refuses startup if accounts exist. The claim transaction assigns unowned drafts, moves existing saved/tried markers into scoped tables and moves editorial clip bytes and version IDs into the claiming household's private recordings. Submitted canonical clip bytes and review history remain in place. Unclaimed private data is not accessible to household accounts. A second claim fails atomically. Never downgrade an account-bearing database to an older shared-workspace binary.

The moderator can inspect submitted clips and the exact personal editorial clip explicitly linked to a remix; replacement or deletion does not grant access to newer footage. Approval does not publish video bytes. Admin and household credentials are separate.

This is a loopback-only adult pilot, not a verified guardian consent or internet-grade identity system. Password recovery, MFA, household deletion/export, consent management, stronger rate limiting, HTTPS, retention and independent security/legal review remain release gates.

## Next phases

Personalized discovery and suitability metadata; guided creation and meaningful remixing; simulated Traveling Experience and Homecoming; then permission-controlled exchanges and Experience Passport after safety review. No public launch or monetization yet.
