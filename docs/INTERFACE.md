# Interface revision · Family field guide

The first screen should answer “What should we do today?” Show a single illustrated invitation, compact constraints and an immediately browsable shelf. Use ink outlines, lavender sky, sunny yellow, tomato accents and locally served type. Each editorial activity gets a recognizable picture. No public counts of families, ratings or claims of participation.

## Acceptance checks

- At 1280px wide, show three cards per row. At 390px use one column and keep primary navigation, time and group size visible before scrolling. No horizontal overflow at 320px. Respect reduced motion and visible keyboard focus.
- Browse all by default. Category buttons filter the current selection and announce the count. Applying time, materials, players, mood and setting retains the category. Reset restores the whole catalog. Back from detail preserves the results.
- Surprise me opens a random visible activity. Disable at zero matches. An empty view offers a reset. Every card has a single keyboard action. Keep illustrations decorative.
- Use numbered steps, clearly separated safety advice and visible save, tried, reinvent and share actions. Keep submitted text private and render as plain text. Group creation fields. Explain empty collection sections.
- Run browser journeys, server tests and syntax checks. Verify narrow and wide layouts manually.

Reference board https://dribbble.com/search/kids-activities. Use the illustrated landscapes and compact discovery controls as direction. Draw all artwork from scratch.

## Create and reinvent · Workshop

Use one continuous form so an adult can move freely between the idea, setup, instructions and optional video. No publishing or new storage. Reuse the same category illustrations as the local collection.

- Show the activity card beside the form on wide screens. At phone widths place a collapsible preview before the form. Keep the editor usable at 320px.
- Show title and description counts. Reflect category, player range, time, setting and material choices immediately. Treat all entered text as plain text. Keep the preview local and label the submission as private.
- Use native, keyboard-selectable category choices. Prefill a remix except for the new name and change note. Reset the preview on a new creation or after saving. Preserve the adult confirmation, silent video processing, failure recovery and original submission routes.
- Reject reversed player ranges and malformed instruction lists before sending. Retain the draft on error. Run the original video and remix journeys plus preview, mobile reset and invalid-input checks.
- Opening /?create starts a blank original. Do not include form contents in the address. Leaving Create clears the route.

## Discover revision · Family outings

References from Dribbble include [WanderPulse](https://dribbble.com/shots/27891450-WanderPulse-Editorial-Travel-Discovery-Activity-Feed) for the editorial landscape and [Kova](https://dribbble.com/shots/27224580-Kova-Hyperlocal-Social-Events-Activity-Discovery-App) for compact browsing and account placement. Use original local artwork.

- Pair an illustrated invitation with the constraint form. Stack on phones. Preserve authenticated household navigation, collection, creation, the journal and access controls. No signed-in identity in the anonymous layout.
- Search visible catalog titles, materials and descriptions locally, ignoring case and surrounding whitespace. Intersect with the selected category and submitted filters. Recompute count and random choice. Reset clears search. Keep queries out of URLs and storage.
- Surface duration, group size and setting on cards. Preserve one keyboard action per public card. Test at 320px, 390px and desktop including empty results and escape from the materials picker.
- In the signed-in layout, show the household name next to its initial at desktop and phone widths. Reserve space for navigation on tablets. Verify searching and clearing results before logging a play session.

## Discovery refinement (Phase 2.6)

Keep the original illustrated hero and three-column catalog. Add four quick collection tiles, a sort control, compact suggested-age and setup chips, and a clear card action. Bookmark is a separate 44px button with a stable accessible name and pressed state, never nested inside the open action. Only show direct visible variation counts. All editorial covers are local artwork. Clear filters resets category, quick collection, search, sort and submitted constraints, not household preferences. Preserve filter state and return focus on in-app Back. See DISCOVERY_REFINEMENT.md.

## Discovery card revision

Keep the default grid order and responsive breakpoints. Give each activity a short invitation while retaining the original description in detail and search. Keep the title, age, setup, seated availability and play facts readable at 320px. Make the whole card open details, with a separate bookmark and a visible focus ring. Show only verified direct reinvention counts. Replace repeated sparkles and floating shadows with activity-specific illustrations, including scenes for the six featured examples. Preserve the illustrated daily feature and quick collections. No account, storage or moderation changes.

Check that a matching seed shows its invitation, a remix cannot inherit it by title, and the original description remains searchable. Test bookmarks, detail navigation, filtering and narrow layouts.

### Local review

Verified the card heading hit area, separate bookmark, original detail text, search, and grid widths of 320, 390, 820 and 1360 pixels. All four JavaScript tests passed. With an H.264-capable test encoder, 127 Python tests passed and three media socket tests exceeded the system path length. All seven media worker tests passed on rerun with a shorter temporary directory. The test client issued one deprecation warning.

Author review found no new remote content or ownership changes. Invitations use fixed editorial IDs with text-only rendering, and covers remain local SVG assets. Independent code and security review tools were unavailable. Keep this branch in draft pending review.
