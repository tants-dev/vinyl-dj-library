from db.models import BpmKeyData, Release, Track


def test_library_status_counts_unenriched_tracks(session, client):
    session.add(Release(id=1, title="R", artists="A"))
    session.commit()
    t1 = Track(release_id=1, position="A1", title="Has BPM")
    t2 = Track(release_id=1, position="A2", title="No BPM")
    session.add(t1)
    session.add(t2)
    session.commit()
    session.refresh(t1)
    session.add(BpmKeyData(track_id=t1.id, bpm=128.0, bpm_source="manual"))
    session.commit()

    resp = client.get("/library-status")

    assert resp.status_code == 200
    assert "1 track(s) need BPM/key" in resp.text


def test_library_status_with_empty_db(session, client):
    resp = client.get("/library-status")
    assert resp.status_code == 200
    assert "0 track(s) need BPM/key" in resp.text


def test_library_status_shows_not_synced_when_no_release_has_a_sync_timestamp(session, client):
    resp = client.get("/library-status")
    assert "Not synced yet" in resp.text


def test_library_status_shows_last_synced_timestamp_from_most_recent_release(session, client):
    # Regression test: last_synced was hardcoded to None, so it
    # always said "Not synced yet" even after a real sync populated
    # Release.discogs_synced_at on every row.
    session.add(
        Release(id=1, title="Old", artists="A", discogs_synced_at="2026-06-20T10:00:00+00:00")
    )
    session.add(
        Release(id=2, title="New", artists="B", discogs_synced_at="2026-06-22T07:15:00+00:00")
    )
    session.commit()

    resp = client.get("/library-status")

    assert "Not synced yet" not in resp.text
    assert "2026-06-22 07:15 UTC" in resp.text


def test_search_form_handles_enter_key_via_htmx_not_native_submit(session, client):
    # Regression test: the #controls form has hx-get but used to declare an
    # explicit hx-trigger that didn't include "submit". That overrides
    # htmx's default form trigger entirely (rather than adding to it), so
    # pressing Enter fell through to a native browser form submission --
    # a full-page GET to "/" (no action= set) that ignores q/year/genre/
    # artist entirely, which looked like the search being cleared. "submit"
    # must be explicitly listed in hx-trigger for htmx to intercept Enter.
    resp = client.get("/vinyl")
    assert 'hx-trigger="input changed delay:200ms from:input[name=\'q\']' in resp.text
    form = resp.text.split('id="controls"')[1]
    assert "submit" in form.split('hx-trigger="')[1].split('"')[0]


def test_sync_and_enrich_buttons_have_loading_feedback(session, client):
    # Sync/enrich can take 60-90s against a real collection with no visual
    # feedback otherwise -- the button just looks frozen. hx-disabled-elt
    # grays the button out and hx-indicator shows a spinner+text while the
    # request is in flight. They live outside the menu, which closes on use.
    resp = client.get("/vinyl")
    assert 'hx-post="/sync"' in resp.text
    assert 'hx-indicator="#sync-spinner"' in resp.text
    assert 'hx-disabled-elt="this"' in resp.text
    assert 'id="sync-spinner"' in resp.text
    assert 'hx-indicator="#enrich-spinner"' in resp.text
    assert 'id="enrich-spinner"' in resp.text
    panel = resp.text.split('class="menu-panel"')[1].split("</details>")[0]
    assert "sync-spinner\" class" not in panel


def test_menu_offers_occasional_actions_on_every_page(session, client):
    for path in ("/", "/vinyl", "/decks", "/tap-bpm", "/conflicts", "/track-id"):
        text = client.get(path).text
        for action in ("/sync", "/enrich", "/shutdown"):
            assert f'hx-post="{action}"' in text, (path, action)


def test_nav_marks_the_current_page_and_only_that(session, client):
    session.add(Release(id=1, title="R", artists="A"))
    session.commit()
    pages = {
        "/": ("home-nav-link", "page"),
        "/vinyl": ("vinyl-nav-link", "page"),
        "/release/1": ("vinyl-nav-link", "true"),
        "/conflicts": ("vinyl-nav-link", "true"),
        "/decks": ("decks-nav-link", "page"),
        "/tap-bpm": ("tap-bpm-nav-link", "page"),
    }
    for path, (link, value) in pages.items():
        nav = client.get(path).text.split('class="site-nav"')[1].split("<details")[0]
        assert nav.count("aria-current") == 1, path
        assert f'class="{link}" aria-current="{value}"' in nav, path


def test_library_links_to_open_conflicts(session, client):
    assert "conflict-count-link" not in client.get("/vinyl").text
