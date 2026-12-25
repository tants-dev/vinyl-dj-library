from db.models import BpmKeyData, Release, Track


def test_release_detail_shows_tracks(session, client):
    session.add(
        Release(
            id=1,
            title="Test Release",
            artists="Test Artist",
            label="Test Label",
            catalog_number="TL001",
            year=1995,
            format="Vinyl",
            genres="Electronic",
            styles="House",
        )
    )
    session.commit()
    t1 = Track(release_id=1, position="A1", title="Track One")
    t2 = Track(release_id=1, position="A2", title="Track Two")
    session.add(t1)
    session.add(t2)
    session.commit()
    session.refresh(t1)
    session.add(
        BpmKeyData(
            track_id=t1.id,
            bpm=140.0,
            key="F minor",
            camelot_key="4A",
            bpm_source="manual",
            key_source="manual",
        )
    )
    session.commit()

    resp = client.get("/release/1")

    assert resp.status_code == 200
    assert "Test Release" in resp.text
    assert "Track One" in resp.text
    assert "Track Two" in resp.text
    assert "140" in resp.text
    assert "no BPM/key yet" in resp.text  # Track Two has none
    assert "Electronic" in resp.text
    assert "House" in resp.text
    assert "Vinyl" in resp.text


def test_release_detail_has_no_featured_track_block(session, client):
    session.add(Release(id=1, title="Test Release", artists="Test Artist"))
    session.commit()
    session.add(Track(release_id=1, position="A1", title="Track One"))
    session.commit()

    resp = client.get("/release/1")

    assert "featured-track" not in resp.text


def test_release_not_found_returns_404(session, client):
    resp = client.get("/release/9999")
    assert resp.status_code == 404


def test_tracks_are_listed_as_printed_on_the_record(session, client):
    """Sorting positions as text put A10 before A2."""
    session.add(Release(id=77, title="Long Side", artists="A"))
    session.commit()
    for position in ("B1", "A10", "A2", "A1"):
        session.add(Track(release_id=77, position=position, title=f"Tune {position}."))
    session.commit()
    text = client.get("/release/77").text
    places = [text.index(f"&middot; Tune {p}.") for p in ("A1", "A2", "A10", "B1")]
    assert places == sorted(places)
