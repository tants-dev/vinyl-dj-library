"""Saved crates: tracks in playing order, with notes between them."""

import sqlite3

import pytest
from sqlalchemy import create_engine
from sqlmodel import SQLModel, select

from api.routes.saved_crates import (
    add_track,
    crate_tracks,
    move_track,
    remove_track,
    save_pair_notes,
)
from db.models import BpmKeyData, Release, SavedCrate, SavedCrateNote, SavedCrateTrack, Track

TABLES = {"savedcrate", "savedcratetrack", "savedcratenote"}


@pytest.fixture
def tracks(session):
    """Ids of four library tracks: One and Two with BPM and key, then Three
    and Four without."""
    session.add(Release(id=1, title="Fabric 01", artists="Alarico"))
    ids = []
    for n, title in enumerate(["One", "Two", "Three", "Four"], start=1):
        track = Track(release_id=1, position=f"A{n}", title=title)
        session.add(track)
        session.commit()
        ids.append(track.id)
    session.add(BpmKeyData(track_id=ids[0], bpm=131, key="D major", camelot_key="10B"))
    session.add(BpmKeyData(track_id=ids[1], bpm=130, key="E major", camelot_key="12B"))
    session.commit()
    return ids


def make_crate(session, track_ids=(), name="Winter mix", created_at="2026-12-24T12:00:00+00:00"):
    crate = SavedCrate(name=name, created_at=created_at)
    session.add(crate)
    session.commit()
    for track_id in track_ids:
        add_track(session, crate.id, track_id)
    return crate.id


def titles(session, crate_id):
    return [row["track"].title for row in crate_tracks(session, crate_id)]


def notes(session, crate_id):
    return [row["note"] for row in crate_tracks(session, crate_id)]


def positions(session, crate_id):
    return sorted(
        session.exec(
            select(SavedCrateTrack.position).where(SavedCrateTrack.crate_id == crate_id)
        ).all()
    )


# --- Tables ---------------------------------------------------------------


def _tables(path):
    conn = sqlite3.connect(path)
    try:
        return {row[0] for row in conn.execute("SELECT name FROM sqlite_master")}
    finally:
        conn.close()


def test_tables_are_created_in_an_empty_database(tmp_path):
    path = tmp_path / "new.db"
    SQLModel.metadata.create_all(create_engine(f"sqlite:///{path}"))
    assert TABLES <= _tables(path)


def test_tables_are_added_to_an_existing_database(tmp_path):
    path = tmp_path / "old.db"
    engine = create_engine(f"sqlite:///{path}")
    before = [t for name, t in SQLModel.metadata.tables.items() if name not in TABLES]
    SQLModel.metadata.create_all(engine, tables=before)
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO release (id, title, artists) VALUES (7, 'Kept', 'Me')")
    conn.commit()
    assert not TABLES & _tables(path)

    SQLModel.metadata.create_all(engine)

    assert TABLES <= _tables(path)
    assert conn.execute("SELECT id, title FROM release").fetchall() == [(7, "Kept")]
    conn.close()


# --- Order ----------------------------------------------------------------


def test_tracks_are_added_at_the_end(session, tracks):
    crate = make_crate(session, [tracks[2], tracks[0]])
    assert titles(session, crate) == ["Three", "One"]


def test_a_track_is_only_added_once(session, tracks):
    crate = make_crate(session, tracks[:2])
    assert add_track(session, crate, tracks[0]) is False
    assert titles(session, crate) == ["One", "Two"]


def test_a_track_can_be_in_several_crates(session, tracks):
    first, second = make_crate(session, tracks[:1]), make_crate(session, tracks[:1])
    assert titles(session, first) == titles(session, second) == ["One"]


def test_removing_from_the_middle_leaves_no_gap(session, tracks):
    crate = make_crate(session, tracks[:3])
    remove_track(session, crate, tracks[1])
    assert titles(session, crate) == ["One", "Three"]
    assert positions(session, crate) == [1, 2]
    add_track(session, crate, tracks[3])
    assert titles(session, crate) == ["One", "Three", "Four"]


