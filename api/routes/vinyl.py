from datetime import datetime

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlmodel import Session, func, select

from db.models import Release, Track
from db.session import get_session
from api.routes.conflicts import open_conflict_count
from api.routes.crate import crate_context, crate_filters
from api.routes.decks import decks_context
from api.routes.search import DEFAULT_SORT

router = APIRouter()


def _format_last_synced(session: Session) -> str:
    raw = session.exec(select(func.max(Release.discogs_synced_at))).one()
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw).strftime("%Y-%m-%d %H:%M UTC")
    except ValueError:
        return raw


@router.get("/vinyl", response_class=HTMLResponse)
def vinyl_index(
    request: Request,
    filters: dict = Depends(crate_filters),
    session: Session = Depends(get_session),
):
    """The vinyl library: search and browse.

    Lived at "/" until Phase T0 moved it here to make room for the landing
    page (see docs/ROADMAP.md Part 2).

    Takes the same filter parameters as /crate so a filtered view has a real
    URL — landing on one renders it already filtered, with the controls set to
    match, rather than resetting to the whole collection.
    """
    return request.app.state.templates.TemplateResponse(
        request,
        "index.html",
        {
            "conflict_count": open_conflict_count(session),
            "default_sort": DEFAULT_SORT,
            **crate_context(session, filters),
            **decks_context(session),
        },
    )


@router.get("/library-status", response_class=HTMLResponse)
def library_status(request: Request, session: Session = Depends(get_session)):
    """What the menu shows under Sync and Enrich, fetched each time it opens."""
    unenriched_count = session.exec(
        select(func.count())
        .select_from(Track)
        .where(~Track.bpm_key.has())
    ).one()
    return request.app.state.templates.TemplateResponse(
        request,
        "partials/library_status.html",
        {
            "last_synced": _format_last_synced(session),
            "unenriched_count": unenriched_count,
        },
    )
