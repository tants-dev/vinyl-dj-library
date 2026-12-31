# Roadmap

Phased build plan. Phases are ordered by dependency, not by date — no fixed deadlines, work through them in order. Check off items as they land and update [ARCHITECTURE_CURRENT.md](ARCHITECTURE_CURRENT.md) accordingly (see [CLAUDE.md](../CLAUDE.md)).

The roadmap is in two parts:

- **Part 1 — Vinyl library** (Phases 0–8 below). The original tool. Mostly built.
- **Part 2 — Track ID** (Phases T0–T7). Evolving the app from `vinyl-dj` into a broader `dj` app with a second domain: identifying tracks from saved Instagram videos. Not started — planned 2026-07-28, see [ADR-007](DECISIONS.md#adr-007-evolve-vinyl-dj-into-a-two-domain-dj-app-vinyl--track-id). Phase numbers are independent of Part 1; they're prefixed `T` to keep them distinct.

---

# Part 1 — Vinyl library

## Phase 0 — Foundations & API access

Goal: have everything needed to start pulling real data.

- [ ] Discogs personal access token obtained, collection folder ID identified.
- [x] GetSongBPM API key obtained and confirmed working live against the real API.
- [ ] Beatport API partner application submitted ([open risk, ADR-003](DECISIONS.md#adr-003-tiered-bpmkey-data-strategy--beatport-primary-getsongbpm-fallback-local-audio-analysis-last-resort-manual-override-always-available)) — track approval/denial here.
- [x] Python project scaffolded (`pyproject.toml`, dependencies, `.env` for secrets, gitignore for `vinyl_library.db` and `.env`).
- [x] SQLite schema created per [ARCHITECTURE_TARGET.md](ARCHITECTURE_TARGET.md#4-data-model-sqlite) (`db/models.py`, created automatically on app startup).

## Phase 1 — Discogs collection sync

Goal: your real vinyl collection lives in the local database.

- [x] `sync/discogs_sync.py` pulls collection releases + full tracklists into SQLite.
- [x] Sync is idempotent and re-runnable (upsert, not duplicate) — Release matched by Discogs id, Track matched by (release_id, position) specifically so a re-sync never orphans a previously-enriched track's `BpmKeyData` by issuing it a new row id. Verified with a regression test.
- [x] Rate-limit handling for Discogs' 60 req/min cap — fixed 1.1s delay between requests (simpler and robust enough at this scale vs. parsing the `X-Discogs-Ratelimit-*` headers).
- [x] Manual trigger — the existing "Sync Discogs" button in the UI (`POST /sync`) now does the real thing instead of a stub.
- [x] Spot-check: synced the real collection — 42 releases, 348 tracks, all fields (artist credits incl. multi-artist joins, label, catalog #, year, format, cover art) verified correct against live API responses.

## Phase 2 — BPM/key enrichment pipeline

Goal: tracks get BPM/key automatically, with provenance tracked.

- [ ] Beatport source adapter (if/once partner access is approved).
- [x] GetSongBPM source adapter (`enrich/sources/getsongbpm.py`) — implemented and verified live against the real API with a real key (deadmau5 - Strobe, Daft Punk - One More Time, both matched correctly). Searches by title only and matches artist client-side (exact, normalized) — the API doesn't support server-side artist filtering despite what the docs imply.
- [x] Pipeline tries sources in priority order, stores `source` + `confidence` per [ADR-003](DECISIONS.md#adr-003-tiered-bpmkey-data-strategy--beatport-primary-getsongbpm-fallback-local-audio-analysis-last-resort-manual-override-always-available). Also now resilient to a single source erroring mid-batch (logs and moves on instead of aborting the rest of the tracks).
- [ ] Negative-result caching so dead-end lookups aren't repeated every run. **Explicitly deferred (2026-06-22)** — user wants to think about adding another data source for the 237 still-unresolved tracks before investing in caching the current source's misses.
- [x] Run against the real synced collection, eyeball match-rate and accuracy across the whole library. **111/348 tracks (~32%) matched** against the real 42-release collection. Spot-checked outliers (e.g. a 200 BPM result) against the raw API directly to rule out a matching bug — confirmed it's genuinely what GetSongBPM has on file (likely their own half/double-time tempo-detection ambiguity, a known characteristic of crowd-sourced BPM data), not a false match. See [ARCHITECTURE_CURRENT.md](ARCHITECTURE_CURRENT.md) for the real bug this run uncovered and fixed (artist fallback).

## Phase 3 — Local search & web UI

Goal: this is the thing you actually use while DJing.

- [x] FastAPI backend: `/search`, `/release/{id}` endpoints against local SQLite (instant, no network calls at search time).
- [x] Browser UI: search-as-you-type (htmx, vendored locally — no CDN dependency), results show cover art + BPM + key (Camelot and standard). Currently empty pending real data from Phase 1.
- [x] Release detail view with full tracklist.
- [ ] Confirm it's usable from a tablet/phone on the home network, not just the machine running the server.

## Phase 4 — Manual correction & local audio analysis fallback

Goal: cover the records that no database has — white labels, promos, dubplates, bootlegs.

- [x] `PATCH /track/{id}/bpm-key` manual override endpoint, plus an inline edit form on the release detail page (htmx, JSON-encoded submit, swaps in the updated BPM/key on save). Endpoint accepts an optional `source` field (defaults `"manual"`) so clip analysis and tap results can be saved with the correct provenance. **Saves are partial as of 2026-08-19**: supply a BPM, a key, or both, and whichever you leave blank is kept as it was — requiring both at once was real friction mid-set. Provenance is per field ([ADR-009](DECISIONS.md#adr-009-bpm-and-key-carry-separate-provenance)), so a hand-counted BPM can sit alongside a synced key. Unparseable keys are rejected rather than stored raw.
- [x] Manual values never get clobbered by re-running enrichment — now an explicit guard rather than a side effect (2026-08-19). The pipeline fills fields individually, so the old "skip any track with a row" protection no longer applied; `enrich/pipeline.py` checks `bpm_source`/`key_source == "manual"` per field before writing. A source that disagrees materially (BPM by >0.5, or a different Camelot code) has its proposal written to `bpmkeyconflict` and reviewed on `/conflicts` instead of being applied or discarded — see [ADR-012](DECISIONS.md#adr-012-manual-values-are-authoritative-disagreements-go-to-a-queue).
- [x] Local audio analysis module (`librosa`) for needle-drop sample → BPM/key estimate (`enrich/audio_analysis.py`). BPM via `librosa.beat.beat_track(start_bpm=120)` (biased toward DJ tempos to reduce half/double-time ambiguity). Key via Krumhansl-Schmuckler chroma correlation over 24 pitch classes.
- [x] UI flow for recording/uploading a short sample for a specific track — full clip-analysis page built into `/analyze` (the renamed tap-BPM page), recording 20–30s of audio via Web Audio API `ScriptProcessorNode` → raw PCM → in-browser WAV encoder → `POST /analyze-clip`. Editable BPM result with ÷2/×2 buttons to correct half/double-time errors. Also available standalone (no track pre-selected) and from the release page via "Analyze this track" link.
- [x] Source/confidence clearly distinguishes manual and analyzed values from database matches in the UI — colour-coded source badges on every BPM/key cell (`getsongbpm` blue, `local_analysis` purple, `manual` amber, `beatport` orange). Overwrite confirmation when saving over existing data — `window.confirm()` in clip-analysis JS, and `web/static/bpm-key-form.js` on the edit form. The form's static `hx-confirm` was replaced (2026-08-19) because partial saves made it wrong: it fired whenever the track held *any* manual value, so adding a key prompted "overwrite 138 BPM?" for a BPM field left deliberately blank. It now asks only about fields actually being changed, and only about values entered by hand.
- [ ] Finer-grained source provenance on the Live BPM page: manual typing → `"manual"`, tap tempo → `"tapped"` (new source value), clip recording → `"local_analysis"` (already correct). Implementation: set `save-source` to `"tapped"` in `tap-bpm.js` when "Use this BPM →" is clicked (currently writes `"manual"`); listen for `input` on the shared BPM field to reset source back to `"manual"` when the user overrides a value by hand; add a `"tapped"` entry to `SOURCE_LABELS` in `bpm_key_cell.html` and extend the badge CSS.

## Phase 5 — Polish & DJ-specific workflow features

Goal: make it genuinely nice to use at the decks, not just functional.

> **Doc drift, noted 2026-08-19:** the items below call the tap-tempo/clip-analysis page `/analyze`. The live route is still `GET /tap-bpm` (`api/routes/tap_bpm.py`) — it was never renamed. Left as-is rather than renamed in passing; if it gets renamed, keep a redirect, since `/tap-bpm?track_id=` links are generated from the release page and the decks view.

- [x] Browsable list of all releases shown by default (before any search), filterable by year/genre/artist via dropdowns populated from the actual collection. Clicking a release opens the full release page; clicking a track from search results opens that track featured at the top (with its own manual-entry form immediately visible, no scrolling) with the full release underneath. None of the Discogs metadata shown (label, year, format, genres, styles) is clickable — confirmed live, the only link on the page is "back to search".
- [x] Filter by BPM range — built 2026-08-19, **reversing the "explicitly deprioritized (2026-06-22)" note** that stood here, at the user's request after a session at the decks. `bpm_min`/`bpm_max` inputs sit alongside the year/genre/artist dropdowns. Because BPM lives on the track and not the release, any BPM bound switches the list from release rows to a flat track list ordered by BPM, showing side/track position, length and key.
- [ ] Filter/sort by Camelot-compatible keys (harmonic mixing helper) — still not built. Deliberately left out of the decks view too: the Camelot code is displayed on each deck but not interpreted.
- [x] Sort the library by recently added (default), artist A-Z, or release date — 2026-08-20. "Date added" meant adding `Release.date_added`: it comes from the Discogs *collection listing* (the per-release detail endpoint doesn't know when **you** got the record) and was previously discarded by `sync/discogs_sync.py`, which kept only the ids. The sort governs the track list as well as the release list, with BPM demoted to a tiebreak within a record — so a BPM-range dig no longer orders by tempo outright. Adding "BPM" as a fourth option is the obvious fix if that turns out to matter.
- [x] Filters survive navigation — 2026-08-19. Filtering to one artist and opening a record used to discard the filters, so going back and forth between records by the same artist meant re-picking them every time. `/vinyl` now takes the same query parameters as `/search` and renders a filtered URL already filtered with its controls set to match; `web/static/filters.js` keeps the address bar in sync via `history.replaceState` (so browser Back works) and carries the query string onto the "back to search" and "Vinyl" nav links via `sessionStorage` (so link clicks work too). A "Clear" button resets everything.
- [x] "Last synced" status visible in UI — was hardcoded to `None` (always showed "Not synced yet" even after a real sync); now reads `max(Release.discogs_synced_at)` across the collection. Confirmed live against the real synced collection.
- [x] Sync/enrich triggerable from the UI — the "Sync Discogs" / "Enrich BPM/key" buttons have worked since the skeleton; both are now fully functional against real data.
- [ ] Large-type, glanceable layout tuned for tablet-at-the-decks use — works fine on a 768px tablet viewport today; not yet deliberately tuned for legibility-at-a-glance. The `.filter-bar` horizontal overflow noted below ~500px was fixed in passing on 2026-08-20 (`flex-wrap: wrap`) when the sort control tipped the row over on a tablet too.
- [x] Live tap-tempo BPM counter (`GET /analyze`) — for records with no data at all, tap or press space in time with the beat, rolling average of last 8 taps, auto-resets after 2s gap. Now unified with clip analysis on the same page (see below). When arriving via `?track_id=X`, page shows track title + artist as "Now analyzing" header and both tools can save directly to that track.
- [x] Clip analysis and tap tempo unified on one page (`/analyze`, formerly `/tap-bpm`) with a shared track context: "Now analyzing: [Track] — [Artist]" header when a track is pre-selected; Record Clip and Tap Tempo panels side by side; shared "Save to track" section at the bottom with BPM + Key fields (auto-populated by whichever tool runs), a direct save button for the preset track, and a search field for any other track. "Use this BPM →" button on the tap panel feeds its result into the shared save section. Source set to `local_analysis` for clip results, `manual` for tap/typed values.

## Phase 6 — Decks view

Goal: pair two records against each other while playing, without doing arithmetic in your head mid-mix.

- [x] `GET /decks` — two decks side by side with a mixer strip between them, styled as stylised 1210s either side of a Xone:92 (silver-on-black, circular platter BPM readout). Deliberately not skeuomorphic: no spinning platter, no drawn tonearm — the numbers stay big and flat because this gets read sideways in a dark room.
- [x] Each deck shows BPM, vinyl side and track number (parsed from the Discogs position, so `B2` reads as side B / track 2), track length, title/artist, Camelot key, and cover art + release title. Everything links through to `/track/{id}`, so the release page and its edit form stay one click away.
- [x] Centre strip shows the BPM difference and **the pitch percentage each deck needs to match the other** — the number a 1210's fader is calibrated in, so it's directly actionable. Plus swap and per-deck clear.
- [x] Deck state is server-side ([ADR-011](DECISIONS.md#adr-011-deck-state-lives-in-the-database-not-the-browser)), so the decks page works as its own window while tracks are loaded into it from the library window; the page polls `/decks/panel` every 2s to pick changes up. Verified live across two windows.
- [x] `▶1` / `▶2` buttons on every track row in search results and on the release page, plus a search box on the decks page itself so it stands alone when it's the only window open.
- [ ] Harmonic compatibility highlighting between the two decks — not built, deliberately (see Phase 5). The key is shown, not interpreted.
- [ ] Session history — what was played, in order. Not built. Saved crates (Phase 9) keep the plan for a mix, not a log of what was played.

## Phase 7 — Conflict review

Goal: never silently lose a value counted by ear, and never silently ignore a database that disagrees with it.

- [x] `bpmkeyconflict` table plus `GET /conflicts` review page — "yours vs theirs" per disputed field, with **Keep mine** / **Take theirs**. Open count links from the library status bar.
- [x] Conflicts deduplicate on the proposed value regardless of status, so a rejected proposal doesn't reappear on every subsequent sync. Resolved rows are kept, not deleted — that history is what makes the deduplication work.

## Phase 8 — Crate view

Goal: the library feels like flipping through a crate, on a laptop beside the decks in a dim room. Planned in detail in `openspec/changes/archive/2026-12-25-crate-view/`; the lasting requirements are in `openspec/specs/`. This is the summary.

- [x] BPM/key bug fixes: keys shown without a BPM, corrected keys saved, failed saves explained (2026-12-24).
- [x] Covers saved locally during sync and used on every page, so they work offline ([ADR-015](DECISIONS.md#adr-015-covers-are-saved-as-files-named-by-release-id)) (2026-12-24).
- [x] New dark look on every page, simpler navigation, and edit fields hidden until needed (2026-12-24).
- [x] The crate itself: one sleeve at the front with its tracks beside it, keyboard flipping, and linked pick-list filters ([ADR-016](DECISIONS.md#adr-016-the-library-is-a-crate-sent-whole-and-flipped-in-the-browser)) (2026-12-24).
- [x] Decks strip on the crate page, with a live deck and the pitch needed to match it ([ADR-017](DECISIONS.md#adr-017-one-deck-is-live-and-pitch-is-shown-against-it)) (2026-12-24).
- [x] Final checks: every page, a pretend mix by keyboard alone, and a fresh design review (2026-12-24).
- [x] Archive the `crate-view` change (2026-12-25).
- [ ] A real session at the decks, checking trackpad swipe, reading distance and wrong-deck loads.

## Phase 9 — Saved crates

Goal: keep each mix as a crate, track by track, to check before practising and to look back on. Built 2026-12-24 to 2026-12-25 from the plan in `openspec/changes/archive/2026-12-27-saved-crates/`; the requirements are in `openspec/specs/saved-crates/`. Replaces the setlist idea that was on the stretch list; a mix is in playing order, and a set is listed by BPM.

- [x] Crates page, and a crate that opens for reading: tracks in order, with notes between them ([ADR-018](DECISIONS.md#adr-018-saved-crates-keep-mixing-notes-against-pairs-of-tracks)) (2026-12-24).
- [x] Editing: name, crate note, notes between tracks, reordering, removing, and a search to add tracks (2026-12-24).
- [x] Adding a track to a crate from the library, record and track pages (2026-12-24).
- [x] The first real mix entered (2026-12-25).
- [x] Named sections in either type, such as openers and closers ([ADR-020](DECISIONS.md#adr-020-crate-sections-share-one-running-order)) (2026-12-25).
- [x] Mix and set types, a crate count on each record in the library, and clearer notes between tracks ([ADR-019](DECISIONS.md#adr-019-a-saved-crate-is-a-mix-or-a-set)) (2026-12-25).

## Part 1 stretch / future ideas (not committed)

- **Energy and feel for saved crates, in FNCTN's language** (raised 2026-12-31). Give tracks the stars (energy 1–5) and Feel tags already defined in the FNCTN system (`~/src/digital-dj-library`: `docs/fnctn/ratings.md` and `data/vocabulary.yaml`), and draw a mix as an energy line in its crate.
  - **Why:** the first mix was planned by ear, as a journey: deeper house, minimal, driving tech house, a garage curveball, driving again, then a feel-good closer. The app only knows BPM and key.
  - **Limits:** only for tracks in a saved crate, so it never means tagging the whole collection. Use FNCTN's words, don't invent any. "Closer" and "curveball" describe a place in a mix, not a track, so they stay in the crate's sections and order.
  - **Try first, on paper:** rate the 12 tracks of the first mix. Build it only if the stars trace that journey and rating them doesn't feel like a chore.
  - **To settle before building:** how to use FNCTN's list without copying it. The digital app's ADR-014 says the two share no code, schema or database, so this needs a decision in both projects.
  - **Not planned:** matching vinyl to Rekordbox tracks. On 2026-12-31 only about 54 of 416 vinyl tracks were also there, 9 of them with stars, and 1 of the 12 in the mix. *Possible later step:* crates that hold digital tracks too, once there's a mix that needs both.
- **Printed labels for records, with a readiness check** (raised 2026-12-31). Choose a record's tracks, see what's missing, then print a label with each one's position, title, BPM and key, from a record, a saved crate or recent additions.
  - **Why:** in a planned mix at home the app is hardly looked at, so the useful details are better on the record itself. It also works away from the laptop, and for anyone else going through the crate.
  - **Readiness:** the user sets what a label needs, BPM and key to start with. Each record shows what's missing ("2 keys to go"), not a percentage, then *Ready*, *Printed*, or *Reprint* once a printed detail has changed.
  - **Limits:** only the chosen tracks count, as some records have over 30. A label can always be printed with gaps to fill in by hand. On 2026-12-31, 11 of 57 records had a BPM and key for every track, and 28 had no track with both.
  - **Try first, by hand:** write labels for three or four records from a mix and use them for a session, to learn what gets looked at and what size reads in a dim room. Stick them on a plastic outer sleeve, not the cover.
  - **To settle before building:** what it prints on, sheets of sticky labels or a small label printer, as that sets the size. Stars could go on too if the energy idea above is built.
- System-tray launcher or PWA manifest so it feels more like an installed app.
- Barcode/cover-image based record recognition instead of typed search.
- Mic-based live BPM analysis of whatever's currently playing, on the `/tap-bpm` page above the tap counter (placeholder section already there) — analyze audio captured via the browser mic instead of manual tapping.

---

# Part 2 — Track ID (`vinyl-dj` → `dj`)

Planned 2026-07-28. **Nothing here is built.** Goal: identify tracks from videos saved on Instagram — the caption, the comments, the native audio attribution, or failing all that, the audio itself — and cross-reference the results against the vinyl collection so it's obvious whether a track is already owned or is something to go buy.

## Ground rules for every Part 2 phase

These apply to all of T0–T7 and override convenience:

- **One phase per session/commit.** Finish a phase, summarise what changed, state what to verify, then stop. Don't chain phases together unprompted.
- **Part 1 keeps working after every phase.** Don't touch vinyl logic unless the phase explicitly says to. `pytest` (16 test files) must stay green.
- **No scheduled or background automation for anything touching Instagram.** No cron, no `launchd`, no daemon, no triggering from the FastAPI app. Ingestion and recheck are manual commands the user runs deliberately (see [ADR-008](DECISIONS.md#adr-008-instagram-ingestion-is-manual-only--no-scheduling-no-daemon-no-app-triggered-runs)).
- **Domains stay separated.** Vinyl is curated and trusted; Track ID is unverified and noisy. They meet in exactly one place — the `dj__track_status` crossover mart.
- **macOS setup gets called out explicitly.** Homebrew installs, paths, permissions, terminal quirks — spell them out rather than assuming prior knowledge. The user is new to macOS development.
- **Ask, don't guess.** Anything architecturally ambiguous (LLM provider, UI conventions, naming) gets a question, not a guess. Default to what's already established in the codebase.

## Naming & separation conventions (decided, no dbt)

There is no dbt in this project and none is being added ([ADR-007](DECISIONS.md#adr-007-evolve-vinyl-dj-into-a-two-domain-dj-app-vinyl--track-id)). The staging/marts separation from the original brief is mirrored in Python packages and table-name prefixes instead:

| Brief's dbt concept | What it is here |
|---|---|
| `vinyl__staging` / `vinyl__marts` | `db/vinyl/` model module; existing tables |
| `trackid__staging` | `db/trackid/` model module; `trackid__identification_queue` |
| `trackid__marts` | `db/trackid/`; `trackid__track_candidates` |
| crossover mart | `db/crossover/`; `dj__track_status` |

## Target data model (build in T2, not before)

- `vinyl_holdings` (mart) — artist, title, format, label, condition, crate location, acquired date.
- `identification_queue` (staging) — one row per saved video: caption text, comment candidates, native IG audio attribution (if present), fingerprint result, source, confidence, status (`unresolved` / `resolved` / `pending_release`).
- `track_candidates` (mart) — confirmed artist + title, confidence, resolved_at, resolution source.
- `dj_track_status` (crossover mart) — one row per identified track: `in_vinyl` (bool + pressing ref), `in_digital_files` (bool + path), status (`owned` / `wanted` / `pending_release`).

**Open question for T1/T2:** `vinyl_holdings` is not just a rename of the existing `release`/`track` tables. Condition, crate location, and acquired date don't exist in the DB today and aren't pulled by `sync/discogs_sync.py`. Decide when we get there whether `vinyl_holdings` is a view over existing tables, or a real mart with new user-entered fields.

## Phase T0 — Landing page & navigation

Goal: two front doors, vinyl untouched behind one of them. **Done 2026-07-29.**

- [x] Landing page at `/` routing to "Vinyl Library" (existing) and "Track ID" (new, placeholder for now) — `web/templates/home.html`, handler in `api/main.py`.
- [x] Existing vinyl index (search + browse, previously rendered at `/`) moved to `/vinyl`. The handler moved out of `api/main.py` into a new `api/routes/vinyl.py` (taking `_format_last_synced` with it) so the two domains are symmetrical route modules; `main.py` now owns only app setup + the landing page.
- [x] Track ID placeholder at `/track-id` — `api/routes/track_id.py` + `web/templates/track_id.html`.
- [x] Cross-navigation in `base.html`: a `.nav-links` flex cluster (Home / Vinyl / Analyse) replacing the single fixed-position "Analyse" link, plus a "← back to home" link on the vinyl and Track ID pages. The two "← back to search" links (`release.html`, `tap_bpm.html`) now point at `/vinyl` rather than `/`.
- [x] Shell alias renamed `vinyl-dj` → `dj` in `~/.zshrc`. Note this breaks the "alias named after the project directory" convention in the global `~/.claude/CLAUDE.md` — intentional, don't let a future session "fix" it back.
- [x] Branding strings "Vinyl DJ Library" → "DJ" — 4 sites: `base.html` `<title>` + Quit-confirm text, `index.html` `<h1>` (now "Vinyl Library"), `FastAPI(title=...)`. The `Vinyl` matches in `tests/` were left alone — those are Discogs `format="Vinyl"` data values, not branding.
- [x] Everything else stayed put: repo name, directory, GitHub remote, `pyproject.toml` project name, `start.sh`, port 8000, DB filename, table names, class names ([ADR-007](DECISIONS.md#adr-007-evolve-vinyl-dj-into-a-two-domain-dj-app-vinyl--track-id) has the full inventory).
- [x] Verified: **216 tests pass**; `/vinyl` serves the real collection (42 releases, "Last synced: 2026-07-27 18:31 UTC", htmx search returns tracks with BPM + Camelot keys); `/` and `/track-id` render; no console or server errors; nav doesn't collide with the Quit button at a 375px viewport.
- [x] Tests: 9 `client.get("/")` calls in `test_index.py` / `test_browse.py` repointed to `/vinyl`; `test_track_detail.py`'s exact-anchor-set assertion extended for the new nav links; new `tests/test_home.py` (8 tests) covering the landing page, both routes, back-links and the vinyl/landing split.

**Two pre-existing issues found while doing this** (neither caused by T0):

- `tests/test_tap_bpm.py::test_tap_bpm_with_track_id_shows_preset_save_button` was already failing at baseline — a stale assertion (`"Or save to a different track:"`) against copy that lost its "Or " in commit `a851a07`. Fixed the assertion; the feature itself was fine.
- The vinyl page's `.filter-bar` (3 selects) overflows horizontally below ~500px. Pre-existing, untouched, and relevant to the unchecked "large-type, glanceable tablet layout" item in Part 1 Phase 5.

## Phase T1 — Data layer separation scaffolding

Goal: pure restructuring, zero behaviour change.

- [ ] Copy `vinyl_library.db` somewhere safe first — `*.db` is gitignored, so it's the only copy of the enrichment and manual-correction data.
- [ ] Move `db/models.py` → `db/vinyl/models.py` (Release, Track, BpmKeyData), create empty `db/trackid/` + `db/crossover/` scaffolding.
- [ ] Update all import sites — **30 `from db.` imports across 22 files** (`api/main.py`, 7 route modules, `enrich/pipeline.py`, `sync/discogs_sync.py`, 12 test files, `probe_deezer.py`). Mechanical; `pytest` is the gate.
- [ ] **No re-export shim.** Leaving `db/models.py` re-exporting from `db/vinyl/` would make this phase a zero-diff no-op elsewhere, but both import paths would then stay valid forever and the separation would be decorative. The boundary is the entire point of the phase.
- [ ] **Physical table names unchanged** (`release`, `track`, `bpmkeydata`), and the DB filename stays `vinyl_library.db` — reasoning in [ADR-007](DECISIONS.md#adr-007-evolve-vinyl-dj-into-a-two-domain-dj-app-vinyl--track-id). New Track ID tables get `trackid__` / `dj__` prefixes from birth; unprefixed means the original vinyl domain.
- [ ] Verify: `pytest` green, app runs, collection and enrichment data all still present (42 releases / 348 tracks / 111 enriched).

## Phase T2 — Track ID schema

Goal: schema only. No ingestion, no UI.

- [ ] `identification_queue`, `track_candidates`, `dj_track_status` as SQLModel tables per the model above.
- [ ] A couple of seeded fake rows to sanity-check the shape.
- [ ] Resolve the `vinyl_holdings` open question above (view vs. real mart with new fields).
- [ ] Verify: tables created on startup, seeded rows queryable, vinyl untouched.

## Phase T3 — Manual ingestion script

Goal: saved Instagram posts land in `identification_queue` as unresolved rows, on demand only.

- [ ] Standalone Python script, **not wired into the app's run loop** — `instaloader` with a cached session, pulls new saved posts since the last run, writes video reference, caption, comments, and native audio attribution (if present) into `identification_queue` as `unresolved`.
- [ ] Delay / rate-limiting between requests.
- [ ] Exact macOS terminal command documented (venv activation included — the app's `.venv` is activated by `start.sh`, which this script doesn't go through).
- [ ] macOS setup notes: `instaloader` install, where the cached session file lives, and how the one-time login works.
- [ ] README note on account-risk tradeoffs — unofficial API, moderate and infrequent manual use only, no automation ([ADR-008](DECISIONS.md#adr-008-instagram-ingestion-is-manual-only--no-scheduling-no-daemon-no-app-triggered-runs)).
- [ ] Verify: run once against the real saved folder, inspect the rows that land.

## Phase T4 — Resolution pipeline

Goal: turn unresolved rows into candidates, in priority order.

- [ ] 1. Native IG audio attribution, if present.
- [ ] 2. LLM classifier pass over caption + comments to surface real track mentions vs. jokes/spam. **Not a hardcoded blocklist.**
- [ ] 3. Audio fingerprinting (AudD) as fallback.
- [ ] Resolved rows promoted to `track_candidates` with confidence + resolution source tagged, mirroring the `source`/`confidence` provenance pattern already used by `BpmKeyData` ([ADR-003](DECISIONS.md)).
- [ ] Rows failing all three stay `unresolved`; the user manually tags genuinely promising ones as `pending_release` during T5 review.
- [ ] **Decision deferred to this phase:** which LLM provider (Claude API vs. local Ollama vs. other). Ask before building. Note a hosted LLM is the first thing in this app to send data off-machine — worth an ADR against [ADR-001](DECISIONS.md#adr-001-local-first-single-user-no-cloud-hosting) when decided.
- [ ] **Open:** AudD needs an API key and likely `ffmpeg` (Homebrew) for audio extraction — call out the macOS install when we get here.

## Phase T5 — Track ID review UI

Goal: the screen the user actually works from.

- [ ] "Track ID" section with three views: unresolved queue, confirmed list, pending-release list.
- [ ] Each unresolved/pending row shows whatever fragments exist (partial caption, comment snippet).
- [ ] Auto-generated manual-dig links per row — Spotify search, YouTube search, Google — for digging by hand when the pipeline comes up empty.
- [ ] One-click confirm/correct on candidates.
- [ ] Follows existing UI conventions: Jinja2 templates extending `base.html`, htmx partials in `web/templates/partials/`, vendored htmx (no CDN), styling in `web/static/style.css`.

## Phase T6 — Crossover matching

Goal: "do I already own this?"

- [ ] Fuzzy artist+title matching between `track_candidates` and `vinyl_holdings`, reusing the matching approach from the T4 classifier where possible (and mindful of the artist-normalisation logic already in `enrich/sources/getsongbpm.py`).
- [ ] Populate `dj_track_status`; surface "already in your vinyl library" vs. "wanted" in the UI.
- [ ] This is the **only** intentional meeting point of the two domains.

## Phase T7 — Recheck job

Goal: catch tracks that only get an official release later.

- [ ] Manual "recheck unresolved/pending" trigger that re-runs fingerprinting on anything still unresolved or `pending_release`.
- [ ] Manual trigger only, same as T3 ingestion — no scheduling, no daemon.