@pytest.mark.parametrize(
    "moving, by, expected",
    [
        (2, -1, ["One", "Three", "Two"]),
        (0, 1, ["Two", "One", "Three"]),
        (0, -1, ["One", "Two", "Three"]),  # already first
        (2, 1, ["One", "Two", "Three"]),  # already last
    ],
)
def test_moving_a_track(session, tracks, moving, by, expected):
    crate = make_crate(session, tracks[:3])
    move_track(session, crate, tracks[moving], by)
    assert titles(session, crate) == expected
    assert positions(session, crate) == [1, 2, 3]


# --- Notes between tracks -------------------------------------------------


@pytest.fixture
def noted(session, tracks):
    """One, Two, Three, with a note for One into Two."""
    crate = make_crate(session, tracks[:3])
    save_pair_notes(session, crate, {(tracks[0], tracks[1]): "hard swap"})
    return crate


def test_a_note_sits_between_its_pair(session, noted):
    assert notes(session, noted) == ["hard swap", None, None]


def test_a_note_hides_when_its_pair_is_separated_and_returns(session, tracks, noted):
    move_track(session, noted, tracks[2], -1)
    assert titles(session, noted) == ["One", "Three", "Two"]
    assert notes(session, noted) == [None, None, None]

    move_track(session, noted, tracks[2], 1)
    assert notes(session, noted) == ["hard swap", None, None]


def test_the_reversed_pair_has_its_own_note(session, tracks, noted):
    move_track(session, noted, tracks[1], -1)
    assert notes(session, noted) == [None, None, None]

    save_pair_notes(session, noted, {(tracks[1], tracks[0]): "long blend"})
    assert notes(session, noted) == ["long blend", None, None]
    move_track(session, noted, tracks[0], -1)
    assert notes(session, noted) == ["hard swap", None, None]


def test_a_note_returns_when_a_removed_track_does(session, tracks, noted):
    remove_track(session, noted, tracks[1])
    assert notes(session, noted) == [None, None]
    add_track(session, noted, tracks[1])
    move_track(session, noted, tracks[1], -1)
    assert notes(session, noted) == ["hard swap", None, None]


def test_a_note_can_be_rewritten_and_a_blank_one_is_deleted(session, tracks, noted):
    pair = (tracks[0], tracks[1])
    save_pair_notes(session, noted, {pair: "  on the break "})
    assert notes(session, noted)[0] == "on the break"
    save_pair_notes(session, noted, {pair: "  "})
    assert session.exec(select(SavedCrateNote)).all() == []


def test_notes_stay_in_their_own_crate(session, tracks, noted):
    other = make_crate(session, tracks[:2])
    assert notes(session, other) == [None, None]


def test_notes_for_tracks_outside_the_crate_are_ignored(session, tracks, noted):
    save_pair_notes(session, noted, {(tracks[0], tracks[3]): "x", (tracks[0], 999): "y"})
    assert len(session.exec(select(SavedCrateNote)).all()) == 1


# --- The Crates page ------------------------------------------------------


def said(resp):
    return resp.headers.get("hx-trigger", "")


def test_crates_are_listed_newest_first_with_counts(session, client, tracks):
    make_crate(session, tracks[:1], name="First mix", created_at="2026-10-02T12:00:00+00:00")
    make_crate(session, tracks[:3], name="Winter mix")
    text = client.get("/crates").text
    assert text.index("Winter mix") < text.index("First mix")
    assert "3 tracks" in text and "1 track<" in text
    assert "24 Dec 2026" in text and "2 Oct 2026" in text


def test_the_crates_page_says_when_there_are_none(client):
    text = client.get("/crates").text
    assert "No crates yet" in text
    assert 'action="/crates"' in text


def test_crates_is_in_the_navigation_and_marked(session, client):
    crate = make_crate(session)
    link = 'href="/crates" class="crates-nav-link"'
    assert f'{link} aria-current="page"' in client.get("/crates").text
    assert f'{link} aria-current="true"' in client.get(f"/crates/{crate}").text
    for path in ("/", "/vinyl", "/decks", "/tap-bpm"):
        assert f"{link}>" in client.get(path).text, path


