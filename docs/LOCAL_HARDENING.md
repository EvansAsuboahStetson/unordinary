# Local-pilot hardening: first remediation slice

## Scope and threat model

Adult household accounts use same-origin browser cookies, local SQLite, private clips, a separate administrator session and loopback-only Docker. Untrusted inputs include requests, preferences, uploads and submitted text. This change protects ordinary account switches and limits resource abuse. It does not authorize public deployment.

## Acceptance criteria

1. Browser private API calls carry the household identity captured when the page initialized. Missing or mismatched browser context is rejected before private reads/writes. A context is not authentication; server session and ownership checks remain authoritative. Native media requests require a version-specific URL in authenticated mode. Non-browser authenticated API clients remain compatible; explicitly supplied context is always checked. Stale UI fails closed, including account sign-out.
2. Preference refresh cannot supersede a pending save or overwrite an open editor. Failed writes do not leave an apparently current suggestion. Existing filters and household preference semantics remain intact.
3. ASGI middleware caps non-video API mutation bodies at 64 KiB, including chunked requests, with a ten-second intake deadline and bounded concurrent intake. Existing video uploads keep their 20 MiB limit and get a total intake deadline. No full video body buffering in generic middleware. Credential validation errors do not echo submitted input.
4. In authenticated mode, transactional per-household quotas: 200 created submissions, 2,000 play records, 25 MiB normalized clips, in addition to existing global clip quota. Idempotent play retries and cleanup remain possible at quota. Quotas are local-pilot defaults, not a billing system. Legacy mode remains explicit and isolated.
5. Owners may withdraw their submitted approved/rejected clip without administrator intervention. Text and ancestry remain unchanged; review version increments, audit event records withdrawal, old media IDs do not resolve. Reviewed replacement remains locked. A concurrent upload cannot restore a clip after another media mutation. Other households cannot withdraw the clip. Legacy admin workflow retains old semantics.
6. Authentication failures are bounded per normalized account and globally; successful login clears only its own account bucket. Unknown names are bounded by the global cap. Security events for provisioning/reset issuance/reset use omit secrets.
7. FFmpeg receives a minimal environment, not application credentials. This reduces leakage but is NOT a sandbox: same UID/container/database access is still a high-severity deployment gate.

## Verification and residuals

Add synthetic API and browser regressions, including chunked bodies, redaction, stale headers, quota races and privacy withdrawal. Run existing checks. Code Review and Vibe Code Security Reviewer skills guide review; independent review and passing CI required before readiness. Dedicated isolated video worker, dedicated HTTPS hostname, multi-admin MFA, retention/deletion/export, production abuse monitoring and dependency/history scanning remain separate release gates. No public deployment. Preserve layout, existing data and port 8080; additive migration only.

## Review record

Code Review checklist generated: 22 mandatory and 10 recommended checks, two reviewers advised. Vibe Code Security Reviewer routing, authentication, API misuse, storage/upload, secrets, privacy and remediation skills consulted. Author source review is not an independent reviewer approval. CI must be checked on the exact revision; independent agent review remains a merge gate. No live penetration test. Do not treat this as closure of full media isolation, public deployment or legal compliance.

## Author re-review of the remediation

- Context is pinned in the browser and compared against server-authenticated household identity; it is not a substitute credential. Native media uses versioned playback. On mismatch the old view is hidden, made inert, and video players are unloaded. Nonbrowser compatibility is intentionally retained.
- Media writes check both version and monotonic scoped generation inside the write transaction, including the empty-to-present-to-empty race. Withdrawal changes the moderation version and audit record without publishing or changing the text. Existing bytes may remain in database pages/backups; this is access withdrawal, not guaranteed forensic erasure.
- FFmpeg executable resolution supports host installations; inherited credential variables are stripped. Filesystem/process isolation remains unimplemented.
- Scoped quotas and indexed completed-session aggregation bound pilot costs; catalog scan, rate limits per client/IP, general retention controls and production infrastructure remain open.
- Source inspection was limited to current affected paths. No full history secret scan, dependency audit or external penetration testing. Code Review prioritization identified open production blockers; no production clearance is implied.
