"""Landing page and cross-navigation (Phase T0).

The vinyl library used to be served at "/". It now lives at "/vinyl" and "/"
is a landing page routing to the two domains, so these tests pin down both
the new front door and the fact that the vinyl side didn't move anywhere else.
"""


def test_home_page_renders(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Vinyl Library" in resp.text
    assert "Track ID" in resp.text


def test_home_page_links_to_both_domains(client):
    resp = client.get("/")
    assert 'href="/vinyl"' in resp.text
    assert 'href="/track-id"' in resp.text


def test_home_page_is_not_the_vinyl_library(client):
    # Regression guard for the T0 split: the search form and filters belong to
    # /vinyl, not to the landing page. Sync is in the menu every page shares.
    resp = client.get("/")
    assert 'hx-get="/search"' not in resp.text
    assert 'id="controls"' not in resp.text


def test_vinyl_route_serves_the_library(client):
    resp = client.get("/vinyl")
    assert resp.status_code == 200
    assert 'hx-get="/search"' in resp.text
    assert 'hx-post="/sync"' in resp.text


def test_track_id_placeholder_renders(client):
    resp = client.get("/track-id")
    assert resp.status_code == 200
    assert "Track ID" in resp.text


def test_every_page_can_get_back_to_home(client):
    for path in ("/vinyl", "/track-id", "/tap-bpm"):
        resp = client.get(path)
        assert resp.status_code == 200, path
        assert 'href="/"' in resp.text, path


def test_nav_offers_both_domains_on_every_page(client):
    for path in ("/", "/vinyl", "/track-id", "/tap-bpm"):
        resp = client.get(path)
        assert 'class="vinyl-nav-link"' in resp.text, path
        assert 'class="home-nav-link"' in resp.text, path


def test_release_page_back_link_returns_to_vinyl_not_home(session, client):
    from db.models import Release, Track

    session.add(Release(id=1, title="R", artists="A"))
    session.commit()
    session.add(Track(release_id=1, position="A1", title="T"))
    session.commit()

    resp = client.get("/release/1")
    assert 'href="/vinyl"' in resp.text
