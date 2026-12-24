import pytest
from sqlmodel import select

from db.models import BpmKeyData, Release, Track


def make_track(session):
    session.add(Release(id=1, title="Test Release", artists="Test Artist"))
    session.commit()
    track = Track(release_id=1, position="A1", title="Test Track")
    session.add(track)
    session.commit()
    session.refresh(track)
    return track


def test_patch_creates_bpm_key_when_none_exists(session, client):
    track = make_track(session)

    resp = client.patch(
        f"/track/{track.id}/bpm-key", json={"bpm": 128.0, "key": "A minor"}
    )

    assert resp.status_code == 200
    assert resp.json() == {
        "track_id": track.id,
        "bpm": 128.0,
        "key": "A minor",
        "camelot_key": "8A",
        "bpm_source": "manual",
        "key_source": "manual",
    }

    stored = session.get(BpmKeyData, track.id)
    assert stored.bpm == 128.0
    assert stored.key == "A minor"
    assert stored.camelot_key == "8A"
    assert stored.bpm_source == "manual"
    assert stored.key_source == "manual"


def test_patch_updates_existing_row_instead_of_duplicating(session, client):
    track = make_track(session)
    session.add(
        BpmKeyData(
            track_id=track.id,
            bpm=120.0,
            key="C major",
            camelot_key="8B",
            bpm_source="getsongbpm",
            key_source="getsongbpm",
        )
    )
    session.commit()

    resp = client.patch(
        f"/track/{track.id}/bpm-key", json={"bpm": 130.5, "key": "G major"}
    )
    assert resp.status_code == 200

    rows = session.exec(
        select(BpmKeyData).where(BpmKeyData.track_id == track.id)
    ).all()
    assert len(rows) == 1

    stored = session.get(BpmKeyData, track.id)
    assert stored.bpm == 130.5
    assert stored.key == "G major"
    assert stored.camelot_key == "9B"
    assert stored.bpm_source == "manual"
    assert stored.key_source == "manual"


def test_patch_unknown_track_returns_404(session, client):
    resp = client.patch("/track/9999/bpm-key", json={"bpm": 128.0, "key": "A minor"})
    assert resp.status_code == 404


def test_patch_with_unrecognized_key_is_rejected(session, client):
    """Storing the raw string is how unconverted Camelot codes got into the
    `key` column originally — nothing unparseable gets in now."""
    track = make_track(session)
    resp = client.patch(
        f"/track/{track.id}/bpm-key", json={"bpm": 128.0, "key": "not a real key"}
    )

    assert resp.status_code == 400
    assert session.get(BpmKeyData, track.id) is None


def test_patch_with_explicit_source_stores_that_source(session, client):
    track = make_track(session)

    resp = client.patch(
        f"/track/{track.id}/bpm-key",
        json={"bpm": 130.0, "key": "A minor", "source": "local_analysis"},
    )

    assert resp.status_code == 200
    assert resp.json()["bpm_source"] == "local_analysis"

    stored = session.get(BpmKeyData, track.id)
    assert stored.bpm_source == "local_analysis"
    assert stored.key_source == "local_analysis"


def test_patch_source_defaults_to_manual_when_omitted(session, client):
    track = make_track(session)
    resp = client.patch(f"/track/{track.id}/bpm-key", json={"bpm": 128.0, "key": "A minor"})
    assert resp.json()["bpm_source"] == "manual"
    assert session.get(BpmKeyData, track.id).bpm_source == "manual"


def test_patch_from_htmx_returns_html_partial_not_json(session, client):
    track = make_track(session)

    resp = client.patch(
        f"/track/{track.id}/bpm-key",
        json={"bpm": 128.0, "key": "A minor"},
        headers={"HX-Request": "true"},
    )

    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "128" in resp.text
    assert "8A" in resp.text
    assert f'id="bpm-key-{track.id}"' in resp.text
    assert "manual" in resp.text


# --- Partial saves --------------------------------------------------------
#
# The form used to mark both fields `required` and the endpoint overwrote
# both on every save, so a record whose BPM you'd counted but whose key you
# hadn't worked out couldn't be saved at all.


def test_bpm_can_be_saved_without_a_key(session, client):
    track = make_track(session)

    resp = client.patch(f"/track/{track.id}/bpm-key", json={"bpm": 128.0})

    assert resp.status_code == 200
    stored = session.get(BpmKeyData, track.id)
    assert stored.bpm == 128.0
    assert stored.bpm_source == "manual"
    assert stored.key is None
    assert stored.key_source is None


