# Tasks

Work in a separate git worktree, branched after `crate-view` section 4 is committed, with its own copy of `vinyl_library.db`. "Checked in the browser" means the running app at 1280x720. The app stays usable after every group.

## 1. Storage

- [x] 1.1 Add the three tables to `db/models.py`; verify with a test that they are created on both an empty and an existing database, and that existing rows are unchanged
- [x] 1.2 Add functions to add, remove and move a track, keeping positions gapless; verify with unit tests for a repeated track, first and last, and removing from the middle
- [x] 1.3 Add functions to save a pair's note and to list a crate's tracks with the notes that currently apply; verify with unit tests for separated, restored and reversed pairs, a removed and re-added track, a blank note, and the same pair in two crates
- [x] 1.4 Add an ADR for saved crates, covering pair notes and the reliance on sync never deleting tracks, and update both ARCHITECTURE docs' data model; verify the full test suite passes

## 2. Reading crates

- [x] 2.1 Add the Crates page with creating a crate, and its navigation link; verify with tests for order, counts, the empty page, a blank name and the current-page marker
- [x] 2.2 Add the crate page for reading, with the crate's note, tracks and notes between them; verify with tests for order, corrected BPM, missing BPM and key, missing cover, and no editing controls
- [x] 2.3 Escape notes and link web addresses with the built-in `urlize` filter; verify with tests including markup in a note
- [x] 2.4 Check in the browser that a 12-track crate reads clearly from a step or two away and meets the `interface-display` spec; update ROADMAP and ARCHITECTURE_CURRENT

## 3. Editing crates

- [x] 3.1 Add renaming, the crate's note, and deleting with a confirmation; verify with tests, including that deleting leaves library tracks and their BPM and key alone
- [x] 3.2 Add removing and moving tracks; verify with tests, and in the browser that a track can be moved several places using only the keyboard
- [x] 3.3 Add editing of notes between tracks; verify with tests, and in the browser that a note hides and returns as tracks are moved
- [x] 3.4 Add search and Add within a crate; verify with tests for adding, a track already there, and that `/search` output is unchanged
- [x] 3.5 Update ROADMAP and ARCHITECTURE_CURRENT; verify the full test suite passes

## 4. Adding from other pages

Needs `crate-view` section 4.

- [x] 4.1 Add the "add to crate" control and use it on the record and track pages; verify with tests for adding, a track already there, and no crates yet
- [x] 4.2 Use it on the library's front record; verify in the browser that the front record keeps its place and that keys used in the control never flip a record or load a deck
- [x] 4.3 Update ROADMAP and ARCHITECTURE_CURRENT, and move the roadmap's setlist idea to match what was built; verify the full test suite passes

## 5. Final check

- [x] 5.1 Enter the user's current mix with them: create it, order it, add notes, reload and read it back; verify nothing is lost and the page is one they would practise from

## 6. After first use

- [x] 6.1 Add mix and set types, with a migration; verify with tests for existing crates, the default, the BPM order, and changing type and back
- [x] 6.2 Show in the library how many crates a record is in; verify with tests for several tracks in one crate, and in the browser that adding a track updates it
- [x] 6.3 Make notes between tracks stand out from the tracks; verify in the browser on the user's own mix
- [x] 6.4 Update ROADMAP, both ARCHITECTURE docs and add an ADR for the two types; verify the full test suite passes
- [x] 6.5 Add named sections to both types, with a migration; verify with tests for moving across boundaries, notes across them, removing a section and BPM order in a set, and in the browser on a copy of the user's own mix
