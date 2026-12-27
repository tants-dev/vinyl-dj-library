# Current Architecture

What actually exists in this repo right now. Unlike [ARCHITECTURE_TARGET.md](ARCHITECTURE_TARGET.md), this file describes reality, not intent — it should always match the state of the code. See [CLAUDE.md](../CLAUDE.md) for the rule that keeps it that way.

## Status: real data flowing end-to-end — Discogs sync + GetSongBPM enrichment both live

The repo is on GitHub at [tants-dev/vinyl-dj-library](https://github.com/tants-dev/vinyl-dj-library) (**public** — required for the GetSongBPM API key's mandatory backlink, see README.md Credits). The app boots, serves requests, and now holds the user's real Discogs collection: **42 releases, 348 tracks**, synced from the real account, with **111 tracks (~32%) auto-enriched** with real BPM/key data from GetSongBPM. Both `DISCOGS_TOKEN`/`DISCOGS_USERNAME` and `GETSONGBPM_API_KEY` are configured locally in `.env` (gitignored, never committed).

**As of Phase T0 (2026-07-29) the app is branded "DJ" and has two front doors.** `/` is a landing page; the vinyl library is at `/vinyl`; `/track-id` is a placeholder with no functionality behind it yet. Only the vinyl domain actually does anything — everything in [ROADMAP.md](ROADMAP.md) Part 2 beyond T0 (ingestion, schema, resolution, review UI, crossover matching) is **unbuilt**. The shell alias is now `dj`, but the repo, directory, package name, port (8000) and DB file (`vinyl_library.db`, tables `release` / `track` / `bpmkeydata`) are all unchanged — see [ADR-007](DECISIONS.md#adr-007-evolve-vinyl-dj-into-a-two-domain-dj-app-vinyl--track-id).

```
vinyl-dj-library/
  CLAUDE.md
  pyproject.toml
  .env.example
  docs/
    ROADMAP.md
    ARCHITECTURE_CURRENT.md   (this file)
    ARCHITECTURE_TARGET.md
    DECISIONS.md
  db/
    models.py        -- Release, Track, BpmKeyData, BpmKeyConflict, DeckSlot,
                          SavedCrate, SavedCrateSection, SavedCrateTrack,
                          SavedCrateNote (SQLModel).
                          Release.date_added is when the record entered the Discogs
                          collection, and is what the default library sort orders on
                          — distinct from discogs_synced_at, which is near-identical
                          across the whole collection after a full sync and so is
                          useless for ordering.
    session.py        -- SQLite engine + init_db(), auto-creates tables on app startup,
                          then runs _migrate(): hand-written, idempotent schema
                          migrations guarded on PRAGMA table_info (ADR-010). Currently
                          splits the old single `source` column into bpm_source/
                          key_source, adds Release.date_added and DeckSlot.live, and re-parses every
                          stored key into canonical notation + Camelot code. Safe to run repeatedly and on a
                          fresh DB; tests build in-memory DBs via create_all and never
                          hit this path, so tests/test_migration.py builds the old
                          schema explicitly to cover it.
  api/
    main.py            -- FastAPI app (title "DJ"), mounts routers + static files.
                          Owns GET / only: the landing page routing to the two
                          domains. The vinyl index handler used to live here and
                          moved to routes/vinyl.py in Phase T0.
    routes/
      vinyl.py          -- GET /vinyl (the vinyl library: search form, browse list,
                              filter dropdowns). Was GET / until
                              Phase T0. Takes the same filter query params as /crate
                              and renders through the same crate_context(), so a
                              filtered URL renders already filtered with its controls
                              set to match -- that's what makes filters survive
                              navigating away and back. Also GET /library-status:
                              last synced and how many tracks need BPM/key, fetched
                              by the menu each time it opens, so pages that know
                              nothing about the library needn't supply it.
      track_id.py       -- GET /track-id. Placeholder page, no logic behind it.
                              Real UI arrives in Phase T5.
      crate.py          -- GET /crate (htmx partial): every record that fits the
                              filters with its tracks, plus what each pick list can
                              offer. /vinyl renders the same fragment through
                              crate_context(). tracks_by_side() groups and orders a
                              tracklist as printed on the record (A10 after A9);
                              release and track pages use it too.
                              genre, artist and year can repeat in the query, and
                              genre matches whole names.
      saved_crates.py   -- GET /crates (every saved crate, newest first); GET /crates/{id}
                              (for reading, or ?edit=1 for the controls); POST /crates,
                              /crates/{id}, /crates/{id}/delete; adding, moving and
                              removing under /crates/{id}/tracks/{track_id}; GET
                              /crates/{id}/search. GET and POST /add-to-crate/... serve
                              the chooser other pages open. Every edit request carries
                              the whole form, so a note being typed is never lost. Not
                              to be confused with crate.py, the library view.
      conflicts.py      -- GET /conflicts (review queue: values an automated source
                              disputes, "yours vs theirs" per field);
                              POST /conflicts/{id}/accept | /reject. Also exports
                              open_conflict_count(), used by the library page's
                              link to open conflicts.
      decks.py          -- GET /decks (two decks + mixer strip); GET /decks/panel
                              and /decks/strip (polled partials, for this page and the
                              crate); POST /decks/{1|2}/load, /clear, /live, and
                              /decks/swap. live_deck() says which deck is live. Pure helpers split_position() ("B2" ->
                              side B / track 2) and pitch_percent() (what the pitch
                              fader has to do to match the other deck) are unit-tested
                              directly.
      search.py         -- GET /search (htmx partial, queries local SQLite). Result shape
                              is chosen by results_context(): no q and no BPM bound ->
                              browse_releases() (release rows, filterable by year/genre/
                              artist); any q or any BPM bound -> search_tracks() (flat
                              track rows). Both shapes share _sort_order(): recently
                              added (default), artist A-Z, or release date, with
                              artist/title as the tiebreak and BPM demoted to a
                              further tiebreak on track rows. No NULLS LAST is needed
                              anywhere -- SQLite sorts NULL lowest, so descending
                              "newest first" already sinks missing dates and years.
                              BPM lives
                              on the track, not the release, so a range can't be answered
                              with the release list. All filter params are accepted as raw
                              strings and parsed in parse_filters(), not as Optional[int]
                              -- FastAPI 422s on year="" (an unselected <select> submits
                              empty string, not an absent param), a real bug only caught by
                              testing the actual route, not by calling browse_releases()
                              directly in tests. The same applies to the empty number
                              inputs the BPM range submits.
      release.py        -- GET /release/{id} (full release page, no featured track)
      track.py            -- GET /track/{id} (same release.html template, with that one
                              track passed as featured_track so it renders prominently at
                              the top with its own manual-entry form, full release/
                              tracklist underneath); PATCH /track/{id}/bpm-key (manual
                              override, fully functional). The PATCH is a *partial*
                              update: supply a BPM, a key, or both, and a blank field is
                              left as it was rather than nulled. Writing one field stamps
                              only that field's source, which is what allows a
                              hand-counted BPM alongside a synced key. 400s if both are
                              blank or if the key can't be parsed.
      sync.py            -- POST /sync (wired to sync/discogs_sync.py, fully functional;
                              catches httpx.HTTPError so a Discogs failure shows a
                              message instead of a 500)
      enrich.py          -- POST /enrich (wired to enrich/pipeline.py, fully functional;
                              message text reflects whether any source is actually
                              configured, not a hardcoded "not configured" string)
      system.py            -- POST /shutdown (self-SIGTERM, for the UI Quit button)
      tap_bpm.py            -- GET /tap-bpm (redirected to /analyze), accepts optional
                              track_id; fetches preset track and passes title/artist/
                              existing BPM+key to the template
      analyze.py            -- POST /analyze-clip (WAV upload → librosa → {bpm, key,
                              camelot, confidence}); GET /track-search?q= (JSON search
                              sorted title > artist > release, includes existing_bpm/
                              existing_key for overwrite confirmation)
  sync/
    discogs_sync.py   -- fully implemented and verified against the real account
                          (42 releases, 348 tracks). Two-step fetch: paginate the
                          collection-folder listing for release ids, then GET full
                          release detail per id (only the detail endpoint has the
                          tracklist). The listing pass also keeps each item's
                          date_added -- only available there, since the detail
                          endpoint knows nothing about when *you* got the record --
                          and commits those to existing rows *before* the slow detail
                          loop, so sorting by date added works within a second or two
                          of hitting Sync rather than after the full minute-plus run,
                          and survives the detail pass being interrupted.
                          Release upserted by Discogs id; Track upserted
                          by (release_id, position), specifically NOT delete-and-
                          reinsert, so re-syncing never orphans a previously
                          enriched track's BpmKeyData by giving it a new row id
                          (regression-tested). Fixed 1.1s delay between requests
                          for the 60 req/min rate limit. Artist credits reconstructed
                          from Discogs' per-artist "join" field to match what
                          their own artists_sort field produces — verified against
                          4 real multi-artist releases, including an early wrong
                          guess (comma needs no leading space, unlike every other
                          join type) caught by checking real data instead of
                          assuming.
    covers.py         -- saves covers to covers/<release id>.jpg (gitignored, served
                          at /covers) during a sync, when missing or when the URL has
                          changed. An outdated file is deleted before its replacement
                          is downloaded, so a failure is retried next sync instead of
                          passing for a finished one. Never raises for a failed
                          download. cover_src() picks the local file, else the Discogs
                          URL; it's a Jinja global, used wherever a cover is shown.
  enrich/
    pipeline.py        -- tries sources in priority order; a source raising an
                          HTTP error mid-batch is logged and skipped rather
                          than aborting the rest of the tracks. Now selects tracks
                          missing a BPM, a key, or both (not just tracks with no row
                          at all) and fills the two fields independently, so a track
                          with a hand-counted BPM finally gets its key. A field whose
                          source is "manual" is never overwritten; a materially
                          different proposal (BPM by >0.5, or a different Camelot code)
                          becomes a BpmKeyConflict row for review instead (ADR-012).
                          Conflicts deduplicate on the proposed value regardless of
                          status, so a rejected proposal doesn't return every sync. Falls back to the
                          track's release.artists when Track.artists is None
                          (true for any non-compilation vinyl) — this was a real
                          bug found by running enrichment against the actual
                          collection: every lookup was silently searching with an
                          empty artist string and getting 0/348 matches before the
                          fix, 111/348 after.
    camelot.py           -- key parsing + Camelot wheel notation. parse_key() accepts
                          Camelot codes ("4B", "11a"), spelled-out accidentals
                          ("B flat minor"), shorthand ("Bbm", "A#m", "am"), unicode
                          accidentals, and a bare root (reads as major), and normalises
                          all of it onto one canonical spelling plus its code. Enharmonic
                          spellings collapse via pitch class, because _CAMELOT_MAP mixes
                          sharp and flat spellings (3B is "Db major" but 12A is "C# minor").
                          to_camelot() is now a thin wrapper. KEY_OPTIONS is the 24 keys as
                          (label, code) pairs for the edit form's select, registered as a
                          Jinja global in api/main.py.
    sources/
      beatport.py         -- stub, blocked on Beatport partner approval
      getsongbpm.py        -- fully implemented and verified live with a real
                              API key against real tracks (deadmau5 - Strobe,
                              Daft Punk - One More Time). Searches by title
                              only (the API doesn't filter by artist
                              server-side — confirmed empirically), then picks
                              the matching artist out of the results by exact
                              normalized name match (not substring, to avoid
                              false positives like "Air" matching "Fairground
                              Attraction"). Normalizes the API's unicode sharp
                              sign ("♯", not ASCII "#") and enharmonic
                              spelling (e.g. "C#"/"Db") to match camelot.py's
                              table. Reuses a single pooled httpx.Client
                              across all lookups (lazily created, module-level)
                              instead of a fresh connection per call — measured
                              2.5x faster (~173ms -> ~68-77ms per request)
                              against the real API.
    audio_analysis.py  -- fully implemented: librosa BPM (beat_track, start_bpm=120)
                          + key (Krumhansl-Schmuckler chroma correlation over 24
                          pitch classes). Returns Match(bpm, key, source=
                          "local_analysis", confidence). Requires optional 'audio'
                          extra (pip install librosa).
  web/
    templates/          -- Jinja2: base, home (landing page, two domain cards),
                              index (the vinyl library: browsable release list +
                              filters + search), track_id (placeholder),
                              release detail (also doubles as the track-detail page when a
                              featured_track is passed), decks (two decks + its own
                              search box), conflicts (the review queue)
      partials/
        bpm_key_cell.html -- shared BPM/key display + inline edit form. Takes an optional
                              editable flag (defaults true) so the same track's BPM/key can
                              be rendered twice on the track-detail page (once prominently
                              featured, once in its normal tracklist position) without a
                              duplicate DOM id or two htmx-editable forms targeting the same
                              element — only the featured instance is editable/has an id.
        crate.html         -- the crate: every sleeve, title and tracklist, all but
                              the front one hidden, and the pick-list options as JSON
        release_list.html  -- release rows, for a /search with no text or BPM range
        results.html      -- track rows. A div rather than one big <a>, because the deck
                              buttons can't legally sit inside an anchor.
        deck_buttons.html  -- the shared "load onto deck 1/2" control, included by
                              results.html and release.html. Posts with hx-swap="none":
                              the decks view polls, and is usually another window.
        decks_strip.html  -- both decks along the bottom of the crate, polled every 2s.
                              Only swapped in when something has changed, so focus
                              and covers are left alone
        decks_panel.html  -- both decks plus the mixer strip between them. Swapped
                              wholesale by every deck action and by the 2s poll, so the
                              two sides and the pitch figures can never disagree.
    static/
      crate.js            -- flipping (keys, buttons, swipe), selecting tracks, turning
                              sides, loading decks with 1 and 2, switching the live
                              deck with D, each track's pitch against it, and the
                              messages that confirm changes. Shortcuts are ignored while typing
      picks.js            -- draws the genre, artist and year pick lists from the
                              options sent with the crate, without closing an open
                              list, moving focus or reordering it
      htmx.min.js        -- vendored locally (not a CDN reference) so search stays offline
      htmx-json-enc.js    -- vendored htmx extension, lets the edit form POST JSON bodies
                              matching the existing PATCH endpoint's contract
      tap-bpm.js          -- tap-tempo BPM calculation (rolling average of last 8 taps,
                              resets after 2s gap, spacebar shortcut). Now also exposes
                              a "Use this BPM" button (appears after ≥2 taps) that
                              feeds the tapped BPM into the shared save section.
      clip-analysis.js    -- Web Audio API recording (ScriptProcessorNode → Float32Array
                              chunks → in-browser WAV encoder → POST /analyze-clip).
                              Shows editable BPM result with ÷2/×2 correction buttons.
                              On result: auto-populates the shared save-section BPM+key
                              fields. assignToTrack() reads from those fields and sends
                              PATCH /track/{id}/bpm-key with a source for each value:
                              local_analysis if it's still what the clip found,
                              manual if it was typed, tapped or corrected.
      filters.js          -- refreshes the crate as filters change, and keeps the filters
                              and front record alive across navigation:
                              history.replaceState so browser Back works, plus
                              sessionStorage to rewrite the "back to library" and
                              "Library" links. Also owns clearFilters().
      decks.js            -- flashes a deck-load button on success. Needed because the
                              load swaps nothing on the page it was clicked from.
      menu.js             -- closes the menu on use, on a click elsewhere, or on Escape
      bpm-key-form.js      -- opens and cancels the edit fields, which start hidden. Shows why a BPM/key save failed, beside the form, and
                              keeps what was typed. Also overwrite confirmation,
                              replacing a static hx-confirm. With partial saves the
                              static version was simply wrong — it fired whenever the
                              track held any manual value, so adding a key prompted
                              "overwrite 138 BPM?" about a field left deliberately
                              blank. Hooks htmx:confirm and asks only about fields
                              actually being changed, and only about values entered by
                              hand (a synced value costs nothing to re-derive).
      style.css           -- the dark booth look. Colours, type sizes and spacing are
                              variables at the top; --lamp (yellow) is reserved for
                              the live deck, the selection and the current page
```

Every page shares one navigation bar (`base.html`): **Home** (`/`), **Library** (`/vinyl`), **Decks** (`/decks`) and **Analyse** (`/tap-bpm`), with the current page underlined in yellow; release, track and conflict pages mark Library. On the right, a "Sync and more" menu holds Sync Discogs, Enrich BPM/key, Quit (which confirms, then POSTs to `/shutdown`), and the library status. Sync and enrich report progress and results below the bar, outside the menu, so they stay visible when it closes. Links back into the library say "← back to library" and point at `/vinyl`. The Analyse link goes to `web/templates/tap_bpm.html` — a live tap-tempo counter for records with no BPM data at all anywhere (the fastest manual fallback while standing at the decks), plus a "Currently playing" section stubbed "coming soon" reserved for a future mic-based live-analysis feature that's meant to live on the same page, above the tap counter.

**Tests:** `tests/` has 460 pytest cases covering everything with real logic — `enrich/camelot.py` (exhaustive Camelot wheel mapping), `enrich/sources/getsongbpm.py` (request shape — title-only search, since the API doesn't filter by artist server-side; artist-matching is exact-normalized, not substring, with a regression test for the "Air"/"Fairground Attraction" false-positive case; the dict-shaped "no result" response; unicode sharp-sign handling; HTTP error propagation; every enharmonic key spelling round-tripping through `to_camelot()`), `sync/discogs_sync.py` (pagination, the Release/Track upsert behavior, the Track-id-preservation-on-resync regression test, the artist-join formatting verified against real multi-artist examples, missing-credential and HTTP-error errors), `enrich/pipeline.py` (a source raising mid-batch doesn't abort the rest of the tracks; the release-artist-fallback regression test; track-level artist takes priority over release-level when both present), `api/routes/search.py`'s `browse_releases`/`get_filter_options` (year/genre/artist filtering and combinations, distinct-value dedup) plus a regression test hitting the real `/search` route (not just the helper function) with the empty-string filter params an unselected `<select>` actually sends — this is the test that would have caught the `year: Optional[int]` 422 bug if it had existed before the live-browser pass found it, `/track/{id}` GET (featured track + full release render, manual-entry form positioned before the tracklist, no duplicate `bpm-key-{id}` DOM id, only one `<a>` tag — "back to search" — on the whole page, 404), the `/search` query (matches across track/release/artist/label/catalog number, case-insensitivity, no-match and no-BPM-yet states), `/release/{id}` (happy path + 404, no featured-track block), `/track/{id}/bpm-key` PATCH (create vs. update-in-place, per-field source stamping, BPM-only and key-only saves, blank fields reading as omitted rather than as a clear, both-blank and unparseable-key rejection, plus the htmx-vs-JSON response branch), `/sync` and `/enrich` (correct messages depending on whether any source is configured), `/shutdown` (mocks `os.kill` so the suite doesn't kill itself), and the index page's unenriched-track count. Newer suites: `tests/test_camelot.py` (every notation `parse_key` accepts, enharmonic normalisation, junk rejection, and that canonical output re-parses to itself — the migration re-runs it over every stored key on each startup), `tests/test_migration.py` (builds the *old* schema explicitly, since the fixtures below always start from current models, and covers the column split, per-field backfill, the Camelot-in-`key` repair, idempotency, and no-op on fresh/empty databases), `tests/test_bpm_filter.py` (range bounds, combining with the other filters, ordering, tracks with no BPM excluded, and `/vinyl` rendering a filtered URL already filtered with its controls set to match), `tests/test_decks.py` (`split_position` and `pitch_percent` as pure functions, plus load/clear/swap, the same record on both decks, empty slots, and that there's no third deck), and `tests/test_conflicts.py` (accept writes through and stores the key canonically, reject leaves the stored value alone, resolved rows are kept rather than deleted). Uses an in-memory SQLite DB per test (`tests/conftest.py`, `StaticPool` + dependency override on `get_session`) — never touches the real `vinyl_library.db`. Run with `pytest` (after `pip install -e '.[dev]'`). The stub modules (`enrich/sources/beatport.py`, `enrich/audio_analysis.py`) have no tests yet — nothing to verify until they're implemented against real credentials.

