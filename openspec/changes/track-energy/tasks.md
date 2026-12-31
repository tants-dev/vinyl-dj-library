# Tasks

"Checked in the browser" means the running app at 1280x720 and 1024x700, using a copy of the database. The app stays usable after every group.

## 1. Rating a track

- [ ] 1.1 Add energy to `track` and to existing databases on startup; verify with migration tests that existing rows are unchanged and running it twice is harmless
- [ ] 1.2 Add the route that sets or clears a rating; verify with tests for 1 to 5, clearing, out of range, an unknown track, and that a sync, an enrichment and a BPM edit all leave the rating alone
- [ ] 1.3 Add the stars partial and level names, and use it on record and track pages; verify with tests, and in the browser that both copies on a track page change together and a stopped server is explained
- [ ] 1.4 Add ADR-021 for energy, covering where it's stored and the copied level names, and update both ARCHITECTURE docs and the ROADMAP; verify the full test suite passes

## 2. Rating in the crate

- [ ] 2.1 Add the stars to the crate's rows, with empty ones only on the row in use; verify in the browser that the longest titles stay readable, rows don't shift, eight tracks still fit, and contrast meets `interface-display`
- [ ] 2.2 Add `E` then a number, and list it under Keys; verify in the browser for rating, clearing, Escape, another key while waiting, typing in a field, and that `1` and `2` load a deck only when not waiting
- [ ] 2.3 Check in the browser that rating keeps the front record, selected track and scroll position; update ROADMAP and ARCHITECTURE_CURRENT, and verify the full test suite passes

## 3. Finding by energy

- [ ] 3.1 Match and highlight tracks by energy together with BPM and search text; verify with tests for one track matching everything, two tracks that match only between them, two levels, and unrated tracks
- [ ] 3.2 Add energy to the options and counts; verify with tests that it ignores its own ticks, narrows the other lists, and each count equals the records it leaves
- [ ] 3.3 Add the Energy list to the filter bar, with labels as well as values; verify in the browser by keyboard and mouse, including Clear, returning to the page, and that the bar still fits
- [ ] 3.4 Update ROADMAP and ARCHITECTURE_CURRENT; verify the full test suite passes

## 4. Energy in saved crates

- [ ] 4.1 Add the stars to a saved crate's tracks, for reading and editing; verify with tests, and in the browser that rating while editing keeps an unsaved note
- [ ] 4.2 Add the energy line to mixes; verify with tests for gaps, a single point, no ratings, a set and the text equivalent
- [ ] 4.3 Keep the line current as tracks are rated, moved, added and removed; verify in the browser, including moving a track by keyboard without losing focus
- [ ] 4.4 Update ROADMAP and ARCHITECTURE_CURRENT; verify the full test suite passes

## 5. Final check

- [ ] 5.1 Back up the real database and start the app on it; verify every record, BPM, key, crate and note is unchanged
- [ ] 5.2 Rate the user's first mix with them; verify the line matches the journey they had in mind and rating it didn't feel like a chore

## Workflow follow-up

- Archive the change once the user has rated and used their first mix.
