# Product scope: v0.1 local pilot

Unordinary gives people something to do, not something to watch. Start with family-friendly activities, primarily physical games, with adventures, creative challenges and traditions as adjacent categories. A parent opens the app, chooses constraints, reads an experience, tries it offline and optionally adapts it. A remix is a new creation with a preserved parent, not an overwrite. No engagement streaks or public rankings.

## Acceptance criteria

| Story | Acceptance |
|---|---|
| Discover an activity | Only activities fitting all selected constraints appear; empty results have a recovery path. |
| Try an activity | Show steps, materials, time and safety notes; record completion once per local workspace. |
| Save an activity | Save/remove repeatedly without duplicate records; persist across restarts. |
| Create | Require valid title, instructions, safe-use notes and coherent player bounds; new items remain pending. |
| Remix | Preserve parent and change note; never overwrite original; pending items remain outside public catalog and lineage. |
| Review local submissions | Password-authenticated local administrator can review clips and text; decisions are versioned and logged. Only approved items with visible ancestors enter Explore. Creators can revise returned items on the same ID. Unpublished drafts can be discarded unless they have remixes. Editorial entries cannot be discarded. |
| Share | Show direct URL for an editorial experience; link reload resolves it. Local URL is not globally reachable. |

## Next gates

First evaluate voluntary repeat offline play and parent workload with adult-managed pilots. Before any networked beta: implement authenticated household isolation, consent and age-appropriate flows, moderation including activity-specific safety review, deletion/export controls, incident response and independent privacy/legal review. After proving the core loop, explore reviewed community publication, branching DNA, permissions, international experience passport and optional scheduled Homecomings. No fabricated participation, country counts or engagement metrics. Production rollout and payment features are out of scope.

Open decisions: final brand name and clearance, native iOS vs web, authentication vendor, deployment provider, languages, legal jurisdictions, pilot recruitment and business model. No real demand data yet.

## Phase 2.5 catalog

The fifty editorial starter experiences are a proposed varied offline library, not verified user contributions. Keep adult guidance, safety and optional participation visible. Test with real households before public release. See [catalog specification](CATALOG_50.md).

## Guided creation

Signed-in households can start an original idea or reinvent a visible activity, save up to 20 private drafts, and review changes before entering the existing moderation queue. See [guided creation](GUIDED_CREATION.md). Drafts contain writing and setup choices only. Returning to a draft requires selecting any optional video again. Legacy mode and moderation revisions retain their earlier editors.

## Practice round and moderation

Guided submissions now require the adult to try the current version and confirm it worked. The private draft remains editable when it needs changes. A moderator reviews this report separately from safety, privacy, video, screening and reinvention relevance. See [practice and review](PLAYTEST_REVIEW.md). Existing direct submissions have no guided test report and require manual review.

## Traveling experiences

A household can invite another adult on this installation to try an approved creation and reinvent it. My collection tracks approved changes in order. Participants choose whether to accept and when to pass onward. Discover and ordinary remixes remain separate from this opt-in journey. See [Traveling Experiences](TRAVELING_EXPERIENCES.md) for pilot limits and verification.

## Homecoming

The original return command and fixed journey limit have been retired. Approved milestones create private celebrations while travel continues. The creator receives an in-app reveal, sees the ordered approved variations and compares the original and the activity at that milestone. A private keepsake links to the current visible story. See [Homecoming](HOMECOMING.md). No private participant identity, journal, video, push or public sharing is added.

## Living Experiences

Homecoming is a recurring celebration rather than a return command. Approved route milestones are private creator receipts. The same idea continues traveling, and a household can pass it along unchanged, release, renew or recover an expired turn according to its role. See [Living Experiences](LIVING_EXPERIENCES.md), which supersedes the original terminal design.

## Living Experience UI (Phase 5.8)

[Living UI refinement](LIVING_UI.md) makes journeys and private celebrations easier to find, compare and revisit. Collection sections separate active journeys, Homecomings, the household library and ideas. Milestone receipts remain private and journeys continue unchanged. The visual identity and Discover remain intact.

## Household journal (Phase 5.9)

[Household journal](JOURNAL_UI.md) introduces a compact unread notice, an illustrated milestone story before keepsake actions, and contextual return links. Creators can select a local illustration or use the automatic category cover. Activity instructions and safety appear before supporting information.

The household Library shows saved and tried activities beside the private journal on wide screens. On phones, Jump to journal skips the shelves. Empty shelves lead to Discover. Journeys show a paper plane between approved stops. Before the first approval, the route explains First inspiration without announcing another stop or showing an empty progress bar.

## First five minutes (Phase 5.10.1 and 5.10.2)

[Discover and Ready to play](FIRST_FIVE.md) put one eligible suggestion before the finder. The household can try an activity, save a private reflection, then open the existing guided reinvention flow. The local pilot still requires sign-in in household mode.

## Pilot core (Phase 5.11.1–5.11.3)

[One-line reinventions, invitations and journey milestones](PILOT_CORE.md) let a household save a private change after play, copy a complete invitation and see a handoff progress. A recipient may choose to confirm play on the route. Logging alone keeps that information private.
