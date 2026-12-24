# Design

## Context

See proposal.md for motivation. These facts shape the approach:

- The collection is 53 records and 399 tracks. 33 records have five tracks or fewer, 20 have eight or more, and one has 32. 23 records have no BPM at all.
- All 53 records have a cover URL. The ones checked are about 600px and are hosted by Discogs, so nothing is available offline today.
- Deck state is in the database and pages poll for it (ADR-011).
- The app is server-rendered with htmx and small plain scripts (ADR-002). There is no JavaScript test setup.
- It is used on a laptop, in a dim room, from a step or two away.

## Goals / Non-Goals

**Goals:**

- Flipping responds immediately, with no request to the server.
- Search stays the quickest way to reach a known record.
- The app stays usable after each group of tasks.

**Non-Goals:**

- A general keyboard-shortcut system or user-configurable keys.
- Realistic 3D or physics. The crate is suggested, not simulated.
- Supporting collections of thousands of records.

## Layout

```
+--------------------------------------------------------------+
| Home  Library  Decks  Analyse                  Sync and more |
| [ search  / ]  BPM 130 to 145  Genre  Artist  Year   Sort  Clear |
|     ___________________                                      |
|    /___________________\     Side A                          |
|   +---------------------+  > 1 Leftfoot Lover 131 10B +4.6% [e][1][2]|
|   |                     |    2 Outer Edge     130 12B +5.4% [e][1][2]|
|   |    FRONT SLEEVE     |                                    |
|   |                     |    Side B                          |
|   +---------------------+    1 ...                           |
|  [<] A Thousand Futures [>]                                  |
|          Voigtmann                                           |
|           2 of 53                                            |
+--------------------------------------------------------------+
| Deck 1 Live  YesLDN  8A 137 | 6.0 apart | 131 10B  Leftfoot  Deck 2|
|                             |   Swap    |    +4.6%             |
+--------------------------------------------------------------+
```

This follows a clickable mockup the user tried and adjusted, saved in [mockup/index.html](mockup/index.html). It is a reference for look and behaviour, not code to copy: where it differs from the specs, the specs win. The records behind show their **top edges**, as they do when you look into a real crate. Flipping forward tips the front sleeve towards the viewer.

## Decisions

### 1. Render every matching record at once, and flip in the browser

The server sends all matching records with their tracks, and `crate.js` shows one at a time. At 399 tracks this is a small page, and flipping never waits.

*Alternative:* fetch each record on flip. Rejected: it adds a delay to the one action that must feel physical, and only pays off for much larger collections.

### 2. A separate crate endpoint, leaving `/search` alone

`GET /crate` returns the crate fragment for the current filters. `/vinyl` renders the same fragment on first load, so the two can't drift apart. `/search` still returns track rows for the search box on the Decks page.

A record is included when at least one of its tracks meets the BPM range and either the track or the record matches the text. The current result limits don't apply.

`genre`, `artist` and `year` can each be repeated (`?genre=House&genre=Techno`). A single value still works, so existing links and saved filters do too.

### 3. The cursor starts in the crate, not in search

`1` and `2` load decks, but they are also typed in searches and BPM filters. Shortcuts are therefore ignored while a field has focus, and search no longer takes focus on load. `/` moves into search. `Enter` or `Esc` returns to the crate.

*Alternative:* keep search focused and use modifier keys for loading. Rejected: it makes the most common action harder.

### 4. The live deck is stored in the database

`deckslot` gains a `live` column, added by an idempotent migration. This follows ADR-011: the crate and the Decks page may be open in separate windows and must agree. Deck 1 is live until changed. Swapping decks moves the live marker with its record.

*Alternative:* keep it in the browser. Rejected for the reason given in ADR-011.

### 5. Pitch relative to the live deck is worked out in the browser

Each track row carries its BPM, and the strip carries the live BPM. `crate.js` recalculates when the strip changes. The strip itself is rendered on the server, so the other deck's figure uses the existing `pitch_percent()`. Rendering this on the server would mean replacing the crate each time a deck changes, which would lose your place.

