import httpx

from sqlmodel import select

from db.models import BpmKeyConflict, BpmKeyData, Release, Track
from enrich import pipeline


class _FakeSource:
    __name__ = "fake_source"

    def __init__(self, configured, behavior):
        self._configured = configured
        self._behavior = behavior

    def is_configured(self):
        return self._configured

    def lookup(self, artist, title):
        return self._behavior(artist, title)


def _seed_track(session):
    session.add(Release(id=1, title="R", artists="A"))
    session.commit()
    track = Track(release_id=1, position="A1", title="Some Track")
    session.add(track)
    session.commit()
    session.refresh(track)
    return track


def test_a_failing_source_does_not_abort_the_whole_track(session, monkeypatch):
    track = _seed_track(session)

    def raise_http_error(artist, title):
        raise httpx.HTTPError("boom")

    def succeed(artist, title):
        from enrich.sources.base import Match

        return Match(bpm=128.0, key="A minor", source="fake_source_2")

    failing = _FakeSource(configured=True, behavior=raise_http_error)
    working = _FakeSource(configured=True, behavior=succeed)
    monkeypatch.setattr(pipeline, "SOURCES_IN_PRIORITY_ORDER", [failing, working])

    enriched = pipeline.enrich_unmatched_tracks(session)

    assert enriched == 1
    stored = session.get(BpmKeyData, track.id)
    assert stored.bpm == 128.0
    assert stored.bpm_source == "fake_source_2"
    assert stored.key_source == "fake_source_2"
    assert stored.camelot_key == "8A"


def test_a_failing_source_does_not_crash_when_no_fallback_matches(session, monkeypatch):
    _seed_track(session)

    def raise_http_error(artist, title):
        raise httpx.HTTPError("boom")

    failing = _FakeSource(configured=True, behavior=raise_http_error)
    monkeypatch.setattr(pipeline, "SOURCES_IN_PRIORITY_ORDER", [failing])

    enriched = pipeline.enrich_unmatched_tracks(session)

    assert enriched == 0


def test_no_configured_sources_enriches_nothing(session, monkeypatch):
    _seed_track(session)
    unconfigured = _FakeSource(configured=False, behavior=lambda a, t: None)
    monkeypatch.setattr(pipeline, "SOURCES_IN_PRIORITY_ORDER", [unconfigured])

    assert pipeline.enrich_unmatched_tracks(session) == 0


def test_falls_back_to_release_artist_when_track_has_none(session, monkeypatch):
    # Regression test: most vinyl isn't a various-artists compilation, so
    # Track.artists is None and the real credit only lives on the release
    # (see api/routes/search.py, which already falls back this way for
    # display). The pipeline used to pass an empty string in this case,
    # silently failing every lookup against the real GetSongBPM API even
    # though the artist was known via the release.
    session.add(Release(id=99, title="Some Release", artists="The Real Artist"))
    session.commit()
    track = Track(release_id=99, position="A1", title="Some Track")
    session.add(track)
    session.commit()
    session.refresh(track)

    captured_artist = {}

    def capture(artist, title):
        from enrich.sources.base import Match

        captured_artist["value"] = artist
        return Match(bpm=120.0, key="C major", source="fake_source")

    source = _FakeSource(configured=True, behavior=capture)
    monkeypatch.setattr(pipeline, "SOURCES_IN_PRIORITY_ORDER", [source])

    pipeline.enrich_unmatched_tracks(session)

    assert captured_artist["value"] == "The Real Artist"


def test_skips_tracks_that_already_have_bpm_key_data(session, monkeypatch):
    """The pipeline must not overwrite any existing BpmKeyData row — including
    rows written by local_analysis or a previous enrichment run, not just manual."""
    track = _seed_track(session)
    session.add(BpmKeyData(track_id=track.id, bpm=120.0, key="C major",
                           camelot_key="8B", bpm_source="local_analysis",
                           key_source="local_analysis"))
    session.commit()

    called = {"count": 0}

    def should_not_be_called(artist, title):
        called["count"] += 1

    source = _FakeSource(configured=True, behavior=should_not_be_called)
    monkeypatch.setattr(pipeline, "SOURCES_IN_PRIORITY_ORDER", [source])

    enriched = pipeline.enrich_unmatched_tracks(session)

    assert enriched == 0
    assert called["count"] == 0, "lookup was called for a track that already had data"


