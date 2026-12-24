# Proposal

## Why

The library page is where a mix gets planned, but it is laid out like an admin tool. Its default view shows no BPM or key, and its controls fill the top 44% of a 1024x768 screen. It should feel like flipping through a crate of records, on a laptop beside the decks in a dim room.

## What Changes

- **BREAKING (page behaviour):** `/vinyl` stops being a list of rows and becomes a crate: one sleeve at the front, with every track's BPM and key beside it.
- Keyboard-first control: flip records, pick a track, load a deck, search, and switch the live deck without the mouse. Search no longer takes the cursor when the page opens.
- Search and BPM filtering narrow the crate to matching records and highlight the matching tracks.
- Genre, artist and year become pick lists: tick several options, type to find one, and see how many records each has. Every filter narrows the options in the others.
- A decks strip along the bottom of the crate shows both decks. One deck is marked live. Each track, and the record on the other deck, shows the pitch change needed to match it.
- Cover images are saved locally during sync, so the crate works offline.
- A new dark look across every page: sleeves supply the colour, and one accent marks what is live or selected.
- Sync, Enrich, Quit and BPM/key editing move out of the way until needed.
- Three bug fixes:
  - A track with a key but no BPM is shown as having neither.
  - A key corrected after recording a clip is ignored on save.
  - A failed BPM/key save shows no message.

**Out of scope:** key-matching suggestions, detecting the live deck automatically, a phone layout, and Track ID.

## Capabilities

### New Capabilities

- `crate-browsing`: flipping through records, the front record's tracks, keyboard control, searching, linked filters and sorting.
- `deck-strip`: the decks summary on the crate page, the live deck, and pitch relative to it.
- `cover-art`: saving covers locally and showing a stand-in when there is none.
- `bpm-key-entry`: showing, editing and saving a track's BPM and key.
- `interface-display`: legibility, use of colour, navigation and focus across all pages.

### Modified Capabilities

None. No specs exist yet.

## Impact

- **Pages:** `web/templates/index.html` is rebuilt. `base.html`, `decks.html`, `release.html`, `tap_bpm.html`, `conflicts.html`, `home.html` and `track_id.html` keep their layout and take on the new look.
- **Styles and scripts:** `style.css` is reworked. A new `crate.js` is added. `filters.js` and `clip-analysis.js` change.
- **Routes:** a new crate fragment endpoint, a live-deck action, and a decks strip fragment. `/search` keeps its current output, because the Decks page uses it.
- **Data:** one new column on `deckslot`, added by an idempotent startup migration (ADR-010). Covers are stored in a gitignored folder.
- **Sync:** downloads cover images as well as record details.
- **Dependencies:** none added. There is still no Node build step (ADR-002).
- **Docs:** ROADMAP, ARCHITECTURE_CURRENT, ARCHITECTURE_TARGET and DECISIONS are updated as each part lands.
