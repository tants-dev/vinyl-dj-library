# Architecture Decisions

ADR-style log of choices made for the vinyl DJ library tool, and why. Newest at the bottom. Don't rewrite history here — if a decision is reversed, add a new entry that supersedes it and mark the old one superseded.

---

## ADR-001: Local-first, single-user, no cloud hosting

**Status:** Accepted

**Decision:** The app runs entirely on the user's own machine (or home network). No cloud deployment, no multi-tenant auth, no hosted database.

**Why:** This is a personal vinyl collection lookup tool used while DJing at home. There's exactly one user. Cloud hosting would add deployment, auth, and ops complexity with zero benefit — it would also mean collection data and API keys live somewhere outside the user's control for no reason.

**Implications:** No need for user accounts, sessions, or a production deployment story. Local web server bound to localhost/LAN is sufficient. Backups are the user's own responsibility (e.g. commit the SQLite file, or periodic copy).

---

## ADR-002: Python + FastAPI + SQLite as the core stack

**Status:** Accepted

**Decision:** Backend and sync/enrichment scripts are Python. Web API is FastAPI. Local storage is a single SQLite file.

**Why:** User has no strong stack preference but picked Python. Python has mature clients for Discogs, easy HTTP for the BPM APIs, and (if local audio analysis is ever added, see ADR-003) the best ecosystem for that (`librosa`, `essentia`, `aubio`). FastAPI is lightweight, has good async support for calling external APIs without blocking, and needs no separate build toolchain. SQLite needs zero setup/ops for a single-user local app and is trivially backed up as one file.

**Implications:** No Node/JS build step required. Frontend will be server-rendered (Jinja2) plus light JS/htmx rather than a full SPA framework, to keep the whole stack in one language and avoid a frontend build pipeline.

---

## ADR-003: Tiered BPM/key data strategy — Beatport primary, GetSongBPM fallback, local audio analysis last resort, manual override always available

**Status:** Accepted (with a known open risk — see below)

**Decision:** When enriching a track with BPM/key, try sources in this order and stop at the first hit:
1. **Beatport API** — best coverage and accuracy for electronic music specifically, which is most of what this tool is for.
2. **GetSongBPM.com API** — open, self-serve API key, decent general coverage, used when Beatport has no match or isn't accessible.
3. **Local audio analysis** — if the user records a short needle-drop sample (mic/line-in capture), run it through `librosa`/`essentia` to estimate BPM and key directly from audio.
4. **Manual entry** — the user can always type in or correct BPM/key by hand; this is stored as a distinct "manual" source and is never overwritten by automated re-enrichment.

Every stored BPM/key value keeps a `source` field (`beatport` / `getsongbpm` / `local_analysis` / `manual`) so the UI can show provenance and so re-running enrichment doesn't clobber manual corrections.

**Why:** Beatport is the gold standard for electronic music BPM/key data, which matters because most of what gets bought on vinyl by electronic DJs is exactly the kind of release Beatport catalogs well. But **Beatport's API is partner-gated, not open self-serve** — there's no guarantee of approval, and even if approved there may be usage restrictions. GetSongBPM is a safe, genuinely open fallback with no approval gate, though its coverage skews more mainstream/pop and will miss a lot of niche electronic vinyl. Crucially, vinyl-only DJ collections routinely include **white labels, promos, dubplates, and bootlegs that exist in no metadata database at all** — for those, the only option is analyzing the actual audio, which means a local-analysis path is a real feature need here, not a nice-to-have.

**Open risk:** Beatport API partner access is not guaranteed. Until/unless that access is obtained, GetSongBPM becomes the de facto primary source and coverage expectations should be set accordingly. Revisit this ADR once Beatport access is confirmed approved or denied.

---

## ADR-004: Local web app (FastAPI + browser UI) over CLI or Electron

**Status:** Accepted

**Decision:** The DJing-time interface is a local web app — FastAPI backend serving a simple search page — rather than a terminal tool or a packaged Electron/Tauri desktop app.

**Why:** A web UI on localhost works from any device on the home network (laptop, tablet propped up near the decks, phone) without needing a native app build per platform. It's visually friendlier for fast record lookups (cover art, sortable BPM/key columns) than a CLI, and far less build/packaging complexity than Electron. Since this is local-first (ADR-001) there's no real downside to "it's a web page" — there's no actual network exposure concern beyond the home LAN.

**Implications:** Needs a `uvicorn` (or similar) process running locally before use. A future stretch goal could add a system-tray launcher or a basic PWA manifest for an app-like feel on a tablet, but that's not in scope for the initial build.