The cost is one formula in two places: `(live / track - 1) * 100`, matching `pitch_percent()` in `api/routes/decks.py`. Both get a comment pointing to the other.

The in-reach limit is a fixed 8%, the standard range of a 1210.

### 6. Covers are files named by release id

Covers are saved as files in a gitignored `covers/` folder and served locally. A file's presence is the record that it exists, so no column is needed. Sync downloads a cover if it is missing or its URL has changed. A failed download never fails the sync.

If there is no local file, the page uses the Discogs URL. If that fails too, it shows a plain sleeve with artist, title and catalogue number.

*Alternative:* store images in SQLite. Rejected: it bloats the database file, which is copied by hand for backups.

### 7. Long records show one side at a time

Tracks are grouped by the side in their position, using the existing `split_position()`, and ordered by side and then number so `A10` follows `A9`. Records with more than eight tracks show one side at a time. Moving past the last track of a side turns to the next. Records without side letters show one list, which scrolls if needed.

### 8. Linked pick lists, worked out on the server

Ticks within one list mean "any of these", and separate lists combine. Each list's options and counts are worked out with every filter applied *except its own*, including search text and BPM range. Without that exception, ticking House would remove Techno from the list and make a second choice impossible.

The `/crate` response carries the updated lists along with the records, so one request keeps both in step, and the counts can be tested in Python. Updating the lists must not close an open one, move focus or reorder it. Options already ticked are listed first when a list opens, and hold their position until it is reopened.

Genre keeps offering both Discogs genres and styles, as it does today, but matches whole names. Today's partial match makes "House" include "Deep House", which would contradict the counts.

Sorting stays a plain dropdown, because only one order applies at a time.

*Alternative:* work out the options in the browser, as the mockup does. Rejected: the filter rules would exist in both Python and JavaScript, and could disagree.

### 9. One accent colour, and system fonts

The background and text are neutral. The accent is reserved for the live deck, the selected track and the current page. Highlighted search matches and out-of-reach tracks use brightness, not another colour. Source labels become quiet text.

System fonts are kept because they need no download and are clear at large sizes. Numbers use fixed-width figures so columns line up.

An active filter is shown with a brighter border and text, not the accent.

Colours, type sizes and spacing are defined once as CSS variables, starting from the mockup's values and checked in rendered pages against the contrast requirements in the `interface-display` spec:

| Use | Value |
|---|---|
| Background | `#161616` |
| Raised surface | `#232323` |
| Lines | `#373737` |
| Text | `#f1f1ef` |
| Secondary text | `#b4b4b1` |
| Dimmed text | `#979794` |
| Accent (lamp yellow) | `#ffd166` |
| BPM in a track row | 31px, bold |
| BPM on the strip | 38px, bold |

### 10. Motion only follows an action

Flipping uses a short slide of under 200ms. Holding an arrow key skips it. With reduced motion turned on, records change instantly.

## Risks / Trade-offs

- [Shortcuts can't be covered by the Python tests] → Keep `crate.js` small, test the markup and data it relies on, and check each shortcut in a real browser.
- [Moving focus out of search changes a habit] → `/` is shown in the search box as a hint.
- [`1` or `2` could replace the record that is playing on the strip] → This only changes the display, and today's buttons behave the same way. Loading the right track again restores it.
- [Covers of about 600px look soft if shown too large] → Cap the sleeve at about 360px.
- [Linked filters can leave a ticked option with no records] → Keep ticked options in the list with a count of 0, so they can always be unticked.
- [The first sync after this change takes longer] → Covers are only downloaded when missing or changed.
- [Existing tests check the current markup] → Update them alongside each change, stating the new intent, instead of deleting them.

## Migration Plan

1. Copy `vinyl_library.db` before first running the version that adds the `live` column.
2. The column is added on startup. Existing deck contents are kept.
3. Run a sync once to download the existing covers.

To roll back, return to the previous commit. The extra column and the `covers/` folder are harmless to the older version.
