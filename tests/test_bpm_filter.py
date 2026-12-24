"""Filtering the library by BPM range, and keeping filters across navigation.

BPM lives on the track, not the release, so a BPM range can't be answered
with the release list — any BPM bound switches the page to track rows.
"""

from db.models import BpmKeyData, Release, Track


def seed(session):
    session.add(
        Release(id=1, title="Fabric 01", artists="Alarico", year=2020, genres="Techno")
    )
    session.add(
        Release(id=2, title="Blue Note", artists="Aaliyah", year=1996, genres="R&B")
    )
    session.commit()

    rows = [
        (1, "A1", "Hard One", 145.0, "1A"),
        (1, "B1", "Slow One", 122.0, "8A"),
        (2, "A1", "One In A Million", 141.0, "11A"),
        (2, "B1", "No BPM Yet", None, None),
    ]
    for release_id, position, title, bpm, camelot in rows:
        track = Track(release_id=release_id, position=position, title=title)
        session.add(track)
        session.commit()
        session.refresh(track)
        if bpm is not None:
            session.add(
                BpmKeyData(
                    track_id=track.id,
                    bpm=bpm,
                    camelot_key=camelot,
                    bpm_source="manual",
                    key_source="manual",
                )
            )
    session.commit()


def test_bpm_range_returns_track_rows_not_release_rows(session, client):
    seed(session)

    resp = client.get("/search", params={"bpm_min": "140", "bpm_max": "147"})

    assert resp.status_code == 200
    assert "Hard One" in resp.text
    assert "One In A Million" in resp.text
    assert "Slow One" not in resp.text


def test_bpm_min_alone_is_an_open_ended_range(session, client):
    seed(session)

    resp = client.get("/search", params={"bpm_min": "140"})

    assert "Hard One" in resp.text
    assert "Slow One" not in resp.text


def test_bpm_max_alone_is_an_open_ended_range(session, client):
    seed(session)

    resp = client.get("/search", params={"bpm_max": "130"})

    assert "Slow One" in resp.text
    assert "Hard One" not in resp.text


def test_bounds_are_inclusive(session, client):
    seed(session)

    resp = client.get("/search", params={"bpm_min": "145", "bpm_max": "145"})

    assert "Hard One" in resp.text


def test_tracks_without_a_bpm_are_excluded_from_a_range(session, client):
    seed(session)

    resp = client.get("/search", params={"bpm_min": "1", "bpm_max": "300"})

    assert "No BPM Yet" not in resp.text


def test_bpm_range_combines_with_artist_filter(session, client):
    seed(session)

    resp = client.get(
        "/search", params={"bpm_min": "140", "bpm_max": "147", "artist": "Alarico"}
    )

    assert "Hard One" in resp.text
    assert "One In A Million" not in resp.text


def test_bpm_range_combines_with_genre_filter(session, client):
    seed(session)

    resp = client.get("/search", params={"bpm_min": "100", "genre": "R&B"})

    assert "One In A Million" in resp.text
    assert "Hard One" not in resp.text


def test_bpm_range_combines_with_a_text_query(session, client):
    seed(session)

    resp = client.get("/search", params={"q": "One", "bpm_min": "140"})

    assert "One In A Million" in resp.text
    assert "Slow One" not in resp.text


def test_the_chosen_sort_governs_a_bpm_range_not_bpm_itself(session, client):
    """A tempo dig used to be ordered by BPM outright. Now the sort control
    decides the running order and BPM is only the tiebreak — so with no
    date_added on either release, artist order wins."""
    seed(session)

    resp = client.get("/search", params={"bpm_min": "100"})

    # Aaliyah before Alarico (artist tiebreak, both releases undated)...
    assert resp.text.index("One In A Million") < resp.text.index("Slow One")
    # ...and within Alarico's record, BPM order: 122 before 145.
    assert resp.text.index("Slow One") < resp.text.index("Hard One")


def test_sorting_by_bpm_range_still_falls_to_bpm_within_one_record(session, client):
    seed(session)

    resp = client.get("/search", params={"bpm_min": "100", "artist": "Alarico"})

    assert resp.text.index("Slow One") < resp.text.index("Hard One")


def test_no_filters_still_shows_the_release_list(session, client):
    seed(session)

    resp = client.get("/search")

    # Release rows link to the release; track rows link to the track.
    assert 'href="/release/1"' in resp.text
    assert "Hard One" not in resp.text


def test_a_blank_bpm_field_is_not_a_filter(session, client):
    """Empty number inputs submit "" — that must read as "no bound" rather
    than failing to parse."""
    seed(session)

    resp = client.get("/search", params={"bpm_min": "", "bpm_max": ""})

    assert resp.status_code == 200
    assert 'href="/release/1"' in resp.text


def test_junk_in_a_bpm_field_is_ignored(session, client):
    seed(session)

    resp = client.get("/search", params={"bpm_min": "abc"})

    assert resp.status_code == 200


# --- Filters survive navigation ------------------------------------------


def test_vinyl_page_renders_a_filtered_url_already_filtered(session, client):
    """Landing on a filtered URL — via browser Back, or a rewritten "back to
    search" link — must not reset to the whole collection."""
    seed(session)

    resp = client.get("/vinyl", params={"bpm_min": "140", "bpm_max": "147"})

    assert resp.status_code == 200
    assert "Hard One" in resp.text
    assert "Slow One" not in resp.text


def test_vinyl_page_shows_the_filter_controls_set_to_match(session, client):
    seed(session)

    resp = client.get("/vinyl", params={"artist": "Alarico", "bpm_min": "140"})

    assert '<option value="Alarico" selected>' in resp.text
    assert 'name="bpm_min"' in resp.text and 'value="140"' in resp.text


def test_vinyl_page_with_no_filters_is_unchanged(session, client):
    seed(session)

    resp = client.get("/vinyl")

    assert 'href="/release/1"' in resp.text
    assert 'href="/release/2"' in resp.text


def test_vinyl_page_preserves_a_text_query(session, client):
    seed(session)

    resp = client.get("/vinyl", params={"q": "Hard"})

    assert "Hard One" in resp.text
    assert 'value="Hard"' in resp.text
