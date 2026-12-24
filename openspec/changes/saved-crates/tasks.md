# Tasks

Work in a separate git worktree, branched after `crate-view` section 4 is committed, with its own copy of `vinyl_library.db`. "Checked in the browser" means the running app at 1280x720. The app stays usable after every group.

## 1. Storage

- [ ] 1.1 Add the three tables to `db/models.py`; verify with a test that they are created on both an empty and an existing database, and that existing rows are unchanged
- [ ] 1.2 Add functions to add, remove and move a track, keeping positions gapless; verify with unit tests for a repeated track, first and last, and removing from the middle
- [ ] 1.3 Add functions to save a pair's note and to list a crate's tracks with the notes that currently apply; verify with unit tests for separated, restored and reversed pairs, a removed and re-added track, a blank note, and the same pair in two crates
- [ ] 1.4 Add an ADR for saved crates, covering pair notes and the reliance on sync never deleting tracks, and update both ARCHITECTURE docs' data model; verify the full test suite passes

## 2. Reading crates

- [ ] 2.1 Add the Crates page with creating a crate, and its navigation link; verify with tests for order, counts, the empty page, a blank name and the current-page marker
- [ ] 2.2 Add the crate page for reading, with the crate's note, tracks and notes between them; verify with tests for order, corrected BPM, missing BPM and key, missing cover, and no editing controls
- [ ] 2.3 Add the filter that escapes notes and links web addresses; verify with unit tests including markup in a note
- [ ] 2.4 Check in the browser that a 12-track crate reads clearly from a step or two away and meets the `interface-display` spec; update ROADMAP and ARCHITECTURE_CURRENT

## 3. Editing crates

- [ ] 3.1 Add renaming, the crate's note, and deleting with a confirmation; verify with tests, including that deleting leaves library tracks and their BPM and key alone
- [ ] 3.2 Add removing and moving tracks; verify with tests, and in the browser that a track can be moved several places using only the keyboard
- [ ] 3.3 Add editing of notes between tracks; verify with tests, and in the browser that a note hides and returns as tracks are moved
- [ ] 3.4 Add search and Add within a crate; verify with tests for adding, a track already there, and that `/search` output is unchanged
- [ ] 3.5 Update ROADMAP and ARCHITECTURE_CURRENT; verify the full test suite passes

## 4. Adding from other pages

Needs `crate-view` section 4.

- [ ] 4.1 Add the "add to crate" control and use it on the record and track pages; verify with tests for adding, a track already there, and no crates yet
- [ ] 4.2 Use it on the library's front record; verify in the browser that the front record keeps its place and that keys used in the control never flip a record or load a deck
- [ ] 4.3 Update ROADMAP and ARCHITECTURE_CURRENT, and move the roadmap's setlist idea to match what was built; verify the full test suite passes

## 5. Final check

- [ ] 5.1 Enter the user's current mix with them: create it, order it, add notes, reload and read it back; verify nothing is lost and the page is one they would practise from