def test_key_can_be_saved_without_a_bpm(session, client):
    track = make_track(session)

    resp = client.patch(f"/track/{track.id}/bpm-key", json={"key": "3A"})

    assert resp.status_code == 200
    stored = session.get(BpmKeyData, track.id)
    assert (stored.key, stored.camelot_key) == ("Bb minor", "3A")
    assert stored.key_source == "manual"
    assert stored.bpm is None
    assert stored.bpm_source is None


def test_saving_only_a_bpm_leaves_an_existing_key_untouched(session, client):
    """The mixed case: a key that came from a sync, a BPM counted by hand."""
    track = make_track(session)
    session.add(
        BpmKeyData(
            track_id=track.id,
            key="C major",
            camelot_key="8B",
            key_source="getsongbpm",
        )
    )
    session.commit()

    client.patch(f"/track/{track.id}/bpm-key", json={"bpm": 128.0})

    session.expire_all()
    stored = session.get(BpmKeyData, track.id)
    assert (stored.bpm, stored.bpm_source) == (128.0, "manual")
    assert (stored.key, stored.camelot_key) == ("C major", "8B")
    assert stored.key_source == "getsongbpm"


def test_saving_only_a_key_leaves_an_existing_bpm_untouched(session, client):
    track = make_track(session)
    session.add(BpmKeyData(track_id=track.id, bpm=140.0, bpm_source="local_analysis"))
    session.commit()

    client.patch(f"/track/{track.id}/bpm-key", json={"key": "6A"})

    session.expire_all()
    stored = session.get(BpmKeyData, track.id)
    assert (stored.bpm, stored.bpm_source) == (140.0, "local_analysis")
    assert (stored.key, stored.key_source) == ("G minor", "manual")


def test_blank_fields_read_as_omitted_not_as_a_clear(session, client):
    """HTML inputs submit "" for fields left alone, which must not null out
    stored values or fail float parsing."""
    track = make_track(session)
    session.add(
        BpmKeyData(
            track_id=track.id,
            bpm=120.0,
            key="C major",
            camelot_key="8B",
            bpm_source="getsongbpm",
            key_source="getsongbpm",
        )
    )
    session.commit()

    resp = client.patch(f"/track/{track.id}/bpm-key", json={"bpm": "130", "key": ""})

    assert resp.status_code == 200
    session.expire_all()
    stored = session.get(BpmKeyData, track.id)
    assert stored.bpm == 130.0
    assert stored.key == "C major"


def test_saving_with_both_fields_blank_is_rejected(session, client):
    track = make_track(session)

    resp = client.patch(f"/track/{track.id}/bpm-key", json={"bpm": "", "key": ""})

    assert resp.status_code == 400
    assert session.get(BpmKeyData, track.id) is None


def test_key_is_stored_canonically_however_it_is_written(session, client):
    """Whatever notation goes in, one spelling comes out — the select submits
    Camelot codes, the analyze page and API send key names."""
    track = make_track(session)

    client.patch(f"/track/{track.id}/bpm-key", json={"key": "b flat minor"})

    stored = session.get(BpmKeyData, track.id)
    assert (stored.key, stored.camelot_key) == ("Bb minor", "3A")


@pytest.mark.parametrize(
    "sent, bpm_source, key_source",
    [
        ({}, "manual", "manual"),
        ({"source": "local_analysis"}, "local_analysis", "local_analysis"),
        ({"bpm_source": "local_analysis", "key_source": "manual"}, "local_analysis", "manual"),
        ({"bpm_source": "manual", "key_source": "local_analysis"}, "manual", "local_analysis"),
        ({"source": "local_analysis", "key_source": "manual"}, "local_analysis", "manual"),
    ],
    ids=["neither", "shared", "key-corrected", "bpm-corrected", "one-overrides-shared"],
)
def test_patch_can_label_bpm_and_key_separately(session, client, sent, bpm_source, key_source):
    track = make_track(session)
    resp = client.patch(
        f"/track/{track.id}/bpm-key", json={"bpm": 128.0, "key": "9A", **sent}
    )
    assert resp.status_code == 200
    stored = session.get(BpmKeyData, track.id)
    assert (stored.bpm_source, stored.key_source) == (bpm_source, key_source)
