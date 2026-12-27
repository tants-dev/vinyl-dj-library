"""The crate: every record that fits the filters, with its tracks.

All of them are sent at once and web/static/crate.js shows one at a time, so
flipping never waits on a request. /vinyl renders the same fragment on first
load, through crate_context(), so the two can't drift apart.

Separate from /search, which returns track rows for the Decks page.
"""

from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import selectinload
from sqlmodel import Session, select

from db.models import Release, Track
from db.session import get_session
from api.routes.decks import split_position
from api.routes.saved_crates import crates_by_release, crates_label
from api.routes.search import _sort_order, parse_filters

router = APIRouter()

# Beyond this many tracks, a record shows one side at a time.
LONG_RECORD = 8


def crate_filters(
    q: str = "",
    bpm_min: str = "",
    bpm_max: str = "",
    sort: str = "",
    genre: List[str] = Query([]),
    artist: List[str] = Query([]),
    year: List[str] = Query([]),
) -> dict:
    """The crate's filters, as a FastAPI dependency.

    genre, artist and year repeat (?genre=House&genre=Techno). Years stay as
    text, because they're only ever compared with the options offered.
    """

    def ticked(values):
        return list(dict.fromkeys(v.strip() for v in values if v.strip()))

    single = parse_filters(q=q, bpm_min=bpm_min, bpm_max=bpm_max, sort=sort)
    return {
        **{name: single[name] for name in ("q", "bpm_min", "bpm_max", "sort")},
        "genre": ticked(genre),
        "artist": ticked(artist),
        "year": ticked(year),
    }


def tracks_by_side(tracks: List[Track]) -> List[dict]:
    """Group tracks as they're printed on the record: side, then number, so
    A10 follows A9. Tracks without a side letter share one group, at the end."""
    sides: Dict[Optional[str], list] = {}
    for track in tracks:
        place = split_position(track.position)
        number = int(place["number"]) if place["number"] else None
        sides.setdefault(place["side"], []).append((number, track))

    return [
        {
            "side": side,
            "tracks": [
                {"number": number, "track": track}
                for number, track in sorted(
                    sides[side], key=lambda t: (t[0] or 0, t[1].position, t[1].id)
                )
            ],
        }
        for side in sorted(sides, key=lambda s: (s is None, s or ""))
    ]


def in_playing_order(tracks: List[Track]) -> List[Track]:
    return [row["track"] for side in tracks_by_side(tracks) for row in side["tracks"]]


def _genres(release: Release) -> List[str]:
    """Discogs genres and styles together, as whole names."""
    names = f"{release.genres or ''},{release.styles or ''}".split(",")
    return list(dict.fromkeys(n.strip() for n in names if n.strip()))


# What a record offers to each pick list.
PICK_VALUES = {
    "genre": _genres,
    "artist": lambda release: [release.artists] if release.artists else [],
    "year": lambda release: [str(release.year)] if release.year else [],
}


def _contains(text: str, *fields: Optional[str]) -> bool:
    return any(text in field.casefold() for field in fields if field)


def _in_range(track: Track, low: Optional[float], high: Optional[float]) -> bool:
    if low is None and high is None:
        return True
    bpm = track.bpm_key.bpm if track.bpm_key else None
    if not bpm:
        return False
    return (low is None or bpm >= low) and (high is None or bpm <= high)


def _match(release: Release, filters: dict) -> Optional[dict]:
    """Match a record on search text and BPM. None means it isn't in the crate.

    `selected` prefers a track that matched by its own name, so searching for
    a title lands on it even when the record's name matches too.
    """
    text = filters["q"].casefold()
    low, high = filters["bpm_min"], filters["bpm_max"]
    by_record = not text or _contains(
        text, release.title, release.artists, release.label, release.catalog_number
    )
    sides = tracks_by_side(release.tracks)
    in_range = [
        row["track"]
        for side in sides
        for row in side["tracks"]
        if _in_range(row["track"], low, high)
    ]
    by_name = [t for t in in_range if text and _contains(text, t.title, t.artists)]
    matches = in_range if by_record else by_name

    # A record with no tracklist can still match by name, just not by BPM.
    no_tracklist = not release.tracks and by_record and low is None and high is None
    if not matches and not no_tracklist:
        return None

    return {
        "release": release,
        "sides": sides,
        "long": len(release.tracks) > LONG_RECORD and len(sides) > 1,
        "matching": {t.id for t in matches},
        "selected": (by_name or matches)[0].id if matches else None,
    }


def _picked(release: Release, filters: dict, ignoring: Optional[str] = None) -> bool:
    """Any tick within a list will do; separate lists must all agree."""
    return all(
        not filters[name] or set(filters[name]) & set(values(release))
        for name, values in PICK_VALUES.items()
        if name != ignoring
    )


def _options(found: List[dict], filters: dict) -> Dict[str, list]:
    """What each list offers, and how many records each option would leave.

    Counted under every filter but the list's own. Otherwise ticking House
    would take Techno off the list, and a second choice would be impossible.
    """
    options = {}
    for name, values in PICK_VALUES.items():
        # Ticked options stay, even at 0, so they can always be unticked.
        counts = dict.fromkeys(filters[name], 0)
        for record in found:
            if _picked(record["release"], filters, ignoring=name):
                for value in values(record["release"]):
                    counts[value] = counts.get(value, 0) + 1
        order = sorted(counts, key=str.casefold, reverse=name == "year")
        options[name] = [
            {"value": v, "count": counts[v], "ticked": v in filters[name]}
            for v in order
        ]
    return options


def crate_context(session: Session, filters: dict) -> dict:
    query = (
        select(Release)
        .options(selectinload(Release.tracks).selectinload(Track.bpm_key))
        .order_by(*_sort_order(filters["sort"]))
    )
    matched = (_match(release, filters) for release in session.exec(query).all())
    found = [record for record in matched if record]

    narrowed = bool(
        filters["q"]
        or filters["bpm_min"] is not None
        or filters["bpm_max"] is not None
    )
    saved_in = crates_by_release(session)
    return {
        "records": [
            {**r, "crates": crates_label(saved_in.get(r["release"].id, 0))}
            for r in found
            if _picked(r["release"], filters)
        ],
        "options": _options(found, filters),
        "filters": filters,
        # Whether matching tracks are worth pointing out: with no text or BPM
        # range, every track matches.
        "highlight": narrowed,
        "filtered": narrowed or any(filters[name] for name in PICK_VALUES),
    }


@router.get("/crate", response_class=HTMLResponse)
def crate(
    request: Request,
    filters: dict = Depends(crate_filters),
    session: Session = Depends(get_session),
):
    return request.app.state.templates.TemplateResponse(
        request, "partials/crate.html", crate_context(session, filters)
    )