def test_creating_a_crate_opens_it_for_editing(session, client):
    resp = client.post("/crates", data={"name": "  Winter mix "}, follow_redirects=False)
    crate = session.exec(select(SavedCrate)).one()
    assert crate.name == "Winter mix"
    assert resp.status_code == 303
    assert resp.headers["location"] == f"/crates/{crate.id}?edit=1"


@pytest.mark.parametrize("name", ["", "   "])
def test_a_crate_needs_a_name(session, client, name):
    resp = client.post("/crates", data={"name": name})
    assert resp.status_code == 400
    assert "A crate needs a name." in resp.text
    assert session.exec(select(SavedCrate)).all() == []


# --- Reading --------------------------------------------------------------


def test_a_crate_opens_for_reading(client, noted):
    text = client.get(f"/crates/{noted}").text
    assert [text.index(f"<strong>{t}</strong>") for t in ("One", "Two", "Three")] == sorted(
        text.index(f"<strong>{t}</strong>") for t in ("One", "Two", "Three")
    )
    assert text.index("<strong>One<") < text.index("hard swap") < text.index("<strong>Two<")
    assert text.count("set-note") == 1  # nothing shown where there is no note
    assert "131" in text and "10B" in text and "A1" in text
    assert "?edit=1" in text
    for control in ("<textarea", "data-crate-edit id=", "Remove", "Delete crate"):
        assert control not in text


def test_missing_values_are_marked(client, noted):
    text = client.get(f"/crates/{noted}").text
    assert text.count("No BPM yet") == text.count("No key yet") == 1


def test_a_corrected_bpm_shows_in_the_crate(client, tracks, noted):
    client.patch(f"/track/{tracks[0]}/bpm-key", json={"bpm": 133})
    text = client.get(f"/crates/{noted}").text
    assert "133" in text and "131" not in text


def test_the_crate_note_is_escaped_and_its_links_work(session, client):
    crate = make_crate(session)
    client.post(
        f"/crates/{crate}",
        data={"name": "Mix", "note": "<b>Done</b> https://example.com/mix?a=1&b=2"},
    )
    text = client.get(f"/crates/{crate}").text
    assert "&lt;b&gt;Done&lt;/b&gt;" in text and "<b>Done" not in text
    assert 'href="https://example.com/mix?a=1&amp;b=2"' in text


def test_notes_between_tracks_are_escaped(session, client, tracks, noted):
    save_pair_notes(session, noted, {(tracks[0], tracks[1]): "<script>x</script>"})
    for path in (f"/crates/{noted}", f"/crates/{noted}?edit=1"):
        assert "<script>x" not in client.get(path).text


def test_an_unknown_crate_is_not_found(client):
    assert client.get("/crates/99").status_code == 404


# --- Editing --------------------------------------------------------------


def test_done_saves_everything_and_returns_to_reading(session, client, tracks, noted):
    resp = client.post(
        f"/crates/{noted}",
        data={"name": "Renamed", "note": "At home", f"pair-{tracks[1]}-{tracks[2]}": "long blend"},
        follow_redirects=False,
    )
    assert (resp.status_code, resp.headers["location"]) == (303, f"/crates/{noted}")
    text = client.get(f"/crates/{noted}").text
    assert "Renamed" in text and "At home" in text
    assert notes(session, noted) == ["hard swap", "long blend", None]


def test_a_blank_name_is_refused_but_notes_are_kept(session, client, tracks, noted):
    form = {"name": " ", f"pair-{tracks[1]}-{tracks[2]}": "long blend"}
    resp = client.post(f"/crates/{noted}", data=form)
    assert resp.status_code == 400
    assert "A crate needs a name." in resp.text
    assert session.get(SavedCrate, noted).name == "Winter mix"
    assert notes(session, noted) == ["hard swap", "long blend", None]

    resp = client.post(f"/crates/{noted}", data=form, headers={"hx-request": "true"})
    assert resp.status_code == 204
    assert "A crate needs a name." in said(resp)


