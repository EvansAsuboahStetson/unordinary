# Five-household pilot

## Four-week check

The coordinator lines up a recipient before each handoff and follows up manually. Use the [handoff log](pilot-handoff-log.csv) for the exchange dates and replay question. At the end of week four, tally the following from voluntary adult check-ins. Keep household tallies under pilot aliases and record counts only.

| Question | Pilot target |
| --- | --- |
| How many households played at least four activities? | 3 of 5 |
| How many rules did families write down? | At least 5 |
| How many distinct households played another family’s version? | At least 2 |
| Did a child ask to play again? | At least 1 yes |

Count each receiving household once for the third target. A child asking for another round counts for the fourth, even if the family does not open the app again. An unanswered check-in stays unknown. These are targets to test with families.

## When a received rule gets played

After **Played it**, the recipient can tick **Let the other family know we played** and save the session. The journal saves first. If sharing fails, the recipient can retry the acknowledgement separately. Leaving the box clear saves the journal privately. A stopped session never offers the checkbox. Recipients can still share a completed play later from Journeys.

When the original version is played and shared, its creator sees **Another family played your rule!** on returning to Discover, with a link to the activity. The notice is available before a recipient writes or submits a variation. Opening or dismissing the notice clears it across the household’s devices. An unread Homecoming takes priority. Approval of the first reinvention moves the journey on to the Homecoming reveal.

## First pilot improvements

## Acceptance criteria

1. After a completed session, a household can record a single change in a private draft. Preserve source, instructions, materials, safety, cover choice and active journey. Allow short notes, reject blank and overlong input, prevent duplicate clicks and protect any existing journey draft. Allow resuming now or later. Saving cannot publish, count a stop, certify a trial or bypass moderation.
2. Every new and replacement invitation presents the actual server expiry, recipient eligibility, code and one ready-to-send message. Copying is explicit. Provide a manual fallback and accept either the message or code for preview. Never put codes in URLs, logs, screenshots or persistent history. Preview is separate from acceptance.
3. Acknowledge the first completed play and private version. Show acceptance, optional confirmed play, approved changes and Homecomings without inventing progress. Only the current recipient with completed play may explicitly share a play milestone. No journal, identity, unapproved change or private video in the timeline. Passing unchanged and Homecoming do not end a journey.

Verify with separate test households, expired and replaced invitations, stopped play, draft persistence and resumption, approval, private data isolation and narrow layouts. Keep the pilot local and unmerged pending independent review.

## Implementation and compatibility

A quick version uses the existing versioned household draft PUT at step zero. It has its own ID and preserves the source token and active journey ID. Source steps are left intact so the adult must make a real edit, check suitability, try the variation and complete review before it can travel. Short private notes can be expanded before submission. Source suitability is not certified for a new variation. Open Create to resume or discard the draft.

All journey routes below are relative to /api/household/journeys. Invitation issuance now returns expires in Unix seconds alongside code. Only start also returns id. Send only the code field back to preview and accept. The server caps validity at the remaining handoff time or seven days, whichever is shorter. The interface extracts the code from a pasted invitation and sends no other message text. Copying puts the invitation on the device clipboard. Share with a single eligible adult using this installation.

Visible journey summaries include accepted for an active receiver, invite_expires for an outstanding invitation visible to its steward and play_shared for the latest approved version. POST /{id}/share-play takes the current revision. Only an active recipient with a completed play and no pending submission can confirm play. One anonymous flag per approved stop is stored in journey_play_ack. It contains no household, session ID, note or time. Repeated confirmation has no extra effect. The acknowledgement stays with that version if handed on unchanged. Approval of a new version starts with no acknowledgement for it. The action does not increment the route, change deadlines or trigger a Homecoming. The existing three-reinvention threshold still applies.

## Verification

The full Python run passed 153 tests. An additional replacement-expiry case passed separately alongside the two browser flows. Six JavaScript tests, syntax and whitespace checks passed. One Starlette test client deprecation warning remains. The initial clipboard test accidentally invoked the failing stub during setup. After correcting the stub, both copying paths passed. Browser review caught stale validation and completion messages and clipped input. The final previews show the corrected wrapping field and cleared errors.

Author review covered authenticated access, the recipient and revision checks, the per-version flag and separation of draft and public fields. Verified at 320, 390 and 1200 pixels using simulated adult accounts. No real family testing or independent review was performed. Dedicated code and security reviewers were unavailable. Keep this local pilot branch unmerged pending review.
