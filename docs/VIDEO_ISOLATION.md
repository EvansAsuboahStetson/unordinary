# Phase 2.4.2 — Isolated video processing

## Goal and scope

Remove untrusted video parsing from the application container while retaining household authorization, existing video bytes, IDs, lineage and moderation rules. Local pilot only. No cloud upload, storage migration, public network exposure or UI redesign.

## Acceptance criteria

- Docker Compose starts a dedicated media worker and the existing web service. Worker receives only raw video bytes over a private Unix-domain socket, no household ID, password, DB path, file name or command. No TCP listener or outbound network. Worker has read-only root filesystem, bounded temporary storage, non-root UID distinct from web, no capabilities, no-new-privileges, CPU/memory/PID limits, and no database, source bind, credentials or Docker socket mounts. Web mounts only its existing data volume and read-only socket volume. Web runtime has no ffmpeg/ffprobe executables.
- Fixed length-prefixed request and bounded response protocol. Input <=20 MiB, output <=12 MiB, finite duration <=60.1s. Reject invalid framing, truncated or oversized responses, worker unavailable/timeout, and malformed clip with stable errors. Do not fall back to in-process parsing in Compose. Existing test-only host mode explicitly opts into in-process normalization; ordinary host run without a socket cannot upload.
- Worker receives one request at a time; existing application upload slots bound callers. Intake and result deadlines are absolute monotonic deadlines, subprocess timeouts preserved. Worker only writes temporary files in a private bounded tmpfs. No raw videos retained after normal completion or logged. No user-controlled command or filesystem path.
- API still authorizes actor, ownership, moderation status and generation/version before saving in a transaction. Worker failure never overwrites a previously stored clip. Existing clip reads, moderation and withdrawal work when worker is offline. Preserve normalized silent MP4, stripping audio and metadata. No new external dependencies.
- Defaults: 100 MiB household, 1024 MiB total, 20 MiB raw input, 12 MiB normalized output, 60s. Local operator can set UNORDINARY_VIDEO_HOUSEHOLD_MIB and UNORDINARY_VIDEO_LIBRARY_MIB (positive integers, max 10240, household <= total). Validate at startup, fail rather than silently use invalid configuration. Lowering limits blocks future writes over quota without deleting existing clips. Quotas describe logical clip bytes, not physical SQLite file size/WAL/backups.
- Keep SQLite transactional storage for this release. Dedicated object storage is a future migration requiring deletion/rollback/authorization design. Existing data volume name, paths and host port 8080 remain unchanged. Do not delete volumes. Existing app/worker service logs must not print media or credentials.

## Plan and evidence

1. Specify and add transport/worker regression tests first; test missing worker, invalid/malformed result, valid clip and storage config. Preserve previous tests.
2. Extract existing codec into isolated module; implement standard-library framed socket protocol and worker. Route web normalization to socket; allow explicit test mode only.
3. Add two Docker image targets, Compose restrictions, quota configuration and worker integration CI. Verify worker lacks credentials/data/ffmpeg on web; test real encoding through socket and worker outage preserves existing clip.
4. Update docs and report actual checks, source review, independent review. Keep PR draft if independent reviewers unavailable or CI not verified.

## Residual risks

Container separation is not a VM security guarantee. Compromised codec could control returned media or disrupt worker; shared kernel and IPC remain trust boundaries. Bound responses and keep authorization in web. No full production hardening or external household beta: named admin/MFA, dedicated HTTPS origin, retention/deletion/export, dependency/history scans and independent safeguarding review remain open. Physical SQLite growth can exceed logical quota; monitor disk and plan object storage before scaling.