def test_uses_track_artist_over_release_artist_when_both_present(session, monkeypatch):
    # Compilation case: a track can have its own distinct artist credit.
    session.add(Release(id=98, title="Various Artists Comp", artists="Various"))
    session.commit()
    track = Track(
        release_id=98, position="A1", title="Some Track", artists="The Track Artist"
    )
    session.add(track)
    session.commit()
    session.refresh(track)

    captured_artist = {}

    def capture(artist, title):
        from enrich.sources.base import Match

        captured_artist["value"] = artist
        return Match(bpm=120.0, key="C major", source="fake_source")

    source = _FakeSource(configured=True, behavior=capture)
    monkeypatch.setattr(pipeline, "SOURCES_IN_PRIORITY_ORDER", [source])

    pipeline.enrich_unmatched_tracks(session)

    assert captured_artist["value"] == "The Track Artist"


# --- Gap filling and conflicts -------------------------------------------
#
# Enrichment used to skip any track that had a BpmKeyData row at all, so a
# track with a hand-counted BPM never got its key filled in. It now works
# field by field, and parks disagreements rather than resolving them itself.


def _fake_match(bpm=None, key=None, source="fake_source"):
    from enrich.sources.base import Match

    return Match(bpm=bpm, key=key, source=source)


def _run_with_match(session, monkeypatch, match):
    source = _FakeSource(configured=True, behavior=lambda artist, title: match)
    monkeypatch.setattr(pipeline, "SOURCES_IN_PRIORITY_ORDER", [source])
    return pipeline.enrich_unmatched_tracks(session)


def test_fills_a_missing_key_on_a_track_with_a_manual_bpm(session, monkeypatch):
    track = _seed_track(session)
    session.add(BpmKeyData(track_id=track.id, bpm=128.0, bpm_source="manual"))
    session.commit()

    enriched = _run_with_match(
        session, monkeypatch, _fake_match(bpm=128.0, key="A minor")
    )

    assert enriched == 1
    session.expire_all()
    stored = session.get(BpmKeyData, track.id)
    assert (stored.key, stored.camelot_key) == ("A minor", "8A")
    assert stored.key_source == "fake_source"
    # The hand-counted BPM and its provenance are untouched.
    assert (stored.bpm, stored.bpm_source) == (128.0, "manual")


def test_fills_a_missing_bpm_on_a_track_with_a_manual_key(session, monkeypatch):
    track = _seed_track(session)
    session.add(
        BpmKeyData(
            track_id=track.id, key="A minor", camelot_key="8A", key_source="manual"
        )
    )
    session.commit()

    _run_with_match(session, monkeypatch, _fake_match(bpm=128.0, key="A minor"))

    session.expire_all()
    stored = session.get(BpmKeyData, track.id)
    assert (stored.bpm, stored.bpm_source) == (128.0, "fake_source")
    assert stored.key_source == "manual"


def test_a_disagreeing_bpm_is_parked_not_applied(session, monkeypatch):
    track = _seed_track(session)
    session.add(BpmKeyData(track_id=track.id, bpm=128.0, bpm_source="manual"))
    session.commit()

    _run_with_match(session, monkeypatch, _fake_match(bpm=64.0, key="A minor"))

    session.expire_all()
    assert session.get(BpmKeyData, track.id).bpm == 128.0

    conflicts = session.exec(select(BpmKeyConflict)).all()
    assert len(conflicts) == 1
    conflict = conflicts[0]
    assert (conflict.field, conflict.status) == ("bpm", "open")
    assert (conflict.existing_value, conflict.proposed_value) == ("128", "64")
    assert (conflict.existing_source, conflict.proposed_source) == (
        "manual",
        "fake_source",
    )


