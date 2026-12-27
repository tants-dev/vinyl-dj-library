# Design

## Context

See proposal.md for motivation. These facts shape the approach:

- Discogs sync matches existing tracks by record and position and never deletes any (`sync/discogs_sync.py`). Track ids are stable, and a record that leaves the collection stays in the database, so an old crate keeps its tracks.
- `init_db()` creates missing tables on startup, so new tables need no migration step (ADR-010).
- `crate-view` is being built at the same time and owns the names `/crate`, `api/routes/crate.py`, `crate.js` and `partials/crate.html` for browsing the library.
- Pages are server-rendered with htmx (ADR-002). `/search` returns finished track rows.

## Goals / Non-Goals

**Goals:**

- A crate reads like a printed setlist: nothing to operate until Edit is chosen.
- Rearranging a crate never loses a note or attaches it to the wrong pair.

**Non-Goals:**

- Sharing or exporting crates.
- Undo. Hidden notes cover the most likely loss.

## Decisions

### 1. Three tables

```
savedcrate              savedcratetrack            savedcratenote
----------              ---------------            --------------
id                      crate_id  (key)            crate_id       (key)
name                    track_id  (key)            from_track_id  (key)
note                    position                   to_track_id    (key)
created_at                                         note
```

`savedcratetrack` is keyed on crate and track, which enforces one appearance per crate. Positions run from 1 with no gaps and are rewritten on every change; crates are small enough for that to cost nothing.

*Alternative:* allow a track twice. Rejected: it is rare in a vinyl mix, and "the note from A to B" would become ambiguous.

### 2. A note is stored against the pair, not against a row

The page looks up a note for each neighbouring pair. A note for a pair that isn't together is simply not found, so hiding and restoring need no extra code when tracks move. Removing a track leaves its notes in place; deleting the crate deletes them.

*Alternative:* a "note into the next track" column on `savedcratetrack`. Rejected: after a reorder it would describe the wrong pair.

### 3. Named "saved crate" in code, "Crates" on screen

Code uses `SavedCrate` and `api/routes/saved_crates.py`, so it can't be mistaken for the library's crate view. The user sees "Crates" and `/crates`, and the other page is "Library" in the menu.

### 4. Reading and editing are two renderings of one page

`/crates/{id}` is for reading, and `?edit=1` shows the controls. Each change posts to the server and gets the track list back as a fragment. Every request sends the whole form, so a note still being typed is saved before the list is redrawn. Fields also save when left. Moving uses Earlier and Later buttons, which work by keyboard and need no script. Focus returns to the moved track's button after the swap, so it can be pressed repeatedly.

*Alternative:* drag and drop. Rejected for now: it needs a script or library and still needs a keyboard equivalent.

### 5. Search inside a crate gets its own results

The crate's search reuses the query behind `/search`, but renders its own short rows with an Add button. `/search` output is left alone because the Decks page uses it.

### 6. Adding from other pages uses one shared partial

A small button opens one shared dialog in `base.html`, filled when opened with the crates, newest first. A dialog isn't cut off by the scrolling tracklist, as a dropdown would be. The result shows as a toast, which moves out of `crate.js` so any page can use it. In the library, `crate.js` ignores its keys while the dialog is open.

### 7. Notes are escaped, then linked

Notes are plain text. Jinja's built-in `urlize` filter escapes the crate's note first and then links the web addresses in it, so a note can't add markup to the page. Notes between tracks are escaped and not linked.

### 8. A set is a mix shown differently

`savedcrate.kind` is `mix` or `set`, added by an idempotent migration that makes existing crates mixes. Order and notes are stored the same way for both. A set leaves them out and sorts by BPM when drawn, so changing type loses nothing.

### 9. Notes between tracks have their own colour

In the first version they were the same colour and nearly the same size as the tracks, and didn't stand out. They now sit in a blue panel under the track titles. It is a second colour alongside the accent, so it is used for these notes and nothing else.

### 10. The library's crate count is sent with the crate

It is worked out by one query when the crate is drawn. Adding a track returns the record's new count in the response headers, so the page updates without reloading the crate.

### 11. Sections sit on top of one running order

`savedcratesection` holds each section's name and place, and `savedcratetrack.section_id` says which a track is in. Track positions still run from 1 through the whole crate, and are rewritten whenever a track or section moves. So notes, numbering and neighbours work as before, without knowing about sections.

Tracks in no section come last, because that is where a track added from the library lands.

*Alternative:* number tracks within each section. Rejected: finding the next track would then differ at each boundary, which is where notes would break.

## Risks / Trade-offs

- [Two sessions editing the same files] → Build this in a separate git worktree, branched after `crate-view` section 4 is committed. The worktree gets its own `vinyl_library.db`; copy one in, don't share it.
- [Hidden notes can't be seen or deleted while their pair is apart] → Accepted. They take no space on the page and go when the crate is deleted.
- [Changing a crate loses the earlier order] → Accepted by the user. A duplicate button could be added later.
- [If sync ever starts deleting tracks, old crates would lose entries] → Record this in the ADR so that change accounts for it.

## Migration Plan

1. Copy `vinyl_library.db` before first running this version.
2. The tables are created on startup.

To roll back, return to the previous commit. The extra tables are harmless to the older version.
