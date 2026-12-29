# Family journey | local pilot

Baseline 6cf1233. Keep the FastAPI and SQLite repository as the proposed integration base. Its pending queue and server-side validation already enforce a useful publication boundary. Keep the standalone edition as an offline reference and independent test fixture. No automatic transfer of household data.

## J0 · Opening an activity (current change)

- From filtered results, selecting a card must replace loading with its title, steps, safety advice and actions. Only update the address for the selected editorial activity. A stale response must never overwrite a newer selection.
- Opening the displayed link after a reload must recover that activity and its editorial ancestry. Navigation away removes the query. An unavailable link must return to discovery with an error, without showing pending details.
- Verify on mobile with The Story Circle and on desktop with Cup Kingdom. Check a missing ID. A heading in a hidden result card cannot satisfy the detail assertion. Keep the existing save, completion, remix, keyboard and link tests enabled.

## J1 · Returning to play (proposed next change)

The existing completed table answers “ever tried?” once per activity. It cannot measure replay. Preserve those rows without inventing dates or play counts. The standalone edition demonstrates a separate in-progress state.

1. An adult starts an editorial activity. PUT /api/plays/{uuid} with experience_id creates one active play. Repeating the same request returns its current state. Reusing the key for another activity or starting a second active play returns 409. Unknown and pending activities return 404.
2. GET /api/workshop includes active_play or null. Reload resumes the same instructions. Make stopping as easy as finishing. Neither a page view nor elapsed time counts as completion.
3. PUT /api/plays/{uuid}/outcome accepts completed or stopped. Repeat the same outcome safely. Reject a conflicting outcome with 409 and unknown keys with 404. Only an explicit completion writes the existing tried marker and completion day in the same transaction. The old tried endpoint must never create a play.
4. Store only a random play key, activity ID, state and nullable UTC completion day. Use a unique partial index for one active play and a foreign key to experience. Apply an additive migration. Test restart, competing starts, failed writes and rollback on a copy of a populated database. Rolling back code must preserve old markers.
5. Count households reporting completions on two distinct days during four weeks. Divide by enrolled households and disclose missing reports. Ask adults separately whether the return was voluntary and worthwhile. Local events alone cannot prove either. No telemetry or child identifiers.

## J2 · Reinvent and pass on (deferred)

The repository accepts a change note even when rules are identical. The offline edition requires a completed parent and a substantive edit. For a future tested remix, require changed instructions or playable constraints, keep an immutable parent and retain draft-only status. Test title-only rejection, sibling independence and exclusion of pending versions from discovery, detail, lineage and export.

The nine editorial cards use four categories and fixed material choices. Review the 30 offline samples individually for age, accessibility, safety, duplicate IDs and unsupported materials before mapping six worlds. Reject unmapped requirements instead of dropping them. Existing seed inserts ignore ID collisions, so use reviewed migrations for corrections.

Keep private file exchange separate from editorial publication. Require bounded parsing, adult preview, explicit consent and atomic conflict rejection. Reimporting an identical chain must do nothing. Only a newly accepted descendant of a local creation may trigger Homecoming. Never infer geography, verified authorship or remote participation from a file.

Before involving families, document withdrawal, retention and deletion, review activities with safeguarding and privacy specialists and obtain informed adult consent. Keep one workspace on loopback. Network access needs authenticated household isolation and moderation first.
