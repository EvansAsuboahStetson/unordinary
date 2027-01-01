# Phase 4 • Traveling Experiences

The five-step pilot uses distinct signed-in adult households in one local installation. Adults exchange an invitation code outside the app. There is no directory, automatic delivery, email, remote server, location or child account. Keep Discover unchanged.

1. Start from your own approved and visible submission. Preview the consent text and explicitly create a single-use code. A seed such as Cup Kingdom has no household owner. For the example use a household-created equivalent. Only one journey per starting experience.
2. Another household can preview the current activity and safety instructions before accepting. Preview never joins or consumes a code. A participant cannot take another turn on that route. Codes expire after seven days, are stored as digests, can be replaced or withdrawn and are never put in URLs. Use a new code when a handoff stalls.
3. The recipient tries the original, records a completed session and chooses a creative change through the existing guided wizard. One linked draft per turn. The normal play test, source freshness, version checks and moderation apply. A regular sibling remix never advances a journey.
4. Only an approved, visible direct child counts. The contributing household chooses when to pass onward. A pending submission stays private to its author and moderation team. Returned work must be retested and still change the chosen aspect of the source. A title-only revision must fail. Discarding or rejection releases the turn for another attempt. A recipient can give up a turn before submission. The previous contributor can then issue a new code.
5. My collection shows participants a private, ordered route with approved titles and change notes. Do not expose household identifiers, player notes, clips, contact details or invented places. A hidden ancestor makes the route unavailable. No automatic Homecoming or Passport events. Bound to 12 reinventions per route and 20 routes per household.

## Verification
Check ownership, opt-in, preview, single use, expiry, withdrawal, simultaneous claims, original play, draft conflicts, approval, onward travel, private timeline, hidden ancestry and narrow screens. Exercise a full three-household journey with test accounts. The pilot is restricted to loopback. Independent safeguarding and security review must precede real-world networked exchange.

## Household API

All routes below require a household session and use the prefix `/api/household/journeys`.

- GET the collection for participating routes, ordered stops, state and revision. Unavailable routes return no stops. Completed and unavailable journeys count toward the household limit.
- POST `/start/{source}` returns the journey ID and the only copy of the code shown by the app. POST `/preview` or `/accept` with a JSON code field. Acceptance claims an available turn in a write transaction.
- POST `/{id}/pass`, `/{id}/withdraw` or `/{id}/release` with the current revision. Passing replaces any live code. Withdrawal cancels an unclaimed invitation. Release returns an accepted turn after clearing any draft or submission.
- The signed-in workshop includes turns for the current recipient. A completed play record for the current activity qualifies, including a previous session. Set journey_id on the guided draft from its first save. The source and journey cannot change on subsequent saves. Approval advances the route in the moderation transaction.

## Manual walkthrough

Use three test household accounts on the same installation and a separate moderator login. In My collection, open an approved submission owned by the first account and choose Start a journey. Copy the code before leaving. In the second account choose My collection, Receive an experience, then Preview invitation. Check the safety instructions, accept, try the activity offline and log a completed play session. Choose Reinvent for this journey, change the selected aspect, try the new version and submit it. Confirm the first household sees only the original until approval. After moderator approval, the second household can choose Pass it onward and share a fresh code with the third account. Check that the first code no longer works and the route contains no journal notes.

## Verification record

The first suite found an outdated exact workshop expectation. The isolation test now also requires empty turns for an unrelated household. A separate regression reproduced acceptance of a title-only revision after a change request. Revisions on this route now check the saved focus against the parent again.

Final local run passed 143 Python tests including the browser walkthrough and three-household API test, with one Starlette test client deprecation warning. Four JavaScript tests and syntax checks for app, creation and travel passed. Browser checks at 320 and 1200 pixels passed without page overflow. These are test accounts and simulated play reports. Independent code and security review tools were unavailable. Keep this draft unmerged pending independent review.

## Phase 5 follow-up

[Homecoming](HOMECOMING.md) supersedes the original no-Homecoming scope above: a visible journey can return once it has an approved handoff, and returns automatically at its existing cap. Completion is terminal and clears unused invitations. The reveal is creator-only; other participants see a returned state.

## Phase 5.7 — Living Experiences

[Living Experiences](LIVING_EXPERIENCES.md) replaces the terminal Homecoming, 12-reinvention cap and original handoff lifecycle. Milestones are independent, steward and receiver are separate, and expired handoffs can be recovered. The current journey remains linear; branching is deferred.

### Five-household pilot handoffs

The coordinator asks a participating adult to receive the next turn before the sender creates a code. Confirm a backup household if the first adult becomes unavailable. An approved household variation of an editorial activity can be the starting game. The coordinator handles pairing privately through the pilot’s existing adult contact channel.

Aim for the first approved change within seven days of the originating household being ready. Keep one row per journey in the coordinator’s private pilot log. Record the journey identifier and dates for ready, recipient confirmed, invitation accepted, play completed, submitted for review, and approved. Leave future dates blank. At the weekly check-in, record which stage is waiting and whether the coordinator needs to find a new recipient or follow up on review. Keep invitation codes, contact details and child names out of this log.

At the first Homecoming, ask the originating adult whether their child asked to play the returned version and whether they played it. Record yes, no, or unknown for each. Opening the reveal alone does not answer either question.

Households can choose **Did you change a rule?** on an activity and save one sentence immediately. Saving creates a private draft linked to the source. For a received journey, a completed play is still required before capturing the change. **Share link** opens an existing activity. **Send to another household** starts an invitation from an eligible approved idea.
