# Proposal

## Why

The user is learning to mix and practises one mix many times before recording it. There is nowhere to keep the records in a mix, their order, and how each blends into the next, either to check before practising or to look back on later.

## What Changes

- A new Crates page lists every saved crate, newest first.
- A crate is a named list of tracks from the library: a mix, in playing order, or a set, in any order and listed by BPM. It opens as a clean page to read from: sleeve, side and position, title, artist, BPM and key.
- Crates can be created, renamed and deleted. Tracks can be added, removed and reordered.
- An optional note can be written between two neighbouring tracks, such as "hard swap in the breakdowns". It belongs to that pair in that order, so it only shows while the second track comes straight after the first.
- Either type can be split into named sections, such as openers and closers.
- An optional note can be written for the whole crate.
- The library shows how many crates each record is in.
- Tracks can be added from a search on the crate itself, and from the library and record pages.

**Out of scope:** a log of practice runs, older versions of a crate, duplicating a crate, recording the pitch used, anything tied to the decks, suggested orders or key matching, and tracks that aren't in the library.

## Capabilities

### New Capabilities

- `saved-crates`: keeping named, ordered lists of tracks with notes on the crate and between neighbouring tracks.

### Modified Capabilities

None.

## Impact

- **Data:** three new tables. No existing table changes.
- **Routes and pages:** a new router under `/crates`, with a list page and a crate page. The navigation gains a Crates link.
- **Existing pages:** an "add to crate" control on the library, record and track pages.
- **Dependencies:** none added.
- **Depends on `crate-view`:** that change is rebuilding the library page and the shared look. Adding from the library waits until its section 4 has landed. The rest does not, apart from the navigation link in `base.html` and additions to `style.css`.
- **Docs:** ROADMAP, ARCHITECTURE_CURRENT, ARCHITECTURE_TARGET and DECISIONS are updated as each part lands.
