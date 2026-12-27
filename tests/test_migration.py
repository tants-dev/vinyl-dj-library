"""Schema migration of an existing database.

`SQLModel.metadata.create_all` only creates missing tables, so a live
database needs its columns altered by hand (ADR-010). These tests build a
database in the *old* shape and check the upgrade path, which the rest of the
suite never exercises — the `session` fixture always starts from the current
models.
"""

import sqlite3

import pytest
from sqlalchemy import create_engine, text

from db.session import _add_crate_kind, _add_crate_track_section, _add_deck_live, _migrate_bpm_key_sources, _repair_key_notation

OLD_SCHEMA = """
CREATE TABLE bpmkeydata (
    track_id INTEGER PRIMARY KEY,
    bpm FLOAT,
    key VARCHAR,
    camelot_key VARCHAR,
    source VARCHAR,
    confidence FLOAT,
    matched_at VARCHAR
)
"""


@pytest.fixture
def old_db(tmp_path):
    """A database in the pre-migration shape, with rows mirroring the real
    ones: a fully synced track, a synced BPM with no key, a clean manual
    entry, and a manual entry with a Camelot code typed into `key`."""
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.execute(OLD_SCHEMA)
    conn.executemany(
        "INSERT INTO bpmkeydata (track_id, bpm, key, camelot_key, source) "
        "VALUES (?, ?, ?, ?, ?)",
        [
            (1, 80.0, "F# major", "2B", "getsongbpm"),
            (2, 92.0, None, None, "getsongbpm"),
            (3, 140.0, "G minor", "6A", "manual"),
            (4, 128.0, "4B", None, "manual"),
        ],
    )
    conn.commit()
    conn.close()
    return path


def _migrate(path):
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        _migrate_bpm_key_sources(conn)
        _repair_key_notation(conn)


def _columns(path):
    conn = sqlite3.connect(path)
    try:
        return {row[1] for row in conn.execute("PRAGMA table_info(bpmkeydata)")}
    finally:
        conn.close()


def _rows(path):
    conn = sqlite3.connect(path)
    try:
        return {
            row[0]: row[1:]
            for row in conn.execute(
                "SELECT track_id, bpm, key, camelot_key, bpm_source, key_source "
                "FROM bpmkeydata"
            )
        }
    finally:
        conn.close()


def test_source_column_is_split_per_field(old_db):
    _migrate(old_db)

    assert "source" not in _columns(old_db)
    assert {"bpm_source", "key_source"} <= _columns(old_db)


def test_existing_provenance_is_preserved_on_both_fields(old_db):
    _migrate(old_db)
    rows = _rows(old_db)

    assert len(rows) == 4
    assert rows[1][3:] == ("getsongbpm", "getsongbpm")
    assert rows[3][3:] == ("manual", "manual")


def test_a_bpm_with_no_key_gets_no_key_source(old_db):
    """The 12 real rows in this shape must not claim a source for a key they
    don't have."""
    _migrate(old_db)

    assert _rows(old_db)[2] == (92.0, None, None, "getsongbpm", None)


def test_camelot_codes_typed_into_the_key_field_are_repaired(old_db):
    """The bug this migration exists for: `key` held "4B" and `camelot_key`
    was left null, so the row displayed fine but wasn't comparable."""
    _migrate(old_db)

    bpm, key, camelot, bpm_source, key_source = _rows(old_db)[4]
    assert (key, camelot) == ("Ab major", "4B")
    assert (bpm_source, key_source) == ("manual", "manual")


def test_already_correct_rows_are_left_alone(old_db):
    _migrate(old_db)

    assert _rows(old_db)[3][:3] == (140.0, "G minor", "6A")


def test_migration_is_idempotent(old_db):
    _migrate(old_db)
    first = _rows(old_db)
    _migrate(old_db)
    _migrate(old_db)

    assert _rows(old_db) == first
    assert "source" not in _columns(old_db)


