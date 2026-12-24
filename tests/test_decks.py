import pytest

from api.routes.decks import pitch_percent, split_position
from db.models import BpmKeyData, DeckSlot, Release, Track


def seed(session):
    session.add(
        Release(id=1, title="Fabric 01", artists="Alarico", cover_image_url="/cover.jpg")
    )
    session.commit()

    tracks = []
    for position, title, bpm, duration in [
        ("A1", "Hard One", 122.0, "6:12"),
        ("B2", "Other One", 126.0, "5:40"),
        ("C", "No BPM", None, None),
    ]:
        track = Track(release_id=1, position=position, title=title, duration=duration)
        session.add(track)
        session.commit()
        session.refresh(track)
        if bpm:
            session.add(
                BpmKeyData(
                    track_id=track.id, bpm=bpm, camelot_key="8A", bpm_source="manual"
                )
            )
        tracks.append(track)
    session.commit()
    return tracks


# --- Pure helpers ---------------------------------------------------------


@pytest.mark.parametrize(
    "position, side, number",
    [
        ("A1", "A", "1"),
        ("B2", "B", "2"),
        ("A", "A", None),        # single-sided or untracked position
        ("AA3", "AA", "3"),      # double-grooved 12"
        ("a1", "A", "1"),
        ("4", None, "4"),        # numbered straight through, no side
        ("", None, None),
        (None, None, None),
    ],
)
def test_split_position(position, side, number):
    assert split_position(position) == {"side": side, "number": number}


def test_pitch_percent_matches_the_fader():
    """122 up to 126 is the +3.3% a 1210's fader would show."""
    assert round(pitch_percent(122.0, 126.0), 1) == 3.3
    assert round(pitch_percent(126.0, 122.0), 1) == -3.2


def test_pitch_percent_is_zero_for_matched_decks():
    assert pitch_percent(128.0, 128.0) == 0


@pytest.mark.parametrize("a, b", [(None, 126.0), (122.0, None), (None, None), (0, 126.0)])
def test_pitch_percent_needs_both_bpms(a, b):
    assert pitch_percent(a, b) is None


# --- Loading and clearing -------------------------------------------------


def test_decks_start_empty(session, client):
    resp = client.get("/decks")

    assert resp.status_code == 200
    assert resp.text.count("Nothing loaded") == 2


def test_loading_a_track_puts_it_on_that_deck(session, client):
    tracks = seed(session)

    resp = client.post(f"/decks/1/load", json={"track_id": tracks[0].id})

    assert resp.status_code == 200
    assert "Hard One" in resp.text
    assert session.get(DeckSlot, 1).track_id == tracks[0].id
    assert session.get(DeckSlot, 2) is None


def test_loading_replaces_whatever_was_on_the_deck(session, client):
    tracks = seed(session)
    client.post("/decks/1/load", json={"track_id": tracks[0].id})

    client.post("/decks/1/load", json={"track_id": tracks[1].id})

    session.expire_all()
    assert session.get(DeckSlot, 1).track_id == tracks[1].id


def test_the_same_track_can_sit_on_both_decks(session, client):
    """Two copies of a record is a normal thing to have."""
    tracks = seed(session)

    client.post("/decks/1/load", json={"track_id": tracks[0].id})
    client.post("/decks/2/load", json={"track_id": tracks[0].id})

    session.expire_all()
    assert session.get(DeckSlot, 1).track_id == session.get(DeckSlot, 2).track_id


def test_clearing_empties_only_that_deck(session, client):
    tracks = seed(session)
    client.post("/decks/1/load", json={"track_id": tracks[0].id})
    client.post("/decks/2/load", json={"track_id": tracks[1].id})

    resp = client.post("/decks/1/clear")

    assert resp.status_code == 200
    session.expire_all()
    assert session.get(DeckSlot, 1).track_id is None
    assert session.get(DeckSlot, 2).track_id == tracks[1].id


def test_clearing_an_already_empty_deck_is_harmless(session, client):
    assert client.post("/decks/2/clear").status_code == 200


def test_swapping_exchanges_the_decks(session, client):
    tracks = seed(session)
    client.post("/decks/1/load", json={"track_id": tracks[0].id})
    client.post("/decks/2/load", json={"track_id": tracks[1].id})

    resp = client.post("/decks/swap")

    assert resp.status_code == 200
    session.expire_all()
    assert session.get(DeckSlot, 1).track_id == tracks[1].id
    assert session.get(DeckSlot, 2).track_id == tracks[0].id


def test_swapping_works_with_one_deck_empty(session, client):
    tracks = seed(session)
    client.post("/decks/1/load", json={"track_id": tracks[0].id})

    client.post("/decks/swap")

    session.expire_all()
    assert session.get(DeckSlot, 1).track_id is None
    assert session.get(DeckSlot, 2).track_id == tracks[0].id


def test_loading_an_unknown_track_returns_404(session, client):
    assert client.post("/decks/1/load", json={"track_id": 9999}).status_code == 404


def test_there_is_no_third_deck(session, client):
    tracks = seed(session)

    assert client.post("/decks/3/load", json={"track_id": tracks[0].id}).status_code == 404
    assert client.post("/decks/3/clear").status_code == 404


# --- What each deck shows -------------------------------------------------


def test_a_loaded_deck_shows_side_number_length_and_bpm(session, client):
    tracks = seed(session)
    client.post("/decks/2/load", json={"track_id": tracks[1].id})

    text = client.get("/decks").text

    assert "Other One" in text
    assert "126" in text        # BPM
    assert ">B<" in text        # vinyl side
    assert "5:40" in text       # length


def test_a_track_with_no_bpm_offers_the_analyse_page(session, client):
    tracks = seed(session)
    client.post("/decks/1/load", json={"track_id": tracks[2].id})

    text = client.get("/decks").text

    assert f'href="/tap-bpm?track_id={tracks[2].id}"' in text


def test_a_deck_links_to_its_track_page(session, client):
    """Getting to the release and its edit form has to stay one click away."""
    tracks = seed(session)
    client.post("/decks/1/load", json={"track_id": tracks[0].id})

    assert f'href="/track/{tracks[0].id}"' in client.get("/decks").text


def test_the_mixer_shows_the_pitch_needed_to_match(session, client):
    tracks = seed(session)
    client.post("/decks/1/load", json={"track_id": tracks[0].id})
    client.post("/decks/2/load", json={"track_id": tracks[1].id})

    text = client.get("/decks").text

    assert "+3.3%" in text   # deck 1 up to deck 2
    assert "-3.2%" in text   # deck 2 down to deck 1
    assert "4.0" in text     # BPM difference


def test_the_mixer_stays_quiet_until_both_decks_have_a_bpm(session, client):
    tracks = seed(session)
    client.post("/decks/1/load", json={"track_id": tracks[0].id})

    text = client.get("/decks").text

    assert "Load both decks" in text
    assert "%" not in text.split("mixer-hint")[0].split("mixer-delta")[-1]


def test_the_panel_endpoint_renders_the_same_decks(session, client):
    """The page polls this so a track loaded from another window turns up."""
    tracks = seed(session)
    client.post("/decks/1/load", json={"track_id": tracks[0].id})

    resp = client.get("/decks/panel")

    assert resp.status_code == 200
    assert "Hard One" in resp.text
    assert 'id="decks-panel"' in resp.text


def test_search_results_offer_deck_buttons(session, client):
    seed(session)

    text = client.get("/search", params={"q": "Hard"}).text

    assert 'hx-post="/decks/1/load"' in text
    assert 'hx-post="/decks/2/load"' in text
