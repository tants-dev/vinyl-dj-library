import pytest

from api.routes.decks import live_deck, pitch_percent, pitch_text, split_position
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


# --- The live deck ---------------------------------------------------------


def load(client, deck, track):
    assert client.post(f"/decks/{deck}/load", json={"track_id": track.id}).status_code == 200


def set_bpm(session, track, bpm):
    session.get(BpmKeyData, track.id).bpm = bpm
    session.commit()


def strip_decks(client):
    """The strip, cut into (deck 1, middle, deck 2)."""
    text = client.get("/decks/strip").text
    first, rest = text.split('class="strip-gap"')
    middle, second = rest.split('strip-deck-2"')
    return first, middle, second


@pytest.mark.parametrize(
    "percent, shown", [(4.58, "+4.6%"), (-4.38, "-4.4%"), (0, "+0.0%"), (-0.04, "+0.0%"), (14.17, "+14.2%")]
)
def test_pitch_text(percent, shown):
    assert pitch_text(percent) == shown


def test_deck_one_is_live_until_changed(session, client):
    tracks = seed(session)
    assert live_deck(session) == 1
    load(client, 2, tracks[0])
    assert live_deck(session) == 1


def test_switching_the_live_deck(session, client):
    assert client.post("/decks/2/live").status_code == 200
    assert live_deck(session) == 2
    client.post("/decks/2/live")  # choosing it again changes nothing
    assert live_deck(session) == 2
    client.post("/decks/1/live")
    assert live_deck(session) == 1
    assert client.post("/decks/3/live").status_code == 404


def test_loading_and_clearing_leave_the_live_deck_alone(session, client):
    tracks = seed(session)
    client.post("/decks/2/live")
    load(client, 2, tracks[0])
    client.post("/decks/2/clear")
    assert live_deck(session) == 2


def test_swapping_takes_the_live_marker_along(session, client):
    tracks = seed(session)
    load(client, 1, tracks[0])
    client.post("/decks/swap")
    assert live_deck(session) == 2
    assert session.get(DeckSlot, 2).track_id == tracks[0].id
    client.post("/decks/swap")
    assert live_deck(session) == 1


@pytest.mark.parametrize("page", ["/decks", "/vinyl", "/decks/strip"])
def test_exactly_one_deck_is_marked_live(session, client, page):
    for deck in (1, 2):
        client.post(f"/decks/{deck}/live")
        text = client.get(page).text
        assert text.count('class="live-badge"') == 1
        assert f'hx-post="/decks/{3 - deck}/live"' in text
        assert f'hx-post="/decks/{deck}/live"' not in text


# --- The strip -------------------------------------------------------------


def test_the_strip_shows_both_decks_and_the_difference(session, client):
    tracks = seed(session)
    set_bpm(session, tracks[0], 137.0)
    set_bpm(session, tracks[1], 131.0)
    load(client, 1, tracks[0])
    load(client, 2, tracks[1])

    first, middle, second = strip_decks(client)
    assert "Hard One" in first and "137" in first and "8A" in first
    assert "Other One" in second and "131" in second
    assert "6.0" in middle
    # Only the deck that isn't live has anything to move.
    assert "+4.6%" in second and "strip-pitch" not in first
    assert 'data-live-bpm="137.0"' in first and "data-live-bpm" not in second

    client.post("/decks/2/live")
    first, _, second = strip_decks(client)
    assert "-4.4%" in first and "strip-pitch" not in second


def test_a_pitch_out_of_reach_is_dimmed(session, client):
    tracks = seed(session)
    set_bpm(session, tracks[0], 137.0)
    set_bpm(session, tracks[1], 120.0)
    load(client, 1, tracks[0])
    load(client, 2, tracks[1])
    second = strip_decks(client)[2]
    assert "+14.2%" in second and "strip-far" in second


@pytest.mark.parametrize("other", [None, 2], ids=["empty", "no-bpm"])
@pytest.mark.parametrize("live", [1, 2])
def test_no_figures_unless_both_decks_have_a_bpm(session, client, other, live):
    tracks = seed(session)
    load(client, 1, tracks[0])
    if other:
        load(client, 2, tracks[other])
    client.post(f"/decks/{live}/live")

    text = client.get("/decks/strip").text
    assert "strip-pitch" not in text and "BPM apart" not in text
    assert ("data-live-bpm" in text) is (live == 1)
    assert ("Empty." in text) is (other is None)


def test_the_library_renders_the_strip_with_the_page(session, client):
    load(client, 1, seed(session)[0])
    assert client.get("/decks/strip").text.strip() in client.get("/vinyl").text