def test_moving_keeps_a_note_still_being_typed(session, client, tracks, noted):
    resp = client.post(
        f"/crates/{noted}/tracks/{tracks[2]}/move?by=-1",
        data={"name": "Winter mix", f"pair-{tracks[0]}-{tracks[1]}": "changed"},
    )
    assert resp.status_code == 200
    assert titles(session, noted) == ["One", "Three", "Two"]
    assert "changed" not in resp.text
    client.post(f"/crates/{noted}/tracks/{tracks[2]}/move?by=1")
    assert notes(session, noted)[0] == "changed"


def test_removing_a_track(session, client, tracks, noted):
    resp = client.post(f"/crates/{noted}/tracks/{tracks[0]}/remove")
    assert "<strong>One<" not in resp.text
    assert titles(session, noted) == ["Two", "Three"]
    assert session.get(Track, tracks[0])


def test_deleting_a_crate_leaves_the_library_alone(session, client, tracks, noted):
    other = make_crate(session, tracks[:2], name="Other")
    save_pair_notes(session, other, {(tracks[0], tracks[1]): "keep"})
    resp = client.post(f"/crates/{noted}/delete")
    assert resp.headers["hx-redirect"] == "/crates"
    assert client.get(f"/crates/{noted}").status_code == 404
    assert [n.note for n in session.exec(select(SavedCrateNote)).all()] == ["keep"]
    assert len(session.exec(select(SavedCrateTrack)).all()) == 2
    assert len(session.exec(select(Track)).all()) == 4
    assert session.get(BpmKeyData, tracks[0]).bpm == 131


def test_searching_within_a_crate(client, noted):
    found = client.get(f"/crates/{noted}/search?q=four").text
    assert "Four" in found and "Add" in found
    assert "No matches" in client.get(f"/crates/{noted}/search?q=zzz").text
    assert client.get(f"/crates/{noted}/search?q=").text.strip() == ""


def test_adding_from_a_search_in_the_crate(session, client, tracks, noted):
    resp = client.post(f"/crates/{noted}/tracks/{tracks[3]}", data={"name": "Winter mix"})
    assert "Four added" in said(resp)
    assert titles(session, noted) == ["One", "Two", "Three", "Four"]

    resp = client.post(f"/crates/{noted}/tracks/{tracks[3]}", data={"name": "Winter mix"})
    assert "Four is already here" in said(resp)
    assert len(titles(session, noted)) == 4


# --- Adding from other pages ----------------------------------------------


def test_library_record_and_track_pages_offer_it(client, tracks):
    opener = f'hx-get="/add-to-crate/{tracks[0]}"'
    for path in ("/vinyl", "/release/1", f"/track/{tracks[0]}"):
        assert opener in client.get(path).text, path


def test_search_rows_for_the_decks_page_do_not(client, tracks):
    assert "add-to-crate" not in client.get("/search?q=one").text


def test_choosing_a_crate(session, client, tracks):
    assert "There are no crates yet" in client.get(f"/add-to-crate/{tracks[0]}").text
    crate = make_crate(session)
    chooser = client.get(f"/add-to-crate/{tracks[0]}").text
    assert "Winter mix" in chooser and f'hx-post="/add-to-crate/{tracks[0]}/{crate}"' in chooser


def test_adding_from_elsewhere(session, client, tracks):
    crate = make_crate(session, tracks[:1])
    resp = client.post(f"/add-to-crate/{tracks[1]}/{crate}")
    assert "Two added to Winter mix" in said(resp)
    resp = client.post(f"/add-to-crate/{tracks[1]}/{crate}")
    assert "Two is already in Winter mix" in said(resp)
    assert titles(session, crate) == ["One", "Two"]


def test_messages_survive_names_that_headers_cannot_hold(session, client, tracks):
    crate = make_crate(session, name="Été ☀")
    assert client.post(f"/add-to-crate/{tracks[0]}/{crate}").status_code == 204
