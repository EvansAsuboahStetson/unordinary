# Phase 2.5 — Fifty editorial experiences

## Goal
Give adults enough varied, repeatable offline activities to return regularly. Expand the built-in editorial catalog from nine to exactly fifty; community submissions are additional, not counted in fifty.

## Acceptance criteria
- Add 41 original starter experiences, with stable slug IDs, unique titles, 3–5 clear steps, explicitly listed existing materials, realistic group size/duration/setting, a suggested age range, setup minutes, specific safety guidance and a practical adaptation. Include a replay or reinvention prompt in the steps.
- Retain four existing categories. Target 15 games, 14 creative challenges, 12 adventures, 9 traditions; calm is a mood across categories rather than a fifth category. Include at least 8 calm experiences, 15 no-material experiences, 15 seated options, 8 preschool-suitable options, 8 outdoor-compatible experiences and activities for one person and groups. Age guidance is provisional and assumes adult supervision.
- No sharp tools, risky physical contests, roads, strangers, collecting identifying information, pressured disclosure, public posting, food preparation or purchases. Outdoor activities stay inside a familiar adult-approved area; no running/chasing. Only approved existing materials. Respect the option to stop/pass.
- Preserve original nine seed payloads, IDs, parent relationships and suitability. New entries are editorial roots; do not invent community participation, play counts, lineage, reviews or videos. Add seeds through the existing insert-or-ignore path, no destructive migration. Existing households, preferences, saved/played records, drafts, clips and source digests remain intact.
- Keep the existing Discover layout, search, filters, Today and Surprise behavior. Reuse local category illustrations for new entries in this increment, retaining original individual illustrations. Distinct illustrations can follow; no new image network requests. All entries should open, filter, save and reinvent via existing API.
- Validate data against existing Pydantic schemas and exact catalog counts. Test fresh install, upgrade from nine, idempotence, private draft exclusion and matching constraints for the expanded content. Update tests whose hard-coded counts intentionally change, without removing original regression assertions.

## Plan
1. Commit spec and new data/upgrade acceptance tests first.
2. Add a separate authored catalog data module and integrate it into seed.py without modifying the original nine.
3. Update existing filter/browser regression expectations and documentation, review every entry for materials/safety and the changed code for authorization, data integrity and injection. Use required review plugins.
4. Run CI, report actual results, obtain independent review before readiness. No public release or production security claims.

## Decisions and limitations
The category proportions and activity content are proposed editorial decisions; no clinical accessibility or child-safety certification, no actual household play testing, and no claim that games are unprecedented. Adult safeguarding/editorial review remains a release gate. Existing production security gates are unchanged.