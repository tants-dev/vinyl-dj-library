from typing import List, Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlmodel import Session, select

from db.models import BpmKeyData, Release, Track
from db.session import get_session

router = APIRouter()

# A text search is a "find me this record" query, so a short list is fine. A
# BPM-range browse is digging — you want to see everything in the window.
SEARCH_LIMIT = 50
BROWSE_LIMIT = 200

# Filter names the library page round-trips through the URL, so a filtered
# view survives navigating away and back (see web/static/filters.js).
FILTER_PARAMS = ("q", "year", "genre", "artist", "bpm_min", "bpm_max", "sort")

# (value, label) for the sort dropdown, in the order they're offered.
SORT_OPTIONS = (
    ("date_added", "Recently added"),
    ("artist", "Artist A-Z"),
    ("release_date", "Release date"),
)
DEFAULT_SORT = "date_added"
_SORT_VALUES = {value for value, _ in SORT_OPTIONS}


def parse_filters(
    q: str = "",
    year: str = "",
    genre: str = "",
    artist: str = "",
    bpm_min: str = "",
    bpm_max: str = "",
    sort: str = "",
) -> dict:
    """Normalise raw query-string values into filter arguments.

    Everything arrives as a string — an unselected `<select>` submits "" and
    an empty number input does too, and FastAPI's `Optional[int]` rejects ""
    with a 422 rather than treating it as absent, so the parsing is done here
    instead of in the signature.
    """

    def number(raw):
        try:
            return float(raw.strip()) if raw.strip() else None
        except ValueError:
            return None

    return {
        "q": q.strip(),
        "year": int(year.strip()) if year.strip().lstrip("-").isdigit() else None,
        "genre": genre.strip() or None,
        "artist": artist.strip() or None,
        "bpm_min": number(bpm_min),
        "bpm_max": number(bpm_max),
        # An unknown or absent sort falls back rather than erroring — this
        # arrives from a URL, which anyone can edit.
        "sort": sort.strip() if sort.strip() in _SORT_VALUES else DEFAULT_SORT,
    }


def _apply_release_filters(query, year, genre, artist):
    """Year/genre/artist narrowing, shared by both result shapes."""
    if year:
        query = query.where(Release.year == year)
    if artist:
        query = query.where(Release.artists == artist)
    if genre:
        # genres and styles are comma-joined strings; match against both so that
        # selecting a broad genre ("Electronic") or a specific style ("Techno")
        # both work.
        query = query.where(
            Release.genres.contains(genre) | Release.styles.contains(genre)
        )
    return query


def _sort_order(sort: str) -> list:
    """ORDER BY terms for a sort choice, applied to a query selecting Releases.

    Nothing here needs NULLS LAST: SQLite sorts NULL lowest, so descending
    "newest first" already puts un-backfilled dates and missing years at the
    bottom. Artist/title is the tiebreak everywhere, so equal dates and shared
    years come out in a stable, readable order rather than by row id.
    """
    if sort == "artist":
        return [Release.artists, Release.title]
    if sort == "release_date":
        return [Release.year.desc(), Release.artists, Release.title]
    return [Release.date_added.desc(), Release.artists, Release.title]


def browse_releases(
    session: Session,
    year: Optional[int] = None,
    genre: Optional[str] = None,
    artist: Optional[str] = None,
    sort: str = DEFAULT_SORT,
) -> List[Release]:
    """The default/filtered list of releases shown when there's no search
    query — clicking a row goes to the full release page.
    """
    query = _apply_release_filters(select(Release), year, genre, artist)
    return session.exec(query.order_by(*_sort_order(sort))).all()


def search_tracks(
    session: Session,
    q: Optional[str] = None,
    year: Optional[int] = None,
    genre: Optional[str] = None,
    artist: Optional[str] = None,
    bpm_min: Optional[float] = None,
    bpm_max: Optional[float] = None,
    sort: str = DEFAULT_SORT,
) -> List[dict]:
    """Track-level results, for a text search or a BPM-range dig.

    A BPM range can't be answered with the release list — BPM lives on the
    track, and "what have I got at 140–145?" is a question about tracks, not
    records. So any BPM bound switches the page to track rows.
    """
    has_bpm_filter = bpm_min is not None or bpm_max is not None

    query = (
        select(Track, Release, BpmKeyData)
        .join(Release, Track.release_id == Release.id)
        .join(BpmKeyData, BpmKeyData.track_id == Track.id, isouter=not has_bpm_filter)
    )
    query = _apply_release_filters(query, year, genre, artist)

    if q:
        like = f"%{q}%"
        query = query.where(
            Track.title.ilike(like)
            | Track.artists.ilike(like)
            | Release.title.ilike(like)
            | Release.artists.ilike(like)
            | Release.label.ilike(like)
            | Release.catalog_number.ilike(like)
        )

    if bpm_min is not None:
        query = query.where(BpmKeyData.bpm >= bpm_min)
    if bpm_max is not None:
        query = query.where(BpmKeyData.bpm <= bpm_max)

    # BPM is the tiebreak, not the sort: within one record the tracks read
    # in tempo order, but the chosen sort still decides the running order.
    order = _sort_order(sort) + [BpmKeyData.bpm]
    query = query.order_by(*order)
    query = query.limit(BROWSE_LIMIT if has_bpm_filter else SEARCH_LIMIT)

    return [
        {
            "track_id": track.id,
            "release_id": release.id,
            "release_title": release.title,
            "artists": track.artists or release.artists,
            "position": track.position,
            "title": track.title,
            "duration": track.duration,
            "cover_image_url": release.cover_image_url,
            "bpm": bpm_key.bpm if bpm_key else None,
            "key": bpm_key.key if bpm_key else None,
            "camelot_key": bpm_key.camelot_key if bpm_key else None,
        }
        for track, release, bpm_key in session.exec(query).all()
    ]


def results_context(session: Session, filters: dict) -> dict:
    """Pick the result shape for a set of filters, and render the data for it.

    Returns the partial to include plus its context, so the full page and the
    htmx fragment can't drift apart.
    """
    if filters["q"] or filters["bpm_min"] is not None or filters["bpm_max"] is not None:
        return {
            "results_partial": "partials/results.html",
            "results": search_tracks(session, **filters),
            "query": filters["q"],
            "filters": filters,
        }
    return {
        "results_partial": "partials/release_list.html",
        "releases": browse_releases(
            session,
            year=filters["year"],
            genre=filters["genre"],
            artist=filters["artist"],
            sort=filters["sort"],
        ),
        "filters": filters,
    }


def get_filter_options(session: Session) -> dict:
    """Distinct years/genres/artists actually present in the collection, for
    populating the browse-list filter dropdowns.
    """
    releases = session.exec(select(Release)).all()
    years = sorted({r.year for r in releases if r.year}, reverse=True)
    artists = sorted({r.artists for r in releases if r.artists})
    genre_set = set()
    for r in releases:
        for field in (r.genres, r.styles):
            if field:
                for g in field.split(","):
                    g = g.strip()
                    if g:
                        genre_set.add(g)
    return {"years": years, "genres": sorted(genre_set), "artists": artists}


@router.get("/search", response_class=HTMLResponse)
def search(
    request: Request,
    q: str = "",
    year: str = "",
    genre: str = "",
    artist: str = "",
    bpm_min: str = "",
    bpm_max: str = "",
    sort: str = "",
    session: Session = Depends(get_session),
):
    filters = parse_filters(q, year, genre, artist, bpm_min, bpm_max, sort)
    context = results_context(session, filters)
    return request.app.state.templates.TemplateResponse(
        request, context["results_partial"], context
    )
