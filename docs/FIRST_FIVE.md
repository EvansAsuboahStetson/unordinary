# First five minutes · 5.10.1 and 5.10.2

Discover leads with one illustrated server recommendation for a household, or a stable daily editorial choice in shared mode. Respect saved eligibility for Surprise and the pick, including empty and failed responses. Search, quick collections and temporary constraints narrow the choices. Show group size, materials and time including known setup. Never report unknown preparation as zero. Let adults adjust exact counts from 1 through 20, see active constraints and change them without saving defaults. Preserve account access rules.

Ready to play shows materials, adult safety guidance and numbered instructions before recording or sharing. Show only the signed-in household’s latest nonempty note for this visible activity, even beyond the first journal page. Let an adult choose Played it or Stopped early, add an optional note and explicitly save. Only a successful completion offers We changed something through the existing reinvention path. Preserve idempotent retries, journey restrictions, approval, shared mode and ancestry.

Verify narrow phones and desktop, empty results and recovery, saved constraints, cross-household isolation, repeat visits, stopped play and journey reinvention. Keep this draft separate from main pending review.

## Compatibility and privacy

The temporary finder uses the existing POST /api/discover query for play duration and other constraints, then checks known play time plus setup against the chosen budget. Unknown setup is excluded from a timed search. Unfiltered browsing still includes activities with unknown setup. This supersedes the hero and finder layout in INTERFACE.md. Saved preferences still govern daily recommendations and Surprise me. They do not hide the rest of the catalog.

GET /api/experiences/{id}/last-note returns only the signed-in household’s most recent nonempty reflection for a visible activity. A missing note, missing activity or unavailable activity returns a null reflection. A household session is required. The server uses the existing private play history, with no extra stored copy. No note is included in the public detail, journey or invitation. Saving a session uses the existing POST and a per-session retry key.

## Verification

The full run passed 150 Python tests with one existing Starlette test client deprecation warning. An additional browser case passed separately for five players with a 15-minute limit, then a 30-minute limit. Six JavaScript tests and syntax checks passed. The first empty-result assertion looked for a hidden button by role. The final test checks the hidden actions and disabled controls directly. The extra time test initially used an incorrect form locator and a search shared by two variations. It now targets the controls by role and the original invitation.

Browser previews used sample households at 320, 390 and 1280 pixels. Author checks covered household isolation, a note beyond 50 sessions, a stopped journey, successful reinvention, and focus restoration. The private read uses a parameterized visibility join, authenticated household scope, no-store responses and text-only rendering. No physical device or family usability study was performed. Independent reviewers and the requested review skills were unavailable. This remains an unmerged local pilot.
