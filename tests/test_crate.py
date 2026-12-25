"""The crate: grouping by side, the record query, and the linked pick lists."""

import json
import re

import pytest

from api.routes.crate import crate_context, crate_filters, tracks_by_side
from db.models import BpmKeyData, Release, Track


def tracks(*positions):
    return [Track(id=i, release_id=1, position=p, title=p) for i, p in enumerate(positions, 1)]


def layout(groups):
    return [(g["side"], [row["track"].position for row in g["tracks"]]) for g in groups]


@pytest.mark.parametrize(
    "positions, expected",
    [
        (["A10", "A9", "A1"], [("A", ["A1", "A9", "A10"])]),
        (["B1", "A2", "A1"], [("A", ["A1", "A2"]), ("B", ["B1"])]),
        (["B", "A"], [("A", ["A"]), ("B", ["B"])]),
        (["10", "2", "1"], [(None, ["1", "2", "10"])]),
        (["", "A1"], [("A", ["A1"]), (None, [""])]),
        ([], []),
    ],
    ids=["a10-after-a9", "sides", "bare-sides", "no-sides", "mixed", "empty"],
)
def test_tracks_are_grouped_as_printed(positions, expected):
    assert layout(tracks_by_side(tracks(*positions))) == expected


def seed(session):
    records = [
        # id, title, artist, label, cat, year, genres, styles, added, tracks
        (1, "Night Drive", "Zephyr", "Slump", "SL01", 2023, "Electronic", "House, Techno", "2026-01-01",
         [("A1", "Opener", 131.0), ("A2", "Slow Burn", 120.0), ("B1", "Untimed", None)]),
        (2, "Deep Cuts", "Aaliyah", "Motown", "MT02", 2023, "Electronic", "Deep House", "2026-03-01",
         [("A1", "Drive", 124.0)]),
        (3, "Warehouse", "Marlow", "Slump", "SL03", 1996, "Electronic", "Techno", "2026-02-01",
         [("A1", "Hammer", 145.0), ("B1", "Warehouse", 138.0)]),
        (4, "Songs", "Marlow", None, None, None, "Pop", None, "2025-01-01",
         [("A1", "Ballad", None)]),
    ]
    for id_, title, artist, label, cat, year, genres, styles, added, songs in records:
        session.add(Release(id=id_, title=title, artists=artist, label=label, catalog_number=cat,
                            year=year, genres=genres, styles=styles, date_added=added))
        session.commit()
        for position, name, bpm in songs:
            track = Track(release_id=id_, position=position, title=name)
            session.add(track)
            session.commit()
            session.refresh(track)
            if bpm:
                session.add(BpmKeyData(track_id=track.id, bpm=bpm, bpm_source="manual"))
    session.commit()


def filters(**given):
    lists = {name: given.pop(name, []) for name in ("genre", "artist", "year")}
    return crate_filters(**given, **lists)


def crate(session, **given):
    return crate_context(session, filters(**given))


def ids(context):
    return [r["release"].id for r in context["records"]]


def matching(session, record):
    return {session.get(Track, i).title for i in record["matching"]}


def offered(context, name):
    return {o["value"]: o["count"] for o in context["options"][name]}


# --- which records, and which tracks ---------------------------------------


@pytest.mark.parametrize(
    "given, expected",
    [
        ({}, [2, 3, 1, 4]),
        ({"q": "slump"}, [3, 1]),
        ({"q": "mt02"}, [2]),
        ({"q": "hammer"}, [3]),
        ({"q": "nothing like this"}, []),
        ({"bpm_min": "130", "bpm_max": "145"}, [3, 1]),
        ({"bpm_min": "145", "bpm_max": "145"}, [3]),
        ({"bpm_max": "124"}, [2, 1]),
        ({"q": "drive", "bpm_min": "130"}, [1]),
        ({"genre": ["House"]}, [1]),
        ({"genre": ["House", "Deep House"]}, [2, 1]),
        ({"genre": ["Techno"], "year": ["2023"]}, [1]),
        ({"artist": ["Marlow", "Aaliyah"]}, [2, 3, 4]),
        ({"year": ["1996", "2023"]}, [2, 3, 1]),
        ({"year": ["junk"]}, []),
        ({"sort": "artist"}, [2, 4, 3, 1]),
        ({"sort": "release_date"}, [2, 1, 3, 4]),
        ({"bpm_min": "junk", "genre": ["", " "]}, [2, 3, 1, 4]),
    ],
)
def test_which_records_are_in_the_crate(session, given, expected):
    seed(session)
    assert ids(crate(session, **given)) == expected


def test_a_range_points_out_only_the_tracks_inside_it(session):
    seed(session)
    record = crate(session, bpm_min="130", bpm_max="145", artist=["Zephyr"])["records"][0]
    assert matching(session, record) == {"Opener"}
    assert sum(len(s["tracks"]) for s in record["sides"]) == 3  # the rest stay visible


def test_text_and_range_must_both_fit_the_same_track(session):
    seed(session)
    # "Slow Burn" matches the text at 120, and "Opener" the range: neither both.
    assert ids(crate(session, q="slow burn", bpm_min="130")) == []
    # When the record matches the text, the range alone decides.
    record = crate(session, q="night drive", bpm_min="130")["records"][0]
    assert matching(session, record) == {"Opener"}


def test_a_track_matched_by_name_is_the_one_selected(session):
    seed(session)
    record = crate(session, q="warehouse")["records"][0]
    assert session.get(Track, record["selected"]).title == "Warehouse"  # B1, not A1