**Verified working** (manually tested by booting `uvicorn api.main:app` and curling each route, several real browser passes via the preview tool, and full runs against the real Discogs account):
- `GET /` renders the browsable release list by default (all 42 real releases, cover art, label/catalog/year), with year/genre/artist filter dropdowns populated from the real collection's actual distinct values — confirmed live that selecting "Electronic" correctly narrows the list.
- `GET /search?q=...` queries the local SQLite DB and returns an htmx partial with real BPM/Camelot key data; each result links to `/track/{id}`.
- `GET /track/{id}` — confirmed live: clicking a search result (e.g. Aaliyah - "Beats 4 Da Streets (Intro)") opens that track featured at the top with its manual-entry form immediately visible (no scrolling), the full release's Discogs metadata (label, year, format, genres, styles) underneath as plain text, and the complete tracklist below that — with the featured track's *own* row in that tracklist correctly showing no second edit form (avoiding the duplicate-DOM-id problem). Confirmed via `document.querySelectorAll('a')` that the only link on the page is "back to search" — nothing else is clickable.
- `POST /sync` — ran for real: 42 releases, 348 tracks synced from the live Discogs account in ~68s. Artist credits, label, catalog number, year, format, genres, styles, and cover art all spot-checked correct. Re-running it is idempotent and was confirmed not to duplicate or re-id existing rows.
- `POST /enrich` — ran for real against the synced collection: 111/348 tracks (~32%) matched via GetSongBPM. A few outlier results (e.g. a 200 BPM match) were checked directly against the raw API to rule out a matching bug before being accepted as genuine data-source noise (see "Known data-quality caveat" below).
- `GET /release/{id}` 404s correctly for a nonexistent release; with real data, renders the tracklist with an inline BPM/key edit form per track, pre-filled with enriched values.
- Inline manual edit: filling the BPM/key form and submitting sends a JSON-encoded `PATCH /track/{id}/bpm-key`, persists to SQLite, computes the Camelot key (e.g. "A minor" → "8A"), and swaps the updated value into the page — confirmed visible afterward on both the release page and `/search`.
- Quit button: clicking it (after confirming the dialog) sends `POST /shutdown`, and the server process fully exits — confirmed at the OS level (`pgrep` no longer found it after clicking, not just that the HTTP connection dropped).
- Status bar correctly shows "Last synced: 2026-06-21 23:20 UTC" (the real timestamp from the real sync) instead of the stale hardcoded "Not synced yet".
- `GET /tap-bpm`: simulated precisely-timed taps (500ms apart, JS `setTimeout`) and got 119.6 BPM against an exact target of 120 — within normal timing jitter, confirming the rolling-average math is correct. Verified the reset button clears state, and that a 2.5s gap between taps correctly starts a fresh count rather than computing a bogus ~24 BPM from the long gap. Verified the spacebar shortcut also registers taps.
- Static assets (`htmx.min.js`, `htmx-json-enc.js`, `tap-bpm.js`, `style.css`) serve correctly.

