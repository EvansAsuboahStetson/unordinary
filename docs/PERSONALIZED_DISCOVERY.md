# Phase 2.1–2.4: Personalized discovery

## Goal

Help adult household managers quickly choose a realistic offline activity without collecting child identities, redesigning Discover, or weakening moderation.

## User stories and acceptance criteria

| Story | Acceptance |
|---|---|
| Understand suitability | Show suggested age bands, separate preparation minutes, a seated-play option and practical adaptation notes. Editorial metadata is authored against the actual nine seed activities. Older/community entries without supplied metadata explicitly say unknown; no guessing or certification. |
| Personalize privately | An authenticated adult may save, edit or clear optional household preferences: age bands, players, total available time, setting, materials on hand, maximum preparation, interests and seated-play need. No names, birthdays, diagnoses or free-text profile fields. Persistence across reload/restart; account A cannot access account B preferences. No public preference or play-history endpoint. |
| Find an activity | Existing search, categories and constraint filters remain. Optional age band, preparation cap and seated option intersect existing filters. Unknown metadata never passes an explicitly requested suitability constraint. No automatic relaxation. |
| Pick today's experience | Show one eligible approved activity and short truthful reasons. Strictly respect all selected hard constraints: every selected age band, players, play + preparation time, setting, available materials, preparation cap and seated option. Interest categories are ranking preferences, not hard exclusions. Prefer fewer completed sessions after interest match, then deterministic UTC-date tie-break; no external AI. No preferences means a neutral editorial pick, clearly labeled, not personalized. |
| Surprise safely | With saved preferences, Surprise me selects only from their eligible set intersected with current visible search/filters. Without preferences, existing behavior remains. Empty matches disable Surprise and offer preference editing; no unsafe fallback. |
| Submit new metadata | Optional validated suitability fields in Create; remixes do not inherit suitability automatically, revisions preserve entered values. Admin sees them during existing safety review. Old entries remain browsable but are excluded from recommendations until metadata supplied. |

## Data/API and compatibility

- Add household_preferences keyed by household_id, JSON validated by bounded Pydantic schemas. No foreign household ID accepted. GET /api/household/discovery returns own preferences (or null), one recommendation (or null), eligible IDs, UTC date, mode and explanation. PUT/DELETE /api/household/preferences update own row and return fresh discovery state. Legacy mode returns 403 on these routes; anonymous account mode returns 401.
- Optional nested suitability object on submissions: age_bands (nonempty distinct), prep_minutes (0–60), seated (boolean), adaptation (bounded note, required for seated). Age bands 3–4, 5–8, 9–12, 13–17, adults. Metadata for immutable editorial seeds lives separately from their original payload, preserving ancestry, video source text digests and IDs.
- Existing Discovery accepts optional age_band, max_prep_minutes and seated_only. Existing minutes remains play duration; recommendation time includes preparation. Existing catalog count stays nine. Metadata is guidance, not medical advice or a safety guarantee; adult supervision and instructions remain essential.
- Today is computed on request, stable for the same UTC day/catalog/preferences/completion history. It may change after logging play or editing preferences. No push, autoplay, streak, profile for children, public video or network deployment.
- Additive schema, existing local volume and credentials untouched. No new dependencies. Keep latest Discover artwork, layout, search, navigation and password recovery. Test on isolated branch before merging.

## Verification

Positive/negative validation; metadata for seeds/old drafts; strict eligibility and no match; privacy and session requirements; persistence/clear; deterministic ranking and history; search/filter intersections; browser onboarding/editing/today CTA/mobile overflow; existing moderation, ownership, password recovery, journal, video, Docker smoke and syntax regression gates.

## Open decisions and later work

Catalog expansion to 50 is a separate editorial milestone; no additional activity seeds in this release. Formal suitability and accessibility review with adults remains required. The age bands, preparation estimates and seated suggestions are provisional editorial judgments, not validated demand or universally appropriate advice. Future guided creation, Homecoming and Traveling Experiences stay outside scope.

## Phase 2.5 follow-up

The original nine-entry scope above was the Phase 2.1–2.4 baseline. [Catalog expansion](CATALOG_50.md) adds 41 editorial entries using the same eligibility and suitability contracts; no recommendation constraint is relaxed.
