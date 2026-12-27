# Target Architecture

What this system should look like once the roadmap is complete. See [DECISIONS.md](DECISIONS.md) for the reasoning behind these choices, and [ARCHITECTURE_CURRENT.md](ARCHITECTURE_CURRENT.md) for what actually exists today.

> **Scope note (2026-07-28):** everything below describes the **vinyl library** domain ([ROADMAP.md](ROADMAP.md) Part 1). A second domain — **Track ID**, identifying tracks from saved Instagram videos — has been planned but not built ([ROADMAP.md](ROADMAP.md) Part 2, [ADR-007](DECISIONS.md#adr-007-evolve-vinyl-dj-into-a-two-domain-dj-app-vinyl--track-id), [ADR-008](DECISIONS.md#adr-008-instagram-ingestion-is-manual-only--no-scheduling-no-daemon-no-app-triggered-runs)). This doc gets its data flow, components, and folder structure extended to cover both domains when Phase T0/T1 starts — deliberately not before, so it doesn't describe a shape nobody has committed to yet.

## Goal

Type or scan a record you own → instantly see every track's BPM and key, sourced from your real Discogs collection, while standing at the decks with no internet dependency at lookup time.

## High-level data flow

```
 ┌─────────────┐      sync (manual,         ┌────────────────┐
 │  Discogs API │ ───  occasional)  ───────▶ │   SQLite DB     │
 └─────────────┘                             │ (source of      │
                                              │  truth, local)  │
 ┌─────────────┐                             │                 │
 │ Beatport API │ ─┐                         │  releases       │
 └─────────────┘  │   enrichment pipeline    │  tracks         │
 ┌─────────────┐  ├─ (per unenriched track, ▶│  bpm_key_data   │
 │GetSongBPM API│ ─┤   tries sources in       │  (provenance    │
 └─────────────┘  │   priority order)         │   per value)    │
 ┌─────────────┐  │                          └────────┬────────┘
 │Local audio   │ ─┘                                   │
 │analysis      │                                      │ read-only,
 └─────────────┘                                       │ instant
                                                         ▼
                                              ┌────────────────┐
                                              │ FastAPI backend │
                                              │  /search        │
                                              │  /release/{id}  │
                                              │  /sync          │
                                              │  /enrich        │
                                              └────────┬────────┘
                                                        │
                                                        ▼
                                              ┌────────────────┐
                                              │  Browser UI     │
                                              │  (search-first, │
                                              │  big BPM/key    │
                                              │  display)       │
                                              └────────────────┘
```

Two distinct workflows, deliberately decoupled:
- **Sync/enrich** — slow, network-dependent, run occasionally (when records are bought). Writes to SQLite.
- **Search** — instant, fully local, read-only against SQLite. This is the only thing that happens live while DJing.

## Components

### 1. Discogs sync module (`sync/discogs_sync.py`)
- Authenticates with a Discogs personal access token (simplest option for accessing only your own collection — no need for full OAuth flow).
- Pulls the user's collection folder(s) via `GET /users/{username}/collection/folders/{folder_id}/releases`.
- For each release, fetches full release detail (tracklist, artists, label, catalog number, year, genre/style, cover art URL).
- Upserts into the `releases` and `tracks` tables, keyed by Discogs release ID.
- Saves each new or changed cover to `covers/` (`sync/covers.py`), so pages show it offline. A failed cover never fails the sync, and is retried on the next one ([ADR-015](DECISIONS.md#adr-015-covers-are-saved-as-files-named-by-release-id)).
- Respects Discogs rate limit (60 req/min authenticated) with simple throttling/backoff.
- Idempotent — safe to re-run; only changed records are touched.

### 2. Enrichment pipeline (`enrich/pipeline.py`)
- Runs over tracks that have no BPM/key yet, or whose data is stale.
- For each track, tries sources in priority order per [ADR-003](DECISIONS.md#adr-003-tiered-bpmkey-data-strategy--beatport-primary-getsongbpm-fallback-local-audio-analysis-last-resort-manual-override-always-available):
  1. Beatport API match by artist + title (+ catalog number/label if it helps disambiguate).
  2. GetSongBPM API match by artist + title.
  3. (Optional, user-triggered) local audio analysis from a recorded needle-drop sample.
- Stores match confidence and `source` provenance alongside the BPM/key value.
- Never overwrites a `manual` source value on re-run.
- Caches negative results (no match found) with a timestamp so the pipeline doesn't re-hit the same dead end on every run — but allows manual re-trigger per track.

### 3. Local audio analysis module (`enrich/audio_analysis.py`)
- For tracks with no database match (common for white labels, promos, dubplates, bootlegs).
- User records a short sample (mic or phono/line-in capture) through the UI or a simple CLI helper.
- Uses `librosa` (tempo estimation) and a key-detection approach (e.g. chroma-based Krumhansl-Schmuckler, or `essentia`'s key extractor) to estimate BPM/key directly from audio.
- Lower confidence than database matches by nature — flagged distinctly in the UI so the user knows it's an estimate, not a verified label/database value.

### 4. Data model (SQLite)

```
releases
  id (Discogs release id, PK)
  title, artists, label, catalog_number, year, format, genres, styles
  cover_image_url
  date_added       -- when the record entered the Discogs collection
  discogs_synced_at -- when this row was last pulled

tracks
  id (PK)
  release_id (FK -> releases.id)
  position        -- e.g. "A1", "B2"
  title
  artists          -- may differ from release artist (remixes, comps)
  duration

bpm_key_data
  track_id (FK -> tracks.id)
  bpm
  key              -- standard notation, e.g. "A minor", always canonical
  camelot_key      -- derived, e.g. "8A" — for harmonic mixing at a glance
  bpm_source       -- 'beatport' | 'getsongbpm' | 'local_analysis' | 'manual'
  key_source       -- same values, tracked separately from bpm_source
  confidence       -- nullable, source-dependent
  matched_at

bpm_key_conflict
  id (PK)
  track_id (FK -> tracks.id)
  field            -- 'bpm' | 'key'
  existing_value, existing_source
  proposed_value, proposed_source
  detected_at
  status           -- 'open' | 'accepted' | 'rejected'

deck_slot
  deck (PK)        -- 1 or 2
  track_id (FK -> tracks.id, nullable)
  loaded_at
  live             -- set on the deck being matched to; neither set means deck 1

saved_crate
  id (PK)
  name, note, created_at
  kind             -- 'mix' (in order, with notes) or 'set' (any order, by BPM)

saved_crate_track
  crate_id, track_id (PK together)
  position         -- from 1, no gaps, running on through the sections
  section_id       -- null is no section; those tracks come last

saved_crate_section
  id (PK)
  crate_id, name, position

saved_crate_note
  crate_id, from_track_id, to_track_id (PK together)
  note             -- shown only while the pair is together, in that order
```

`camelot_key` is derived/stored alongside standard key notation since Camelot wheel notation is what DJs actually use for harmonic mixing — computing it at write time avoids a lookup-table join on every search. Both key columns are written through `parse_key()`, so whatever notation was typed, one canonical spelling is stored.

BPM and key carry **separate provenance** ([ADR-009](DECISIONS.md#adr-009-bpm-and-key-carry-separate-provenance)). They don't reliably arrive together: databases often know a tempo but not a key, and at the decks you count the BPM by ear with no idea of the key. One `source` column made the two inseparable, which forced manual entry to supply both at once.

`bpm_key_conflict` holds proposals an automated source made that disagree with a value entered by hand. Nothing is applied from it automatically ([ADR-012](DECISIONS.md#adr-012-manual-values-are-authoritative-disagreements-go-to-a-queue)). `deck_slot` is the two slots of the decks view; it lives in the database rather than the browser so the view can be its own window ([ADR-011](DECISIONS.md#adr-011-deck-state-lives-in-the-database-not-the-browser)). One of them is always live ([ADR-017](DECISIONS.md#adr-017-one-deck-is-live-and-pitch-is-shown-against-it)).

Schema changes to a live database go through the hand-written, idempotent migrations in `db/session.py` ([ADR-010](DECISIONS.md#adr-010-schema-migrations-are-hand-written-and-idempotent-run-on-startup)) — `SQLModel.metadata.create_all()` only creates missing tables and will silently ignore an altered column.

### 5. FastAPI backend (`api/main.py`)
- `GET /crate` — every record that fits the filters, with its tracks and what each pick list can offer. Rendered by the library page too.
- `GET /search?q=...` — search across artist/title/label/catalog number, returning track rows for the Decks page. Local SQLite query only.
- `GET /release/{id}` — full release detail with all tracks and their BPM/key.
- `POST /sync` — triggers a Discogs collection sync.
- `POST /enrich` — triggers the enrichment pipeline over unenriched tracks.
- `PATCH /track/{id}/bpm-key` — manual override entry point. Partial: supply a BPM, a key, or both; a blank field keeps its stored value, and only the fields written have their source stamped. `bpm_source` and `key_source` can differ, for a clip analysis corrected by hand.
- `GET /library-status` — last synced and tracks needing BPM/key, for the menu.
- `GET /conflicts`, `POST /conflicts/{id}/accept|reject` — review queue for values an automated source disputes.
- `GET /decks`, `GET /decks/panel`, `GET /decks/strip`, `POST /decks/{1|2}/load|clear|live`, `POST /decks/swap` — the decks view and its state. The panel endpoint exists to be polled, so the view can sit in a separate window.
- `GET /crates`, `GET /crates/{id}` — saved crates, and one crate for reading or editing, with `POST` routes to create, save, delete, and add, move or remove tracks. `/add-to-crate/{track_id}` adds from any other page.
- `POST /shutdown` — stops the local server (self-`SIGTERM`), for convenience exiting from the UI instead of the terminal.
- No auth — bound to localhost by default; LAN access is the user's own network, not exposed publicly.

### 6. Browser UI (`web/`)
- Server-rendered (Jinja2) with light htmx/JS for instant search-as-you-type, no SPA build step (per [ADR-002](DECISIONS.md#adr-002-python--fastapi--sqlite-as-the-core-stack)).
- **Crate**: the library shows one sleeve at the front with its tracks, BPMs and keys beside it, and the edges of the next records behind ([ADR-016](DECISIONS.md#adr-016-the-library-is-a-crate-sent-whole-and-flipped-in-the-browser)). Worked by keyboard: arrows flip and select, `1` and `2` load a deck, `/` searches.
- Release detail view: full tracklist with per-track BPM/key and where each came from, with inline edit fields that stay hidden until asked for.
- One navigation bar on every page with the current page marked. Sync, enrich, quit and the library status sit in its menu; open conflicts are linked from the library.
- Dark booth look: neutral surfaces, text at 4.5:1 or better, and one yellow accent that only ever means the live deck, the selection or the current page. Notes between tracks in a saved mix are the one use of blue.
- Filters: search text, BPM range, and pick lists for genre, artist and year that take several ticks and narrow each other. They survive going to a record and back, along with the record at the front.
- Sort by recently added (the default), artist, or release date. Recently added leads because "what have I bought lately" is the question asked standing at the shelf; it needs `date_added`, which only the Discogs collection listing carries.
- **Decks strip**: both decks along the bottom of the crate, one marked live, with the pitch the other needs to match it. Every track shows its own figure, dimmed beyond 8% ([ADR-017](DECISIONS.md#adr-017-one-deck-is-live-and-pitch-is-shown-against-it)).
- **Decks view**: two decks side by side with the BPM difference and the pitch percentage each needs to match the other. Styled as stylised 1210s either side of a mixer strip — recognisable at a glance, but not skeuomorphic: no spinning platter, no drawn tonearm, because what matters in a dark room is big flat numbers. Each deck links through to its track page so the edit form stays one click away.
- **Saved crates**: the tracks of a mix in playing order, to read before practising or look back on, with notes between neighbouring tracks ([ADR-018](DECISIONS.md#adr-018-saved-crates-keep-mixing-notes-against-pairs-of-tracks)). Plain to read; controls appear only on Edit. A crate can instead be a set, listed by BPM with no order or notes between ([ADR-019](DECISIONS.md#adr-019-a-saved-crate-is-a-mix-or-a-set)). Either can be split into named sections ([ADR-020](DECISIONS.md#adr-020-crate-sections-share-one-running-order)). The library shows how many crates each record is in.
- Designed to be legible at a glance on a tablet propped up near turntables — large type for BPM/key, minimal clicking.

## Tech stack

| Layer | Choice |
|---|---|
| Language | Python 3.12+ |
| Web framework | FastAPI + Uvicorn |
| Database | SQLite (single file, `vinyl_library.db`) |
| DB access | SQLModel or plain `sqlite3` — TBD at implementation time |
| Frontend | Jinja2 templates + htmx, no JS build step |
| Discogs client | `python3-discogs-client` or direct `httpx` calls against Discogs REST API |
| BPM/key APIs | Beatport API (partner-gated, pending access), GetSongBPM REST API |
| Audio analysis (optional) | `librosa`, possibly `essentia` |
| Packaging | `uv` or `pip` + `requirements.txt`/`pyproject.toml`; run via `uvicorn` locally |

## Proposed folder structure

```
vinyl-dj-library/
  CLAUDE.md
  docs/
    ROADMAP.md
    ARCHITECTURE_CURRENT.md
    ARCHITECTURE_TARGET.md
    DECISIONS.md
  api/
    main.py
    routes/
  sync/
    discogs_sync.py
    covers.py
  enrich/
    pipeline.py
    sources/
      beatport.py
      getsongbpm.py
    audio_analysis.py
  db/
    models.py
    session.py          -- engine, init_db(), and the migration steps themselves;
                           no migrations/ directory, per ADR-010
  web/
    templates/
    static/
  vinyl_library.db      -- gitignored, local data
  covers/               -- gitignored, saved cover images
  .env                  -- gitignored, API keys/tokens
  pyproject.toml
```

## Out of scope (for now)

- Multi-user support, cloud sync, mobile app.
- Automatic record recognition (e.g. camera/barcode scanning a sleeve) — manual search is the v1 interaction model.
- Streaming-service track matching (Spotify audio-features is largely unavailable to new API apps as of late 2024, and isn't needed for a vinyl-only collection anyway).