def test_migration_no_ops_on_a_fresh_database(tmp_path):
    """A database created straight from the current models has no `source`
    column to split — startup must not blow up on it."""
    from sqlmodel import SQLModel

    import db.models  # noqa: F401  (registers the tables)

    path = tmp_path / "fresh.db"
    engine = create_engine(f"sqlite:///{path}")
    SQLModel.metadata.create_all(engine)

    with engine.begin() as conn:
        _migrate_bpm_key_sources(conn)
        _repair_key_notation(conn)

    assert "source" not in _columns(path)
    assert {"bpm_source", "key_source"} <= _columns(path)


def test_migration_no_ops_on_an_empty_database(tmp_path):
    """No bpmkeydata table at all — PRAGMA returns nothing rather than
    erroring, and both steps should bail out quietly."""
    path = tmp_path / "empty.db"
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE unrelated (id INTEGER PRIMARY KEY)"))
        _migrate_bpm_key_sources(conn)
        _repair_key_notation(conn)


# --- deckslot.live ---------------------------------------------------------


def _deck_db(tmp_path, *statements):
    path = tmp_path / "decks.db"
    conn = sqlite3.connect(path)
    for statement in statements:
        conn.execute(statement)
    conn.commit()
    conn.close()
    return path


def _add_live(path):
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        _add_deck_live(conn)


def _deck_rows(path):
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT deck, track_id, live FROM deckslot ORDER BY deck").fetchall()
    finally:
        conn.close()


def test_live_is_added_and_loaded_decks_are_kept(tmp_path):
    path = _deck_db(
        tmp_path,
        "CREATE TABLE deckslot (deck INTEGER PRIMARY KEY, track_id INTEGER, loaded_at VARCHAR)",
        "INSERT INTO deckslot VALUES (1, 394, 'then'), (2, 391, 'then')",
    )
    _add_live(path)
    assert _deck_rows(path) == [(1, 394, 0), (2, 391, 0)]


def test_a_chosen_live_deck_survives_running_again(tmp_path):
    path = _deck_db(
        tmp_path,
        "CREATE TABLE deckslot (deck INTEGER PRIMARY KEY, track_id INTEGER, live BOOLEAN)",
        "INSERT INTO deckslot VALUES (1, 394, 0), (2, 391, 1)",
    )
    _add_live(path)
    assert _deck_rows(path) == [(1, 394, 0), (2, 391, 1)]


def test_adding_live_no_ops_without_the_table(tmp_path):
    _add_live(_deck_db(tmp_path, "CREATE TABLE unrelated (id INTEGER)"))


# --- savedcrate.kind --------------------------------------------------------


def test_existing_crates_become_mixes_and_a_choice_survives(tmp_path):
    path = tmp_path / "crates.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE savedcrate (id INTEGER PRIMARY KEY, name VARCHAR, note VARCHAR)")
    conn.execute("INSERT INTO savedcrate VALUES (1, 'Winter mix', 'At home')")
    conn.commit()
    engine = create_engine(f"sqlite:///{path}")

    def migrate():
        with engine.begin() as c:
            _add_crate_kind(c)
        return conn.execute("SELECT name, note, kind FROM savedcrate").fetchall()

    assert migrate() == [("Winter mix", "At home", "mix")]
    conn.execute("UPDATE savedcrate SET kind = 'set'")
    conn.commit()
    assert migrate() == [("Winter mix", "At home", "set")]
    conn.close()


def test_adding_the_crate_kind_no_ops_without_the_table(tmp_path):
    with create_engine(f"sqlite:///{tmp_path / 'none.db'}").begin() as conn:
        _add_crate_kind(conn)


def test_tracks_already_in_a_crate_start_in_no_section(tmp_path):
    path = tmp_path / "tracks.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE savedcratetrack (crate_id INTEGER, track_id INTEGER, position INTEGER)")
    conn.execute("INSERT INTO savedcratetrack VALUES (1, 7, 1)")
    conn.commit()
    for _ in range(2):
        with create_engine(f"sqlite:///{path}").begin() as c:
            _add_crate_track_section(c)
    assert conn.execute("SELECT * FROM savedcratetrack").fetchall() == [(1, 7, 1, None)]
    conn.close()
