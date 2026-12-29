# Video demonstrations — local pilot v0.2

**Goal:** let a household show an activity in a short silent clip without turning discovery into a passive video feed.

- Editorial experience: attach an optional local "We tried it" clip.
- Pending original: attach a "Show how it works" clip after saving the draft.
- Pending remix: attach a "Show your reinvention" clip while preserving the original ancestry.
- View, replace or remove one clip per experience. Pending deletion cascades to its clip. Failed encoding does not overwrite a saved clip. Clip replacement or deletion increments the review version; replacement of approved and rejected clips is locked. An owner can immediately withdraw a private reviewed clip; an administrator must unpublish an approved activity before replacement and re-review.
- Retain written instructions and safety notes. No autoplay, feed, rankings, public clip links or recordings of children's identifying details. Adult confirmation is procedural, not identity verification.

## Create and remix form lifecycle

Saving text creates a private draft once. The optional clip is processed separately. During submission, controls are temporarily disabled to prevent losing in-flight edits. After success the submitted values remain visible, including the live preview; the form is a read-only receipt, not an editor for saved drafts. After a clip failure, the saved text stays locked and the file picker remains available. Retry uses the existing draft ID instead of creating another experience. Explicitly choosing Create another experience clears the receipt. Navigating away or reloading may clear the in-memory form; saved submissions remain in My collection. This does not provide unsaved draft recovery after reload. An administrator can request changes or unpublish a submission, which enables editing and resubmitting the same draft through My collection.

## Local API

| Method | Route | Behavior |
|---|---|---|
| GET | /api/local/videos/{experience_id} | local metadata and kind |
| PUT | /api/local/videos/{experience_id} | raw clip body, adult confirmation header, validate and normalize |
| GET | /api/local/videos/{experience_id}/content | silent MP4, single-range seeking |
| DELETE | /api/local/videos/{experience_id} | adult-confirmed removal |

Content stays out of discovery, public detail and lineage responses. In default account mode, local video endpoints require household authentication and ownership. Editorial recordings are per-household. Administrator review uses separate authorization. Legacy compatibility mode cannot start with a database containing accounts. Audio and source metadata are discarded, but visible identifiers may remain. Never deploy this pilot as a multi-user service.

## Engineering boundaries

In Docker Compose, a dedicated non-networked media worker runs FFmpeg/ffprobe with demuxer and protocol restrictions, timeouts, bounded input, dimensions and output. The web service sends bounded raw bytes over a Unix socket, holds at most two upload slots, and saves normalized bytes atomically in SQLite. No fallback to local parsing if the worker is down. See [video isolation](VIDEO_ISOLATION.md). Quota checks run in the write transaction: 100 MiB per household and 1024 MiB combined by default, configurable by local environment. The 20 MiB input, 12 MiB processed clip and 60-second limits are unchanged. Database deletion is logical deletion, not forensic erasure of backups or free pages. Existing Docker volume persists clips. Encoding is request-scoped; no distributed queue yet. For production, require authenticated household-scoped authorization, direct object storage uploads to quarantine, sandboxed workers and strict quotas, content review, consent/withdrawal, retention/deletion processes, audited publishing, and operational monitoring. Do not expose raw uploads or allow child DMs.

## Deferred

In-app camera recorder/trim, approved community playback on public activity pages, multiple contributions per experience, video DNA montage, public passport/homecoming, automated video screening and production moderation operations. These require a validated product and trust architecture, not just additional UI.
