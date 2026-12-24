import re

from db.models import BpmKeyData, Release, Track


def _seed(session):
    session.add(
        Release(
            id=1,
            title="Strobe",
            artists="deadmau5",
            label="mau5trap",
            catalog_number="MAU5-001",
            year=2009,
            format="Vinyl",
            genres="Electronic, Progressive House",
            styles="Progressive House",
        )
    )
    session.commit()
    t1 = Track(release_id=1, position="A1", title="Strobe")
    t2 = Track(release_id=1, position="B1", title="Ghosts n Stuff")
    session.add(t1)
    session.add(t2)
    session.commit()
    session.refresh(t1)
    session.add(BpmKeyData(track_id=t1.id, bpm=128.0, key="G# minor", camelot_key="1A",
                            bpm_source="manual", key_source="manual"))
    session.commit()
    return t1, t2


def test_track_detail_shows_featured_track_and_full_release(session, client):
    t1, t2 = _seed(session)

    resp = client.get(f"/track/{t1.id}")

    assert resp.status_code == 200
    assert "featured-track" in resp.text
    assert "Strobe" in resp.text
    assert "128" in resp.text
    # Full release tracklist appears underneath, including the other track.
    assert "Ghosts n Stuff" in resp.text
    assert "Electronic, Progressive House" in resp.text


def test_track_detail_has_manual_entry_form_at_the_top(session, client):
    t1, _ = _seed(session)
    resp = client.get(f"/track/{t1.id}")

    featured_index = resp.text.index("featured-track")
    form_index = resp.text.index("edit-form")
    assert form_index > featured_index
    # The edit form should appear before the "Full release" section heading.
    full_release_index = resp.text.index("Full release")
    assert form_index < full_release_index


def test_track_detail_bpm_key_id_not_duplicated(session, client):
    # The featured track also appears in the full tracklist below; only the
    # featured (editable) instance should carry the DOM id, to avoid an
    # invalid duplicate id and ambiguous htmx hx-target resolution.
    t1, _ = _seed(session)
    resp = client.get(f"/track/{t1.id}")

    assert resp.text.count(f'id="bpm-key-{t1.id}"') == 1


def test_track_detail_no_discogs_metadata_is_clickable(session, client):
    # Discogs metadata (label, year, format, genres, styles) must not be
    # wrapped in <a> tags. The only links allowed are:
    #   - global "Home" nav link (/)
    #   - "← back to library" and the global "Vinyl" nav link (/vinyl)
    #   - global "Crates" nav link (/crates)
    #   - global "Decks" nav link (/decks)
    #   - global "Analyse" nav link (/tap-bpm)
    #   - "Analyse this track" button on the featured track (/tap-bpm?track_id=…)
    #   - tracklist rows linking each track to its own detail page (/track/…)
    t1, t2 = _seed(session)
    resp = client.get(f"/track/{t1.id}")

    anchors = set(re.findall(r'<a\b[^>]*href="([^"]+)"', resp.text))
    expected = {
        "/",                              # global nav (home)
        "/vinyl",                         # back to library + global nav
        "/crates",                        # global nav
        "/decks",                         # global nav
        "/tap-bpm",                       # global nav
        f"/tap-bpm?track_id={t1.id}",    # Analyse this track (featured) + tracklist row
        f"/tap-bpm?track_id={t2.id}",    # Analyse button on tracklist row
        f"/track/{t1.id}",               # featured track row
        f"/track/{t2.id}",               # other tracklist rows
    }
    assert anchors == expected


def test_track_detail_not_found_returns_404(session, client):
    resp = client.get("/track/9999")
    assert resp.status_code == 404


def test_edit_fields_start_closed_with_a_way_in_and_out(session, client):
    t1, _ = _seed(session)
    for path in (f"/track/{t1.id}", "/release/1"):
        text = client.get(path).text
        forms = re.findall(r'<form\s+class="edit-form"\s+(\w+)', text)
        assert forms and set(forms) == {"hidden"}, path
        assert text.count('class="edit-open"') == len(forms), path
        assert text.count('class="edit-cancel"') == len(forms), path


def test_values_say_where_they_came_from(session, client):
    t1, _ = _seed(session)
    data = session.get(BpmKeyData, t1.id)
    data.bpm_source = "local_analysis"
    session.add(data)
    session.commit()

    text = client.get("/release/1").text
    assert '128<span class="source">Analysed</span>' in text
    assert '1A<span class="source">Manual</span>' in text
