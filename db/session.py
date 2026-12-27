from pathlib import Path

from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine

DB_PATH = Path(__file__).resolve().parent.parent / "vinyl_library.db"
engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)


def _table_columns(conn, table: str) -> set:
    """Column names of `table`, or an empty set if it doesn't exist yet."""
    rows = conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
    return {row[1] for row in rows}


def _migrate_bpm_key_sources(conn) -> None:
    """Split the single `source` column into `bpm_source` + `key_source`.

    `SQLModel.metadata.create_all` only ever creates missing tables — it won't
    add a column to one that already exists — so schema changes to a live
    database need doing by hand (docs/DECISIONS.md ADR-010).
    """
    columns = _table_columns(conn, "bpmkeydata")
    if not columns or "source" not in columns:
        return

    if "bpm_source" not in columns:
        conn.execute(text("ALTER TABLE bpmkeydata ADD COLUMN bpm_source VARCHAR"))
        conn.execute(
            text("UPDATE bpmkeydata SET bpm_source = source WHERE bpm IS NOT NULL")
        )
    if "key_source" not in columns:
        conn.execute(text("ALTER TABLE bpmkeydata ADD COLUMN key_source VARCHAR"))
        conn.execute(
            text("UPDATE bpmkeydata SET key_source = source WHERE key IS NOT NULL")
        )
    conn.execute(text("ALTER TABLE bpmkeydata DROP COLUMN source"))


def _add_release_date_added(conn) -> None:
    """Add Release.date_added.

    Left NULL for rows synced before this existed; a re-sync fills them in.
    SQLite sorts NULL lowest, so a descending "newest first" order puts the
    un-backfilled rows at the bottom on its own.
    """
    columns = _table_columns(conn, "release")
    if not columns or "date_added" in columns:
        return
    conn.execute(text("ALTER TABLE release ADD COLUMN date_added VARCHAR"))


def _add_deck_live(conn) -> None:
    """Add DeckSlot.live. Nobody has chosen yet, so neither deck is set, which
    reads as deck 1."""
    columns = _table_columns(conn, "deckslot")
    if not columns or "live" in columns:
        return
    conn.execute(
        text("ALTER TABLE deckslot ADD COLUMN live BOOLEAN NOT NULL DEFAULT 0")
    )


def _add_crate_kind(conn) -> None:
    """Add SavedCrate.kind. Every crate made before it was an ordered mix."""
    columns = _table_columns(conn, "savedcrate")
    if not columns or "kind" in columns:
        return
    conn.execute(
        text("ALTER TABLE savedcrate ADD COLUMN kind VARCHAR NOT NULL DEFAULT 'mix'")
    )


def _add_crate_track_section(conn) -> None:
    """Add SavedCrateTrack.section_id. No crate had sections before it."""
    columns = _table_columns(conn, "savedcratetrack")
    if not columns or "section_id" in columns:
        return
    conn.execute(text("ALTER TABLE savedcratetrack ADD COLUMN section_id INTEGER"))


def _repair_key_notation(conn) -> None:
    """Rewrite stored keys into canonical notation with a matching Camelot code.

    Manual entry used to store whatever was typed and only derived
    `camelot_key` on an exact string match, so rows exist holding a Camelot
    code in `key` and nothing in `camelot_key`. Re-parsing every key fixes
    those and keeps the two columns consistent from here on; keys that can't
    be parsed are left untouched rather than blanked.
    """
    from enrich.camelot import parse_key

    if "key" not in _table_columns(conn, "bpmkeydata"):
        return

    rows = conn.execute(
        text("SELECT track_id, key, camelot_key FROM bpmkeydata WHERE key IS NOT NULL")
    ).fetchall()

    for track_id, key, camelot_key in rows:
        canonical, camelot = parse_key(key)
        if not canonical or (canonical == key and camelot == camelot_key):
            continue
        conn.execute(
            text(
                "UPDATE bpmkeydata SET key = :key, camelot_key = :camelot "
                "WHERE track_id = :track_id"
            ),
            {"key": canonical, "camelot": camelot, "track_id": track_id},
        )


def _migrate() -> None:
    """Bring an existing database up to date with the current models.

    Every step is idempotent and no-ops on a freshly created database, so this
    is safe to run on each startup (and harmless for the in-memory databases
    the test suite builds).
    """
    with engine.begin() as conn:
        _migrate_bpm_key_sources(conn)
        _add_release_date_added(conn)
        _add_deck_live(conn)
        _add_crate_kind(conn)
        _add_crate_track_section(conn)
        _repair_key_notation(conn)


def init_db() -> None:
    """Create tables if they don't exist yet. Safe to call repeatedly."""
    SQLModel.metadata.create_all(engine)
    _migrate()


def get_session():
    with Session(engine) as session:
        yield session
