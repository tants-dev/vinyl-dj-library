# Proposal

## Why

The user chooses and orders records by energy, judged by ear: their first mix was planned as a journey from deeper house up to driving tech house and on to a feel-good closer. The app only knows BPM and key, so it can't help with either choosing or planning that way.

## What Changes

- Any track can be given an energy rating of 1 to 5 stars, on the scale already defined by the FNCTN system used for the digital library. Rating is always optional.
- Stars are shown, and can be changed, in the library crate, on record and track pages, and in saved crates. In the library crate, `E` then a number rates the selected track.
- The level's name, such as "Workhorse", is shown while rating.
- The library gains an Energy pick list that works with the other filters, including BPM on the same track.
- A saved mix shows its energy as a line across its tracks, which changes as tracks are rated or moved.

**Out of scope:** Feel and other FNCTN tags, reminders or progress counts for unrated tracks, stars on the Decks page or decks strip, sorting by energy, energy lines for sets, copying ratings to or from Rekordbox, and printed labels, which are a separate change.

## Capabilities

### New Capabilities

- `track-energy`: rating a track's energy by ear, what each level means, and where ratings are shown and kept.

### Modified Capabilities

- `crate-browsing`: energy joins the pick lists and filters, and `E` joins the keys.
- `saved-crates`: a crate's tracks show their energy, and a mix shows its energy line.

## Impact

- **Data:** one new optional column on `track`, added to the existing database on startup. No existing values change.
- **Routes and pages:** one new route to set a rating and one for a mix's energy line. Changes to the library, record, track and saved crate pages.
- **Dependencies:** none added.
- **Digital library:** unaffected. The five level names are written into this app and nothing is shared with it.
- **Docs:** ROADMAP, ARCHITECTURE_CURRENT, ARCHITECTURE_TARGET and DECISIONS are updated as each part lands.