**Known data-quality caveat:** GetSongBPM is a free, crowd-sourced database. Spot-checking an outlier (Aaliyah - "4 Page Letter" matched at 200 BPM) against the raw API confirmed it's genuinely what's on file for that exact artist/title — not a false match — most likely a half/double-time tempo-detection ambiguity on GetSongBPM's end, which is common for syncopated genres (R&B, hip-hop). This is a property of the data source, not a bug in this codebase; not something to silently "correct" with guesswork.

**Not yet real:**
- No Beatport partner access — that source adapter is still a stub.
- Local audio analysis (`librosa`) is an optional extra, not installed by default, and unimplemented.
- Harmonic (Camelot) compatibility filtering and highlighting — deliberately not built. The key is displayed everywhere including on each deck, but never interpreted.
- Negative-result caching isn't implemented — re-running `/enrich` re-attempts the 237 unmatched tracks from scratch every time rather than remembering they failed last run.

**Known environment gap:** [ARCHITECTURE_TARGET.md](ARCHITECTURE_TARGET.md) specifies Python 3.12+, but the only Python available on this machine is system Python 3.9.6 (no `pyenv`/`uv`/Homebrew found). The project currently targets `>=3.9` in `pyproject.toml` so it actually runs here. This works fine for everything built so far, but should be revisited — see [DECISIONS.md](DECISIONS.md) ADR-006.