def test_a_record_without_a_tracklist_is_still_in_the_crate(session):
    session.add(Release(id=9, title="Bare", artists="Someone"))
    session.commit()
    assert ids(crate(session)) == [9]
    assert ids(crate(session, q="bare")) == [9]
    assert ids(crate(session, bpm_min="1")) == []


# --- linked pick lists -----------------------------------------------------


def test_every_option_is_offered_with_no_filters(session):
    seed(session)
    context = crate(session)
    assert offered(context, "genre") == {
        "Deep House": 1, "Electronic": 3, "House": 1, "Pop": 1, "Techno": 2,
    }
    assert [o["value"] for o in context["options"]["year"]] == ["2023", "1996"]
    assert list(offered(context, "artist")) == ["Aaliyah", "Marlow", "Zephyr"]


def test_lists_narrow_each_other(session):
    seed(session)
    assert offered(crate(session, bpm_min="130", bpm_max="145"), "artist") == {"Marlow": 1, "Zephyr": 1}
    assert offered(crate(session, year=["1996"]), "artist") == {"Marlow": 1}
    assert "Pop" not in offered(crate(session, q="slump"), "genre")


def test_a_list_is_not_narrowed_by_its_own_ticks(session):
    seed(session)
    context = crate(session, genre=["House"])
    assert offered(context, "genre")["Techno"] == 2
    assert [o["value"] for o in context["options"]["genre"] if o["ticked"]] == ["House"]


def test_a_ticked_option_with_no_records_stays(session):
    seed(session)
    assert offered(crate(session, genre=["Pop"], year=["1996"]), "genre")["Pop"] == 0


@pytest.mark.parametrize(
    "given", [{}, {"bpm_min": "125"}, {"q": "slump"}, {"year": ["2023"]}, {"artist": ["Marlow"]}]
)
def test_each_count_is_the_crate_it_produces(session, given):
    seed(session)
    for name, options in crate(session, **given)["options"].items():
        for option in options:
            only = crate(session, **{**given, name: [option["value"]]})
            assert len(only["records"]) == option["count"], (name, option)


# --- through the routes ----------------------------------------------------


@pytest.mark.parametrize(
    "query", ["", "?q=slump", "?bpm_min=130&bpm_max=145", "?genre=House&genre=Deep+House&sort=artist", "?q=zzz"]
)
def test_the_page_and_the_fragment_give_the_same_crate(session, client, query):
    seed(session)
    fragment = client.get("/crate" + query)
    assert fragment.status_code == 200
    assert fragment.text.strip() in client.get("/vinyl" + query).text


def test_an_unknown_parameter_is_ignored(session, client):
    """filters.js keeps the front record in the URL as record=."""
    seed(session)
    assert client.get("/vinyl?record=3").status_code == 200


def test_blank_filters_are_no_filter(session, client):
    seed(session)
    text = client.get("/crate?q=&bpm_min=&bpm_max=&genre=&artist=&year=&sort=").text
    assert text.count('class="about"') == 4


def test_the_controls_match_the_url(session, client):
    seed(session)
    text = client.get("/vinyl?q=Night&bpm_min=130&genre=House&sort=artist").text
    assert 'value="Night"' in text
    assert 'value="130"' in text
    assert '<option value="artist" selected>' in text
    options = json.loads(re.search(r'id="crate-options">(.*?)</script>', text, re.S).group(1))
    assert [o["value"] for o in options["genre"] if o["ticked"]] == ["House"]


def test_only_the_first_record_starts_visible(session, client):
    seed(session)
    text = client.get("/vinyl").text
    abouts = re.findall(r'class="about" data-release="(\d+)" (hidden)?', text)
    assert abouts == [("2", ""), ("3", "hidden"), ("1", "hidden"), ("4", "hidden")]
    assert "1 of 4" in text


def test_tracks_are_only_marked_when_text_or_bpm_is_set(session, client):
    seed(session)
    assert "crate-quiet" not in client.get("/crate?genre=House").text
    text = client.get("/crate?bpm_min=130&artist=Zephyr").text
    assert text.count("crate-hit") == 1 and text.count("crate-quiet") == 2


def test_long_records_offer_one_side_at_a_time(session, client):
    session.add(Release(id=1, title="Nine", artists="A"))
    session.add(Release(id=2, title="Nine, no sides", artists="B"))
    session.commit()
    for n in range(1, 10):
        session.add(Track(release_id=1, position=f"{'A' if n < 5 else 'B'}{n}", title=str(n)))
        session.add(Track(release_id=2, position=str(n), title=str(n)))
    session.commit()
    assert client.get("/crate?artist=A").text.count("data-turn") == 2
    assert client.get("/crate?artist=B").text.count("data-turn") == 0


def test_an_empty_crate_says_why(session, client):
    assert "The crate is empty" in client.get("/vinyl").text
    seed(session)
    text = client.get("/crate?q=zzz").text
    assert "Nothing in the crate matches that" in text and "clearFilters()" in text


def test_titles_cannot_break_out_of_the_page(session, client):
    session.add(Release(id=1, title="<b>x", artists="</script><img src=x>", genres="A"))
    session.commit()
    text = client.get("/crate").text
    assert "<b>x" not in text and "</script><img" not in text


def test_the_keys_are_listed_on_the_page(session, client):
    text = client.get("/vinyl").text
    listed = text.split('<dialog id="keys"')[1].split("</dialog>")[0]
    for key in ("&larr;", "&uarr;", "1", "2", "D", "/", "?"):
        assert f"<kbd>{key}</kbd>" in listed
    assert 'id="keys"' not in client.get("/decks").text