def test_a_disagreeing_key_is_parked_not_applied(session, monkeypatch):
    track = _seed_track(session)
    session.add(
        BpmKeyData(
            track_id=track.id, key="A minor", camelot_key="8A", key_source="manual"
        )
    )
    session.commit()

    _run_with_match(session, monkeypatch, _fake_match(bpm=128.0, key="G minor"))

    session.expire_all()
    assert session.get(BpmKeyData, track.id).camelot_key == "8A"

    conflict = session.exec(select(BpmKeyConflict)).one()
    assert (conflict.field, conflict.existing_value, conflict.proposed_value) == (
        "key",
        "8A",
        "6A",
    )


def test_an_agreeing_value_records_no_conflict(session, monkeypatch):
    track = _seed_track(session)
    session.add(BpmKeyData(track_id=track.id, bpm=128.0, bpm_source="manual"))
    session.commit()

    _run_with_match(session, monkeypatch, _fake_match(bpm=128.0, key="A minor"))

    assert session.exec(select(BpmKeyConflict)).all() == []


def test_a_rounding_difference_is_not_a_conflict(session, monkeypatch):
    track = _seed_track(session)
    session.add(BpmKeyData(track_id=track.id, bpm=128.0, bpm_source="manual"))
    session.commit()

    _run_with_match(session, monkeypatch, _fake_match(bpm=128.4, key="A minor"))

    assert session.exec(select(BpmKeyConflict)).all() == []


def test_an_enharmonic_key_spelling_is_not_a_conflict(session, monkeypatch):
    """"Eb minor" and "D# minor" are the same key written two ways."""
    track = _seed_track(session)
    session.add(
        BpmKeyData(
            track_id=track.id, key="D# minor", camelot_key="2A", key_source="manual"
        )
    )
    session.commit()

    _run_with_match(session, monkeypatch, _fake_match(bpm=128.0, key="Eb minor"))

    assert session.exec(select(BpmKeyConflict)).all() == []


def test_a_non_manual_value_is_left_alone_without_a_conflict(session, monkeypatch):
    """Only your own entries are worth asking about; re-syncing shouldn't
    generate noise about values a database supplied in the first place."""
    track = _seed_track(session)
    session.add(BpmKeyData(track_id=track.id, bpm=128.0, bpm_source="getsongbpm"))
    session.commit()

    _run_with_match(session, monkeypatch, _fake_match(bpm=64.0, key="A minor"))

    session.expire_all()
    assert session.get(BpmKeyData, track.id).bpm == 128.0
    assert session.exec(select(BpmKeyConflict)).all() == []


def test_the_same_disagreement_is_not_recorded_twice(session, monkeypatch):
    """Re-running enrichment must not pile up duplicates of a proposal that's
    already been reviewed or is still waiting."""
    track = _seed_track(session)
    session.add(BpmKeyData(track_id=track.id, bpm=128.0, bpm_source="manual"))
    session.commit()

    match = _fake_match(bpm=64.0, key="A minor")
    _run_with_match(session, monkeypatch, match)
    _run_with_match(session, monkeypatch, match)

    assert len(session.exec(select(BpmKeyConflict)).all()) == 1


def test_a_rejected_proposal_does_not_come_back(session, monkeypatch):
    track = _seed_track(session)
    session.add(BpmKeyData(track_id=track.id, bpm=128.0, bpm_source="manual"))
    session.commit()

    match = _fake_match(bpm=64.0, key="A minor")
    _run_with_match(session, monkeypatch, match)
    session.exec(select(BpmKeyConflict)).one().status = "rejected"
    session.commit()

    _run_with_match(session, monkeypatch, match)

    conflicts = session.exec(select(BpmKeyConflict)).all()
    assert len(conflicts) == 1
    assert conflicts[0].status == "rejected"