---

## ADR-005: Discogs collection sync is pull/cache, not live-per-search

**Status:** Accepted

**Decision:** The user's Discogs collection is synced into the local SQLite DB periodically (manually triggered, e.g. `sync` command/button), not queried live from Discogs on every search.

**Why:** Discogs enforces API rate limits (60 req/min authenticated) and the collection doesn't change every time the user wants to look up a record while DJing. Searching must be instant and work offline; hitting Discogs live per search would be slow, rate-limit-prone, and pointless since collection data changes rarely (only when buying/selling records).

**Implications:** Need a "last synced" indicator and a manual re-sync action. Enrichment (BPM/key lookups) runs against newly-synced/unenriched tracks, not on every search either.

---

## ADR-006: Project targets Python 3.9+, not 3.12+, until the dev machine has a newer interpreter

**Status:** Accepted (temporary — revisit when a newer Python is available)

**Decision:** `pyproject.toml` declares `requires-python = ">=3.9"`. Code avoids 3.10+-only syntax (e.g. `X | None` union types use `typing.Optional` instead).

**Why:** [ARCHITECTURE_TARGET.md](ARCHITECTURE_TARGET.md) originally specified Python 3.12+, but the only interpreter available on this machine when the skeleton was built was system Python 3.9.6 — no `pyenv`, `uv`, or Homebrew were installed to get a newer one without a larger detour. 3.9 is sufficient for everything in the current skeleton (FastAPI, SQLModel, httpx, Jinja2 all support it fine), so there was no reason to block scaffolding on installing new tooling.

**Implications:** If/when a newer Python is installed (e.g. via Homebrew or `uv`), bump `requires-python` back up and this ADR can be marked superseded. Until then, don't introduce 3.10+ syntax (structural pattern matching, `X | Y` unions, etc.) without checking it actually runs locally first.

---

## ADR-007: Evolve `vinyl-dj` into a two-domain `dj` app (vinyl + Track ID)

**Status:** Accepted (2026-07-28) — planned only, nothing built yet. See [ROADMAP.md](ROADMAP.md) Part 2.

**Decision:** The app grows a second domain — **Track ID**, identifying tracks from videos saved on Instagram — alongside the existing vinyl library. Three sub-decisions were settled up front:

1. **No dbt.** The original brief for this work described dbt models and `vinyl__staging` / `trackid__marts` schemas. dbt is not being introduced. The separation is mirrored in Python packages (`db/vinyl/`, `db/trackid/`, `db/crossover/`) and table-name prefixes (`trackid__identification_queue`, `dj__track_status`) against the same single SQLite file.
2. **The rename is branding + the shell alias + internal module paths — nothing else.** Explicitly, what gets renamed and what doesn't:

   | Renamed | Not renamed |
   |---|---|
   | `~/.zshrc` alias `vinyl-dj` → `dj` (T0) | DB tables `release` / `track` / `bpmkeydata` |
   | User-visible "Vinyl DJ Library" → "DJ" — 4 sites: `base.html` title + Quit-confirm text, `index.html` `<h1>`, `FastAPI(title=...)` (T0) | DB filename `vinyl_library.db` |
   | Vinyl index URL `/` → `/vinyl` (T0) | Repo name, directory, GitHub remote, `pyproject.toml` project name |
   | `db/models.py` → `db/vinyl/models.py` — 30 import sites across 22 files (T1) | `start.sh`, port 8000 |
   | | Class names `Release` / `Track` / `BpmKeyData` |
3. **Domains stay separated by trust level.** Vinyl data is curated and trusted; Track ID data is unverified and noisy. They meet in exactly one place — the `dj__track_status` crossover mart.

