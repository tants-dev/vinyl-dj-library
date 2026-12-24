import httpx
import pytest

from db.models import Release, Track
from sync import covers
from sync.covers import cover_path, cover_src, save_cover

URL = "https://example.com/cover.jpeg"
IMAGE = b"\xff\xd8 pretend jpeg"


def respond(status=200, content=IMAGE, content_type="image/jpeg"):
    return httpx.Response(
        status,
        content=content,
        headers={"content-type": content_type},
        request=httpx.Request("GET", URL),
    )


@pytest.fixture
def downloads(monkeypatch):
    """Record download attempts, answering each with `downloads.reply`."""

    class Downloads(list):
        reply = respond()

    calls = Downloads()

    def fake_get(url, **kwargs):
        calls.append(url)
        if isinstance(calls.reply, Exception):
            raise calls.reply
        return calls.reply

    monkeypatch.setattr(covers.httpx, "get", fake_get)
    return calls


def test_missing_cover_is_downloaded(downloads):
    assert save_cover(1, URL) is True
    assert cover_path(1).read_bytes() == IMAGE


def test_unchanged_cover_is_not_downloaded_again(downloads):
    save_cover(1, URL)
    assert save_cover(1, URL, previous_url=URL) is True
    assert downloads == [URL]


def test_changed_cover_replaces_the_old_one(downloads):
    save_cover(1, URL)
    downloads.reply = respond(content=b"new art")
    assert save_cover(1, URL + "?2", previous_url=URL) is True
    assert cover_path(1).read_bytes() == b"new art"


@pytest.mark.parametrize(
    "reply",
    [
        respond(status=404),
        httpx.ConnectTimeout("too slow"),
        httpx.InvalidURL("nonsense"),
        respond(content=b"<html>", content_type="text/html"),
    ],
    ids=["http-error", "timeout", "bad-url", "not-an-image"],
)
def test_failed_download_leaves_nothing_behind(downloads, reply):
    downloads.reply = reply
    assert save_cover(1, URL) is False
    assert not covers.COVERS_DIR.exists() or not list(covers.COVERS_DIR.iterdir())


def test_failed_replacement_is_retried_next_time(downloads):
    """The new URL is stored even when its download fails, so an old file left
    in place would look up to date and never be fetched again."""
    save_cover(1, URL)
    downloads.reply = respond(status=500)
    new_url = URL + "?2"
    assert save_cover(1, new_url, previous_url=URL) is False

    downloads.reply = respond(content=b"new art")
    assert save_cover(1, new_url, previous_url=new_url) is True
    assert cover_path(1).read_bytes() == b"new art"


def test_release_without_a_cover_downloads_nothing(downloads):
    assert save_cover(1, None) is False
    assert downloads == []


def test_cover_src_prefers_local_then_remote_then_nothing(downloads):
    assert cover_src(1, None) is None
    assert cover_src(1, URL) == URL
    save_cover(1, URL)
    assert cover_src(1, URL).startswith("/covers/1.jpg?v=")


@pytest.mark.parametrize("saved", [True, False], ids=["saved", "not-saved"])
def test_every_page_with_a_cover_uses_the_local_copy(session, client, downloads, saved):
    session.add(Release(id=1, title="Record", artists="Someone", cover_image_url=URL))
    session.commit()
    track = Track(release_id=1, position="A1", title="Tune")
    session.add(track)
    session.commit()
    session.refresh(track)
    client.post("/decks/1/load", json={"track_id": track.id})
    if saved:
        save_cover(1, URL)

    pages = [
        "/vinyl",
        "/search?q=Tune",
        "/release/1",
        f"/track/{track.id}",
        "/decks",
        f"/tap-bpm?track_id={track.id}",
    ]
    for page in pages:
        html = client.get(page).text
        assert ('src="/covers/1.jpg?v=' in html) is saved, page
        assert (f'src="{URL}"' in html) is not saved, page
