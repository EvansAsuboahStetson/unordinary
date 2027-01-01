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

## Local password recovery

The administrator verifies the adult manager in person before issuing a code from the household list. Pass it privately to the adult. Choose Forgot password on the account page, enter the household name, code and a new password of 12–128 characters. Sign in again. No email or self-service identity verification is implied.

- Only an authenticated administrator may issue a code over HTTP. A trusted local operator with database access may call the same issuance function. Disable both HTTP operations in legacy mode.
- Keep one digest per household for 15 minutes. A replacement nullifies the previous code. Keep codes out of URLs, logs and account listings. A wrong username, invalid code, replay or expiry gets the same rejection. Do not change credentials at issuance.
- Consume the code, replace the salted password hash and revoke that household's sessions in one write transaction. A concurrent login must recheck the credential version before saving a session. Keep ownership, private media, saved activities and journal history unchanged. Require a normal sign-in afterward.

### Exporting or deleting a household

An adult can open Account and select **Download household data** for a JSON archive. It includes private draft text, play notes, activity submissions, preferences, stamps, and stored household clips (base64). Session credentials and reset codes are excluded. The archive is a private download; anyone with access to that file can read it.

**Delete household** requires typing the current household username. It removes the application's household account and private records, revokes its sessions, and withdraws its activities. Other households keep their own records. Anonymous structural references preserve their journal and journey history; an activity withdrawn from a shared journey can no longer be played there. A fingerprint prevents the staging roster from automatically recreating the account after restart. Deletion covers the Unordinary application database. Downloaded files, the external identity provider account and independently collected pilot-interest contacts are outside its scope.