**Why:** dbt would mean a second data stack (adapter, transformation run step, lineage tooling) bolted onto a single-user local app whose entire storage layer is one SQLite file — real setup cost, and SQLite has no schema namespaces to hold the `vinyl__` / `trackid__` split anyway. Package + prefix separation gives the same conceptual boundary for free and keeps [ADR-002](#adr-002-python--fastapi--sqlite-as-the-core-stack)'s "no extra tooling" posture intact. On the rename: the repo is public and its URL is load-bearing (the GetSongBPM key requires the backlink, see README Credits), and the vinyl library is working software — churning the repo, remote, and package paths before a single Track ID feature exists is risk with no payoff. The alias is the one part the user actually types daily, so that changes now. On separation: mixing an unverified Instagram-comment guess into the same tables as a Discogs-verified pressing would quietly destroy the vinyl data's trustworthiness.

**Why the DB itself isn't renamed:** the physical tables (`release`, `track`, `bpmkeydata`) hold real data — 42 releases, 348 tracks, 111 enriched, plus any manual overrides. Renaming them isn't technically hard (SQLite has `ALTER TABLE ... RENAME TO`, and the file is 45 KB), but it buys nothing: table names are invisible to the user, the domain boundary is enforced by the Python package layout instead, and there is **no migration tool** in the project (`db/session.py` only calls `SQLModel.metadata.create_all()`) — so any model left pointing at an old name would silently recreate an empty `release` table that looks exactly like data loss. New Track ID tables therefore get `trackid__` / `dj__` prefixes from birth while the vinyl tables stay unprefixed. The asymmetry is intentional and self-documenting: unprefixed means the original domain. The DB filename stays `vinyl_library.db` for the same reason — `*.db` is gitignored, so it is the **only** copy of the enrichment and manual-correction data, and a missed reference after a rename means the app quietly starts from an empty file.

**Implications:** Take a copy of `vinyl_library.db` before any phase that touches schema (T1, T2) — it's not in version control. `vinyl_holdings` as described in the target model is also not a rename of existing tables — condition, crate location, and acquired date aren't stored today and aren't pulled by `sync/discogs_sync.py`; whether it becomes a view or a real mart with new user-entered fields is deferred to Phase T1/T2. The LLM provider for the Phase T4 classifier is deliberately undecided; a hosted one would be the first thing in this app to send data off-machine and needs its own ADR against [ADR-001](#adr-001-local-first-single-user-no-cloud-hosting).

---

## ADR-008: Instagram ingestion is manual-only — no scheduling, no daemon, no app-triggered runs

**Status:** Accepted (2026-07-28) — planned only, nothing built yet.

**Decision:** Every operation that talks to Instagram (Phase T3 ingestion, Phase T7 recheck) runs **only** as a standalone command the user types deliberately. No `cron`, no `launchd` agent, no background daemon, no triggering from the FastAPI app's request handlers or lifespan. Requests are rate-limited with delays between them, and the README carries an explicit account-risk note.

**Why:** `instaloader` uses Instagram's unofficial API. Automated, regular, unattended access is exactly the traffic pattern that gets accounts flagged or banned — and the account at risk is the user's own personal one. Moderate, infrequent, human-initiated use is a materially different risk profile from a scheduled job hammering the endpoint on a timer whether or not anyone is watching. Keeping it out of the app's run loop also means a hung or throttled Instagram session can never take down the vinyl library, which is the part used live while DJing.

**Implications:** No `launchd` plist, no scheduler dependency, and no "sync on startup" convenience. The user must remember to run ingestion; the Track ID UI (Phase T5) should therefore show when ingestion last ran, the same way the vinyl side shows "last synced" ([ADR-005](#adr-005-discogs-collection-sync-is-pullcache-not-live-per-search)). This constraint is not a default to be optimised away later — if it ever changes, supersede this ADR explicitly rather than quietly adding a timer.

---

## ADR-009: BPM and key carry separate provenance

**Status:** Accepted (2026-08-19)

**Decision:** `BpmKeyData.source` is replaced by `bpm_source` and `key_source`. Each field records where its own value came from, and the UI badges them independently. Manual entry writes only the fields actually supplied, so a track can legitimately hold a hand-counted BPM alongside a synced key.

**Why:** The single `source` column assumed both values always arrived together from the same place. In practice they don't. The enrichment pipeline already produced rows with a BPM and no key (12 of them in the live collection — GetSongBPM knows the tempo but not the key for plenty of records), and at the decks the common case is the reverse: you count the BPM by ear and have no idea of the key. With one column there was nowhere to say "this half is mine, this half came from a database", so the edit form demanded both fields at once and overwrote both on every save. That's what made manual entry laborious enough to complain about.

**Implications:** A schema migration was needed (see [ADR-010](#adr-010-schema-migrations-are-hand-written-and-idempotent-run-on-startup)); the old `source` value was copied onto whichever fields were populated. Anything reading provenance reads two fields now. Enrichment fills gaps per field rather than skipping any track that has a row at all, which is what makes the mixed case reachable by sync as well as by hand. The `source` field on `Match` (the adapter return type) is unchanged — a single lookup still has one origin; the split is about what's *stored*.

**Related repair:** the same change fixed a silent data bug. `to_camelot()` was an exact dictionary lookup, so any key not spelled precisely `"Bb minor"` stored `NULL` in `camelot_key`. 19 of the first 44 manual entries had a Camelot code (`4B`, `1A`) typed into the `key` column and no `camelot_key` at all. They displayed correctly — the template falls back to `key` — so nothing looked wrong. `parse_key()` now accepts Camelot codes, spelled-out accidentals ("B flat minor"), shorthand ("Bbm", "A#m"), and enharmonic spellings, and normalises everything onto one canonical spelling plus its code. The migration re-parses every stored key, and the edit form is a select of all 24 keys labelled with both notations, so the ambiguity can't recur through the UI.

---

## ADR-010: Schema migrations are hand-written and idempotent, run on startup

**Status:** Accepted (2026-08-19)

**Decision:** `db/session.py` gains a `_migrate()` step that `init_db()` calls after `create_all()`. Each migration inspects the live schema (`PRAGMA table_info`) and applies its change only if needed. No migration framework is added.

**Why:** [ADR-007](#adr-007-evolve-vinyl-dj-into-a-two-domain-dj-app-vinyl--track-id) already noted the problem: `SQLModel.metadata.create_all()` only creates missing *tables*, so a model change to an existing table silently does nothing and the app runs against a stale schema. ADR-009 was the first change that actually needed a column altered rather than added, which forced the question. Alembic is the standard answer, but it brings a migrations directory, a versioning table, and a CLI step before every run — real ceremony for a single-file database on one machine with one user. Reading the schema and applying the change if it's absent is a dozen lines, needs no new dependency, and has no ordering state to get out of sync.

**Implications:** Migrations must be written to be safe to run repeatedly and safe to run against a database created fresh from the current models — the test suite builds in-memory databases via `create_all` and never exercises the upgrade path, so `tests/test_migration.py` constructs the old schema explicitly to cover it. This scales to occasional column changes, not to a busy schema; if migrations start arriving regularly or need ordering between them, supersede this rather than growing a bespoke framework. Take a copy of `vinyl_library.db` before running a new migration for the first time — it's gitignored and is the only copy.

---

## ADR-011: Deck state lives in the database, not the browser

**Status:** Accepted (2026-08-19)

**Decision:** The `/decks` view's two slots are rows in a `deckslot` table. Loading a track is a POST; the decks page polls `/decks/panel` every two seconds to pick up changes.

**Why:** The point of the view is to have it open *while* browsing the library — ideally in its own window on a second screen, since that's how it gets used at the decks. Browser-local state (sessionStorage) can't do that: a decks window and a library window are separate documents, so a track loaded in one would be invisible to the other, and the decks page would have to become a self-contained search UI to be usable at all. Server state makes the windows share one source of truth, and survives a reload mid-set. The cost is a poll, which on localhost against two rows is nothing.

**Implications:** Deck contents persist across restarts — a deliberate choice, since what you had cued is still what's on the platter when you come back. Nothing is seeded: a missing row means an empty deck, so tests and fresh databases need no fixture. If a third surface ever wants live updates, the poll is the thing to replace (SSE), not the storage decision. Deck buttons appear on every track row in the app, so loading works from wherever you happen to be browsing.

---

## ADR-012: Manual values are authoritative; disagreements go to a queue

**Status:** Accepted (2026-08-19) — makes explicit what [ADR-003](#adr-003-tiered-bpmkey-data-strategy--beatport-primary-getsongbpm-fallback-local-audio-analysis-last-resort-manual-override-always-available) always intended.

**Decision:** Enrichment never overwrites a value whose source is `manual`. When a source proposes something materially different (BPM by more than 0.5, or a different Camelot code), the proposal is written to a `bpmkeyconflict` row and surfaced on `/conflicts`, where it's accepted or rejected by hand. Non-manual values are left alone silently.

**Why:** ADR-003 promised manual values would never be clobbered, but the protection was accidental — the pipeline skipped any track that already had a `BpmKeyData` row, regardless of source. That guard disappeared the moment the pipeline started filling fields individually (ADR-009), so it had to become a real check. The queue exists because the two obvious alternatives are both wrong: applying the proposal throws away work done by ear at the decks, and discarding it silently means never finding out that a database reads your 128 as 64 — which is usually a half/double-time detection artefact, but is occasionally a genuine miscount worth knowing about.

**Implications:** Conflicts are matched on the proposed value regardless of status, so a rejected proposal doesn't reappear on every subsequent sync. Resolved rows are kept rather than deleted, since that history is what makes the deduplication work. A tolerance is needed for BPM because sources report whole numbers; keys are compared as Camelot codes so enharmonic spellings ("Eb minor" vs "D# minor") don't register as disagreements.

---

## ADR-013: "Date added" is stored from the Discogs collection listing, not inferred

**Status:** Accepted (2026-08-20)

**Decision:** `Release.date_added` is a real column, populated from the `date_added` field on the Discogs *collection listing*. Sorting the library defaults to it, newest first.

**Why:** Nothing already stored could stand in. `discogs_synced_at` is when the row was last pulled — after a full sync every release carries near-identical values, so ordering by it is arbitrary. `Release.id` is a Discogs release id, unrelated to when the record was acquired. `year` is the pressing year, not the purchase. And the value can't be derived later: the per-release detail endpoint has no notion of when *you* got a record, only the collection listing does — which `sync/discogs_sync.py` was fetching and discarding, keeping just the ids.

**Implications:** Rows synced before this existed are NULL until a re-sync; SQLite sorts NULL lowest, so newest-first sinks them rather than floating them, and no `NULLS LAST` clause is needed. The listing pass now commits dates to existing rows before the slow per-release detail loop, so the sort works seconds after a sync starts instead of a minute later, and survives an interrupted run. Sorting by "release date" deliberately uses the existing `year` rather than adding Discogs' full `released` string: `year` is what the UI already displays, and a sort that disagrees with the visible value would be worse than a coarse one.

**Knock-on:** the sort governs the track list as well as the release list, which demotes BPM to a tiebreak — so a BPM-range dig no longer comes out in tempo order the way it did when that view was built. Adding "BPM" as a fourth sort option is the fix if that proves annoying in use; it was left out because only three options were asked for.

---

## ADR-014: OpenSpec plans individual changes; the four planning docs stay the lasting record

**Status:** Accepted (2026-12-24)

**Decision:** OpenSpec is set up in this repo for Claude Code (`openspec/`, plus its skills and commands in `.claude/`). It is used only to plan individual changes: proposal, design and task list. `ROADMAP.md`, `ARCHITECTURE_CURRENT.md`, `ARCHITECTURE_TARGET.md` and this file remain the lasting record, and win if the two disagree.

**Why:** Larger changes, starting with the planned UI redesign, benefit from a written proposal and task list before code is touched. But OpenSpec also keeps its own specs, which overlap with the existing docs. Without a stated split there would be two sets of plans to keep in sync, and stale docs are already the failure `CLAUDE.md` guards against.

**Implications:** Finishing an OpenSpec change still means updating the four docs in the same turn, before the change is archived. Small fixes skip OpenSpec. The `openspec` CLI is a globally installed Node tool used only for development: the app gains no runtime dependency, and ADR-002's "no Node build step" still holds.

---

## ADR-015: Covers are saved as files named by release id

**Status:** Accepted (2026-12-24)

**Decision:** A Discogs sync saves each record's cover to `covers/<release id>.jpg`, a gitignored folder served by the app. The file's presence is the only record that it was saved; there is no database column. Pages use the local file when there is one, and the Discogs URL otherwise.

**Why:** Search already works offline, but every cover was loaded from Discogs, so a sleeve-led library would be a row of blanks without a connection. Storing images in SQLite was the alternative, and would bloat the one file that gets copied by hand for backups. A "saved" column could fall out of step with the folder, and would need a migration to say what the folder already says.

**Implications:** A cover is downloaded when its file is missing or its URL has changed since the last sync. The outdated file is deleted before the download, because the new URL is stored whether or not the download works, and a leftover file would never be retried. A failed cover never fails the sync. The first sync after this change takes a little longer, as it fetches every cover. Deleting `covers/` is safe: the next sync refills it.

---

## ADR-016: The library is a crate, sent whole and flipped in the browser

**Status:** Accepted (2026-12-24)

**Decision:** The library page shows one record at a time, with its tracks beside the sleeve, instead of a list of rows. `GET /crate` returns every record that fits the filters, tracks included, and `web/static/crate.js` flips through them without asking the server for anything. Genre, artist and year are pick lists that take several ticks, and each offers only what the other filters leave possible. Those options and their counts are worked out on the server and sent with the records. `/search` keeps returning track rows, now only for the Decks page.

**Why:** The page is used standing at the decks, choosing the next record, and a list of thumbnails didn't feel like that. Flipping has to feel physical, which a request per record can't. Sending everything is affordable because the collection is small. The options are computed in Python because the filter rules already live there; a second copy in JavaScript could disagree with the crate, and couldn't be covered by pytest.

**Implications:** The cursor starts in the crate, not in search, because `1` and `2` load decks and are also typed in searches. `/` moves to search. Genre now matches whole names, so "House" no longer includes "Deep House". The page is about 1.4 MB unfiltered at 53 records and 399 tracks, fine from localhost; most of that is each track's edit form. A collection several times the size would need the forms fetched on demand first. The pick lists and shortcuts need JavaScript, and are checked in a browser, not by the test suite.

---

## ADR-017: One deck is live, and pitch is shown against it

**Status:** Accepted (2026-12-24)

**Decision:** Exactly one deck is marked live: the one being matched to. It's a `live` column on `deckslot`, deck 1 until changed, and swapping the decks moves it with the record. The crate shows both decks along the bottom, and every track shows the pitch change it needs to match the live deck. Anything beyond 8% either way is dimmed.

**Why:** Choosing the next record means comparing it with the one that's playing, and until now the app couldn't tell which that was. It's in the database for the reason in ADR-011: the library and Decks page can be open in separate windows and must agree. The limit is a fixed 8% because that's the range of a 1210's fader.

**Implications:** Live is what the user says it is; the app can't hear which deck is playing. `live_deck()` reads only deck 2's flag, so there is always exactly one answer, even with no rows. The pitch sum exists twice, in `pitch_percent()` and in `web/static/crate.js`, because rendering each track's figure on the server would mean replacing the crate, and losing your place, on every deck change. Each points to the other. Half-time and double-time matches aren't recognised, so a 70 BPM track is dimmed against 140.

---

## ADR-018: Saved crates keep mixing notes against pairs of tracks

**Status:** Accepted (2026-12-24)

**Decision:** A crate saved for a mix is a named, ordered list of library tracks, in three new tables: `savedcrate`, `savedcratetrack` and `savedcratenote`. A note on how two tracks mix is stored against the crate and the pair, in order. It shows only while the second track comes straight after the first. A crate holds each track at most once. There is no log of practice runs and no older versions: changing a crate changes it.

**Why:** The crate is something to read before practising and to look back on, so it stays a plain list. A note such as "hard swap in the breakdowns" describes two tracks together, and means nothing next to either one alone. Keeping it on a place in the list, or on the first track, would attach it to the wrong mix as soon as the order changed. Allowing a track twice would make "the note from A into B" ambiguous, for something rare in a vinyl mix.

**Implications:** Notes for separated pairs stay in the database unseen, and return if the pair does. They go when the crate is deleted. Crates show current library details, not copies, so a corrected BPM appears in old crates too. This relies on the Discogs sync never deleting tracks: if that changes, records sold since would vanish from old crates, so whoever changes it must handle that first. In code these are "saved crates", because `crate` already means the library view (ADR-016); on screen they are just Crates.

---

## ADR-019: A saved crate is a mix or a set

**Status:** Accepted (2026-12-25). Extends ADR-018.

**Decision:** Each saved crate has a type, in a `kind` column on `savedcrate`. A mix is played in order, with numbers, ordering controls and notes between tracks. A set is played in any order: it is listed by BPM, unknown ones last, with none of those. Both are stored the same way, so changing type and back keeps the order and notes. Crates made before this are mixes.

**Why:** Not every crate is a planned recording. Some are a selection to take out and choose from on the night, where a fixed order and gaps for mixing notes are clutter. BPM order is what helps find the next record.

**Implications:** A set's stored order is still the order tracks were added, though it is never shown. Notes between tracks also gained their own colour, blue, because in use they blended in with the track names. It means only that, as yellow means only live, selected or current page.

---

## ADR-020: Crate sections share one running order

**Status:** Accepted (2026-12-25). Extends ADR-018 and ADR-019.

**Decision:** A saved crate, of either type, can be split into named sections. Sections are rows in `savedcratesection`, and each track points to one or to none. Track positions still run in one unbroken sequence through the whole crate. Names are free text for each crate, with Openers, Middle Bridge, Core, Drivers and Closers offered as a one-press start.

**Why:** A mix is planned in parts, but played as one. Keeping a single order means numbering, neighbours and the notes between them carry on across a boundary without special handling. The names describe one way of building a mix, so they're a suggestion, not a fixed list.

**Implications:** Any change to tracks or sections must go through `_store()` in `api/routes/saved_crates.py`, which keeps positions in section order. Tracks in no section always come last. Removing a section moves its tracks there and never takes them out of the crate.
