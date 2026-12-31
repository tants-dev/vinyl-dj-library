# Design

## Context

See proposal.md for why. What shapes the approach:

- Every record is sent to the library at once and `crate.js` shows one at a time, so rating a track must not redraw the crate or lose the user's place.
- `1` and `2` load the decks, so numbers alone can't rate.
- The pick lists match whole records, while the BPM range matches tracks (`_match` and `_picked` in `api/routes/crate.py`).
- Editing a saved crate happens inside one form that htmx sends in full with every button in it.
- Yellow means only live, selected or current page, and blue means only notes between tracks (ADR-017, ADR-019).
- The digital library's ADR-014 says the two apps share no code, schema or database.

## Goals / Non-Goals

**Goals:** rating takes one action and never interrupts browsing; ratings mean the same here as in the digital library; the crate still fits a 1280x720 screen and stays usable at 1024 wide.

**Non-Goals:** a general tagging system. If Feel tags come later they get their own design, rather than this one leaving room for them.

## Decisions

### D1. Energy is a column on `track`
A nullable whole number, 1 to 5. Null means not rated. Added with a startup step like those in ADR-010. The Discogs sync updates named fields on existing tracks and deletes none, so it leaves ratings alone; a test holds that in place.

*Alternatives:* a column on `bpmkeydata` would mix a personal judgement with values that carry a source and can be proposed by enrichment, and would create rows for tracks with no BPM or key. A separate table avoids changing an existing one, but adds a join everywhere for a single value.

### D2. The scale's names are copied, and the scale is not
The five short names live in one place in this app, with a comment naming the digital library's `docs/fnctn/ratings.md` as their home. The definitions stay there.

*Alternatives:* reading the digital library's files would tie this app to another folder being present, against ADR-014. The names are five fixed labels, so a copy costs little. If they change, this is the one place to update.

### D3. Setting a rating states the result
`POST /track/{id}/energy?stars=4` sets it, and an empty value clears it. Each star button carries the outcome it wants, so the current star's button carries "clear". Anything outside 1 to 5 is refused.

*Alternative:* a route that toggles. A double click, or the same track open in two windows, would then undo itself.

The value is in the address and the buttons send no form fields, so they work inside a saved crate's edit form without also saving it.

### D4. One stars partial, updated everywhere it appears
The response is the stars alone. A track can be on a page twice (a track page lists its whole record), so a small script replaces every copy. The `bpm-key` cell avoids this by making only one copy editable, but two sets of stars that disagree would look broken.

### D5. Empty stars appear only when they're wanted
A rated track always shows its stars. An unrated one shows nothing until its row is selected, hovered or holds focus, when five outlines appear. On screens without hover they always show. Space is kept either way, so rows never shift.

*Alternative:* always showing outlines. Across an unrated collection that reads as a form to fill in, which the user ruled out.

Stars are drawn in the normal text colour, with the level's name available to screen readers and beside the stars while rating.

### D6. `E` waits for a number
Pressing `E` marks the selected row as waiting and shows the level names. `1` to `5` then clicks that star, so the keyboard and mouse share one path. Escape cancels. Any other crate key cancels and does its usual job. Changing the selection or clicking elsewhere also cancels. There is no timeout: the row shows plainly that it's waiting.

*Alternative:* Shift with a number. It types different characters on different keyboards.

### D7. Energy filters tracks, but looks like a pick list
Asking for 4 stars at 125 to 130 BPM must mean one track that is both. So energy is matched in `_match` with the BPM range, highlights the matching tracks, and decides which is selected. It is drawn and ticked like the other lists. Its counts are worked out before the energy ticks are applied, as each list ignores its own ticks.

Options carry a label as well as a value ("4 · Lifting"), which `picks.js` doesn't yet support. They are listed 1 to 5, only for levels in use.

### D8. The energy line is drawn by the server
An inline SVG above a mix's tracks, one point per track, with breaks where a track isn't rated. It has a text description, since a line means nothing to a screen reader. It sits with the tracks, so moving, adding or removing one redraws it. Rating a track raises an event that reloads the line alone.

It is left out when no track is rated, and for sets. Section boundaries aren't drawn: the headings below already show them.

*Alternative:* a chart library, which is a dependency for one line.

## Risks / Trade-offs

- [The crate row and filter bar are already full] → Build the row first and check the longest titles at 1280 and 1024 wide before going further. If it doesn't fit, the space comes from the pitch and key columns, not the track title.
- [`E` is pressed by accident and `1` then rates instead of loading] → The waiting state is obvious, and a wrong rating is one press to undo.
- [Rating a track while the Energy filter is on leaves it in view though it no longer matches] → Intended, so a record never vanishes while it's being rated. It goes when the filters next change.
- [Ratings drift from the digital library's meaning] → The names show while rating. Nothing else enforces it.

## Migration Plan

Copy `vinyl_library.db` first, as before earlier changes. The column is added on the next start and existing rows stay unrated. To go back, run the previous version: it ignores the extra column.