**Dev tooling note:** the agent's own preview-tool launch config (`/Users/tants/src/.claude/launch.json`, outside this repo) runs the dev server on port 8001, not 8000, specifically so it doesn't collide with a manually-started `uvicorn api.main:app --reload` (which the user runs on the default port 8000 per the README). Both point at the same `vinyl_library.db`.

## Update log

- *(2026-06-21)* Repo created with planning docs only. No code.
- *(2026-06-21)* Pushed to GitHub as a private repo. Built and verified the runnable skeleton: SQLite schema, FastAPI app with search/release/sync/enrich/manual-override routes, htmx-based browser UI (vendored, offline), and stub sync/enrichment modules structured per the target architecture but not yet wired to real API credentials.
- *(2026-06-21)* Added a pytest suite (47 tests) covering all routes and the Camelot mapping. Replaced deprecated `@app.on_event("startup")` with a `lifespan` context manager and updated `TemplateResponse` calls to the new (request, name, context) argument order — both surfaced as deprecation warnings once tests existed to catch them.
- *(2026-06-21)* Built the inline manual BPM/key edit form on the release detail page (`web/templates/partials/bpm_key_cell.html`), shared between the initial render and the `PATCH /track/{id}/bpm-key` htmx response. Vendored the `htmx-json-enc` extension so the form posts JSON without changing the existing API contract. Verified end-to-end in a real browser with seeded data: edit → save → Camelot key computed → reflected on both the release page and search results. Added a test for the new htmx response branch (48 tests total).
- *(2026-06-21)* Added `POST /shutdown` and a Quit button (fixed top-right, every page) so the server can be stopped from the UI instead of the terminal. Sends `SIGTERM` to its own process. Test mocks `os.kill` to verify the signal without killing the test run. Verified live: clicking it actually terminated the OS process, not just the HTTP connection (49 tests total).
- *(2026-06-21)* Implemented `enrich/sources/getsongbpm.py` for real: hits `GET https://api.getsong.co/search/`, parses `tempo` and `key_of`, and normalizes GetSongBPM's enharmonic key spelling (e.g. "C#"/"Db") to match `enrich/camelot.py`'s table so every parsed key round-trips to a real Camelot code — verified with a parametrized test covering all 24 keys. Confirmed live against the real (unauthenticated) endpoint that the URL/params/error shape match what the code expects, without a real API key (none provisioned yet). Also hardened `enrich/pipeline.py` so one source raising an HTTP error mid-batch is logged and skipped instead of aborting every other track. 57 new tests added (106 total).
- *(2026-06-21)* Got a real `GETSONGBPM_API_KEY` and tested against the live API — found and fixed two real bugs the unauthenticated/mocked testing couldn't catch: (1) the API ignores artist filtering entirely (the assumed `song:{title} artist:{artist}` combined lookup syntax just searches that literal string and matches nothing) — rewrote to search by title only and pick the matching artist out of the results client-side, by exact normalized name rather than substring (substring matching produced a real false positive: "Air" matching "Fairground Attraction"); (2) `key_of` uses the unicode sharp sign "♯" (U+266F), not ASCII "#", which silently broke every sharp-key parse — now normalized before lookup. Verified end-to-end through the real running app: seeded deadmau5 - Strobe and Daft Punk - One More Time, hit the Enrich button, got back 128 BPM/G# minor and 122 BPM/D major respectively — both match known real-world values. Also fixed a stale hardcoded "no sources configured" message on `/enrich` that no longer reflected reality once a source was actually live. Repo made public (was private) to satisfy GetSongBPM's mandatory backlink requirement; added a Credits section to README.md. 13 net new/changed tests (119 total).
- *(2026-06-21)* Implemented `sync/discogs_sync.py` for real and got a real Discogs token. Verified the full collection/release-detail contract against the live API before writing code (pagination shape, that tracklist only exists on the per-release detail endpoint, the artist "join" field convention, rate-limit headers). Caught and fixed a real formatting bug by checking against actual multi-artist releases: commas don't get a leading space in Discogs' own `artists_sort`, unlike every other join type ("Prozak (11), Silva Bumpa" not "Prozak (11) , Silva Bumpa") — the fix was verified against 4 real multi-artist releases. Designed the Track upsert to match by `(release_id, position)` rather than delete-and-reinsert specifically so re-syncing can never orphan a previously-enriched track's `BpmKeyData` by giving it a new row id — regression-tested. Ran the real sync: 42 releases, 348 tracks, all spot-checked correct (e.g. Underworld - Born Slippy).
- *(2026-06-21)* Ran `enrich_unmatched_tracks()` against the real synced collection for the first time and got 0/348 matches — investigated rather than accepting that as "low coverage," and found a real bug in `enrich/pipeline.py`: it was passing `track.artists or ""` to the lookup, but `Track.artists` is `None` for any non-compilation release (the real artist credit lives on `Release.artists`, exactly the fallback `api/routes/search.py` already used for display) — so every single lookup was silently searching with an empty artist string. Fixed the pipeline to use the same release-artist fallback, with a regression test capturing the exact artist string passed to the source. Re-ran enrichment: 111/348 tracks (~32%) matched for real. Spot-checked an outlier (a 200 BPM result) directly against the raw API before accepting it, to rule out a matching bug rather than assume — confirmed it's genuine data-source noise, not a false match. 16 net new/changed tests (135 total).
- *(2026-06-21)* Post-MVP UI pass: (1) the index page now shows a browsable list of all releases by default instead of "Start typing", filterable by year/genre/artist via dropdowns populated from the actual collection (`browse_releases`/`get_filter_options` in `api/routes/search.py`); (2) added `GET /track/{id}`, which reuses `release.html` with that track passed as `featured_track` so it renders prominently at the top — with its own manual-entry form immediately visible, no scrolling — followed by the full release's Discogs metadata and complete tracklist; search results now link to `/track/{id}` instead of `/release/{id}`. `bpm_key_cell.html` gained an `editable` flag to avoid a duplicate DOM id when the featured track also appears in the tracklist below it. Confirmed live that none of the Discogs metadata is clickable (only link on the page is "back to search"). A live browser pass (not just the test suite) caught a real bug the tests missed: the `/search` route declared `year: Optional[int]`, which FastAPI 422s on `year=""` — exactly what an unselected `<select>` submits — because the existing tests called `browse_releases()` directly rather than hitting the route through the actual query-string path a browser sends; fixed by accepting `year` as a raw string and parsing manually, with a new regression test against the real route. Also discovered mid-session that `.claude/launch.json`'s port 8000 collided with the user's own long-running `uvicorn --reload` process from before a laptop restart; moved the agent's own preview port to 8001 rather than disturbing it. 21 net new/changed tests (156 total).
- *(2026-06-22)* Fixed: pressing Enter in the search box was clearing the search instead of keeping results. Cause: the `#controls` form has `hx-get="/search"`, but its explicit `hx-trigger` didn't list `"submit"` — an explicit `hx-trigger` *replaces* htmx's default trigger for an element rather than adding to it, so htmx stopped intercepting the form's native submit event entirely. Pressing Enter fell through to a real browser form submission — a full-page GET to `/` (no `action=` set, so it defaults to the current URL), which ignores `q`/`year`/`genre`/`artist` and re-renders the unfiltered browse list, looking exactly like the search getting cleared. Fixed by adding `submit` to the `hx-trigger` list. Verified live via `form.requestSubmit()` (same native-submit path Enter takes): confirmed via network log that it now fires the htmx `/search` AJAX call with no `GET /` page reload, and `window.location.href` stays at `/`. 1 new regression test (157 total).
- *(2026-06-22)* Added loading feedback to the Sync/Enrich buttons (`hx-disabled-elt` + `hx-indicator`, spinner + "Syncing…/Enriching…" text) — they were doing real work the whole time but with zero visual indication, so a 60s+ real sync just looked frozen. Verified live: triggered a real enrich run, confirmed via DOM inspection that the button disables immediately and the indicator's opacity reaches 1 (had to check after the 150ms CSS transition settles, not immediately on trigger). While verifying, noticed the live 237-track enrich run against the real collection took several minutes rather than the ~50s estimated from the earlier 348-track run — `enrich/sources/getsongbpm.py` calls `httpx.get()` directly per lookup with no persistent client/connection reuse, so each of the 237 sequential requests pays fresh TCP/TLS setup; left running in the background rather than killed, since `enrich_unmatched_tracks()` only commits once at the end (killing it would have just discarded that run's progress, not corrupted anything). Worth a connection-pooling fix later if enrichment speed becomes a real annoyance. 1 new test (158 total).
- *(2026-06-25)* Built local audio analysis and redesigned the analyze page. Probed Deezer as a BPM data source (85% artist match rate, 0% BPM fill — Deezer's BPM field is not populated in their API; dead end). Decided on local librosa analysis as the practical path for the remaining ~68% unmatched tracks. Implemented `enrich/audio_analysis.py`: `librosa.beat.beat_track(start_bpm=120)` for BPM (start_bpm biases toward common DJ tempos, reducing half/double-time misdetection), Krumhansl-Schmuckler chroma correlation for key (24 pitch classes, ~70% accuracy on tonal music). Added `POST /analyze-clip` (WAV upload → tempfile → librosa → {bpm, key, camelot, confidence}) and `GET /track-search?q=` (JSON track search sorted by title > artist > release priority, includes existing_bpm/existing_key for the overwrite confirmation flow) in `api/routes/analyze.py`. Chose Web Audio API `ScriptProcessorNode` → in-browser WAV encoding instead of MediaRecorder to avoid an ffmpeg dependency (MediaRecorder outputs WebM/MP4 which librosa can't read without ffmpeg; raw PCM → 44-byte RIFF header → Blob('audio/wav') needs no server-side dep). BPM result is an editable `<input type="number">` flanked by ÷2/×2 buttons so the user can correct the common half/double-time error (confirmed on a real Overmono track: librosa returned 86 instead of 130). Added colour-coded source provenance badges on every BPM/key cell (getsongbpm=blue, local_analysis=purple, manual=amber, beatport=orange) and overwrite confirmation (hx-confirm on the htmx edit form, window.confirm() in JS). Renamed the nav link from "Tap BPM" to "Analyze". Added "Analyze this track" link on the featured-track banner and made tracklist rows clickable links to /track/{id}. Extended `PATCH /track/{id}/bpm-key` to accept an optional `source` field (defaults "manual"). Redesigned the /tap-bpm page into a unified analysis page: "Now analyzing: [Track] — [Artist]" header when arriving via ?track_id=X; Record Clip and Tap Tempo panels side by side in a flex grid; shared "Save to track" section at the bottom with editable BPM + Key fields (auto-populated from whichever tool runs), a direct Save button for the preset track, and a search for any other track. "Use this BPM →" button on the tap panel (appears after ≥2 taps) feeds the tapped BPM into the shared save section with source="manual". Source set to local_analysis for clip results, manual for tap/typed values. Verified end-to-end in preview: both the track-filtered (?track_id=1) and unfiltered views, Use-this-BPM button, and full layout.
- *(2026-06-22)* Benchmarked the connection-pooling idea before committing to it: a standalone script timing 20 real tracks both ways (bare `httpx.get()` per call vs. one reused `httpx.Client()`) measured ~173ms/request unpooled vs ~68ms/request pooled — 2.5x faster, projecting ~41s vs ~16s for the full 237-track backlog. (The multi-minute live run from the previous entry doesn't match either number — almost certainly the headless preview-browser tab getting throttled/backgrounded during idle stretches between tool calls, not a true reflection of server processing speed; stopped that stale background request before benchmarking to avoid contaminating the measurement.) Implemented the fix: `enrich/sources/getsongbpm.py` now lazily creates one module-level `httpx.Client` and reuses it across every `lookup()` call instead of opening a fresh connection each time. Re-verified against 20 *different* real tracks through the actual fixed `lookup()` function (not the standalone benchmark script): 77ms/request, matching the benchmark's pooled number. Tests rewritten to patch `getsongbpm._get_client` (returning a fake client) instead of `httpx.get` directly, plus a new test asserting repeated `lookup()` calls reuse the identical client instance. 159 total.
- *(2026-06-22)* User triage of remaining open items: fix the stale "Not synced yet" status (done — see below); negative-result caching explicitly deferred pending a decision on adding another BPM/key data source for the 237 still-unresolved tracks; BPM-range/Camelot-key filtering explicitly deprioritized for now. Fixed `api/main.py`'s `index()`: `last_synced` was hardcoded to `None`, so the status bar always said "Not synced yet" even with a fully synced real collection — now computed as `max(Release.discogs_synced_at)`, confirmed live showing the real timestamp. Built a new live tap-tempo BPM page (`GET /tap-bpm`, `web/templates/tap_bpm.html`, `web/static/tap-bpm.js`), reachable via a "Tap BPM" link added to `base.html` (top-left, every page) — the fastest manual way to get a usable BPM for a record with no data anywhere, while standing at the decks: tap or press space in time with the beat, rolling average of the last 8 taps, auto-resets after a 2s gap so an interruption doesn't corrupt the running average. Verified live with simulated precisely-timed taps (500ms apart → 119.6 BPM vs. an exact target of 120) and the gap-reset behavior (2.5s gap correctly discarded the prior tap instead of computing a bogus ~24 BPM). The page also has a "Currently playing" section stubbed "coming soon", reserved for a planned future mic-based live-analysis feature meant to sit above the tap counter on the same page. 7 net new/changed tests (163 total).
- *(2026-07-29)* **Phase T0 — the app became "DJ" with two front doors.** `/` is now a landing page (`web/templates/home.html`) with a card per domain; the vinyl library moved to `/vinyl`, its handler relocated from `api/main.py` to a new `api/routes/vinyl.py` (taking `_format_last_synced` with it) so both domains are symmetrical route modules; `/track-id` is a placeholder (`api/routes/track_id.py`). Navigation reworked: the single fixed "Analyse" link in `base.html` became a `.nav-links` flex cluster (Home / Vinyl / Analyse), with inline "← back to home" links on the vinyl and Track ID pages, and the two "← back to search" links repointed from `/` to `/vinyl`. Branding changed in 4 places ("Vinyl DJ Library" → "DJ"; the vinyl page's own `<h1>` is now "Vinyl Library"). Shell alias `vinyl-dj` → `dj`. **No vinyl logic touched, no DB or schema change** — the repo name, package name, port 8000, DB file and table names all stayed put per [ADR-007](DECISIONS.md#adr-007-evolve-vinyl-dj-into-a-two-domain-dj-app-vinyl--track-id). Verified live against the real collection: `/vinyl` renders all 42 releases with cover art and the true "Last synced: 2026-07-27 18:31 UTC", htmx search returns tracks with BPM + Camelot keys, no console or server errors, nav clears the Quit button at a 375px viewport. Tests: 9 `client.get("/")` calls repointed to `/vinyl`, `test_track_detail.py`'s exact-anchor-set assertion extended for the new nav links, new `tests/test_home.py` (8 cases). Also fixed a **pre-existing** failing test — `test_tap_bpm_with_track_id_shows_preset_save_button` asserted copy ("Or save to a different track:") that lost its "Or " back in commit `a851a07`; stale assertion, not a real bug. 216 total, all passing. Known pre-existing issue left alone: the vinyl page's `.filter-bar` overflows horizontally below ~500px.
- *(2026-08-19)* **Post-gig fixes from a real session at the decks, plus the Decks view.** Driven by using the app live while playing.
  - **Manual entry no longer demands both fields.** The edit form marked BPM and key `required` and the endpoint overwrote both on every save, so a record whose tempo you'd counted but whose key you hadn't worked out couldn't be saved at all. `PATCH /track/{id}/bpm-key` is now a partial update, and provenance split into `bpm_source`/`key_source` so the mixed case is representable ([ADR-009](DECISIONS.md#adr-009-bpm-and-key-carry-separate-provenance)). Verified live: saved 138 BPM with no key onto a real track, then added the key separately and confirmed the BPM and its provenance survived.
  - **Found a silent data bug while investigating the key field.** `to_camelot()` was an exact dict lookup, so anything not spelled precisely `"Bb minor"` stored `NULL` in `camelot_key`. Inspecting the live DB: **19 of the 44 manual entries** had a Camelot code (`4B`, `1A`, `12A`) typed into the `key` column with no `camelot_key`. They *looked* fine because the template falls back to `key`, so nothing surfaced it. `parse_key()` now accepts Camelot codes, spelled-out accidentals, shorthand and enharmonic spellings, normalising everything onto one canonical spelling plus its code; the migration re-parsed all 19 (e.g. `4B` → `Ab major` + `4B`). The form's free-text key input became a `<select>` of all 24 keys labelled with both notations (`3A - Bb minor`), which removes the ambiguity structurally rather than by documenting it.
  - **Needed the first real schema migration.** `create_all()` doesn't alter existing tables, so `db/session.py` gained an idempotent `_migrate()` ([ADR-010](DECISIONS.md#adr-010-schema-migrations-are-hand-written-and-idempotent-run-on-startup)). Dry-run against a copy first, then the real DB: 155 rows preserved, `source` split and dropped, all 19 keys repaired, and re-running it changes nothing.
  - **Filters survive navigation.** Filtering to one artist and opening a record discarded the filters, so going back and forth between records by the same artist meant re-picking them every time. `/vinyl` now takes the same query params as `/search`; `web/static/filters.js` keeps the URL in sync via `replaceState` and rewrites the "back to search"/"Vinyl" links from `sessionStorage`. Verified live: filtered to 140–147 BPM, opened a track, and both routes back carried `?bpm_min=140&bpm_max=147`.
  - **BPM range filtering**, reversing its 2026-06-22 deprioritisation at the user's request. Because BPM is per-track, any BPM bound switches the list from release rows to a flat track list ordered by BPM, showing side/position, length and key.
  - **New `/decks` view** — two stylised 1210s either side of a mixer strip, showing BPM, vinyl side, track number, length, key, cover art and release, with the pitch percentage each deck needs to match the other. State is server-side ([ADR-011](DECISIONS.md#adr-011-deck-state-lives-in-the-database-not-the-browser)) and the page polls, so it works as its own window — verified live across two windows: loading a track in the library window appeared on the deck without touching the decks window. Pitch maths checked against real data (120 vs 140 → +16.7% / −14.3%).
  - **New `/conflicts` queue.** ADR-003's "manual values never get clobbered" was only ever an accidental side effect of the pipeline skipping any track with an existing row — a guard that vanished the moment the pipeline started filling fields individually. It's now an explicit per-field check, with disagreements parked for review rather than applied or discarded ([ADR-012](DECISIONS.md#adr-012-manual-values-are-authoritative-disagreements-go-to-a-queue)).
  - **A live browser pass caught something the tests couldn't.** The edit form's static `hx-confirm` fired whenever the track held *any* manual value, so adding a key prompted "overwrite 138 BPM?" about a BPM field left deliberately blank — precisely the friction the partial-save work was meant to remove. Replaced with `web/static/bpm-key-form.js`, which hooks `htmx:confirm` and asks only about fields actually being changed. Confirmed both directions live: adding a key to a manual-BPM track prompts nothing; changing 138 → 150 prompts "Overwrite what you entered by hand (138 BPM)?" and declining leaves the stored value alone.
  - Also fixed several **stale test fixtures** passing `source="manual"` to `BpmKeyData(...)`. SQLModel table models don't validate unknown kwargs, so these were silently dropped and the tests were asserting against provenance they never actually set.
  - 134 net new tests (350 total, all passing).
- *(2026-08-20)* **Library sort.** Three orders on `/vinyl` — recently added (default), artist A-Z, release date — sharing one `_sort_order()` across both the release list and the track list.
  - **"Date added" needed a new column.** Nothing stored could stand in: `discogs_synced_at` is near-identical across the collection after a full sync, `Release.id` is a Discogs id unrelated to acquisition, and `year` is the pressing. The value exists only on the Discogs *collection listing*, which `sync/discogs_sync.py` was fetching and throwing away in favour of the ids alone. Added `Release.date_added` plus a migration ([ADR-013](DECISIONS.md#adr-013-date-added-is-stored-from-the-discogs-collection-listing-not-inferred)).
  - **Backfilled the real collection** with a listing-only pass — one API request populated all 46 releases, rather than the ~50 the full sync makes. `_apply_dates_added()` now runs that step during a normal sync too, committing before the slow detail loop, so the sort works seconds in and survives an interruption. Verified live: the default order puts the two records added 2026-08-22 at the top, matching the raw SQL.
  - **A test caught a real gap:** `sort` had been added to `/search` but not to `/vinyl`'s signature, so a sorted URL was silently ignored on a full page load — the exact path browser Back and the "back to search" link take.
  - **Behaviour change worth noting:** the sort now governs the BPM-range track list too, with BPM demoted to a tiebreak within a record, so a tempo dig no longer comes out in BPM order outright. `tests/test_bpm_filter.py` was updated to state the new intent rather than being deleted.
  - **Fixed in passing:** the `.filter-bar` horizontal overflow logged as a known issue back in Phase T0. The sort control tipped the row over on a tablet as well as at ~500px, so it now wraps (`flex-wrap: wrap`, `flex: 1 1 8rem`).
  - `web/static/filters.js` learned `data-default`: a control sitting at its default stays out of the URL, so the address bar shows `?sort=artist` but plain `/vinyl` when it's back to recently-added. Clear resets it to the default rather than blank. 21 new tests (371 total).
- *(2026-10-06)* **First `beatport`-sourced values in the DB — entered by hand-reviewed lookup, not by the adapter.** After a Discogs sync pulled in a new batch of records, 11 tracks (RCM028, KT025V, PHONICAM005) were matched on Beatport's public website by catalogue number + title, reviewed in conversation, then written with `bpm_source`/`key_source = "beatport"`, `confidence = 1.0`. `enrich/sources/beatport.py` is still a stub and the partner application is still unsubmitted (Phase 0) — so a `beatport` badge in the UI does not mean the adapter works. Mark Ambrose BYTIME003, Heartbreak Hombres HB01 and the Reflex Blue white label RBXWHT002 had no Beatport match and still need clip analysis or tap tempo.
- *(2026-12-24)* **Set up OpenSpec for planning individual changes.** Added `openspec/` (config plus empty `specs/` and `changes/`) and its Claude Code skills and commands under `.claude/`. No app code changed. The four planning docs remain the lasting record ([ADR-014](DECISIONS.md#adr-014-openspec-plans-individual-changes-the-four-planning-docs-stay-the-lasting-record)).
- *(2026-12-24)* **Three BPM/key bug fixes** (group 1 of the `crate-view` OpenSpec change).
  - **A key without a BPM is now shown.** `partials/results.html` only looked at the BPM, so such a track read "no BPM/key yet" in search. Each half is now marked missing on its own.
  - **A corrected key is now saved.** After a clip analysis, `clip-analysis.js` always sent the detected key and ignored the key field. It now sends the field as shown and leaves the notation to `parse_key()`, so its own copy of the Camelot table is gone. A key can also be saved there without a BPM, as the endpoint already allowed.
  - **Failed saves now say why**, on both the edit form and the Analyse page. Before, the form showed nothing and Analyse only said "Error".
  - 2 new tests (373 total). The script changes were checked in a real browser against a copy of the database, including saving with the server stopped.
- *(2026-12-24)* **Covers are saved locally** (group 2 of `crate-view`). Pages used to load every cover from Discogs, so none showed offline. A sync now saves them to `covers/`, and every page uses the saved copy when there is one ([ADR-015](DECISIONS.md#adr-015-covers-are-saved-as-files-named-by-release-id)). 14 new tests (387 total); an autouse fixture keeps the suite away from the real folder. Verified with a real sync: 53 releases in 87s, 53 covers saved (2.4 MB), BPM/key data unchanged, and covers showing with the internet blocked.
- *(2026-12-24)* **New look on every page** (group 3 of `crate-view`). The stylesheet was rewritten around a small set of variables: neutral dark surfaces, text at 4.5:1 or better, and one accent with a fixed meaning. Navigation marks the current page, occasional actions moved into a menu, source badges became plain text, and BPM/key fields stay hidden until you press Edit. `PATCH /track/{id}/bpm-key` now accepts `bpm_source` and `key_source` alongside `source`, so a key corrected by hand after a clip analysis is stored as `manual`; before, it was labelled as analysed, so it missed the protection manual values get. 10 new tests (397 total). Checked in a browser against a copy of the database: every page, the menu, editing, save errors, and each label combination from the Analyse page. The library is still a list; the crate is group 4.
- *(2026-12-24)* **The library became a crate** (group 4 of `crate-view`, [ADR-016](DECISIONS.md#adr-016-the-library-is-a-crate-sent-whole-and-flipped-in-the-browser)). One sleeve at the front, tracks grouped by side beside it, arrow keys to flip and select, `1` and `2` to load a deck, `/` to search. Genre, artist and year take several ticks and narrow each other. Going back from a release returns to the same record and filters. Sort order and conflicts link carried over. `test_crate.py` covers the query, counts and markup (436 tests in total). Keys, swiping, pick lists, editing, returning, reduced motion and a stopped server were checked in headless Chrome against a copy of the database; swiping used simulated events, not a real trackpad.
- *(2026-12-24)* **Decks strip and live deck** (group 5 of `crate-view`, [ADR-017](DECISIONS.md#adr-017-one-deck-is-live-and-pitch-is-shown-against-it)). Both decks sit along the bottom of the crate with one marked live, there and on the Decks page. Each track shows the pitch it needs to match the live deck, dimmed beyond 8%, and `D` switches decks. `deckslot` gained a `live` column by migration. 22 new tests (458 total). Checked in headless Chrome on a copy of the database: 131 against 137 shows +4.6%, 120 shows +14.2% and is dimmed, a deck changed elsewhere appears without moving the crate, and eight tracks fit above the strip at 1280x720.
- *(2026-12-24)* **Final checks on `crate-view`** (group 6). A second design review of the crate and Decks pages, by the same single reviewer who built them, led to: a list of the keys (`?`, or Keys in the navigation), the crate refreshing after a sync or enrich without losing your place, release and track pages listing A2 before A10, and a heading and page title on Analyse. 2 new tests (460 total). A pretend mix was done in headless Chrome using only real key presses, and every page checked at 1280x720 and 1024x700 for errors, contrast, unnamed controls and sideways scrolling. Known and left: loading onto the live deck replaces it without asking, and there is no undo.
- *(2026-12-25)* **`crate-view` archived.** Its requirements are now the five specs in `openspec/specs/`, and the plan is in `openspec/changes/archive/2026-12-25-crate-view/`. It has not yet been used for a real mix.
- *(2026-12-24)* **Saved crates** (`saved-crates` OpenSpec change, [ADR-018](DECISIONS.md#adr-018-saved-crates-keep-mixing-notes-against-pairs-of-tracks)). A Crates page keeps the tracks of a mix in playing order, with a note for the whole crate and notes between neighbouring tracks that show only while the pair is together. Crates open for reading; Edit shows the controls, and fields save as you leave them. Tracks are added from a search in the crate, or with the plus button on the library, record and track pages, which opens a chooser. The toast message moved from `crate.js` to `toast.js`, so every page can use it. Three new tables, no changes to existing ones. 41 new tests (477 in total). Checked in headless Chrome against a copy of the database: reordering by keyboard, notes hiding and returning, library shortcuts staying quiet behind the chooser, and a stopped server. Not yet used for a real mix.
- *(2026-12-25)* **Saved crates merged with the finished `crate-view`.** The plus button sits after the deck buttons on each library row, and toasts sit above the decks strip on the library and at the bottom elsewhere. 501 tests in total. Both sets of keys, the strip and the chooser were checked together in headless Chrome at 1280x720, and the layout at 1024x768.
- *(2026-12-25)* **Crate types and counts** (group 6 of `saved-crates`, [ADR-019](DECISIONS.md#adr-019-a-saved-crate-is-a-mix-or-a-set)), after entering the first real mix. A crate is a mix or a set; a set is listed by BPM with no numbers, arrows or notes between. `savedcrate` gained a `kind` column by migration (`_add_crate_kind`), and `POST /crates/{id}/kind` changes it. The library shows "in 2 crates" beside a record's place, updated as tracks are added. Notes between tracks are now blue panels. 8 new tests (509 total). Checked in headless Chrome on a copy of the real database, including changing the real mix to a set and back.
- *(2026-12-25)* **Crate sections** ([ADR-020](DECISIONS.md#adr-020-crate-sections-share-one-running-order)). A mix or set can be split into named sections, with a one-press start of Openers, Middle Bridge, Core, Drivers and Closers. Tracks are filed with a picker on each row, or carried across a boundary by the arrows, and the search in a crate can add straight to a section. New `savedcratesection` table, and a `section_id` column on `savedcratetrack` by migration (`_add_crate_track_section`). The routes are under `/crates/{id}/sections`. 15 new tests (524 total). Checked in headless Chrome by splitting a copy of the real mix into five sections, with its order and notes unchanged.
- *(2026-12-27)* **`saved-crates` archived.** Its requirements are now in `openspec/specs/saved-crates/`, and the plan is in `openspec/changes/archive/2026-12-27-saved-crates/`. The first real mix is entered and split into sections.
