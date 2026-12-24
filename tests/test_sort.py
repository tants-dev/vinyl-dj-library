"""Sorting the vinyl library.

Three orders — recently added (the default), artist A-Z, release date. The
default matters: "what have I bought lately" is the question you ask standing
at the shelf far more often than "show me everything alphabetically".
"""

import pytest

from api.routes.search import DEFAULT_SORT, SORT_OPTIONS, browse_releases, parse_filters
from db.models import BpmKeyData, Release, Track


def seed(session):
    """Three releases where each sort gives a different answer, so a test
    passing under the wrong order is impossible."""
    session.add(
        Release(
            id=1,
            title="Solace",
            artists="Zephyr",
            year=1996,
            date_added="2026-08-01T10:00:00-07:00",
        )
    )
    session.add(
        Release(
            id=2,
            title="Blue Note",
            artists="Aaliyah",
            year=2024,
            date_added="2026-06-15T10:00:00-07:00",
        )
    )
    session.add(
        Release(
            id=3,
            title="Fabric",
            artists="Marlow",
            year=2010,
            date_added="2026-07-20T10:00:00-07:00",
        )
    )
    session.commit()


def ids(releases):
    return [r.id for r in releases]


def results_of(page):
    """Just the results region.

    Every artist in the collection also appears in the filter dropdown, so
    asserting order against the whole page passes whatever the results say.
    """
    return page.split('id="results"', 1)[1]


# --- the orders themselves ------------------------------------------------


def test_date_added_is_newest_first(session):
    seed(session)

    assert ids(browse_releases(session, sort="date_added")) == [1, 3, 2]


def test_artist_is_alphabetical(session):
    seed(session)

    assert ids(browse_releases(session, sort="artist")) == [2, 3, 1]


def test_release_date_is_newest_first(session):
    seed(session)

    assert ids(browse_releases(session, sort="release_date")) == [2, 3, 1]


def test_the_default_is_date_added(session):
    seed(session)

    assert DEFAULT_SORT == "date_added"
    assert ids(browse_releases(session)) == ids(
        browse_releases(session, sort="date_added")
    )


# --- records that predate the column --------------------------------------


def test_releases_with_no_date_added_sort_last(session):
    """Anything synced before date_added existed is NULL until a re-sync.
    SQLite sorts NULL lowest, so newest-first drops them to the bottom rather
    than floating them to the top."""
    seed(session)
    session.add(Release(id=4, title="Older Sync", artists="Aardvark", date_added=None))
    session.commit()

    assert ids(browse_releases(session, sort="date_added"))[-1] == 4


def test_releases_with_no_year_sort_last_by_release_date(session):
    seed(session)
    session.add(Release(id=4, title="No Year", artists="Aardvark", year=None))
    session.commit()

    assert ids(browse_releases(session, sort="release_date"))[-1] == 4


def test_ties_fall_back_to_artist_and_title(session):
    """Two records bought the same day shouldn't come out in row-id order."""
    same_day = "2026-05-05T09:00:00-07:00"
    session.add(Release(id=10, title="Zed", artists="Zzz", date_added=same_day))
    session.add(Release(id=11, title="Apple", artists="Aaa", date_added=same_day))
    session.commit()

    assert ids(browse_releases(session, sort="date_added")) == [11, 10]


# --- parsing --------------------------------------------------------------


@pytest.mark.parametrize("value", [v for v, _ in SORT_OPTIONS])
def test_every_offered_sort_is_accepted(value):
    assert parse_filters(sort=value)["sort"] == value


@pytest.mark.parametrize("junk", ["", "   ", "bogus", "date_added; DROP TABLE release"])
def test_an_unrecognised_sort_falls_back_to_the_default(junk):
    """Sort arrives from a URL, which is editable — it must not 500."""
    assert parse_filters(sort=junk)["sort"] == DEFAULT_SORT


# --- through the routes ---------------------------------------------------


def test_search_applies_the_sort_to_the_release_list(session, client):
    seed(session)

    text = client.get("/search", params={"sort": "artist"}).text

    assert text.index("Aaliyah") < text.index("Marlow") < text.index("Zephyr")


def test_search_defaults_to_recently_added(session, client):
    seed(session)

    text = client.get("/search").text

    assert text.index("Zephyr") < text.index("Marlow") < text.index("Aaliyah")


def test_sort_applies_to_track_results_too(session, client):
    seed(session)
    for release_id, title in [(1, "Zephyr Track"), (2, "Aaliyah Track")]:
        track = Track(release_id=release_id, position="A1", title=title)
        session.add(track)
        session.commit()
        session.refresh(track)
        session.add(BpmKeyData(track_id=track.id, bpm=130.0, bpm_source="manual"))
    session.commit()

    text = client.get("/search", params={"q": "Track", "sort": "artist"}).text

    assert text.index("Aaliyah Track") < text.index("Zephyr Track")


def test_vinyl_page_renders_the_sort_control_set_to_match_the_url(session, client):
    seed(session)

    page = client.get("/vinyl", params={"sort": "artist"}).text
    text = results_of(page)

    assert '<option value="artist" selected>' in page
    assert text.index("Aaliyah") < text.index("Zephyr")


def test_vinyl_page_marks_the_default_for_the_url_tidying_in_filters_js(session, client):
    """filters.js keeps a control sitting at its default out of the URL, and
    reads that default off the element."""
    seed(session)

    text = client.get("/vinyl").text

    assert 'data-default="{}"'.format(DEFAULT_SORT) in text
    assert '<option value="{}" selected>'.format(DEFAULT_SORT) in text


def test_sort_survives_alongside_the_other_filters(session, client):
    seed(session)

    resp = client.get("/vinyl", params={"sort": "release_date", "year": "2024"})
    results = results_of(resp.text)

    assert resp.status_code == 200
    assert "Aaliyah" in results
    assert "Zephyr" not in results
    assert '<option value="release_date" selected>' in resp.text
