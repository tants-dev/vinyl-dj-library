# Tasks

The app stays usable after every group. "Checked in the browser" means the running app at 1280x720. Read Impeccable's `craft-floor.md` before the first UI edit in a session.

## 1. Bug fixes

- [x] 1.1 Show a key when the BPM is missing in `partials/results.html`; verify with a search test for a track that has only a key
- [x] 1.2 Make `clip-analysis.js` save the key in the key field instead of the detected key; verify in the browser that correcting 8A to 9A stores 9A, and that an unchanged key still saves
- [x] 1.3 Show a message beside the BPM/key form when a save fails, keeping the entered values; verify in the browser with both fields blank and with the server stopped
- [x] 1.4 Add the fixes to the ARCHITECTURE_CURRENT update log; verify the full test suite passes

## 2. Local covers

- [x] 2.1 Add a cover download helper that saves to a gitignored `covers/` folder by release id; verify with tests using fixture responses for success, HTTP error and timeout
- [x] 2.2 Call it from the Discogs sync when a cover is missing or its URL has changed; verify with tests that unchanged covers are skipped and one failure doesn't stop the sync
- [x] 2.3 Serve `covers/`, and use the local file wherever a cover is shown, falling back to the Discogs URL; verify with tests for both cases
- [x] 2.4 Update ROADMAP, both ARCHITECTURE docs and add an ADR for storing covers as files; verify the full test suite passes
- [x] 2.5 Run a real sync, with the user's agreement; verify that `covers/` holds a file for each record and that covers show with the network off

## 3. New look

- [x] 3.1 Define colours, type sizes and spacing as CSS variables and apply them to shared elements (buttons, fields, links, focus); verify text contrast is at least 4.5:1
- [x] 3.2 Rebuild the navigation in `base.html` with the current page marked, and move Sync, Enrich, Quit and last-synced into a menu; verify with tests for the current-page marker and in the browser that sync progress shows after the menu closes
- [x] 3.3 Hide BPM/key edit fields until requested, with a cancel, and turn source badges into quiet text; verify with updated release and track tests
- [x] 3.4 Let a save label BPM and key separately, so a value corrected by hand after a clip analysis is stored as `manual` while an untouched one stays `local_analysis`; verify with endpoint tests for each combination and in the browser from the Analyse page
- [x] 3.5 Apply the look to Decks, Analyse, release, conflicts, home and Track ID without changing their layout; verify each page in the browser and that the accent appears only where the spec allows
- [x] 3.6 Update ARCHITECTURE_CURRENT and ARCHITECTURE_TARGET; verify the full test suite passes

## 4. The crate

- [ ] 4.1 Add a function that groups and orders a record's tracks by side; verify with unit tests for A9/A10, positions without sides, and bare sides such as "A"
- [ ] 4.2 Add the crate query, returning records with their tracks and which tracks match; verify with tests for text, BPM range, both together, several genres, artists and years at once, whole-name genre matching, and each sort order
- [ ] 4.3 Add the linked filter options: each list's values and counts under every filter but its own; verify with tests that lists narrow each other, a list isn't narrowed by its own ticks, a ticked option with no records stays, and each count matches the crate it produces
- [ ] 4.4 Add `GET /crate` and render the same fragment from `/vinyl`; verify with tests that both give the same records for the same filters, and that `/search` is unchanged
- [ ] 4.5 Build the crate layout: front sleeve, top edges behind, details, tracklist and stand-in sleeve; verify in the browser with short, long, no-BPM and missing-cover records
- [ ] 4.6 Add `crate.js` for flipping by key, pointer and swipe, selecting tracks, and turning sides; verify each in the browser, including both ends of the crate and reduced motion
- [ ] 4.7 Add the `1`, `2`, `/`, Enter and Escape keys; verify in the browser that they work in the crate and that typing in a field never loads a deck
- [ ] 4.8 Build the genre, artist and year pick lists, updated along with the crate; verify in the browser finding, ticking several, keyboard use, that a list stays open with its focus while ticking, and that its keys never flip or load
- [ ] 4.9 Update `filters.js` to refresh the crate and remember the front record and every ticked option; verify in the browser that opening a release and going back returns to the same record and filters
- [ ] 4.10 Add editing and Analyse to the crate's tracks; verify in the browser that saving a BPM keeps the front record in place
- [ ] 4.11 Update ROADMAP, both ARCHITECTURE docs and add an ADR for replacing the list with the crate; verify the full test suite passes

## 5. Decks strip

- [ ] 5.1 Copy `vinyl_library.db`, then add the `live` column to `deckslot` with an idempotent migration; verify with migration tests for old, current and empty databases
- [ ] 5.2 Add the switch-live action, and move the live marker when decks are swapped; verify with tests for the default, switching, swapping and empty decks
- [ ] 5.3 Mark the live deck on the Decks page and add a control to switch it; verify with a test and in the browser
- [ ] 5.4 Add the strip to the crate, updating by polling and including the pitch the other deck needs to match the live one; verify with tests for loaded, empty and no-BPM decks and for which deck shows the figure, and in two browser windows that the crate keeps its place
- [ ] 5.5 Show the pitch to match the live deck on each track, dim tracks beyond 8%, and add the `D` key; verify in the browser that 131 against 137 shows +4.6% and that 120 is dimmed
- [ ] 5.6 Update ROADMAP, both ARCHITECTURE docs and add an ADR for the live deck; verify the full test suite passes

## 6. Final checks

- [ ] 6.1 Run Impeccable's `critique` on the crate and Decks pages and fix the serious findings; verify by comparing with the first review (22/40)
- [ ] 6.2 Walk through a pretend mix using only the keyboard: find a record by BPM, load it, switch the live deck, find the next; verify nothing needs the mouse

## Workflow follow-up

- Try it at the decks before archiving.
- Archive the change once the four planning docs are up to date.
