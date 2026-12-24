from sqlmodel import select

from db.models import BpmKeyConflict, BpmKeyData, Release, Track


def seed_conflict(session, field="bpm", existing="128", proposed="64"):
    session.add(Release(id=1, title="Test Release", artists="Test Artist"))
    session.commit()
    track = Track(release_id=1, position="A1", title="Test Track")
    session.add(track)
    session.commit()
    session.refresh(track)

    if field == "bpm":
        session.add(
            BpmKeyData(track_id=track.id, bpm=float(existing), bpm_source="manual")
        )
    else:
        session.add(
            BpmKeyData(
                track_id=track.id,
                key="A minor",
                camelot_key=existing,
                key_source="manual",
            )
        )
    conflict = BpmKeyConflict(
        track_id=track.id,
        field=field,
        existing_value=existing,
        existing_source="manual",
        proposed_value=proposed,
        proposed_source="getsongbpm",
        detected_at="2026-08-19T12:00:00+00:00",
    )
    session.add(conflict)
    session.commit()
    session.refresh(conflict)
    return track, conflict


def test_page_lists_open_conflicts(session, client):
    track, conflict = seed_conflict(session)

    resp = client.get("/conflicts")

    assert resp.status_code == 200
    assert "Test Track" in resp.text
    assert "128" in resp.text
    assert "64" in resp.text


def test_page_is_empty_when_nothing_is_in_dispute(session, client):
    resp = client.get("/conflicts")

    assert resp.status_code == 200
    assert "Nothing in dispute" in resp.text


def test_accepting_writes_the_proposed_bpm_through(session, client):
    track, conflict = seed_conflict(session)

    resp = client.post(f"/conflicts/{conflict.id}/accept")

    assert resp.status_code == 200
    session.expire_all()
    stored = session.get(BpmKeyData, track.id)
    assert stored.bpm == 64.0
    assert stored.bpm_source == "getsongbpm"
    assert session.get(BpmKeyConflict, conflict.id).status == "accepted"


def test_accepting_a_key_stores_it_canonically(session, client):
    """Conflicts hold Camelot codes; the key column holds key names."""
    track, conflict = seed_conflict(session, field="key", existing="8A", proposed="6A")

    client.post(f"/conflicts/{conflict.id}/accept")

    session.expire_all()
    stored = session.get(BpmKeyData, track.id)
    assert (stored.key, stored.camelot_key) == ("G minor", "6A")
    assert stored.key_source == "getsongbpm"


def test_rejecting_leaves_the_stored_value_alone(session, client):
    track, conflict = seed_conflict(session)

    resp = client.post(f"/conflicts/{conflict.id}/reject")

    assert resp.status_code == 200
    session.expire_all()
    assert session.get(BpmKeyData, track.id).bpm == 128.0
    assert session.get(BpmKeyData, track.id).bpm_source == "manual"
    assert session.get(BpmKeyConflict, conflict.id).status == "rejected"


def test_a_resolved_conflict_drops_off_the_page(session, client):
    track, conflict = seed_conflict(session)
    client.post(f"/conflicts/{conflict.id}/reject")

    assert "Nothing in dispute" in client.get("/conflicts").text


def test_resolving_an_unknown_conflict_returns_404(session, client):
    assert client.post("/conflicts/9999/accept").status_code == 404
    assert client.post("/conflicts/9999/reject").status_code == 404


def test_vinyl_page_links_to_open_conflicts(session, client):
    seed_conflict(session)

    resp = client.get("/vinyl")

    assert "1 conflict" in resp.text
    assert 'href="/conflicts"' in resp.text


def test_vinyl_page_says_nothing_when_there_are_no_conflicts(session, client):
    session.add(Release(id=1, title="R", artists="A"))
    session.commit()

    assert 'href="/conflicts"' not in client.get("/vinyl").text


def test_resolved_conflicts_are_kept_not_deleted(session, client):
    """The pipeline checks past proposals so a rejected one doesn't reappear
    on the next sync — the row has to survive resolution."""
    track, conflict = seed_conflict(session)

    client.post(f"/conflicts/{conflict.id}/reject")

    assert len(session.exec(select(BpmKeyConflict)).all()) == 1
