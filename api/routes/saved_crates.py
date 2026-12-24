"""Crates kept for a mix: tracks in playing order, with notes between them.

Not the library's crate view, which is api/routes/crate.py. A crate opens for
reading; ?edit=1 shows the controls. While editing, every request carries the
whole form, so moving a track never loses a note that was still being typed.
"""

import json
import re
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import delete, func
from sqlalchemy.dialects.sqlite import insert
from sqlmodel import Session, select

from api.routes.search import search_tracks
from db.models import SavedCrate, SavedCrateNote, SavedCrateTrack, Track
from db.session import get_session

router = APIRouter()

Pair = Tuple[int, int]

_PAIR_FIELD = re.compile(r"^pair-(\d+)-(\d+)$")
NAME_NEEDED = "A crate needs a name."


# --- Storage ---------------------------------------------------------------


def _places(session: Session, crate_id: int) -> List[SavedCrateTrack]:
    return session.exec(
        select(SavedCrateTrack)
        .where(SavedCrateTrack.crate_id == crate_id)
        .order_by(SavedCrateTrack.position)
    ).all()


def add_track(session: Session, crate_id: int, track_id: int) -> bool:
    """Add a track after the last one. False if the crate already holds it."""
    places = _places(session, crate_id)
    if any(place.track_id == track_id for place in places):
        return False
    session.add(
        SavedCrateTrack(crate_id=crate_id, track_id=track_id, position=len(places) + 1)
    )
    session.commit()
    return True


def remove_track(session: Session, crate_id: int, track_id: int) -> None:
    """Take a track out. Its notes stay, in case it goes back in."""
    kept = []
    for place in _places(session, crate_id):
        if place.track_id == track_id:
            session.delete(place)
        else:
            kept.append(place)
    _renumber(session, kept)


def move_track(session: Session, crate_id: int, track_id: int, by: int) -> None:
    """Move a track earlier (negative) or later, stopping at either end."""
    places = _places(session, crate_id)
    moving = next((p for p in places if p.track_id == track_id), None)
    if not moving:
        return
    to = min(len(places) - 1, max(0, places.index(moving) + by))
    places.remove(moving)
    places.insert(to, moving)
    _renumber(session, places)


def _renumber(session: Session, places: List[SavedCrateTrack]) -> None:
    for position, place in enumerate(places, start=1):
        place.position = position
        session.add(place)
    session.commit()


def save_pair_notes(session: Session, crate_id: int, notes: Dict[Pair, str]) -> None:
    """Store the note for each (from, to) pair. A blank one is deleted."""
    held = {place.track_id for place in _places(session, crate_id)}
    for (from_id, to_id), note in notes.items():
        if not {from_id, to_id} <= held:
            continue
        key = {"crate_id": crate_id, "from_track_id": from_id, "to_track_id": to_id}
        if note.strip():
            # An upsert, because leaving a field and pressing Done can save
            # the same note twice at once.
            session.execute(
                insert(SavedCrateNote)
                .values(**key, note=note.strip())
                .on_conflict_do_update(index_elements=list(key), set_={"note": note.strip()})
            )
        else:
            session.execute(delete(SavedCrateNote).filter_by(**key))
    session.commit()


def crate_tracks(session: Session, crate_id: int) -> List[dict]:
    """The crate in playing order, each track with the one after it and the
    note for mixing into it. Notes for pairs that aren't together are simply
    never looked up."""
    tracks = session.exec(
        select(Track)
        .join(SavedCrateTrack, SavedCrateTrack.track_id == Track.id)
        .where(SavedCrateTrack.crate_id == crate_id)
        .order_by(SavedCrateTrack.position)
    ).all()
    notes = {
        (n.from_track_id, n.to_track_id): n.note
        for n in session.exec(
            select(SavedCrateNote).where(SavedCrateNote.crate_id == crate_id)
        ).all()
    }
    return [
        {
            "track": track,
            "next": following,
            "note": notes.get((track.id, following.id)) if following else None,
        }
        for track, following in zip(tracks, [*tracks[1:], None])
    ]


def list_crates(session: Session) -> List[dict]:
    """Every crate with its number of tracks, newest first."""
    rows = session.exec(
        select(SavedCrate, func.count(SavedCrateTrack.track_id))
        .join(SavedCrateTrack, SavedCrateTrack.crate_id == SavedCrate.id, isouter=True)
        .group_by(SavedCrate.id)
        .order_by(SavedCrate.created_at.desc(), SavedCrate.id.desc())
    ).all()
    return [{"crate": crate, "count": count} for crate, count in rows]


# --- Pages -----------------------------------------------------------------


async def crate_form(request: Request) -> dict:
    """What the edit form holds. Whatever a request leaves out is None or
    empty, and is left alone."""
    form = await request.form()
    notes = {}
    for field, value in form.items():
        pair = _PAIR_FIELD.match(field)
        if pair:
            notes[(int(pair[1]), int(pair[2]))] = value
    return {"name": form.get("name"), "note": form.get("note"), "notes": notes}


def _save_form(session: Session, crate: SavedCrate, form: dict) -> bool:
    """Save everything on the form. False if the name was blank, in which case
    the old name stays and the rest is still saved."""
    name = (form["name"] or "").strip()
    if name:
        crate.name = name
    if form["note"] is not None:
        crate.note = form["note"].strip() or None
    session.add(crate)
    session.commit()
    save_pair_notes(session, crate.id, form["notes"])
    return bool(name) or form["name"] is None


def _crate(session: Session, crate_id: int) -> SavedCrate:
    crate = session.get(SavedCrate, crate_id)
    if not crate:
        raise HTTPException(status_code=404, detail="Crate not found")
    return crate


def _track(session: Session, track_id: int) -> Track:
    track = session.get(Track, track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")
    return track


def _created(crate: SavedCrate) -> str:
    """"24 Dec 2026", in local time."""
    day = datetime.fromisoformat(crate.created_at).astimezone()
    return f"{day.day} {day:%b %Y}"


def _say(message: str) -> Dict[str, str]:
    """Headers that show a message on the page (web/static/toast.js)."""
    return {"HX-Trigger": json.dumps({"say": message})}


def _render(request: Request, template: str, context: dict, **kwargs) -> HTMLResponse:
    return request.app.state.templates.TemplateResponse(
        request, template, context, **kwargs
    )


def _crate_page(
    request: Request, session: Session, crate: SavedCrate, editing: bool, error: str = ""
) -> HTMLResponse:
    return _render(
        request,
        "saved_crate.html",
        {
            "crate": crate,
            "created": _created(crate),
            "rows": crate_tracks(session, crate.id),
            "editing": editing,
            "error": error,
        },
        status_code=400 if error else 200,
    )


def _edited_tracks(
    request: Request, session: Session, crate: SavedCrate, message: Optional[str] = None
) -> HTMLResponse:
    return _render(
        request,
        "partials/saved_crate_tracks.html",
        {"crate": crate, "rows": crate_tracks(session, crate.id), "editing": True},
        headers=_say(message) if message else None,
    )


def _crates_page(request: Request, session: Session, error: str = "") -> HTMLResponse:
    crates = [{**row, "created": _created(row["crate"])} for row in list_crates(session)]
    return _render(
        request,
        "saved_crates.html",
        {"crates": crates, "error": error},
        status_code=400 if error else 200,
    )


@router.get("/crates", response_class=HTMLResponse)
def crates_index(request: Request, session: Session = Depends(get_session)):
    return _crates_page(request, session)


@router.post("/crates", response_class=HTMLResponse)
def create_crate(
    request: Request,
    form: dict = Depends(crate_form),
    session: Session = Depends(get_session),
):
    name = (form["name"] or "").strip()
    if not name:
        return _crates_page(request, session, error=NAME_NEEDED)
    crate = SavedCrate(name=name, created_at=datetime.now(timezone.utc).isoformat())
    session.add(crate)
    session.commit()
    return RedirectResponse(f"/crates/{crate.id}?edit=1", status_code=303)


@router.get("/crates/{crate_id}", response_class=HTMLResponse)
def crate_page(
    crate_id: int,
    request: Request,
    edit: bool = False,
    session: Session = Depends(get_session),
):
    return _crate_page(request, session, _crate(session, crate_id), editing=edit)


@router.post("/crates/{crate_id}", response_class=HTMLResponse)
def save_crate(
    crate_id: int,
    request: Request,
    form: dict = Depends(crate_form),
    session: Session = Depends(get_session),
):
    """Save the form: on Done, and by htmx each time a field is left."""
    crate = _crate(session, crate_id)
    named = _save_form(session, crate, form)
    if request.headers.get("hx-request"):
        return Response(status_code=204, headers=None if named else _say(NAME_NEEDED))
    if not named:
        return _crate_page(request, session, crate, editing=True, error=NAME_NEEDED)
    return RedirectResponse(f"/crates/{crate_id}", status_code=303)


@router.post("/crates/{crate_id}/delete")
def delete_crate(crate_id: int, session: Session = Depends(get_session)):
    crate = _crate(session, crate_id)
    session.execute(delete(SavedCrateNote).where(SavedCrateNote.crate_id == crate_id))
    session.execute(delete(SavedCrateTrack).where(SavedCrateTrack.crate_id == crate_id))
    session.delete(crate)
    session.commit()
    return Response(status_code=204, headers={"HX-Redirect": "/crates"})


@router.post("/crates/{crate_id}/tracks/{track_id}", response_class=HTMLResponse)
def add_to_open_crate(
    crate_id: int,
    track_id: int,
    request: Request,
    form: dict = Depends(crate_form),
    session: Session = Depends(get_session),
):
    crate, track = _crate(session, crate_id), _track(session, track_id)
    _save_form(session, crate, form)
    added = add_track(session, crate_id, track_id)
    return _edited_tracks(
        request, session, crate, f"{track.title} {'added' if added else 'is already here'}"
    )


@router.post("/crates/{crate_id}/tracks/{track_id}/move", response_class=HTMLResponse)
def move_in_crate(
    crate_id: int,
    track_id: int,
    by: int,
    request: Request,
    form: dict = Depends(crate_form),
    session: Session = Depends(get_session),
):
    crate = _crate(session, crate_id)
    _save_form(session, crate, form)
    move_track(session, crate_id, track_id, by)
    return _edited_tracks(request, session, crate)


@router.post("/crates/{crate_id}/tracks/{track_id}/remove", response_class=HTMLResponse)
def remove_from_crate(
    crate_id: int,
    track_id: int,
    request: Request,
    form: dict = Depends(crate_form),
    session: Session = Depends(get_session),
):
    crate = _crate(session, crate_id)
    _save_form(session, crate, form)
    remove_track(session, crate_id, track_id)
    return _edited_tracks(request, session, crate)


@router.get("/crates/{crate_id}/search", response_class=HTMLResponse)
def search_for_crate(
    crate_id: int, request: Request, q: str = "", session: Session = Depends(get_session)
):
    crate, q = _crate(session, crate_id), q.strip()
    results = search_tracks(session, q=q) if q else []
    return _render(
        request,
        "partials/saved_crate_search.html",
        {"crate": crate, "results": results, "query": q},
    )


# --- From other pages ------------------------------------------------------


@router.get("/add-to-crate/{track_id}", response_class=HTMLResponse)
def choose_crate(track_id: int, request: Request, session: Session = Depends(get_session)):
    return _render(
        request,
        "partials/choose_crate.html",
        {"track": _track(session, track_id), "crates": list_crates(session)},
    )


@router.post("/add-to-crate/{track_id}/{crate_id}")
def add_from_elsewhere(
    track_id: int, crate_id: int, session: Session = Depends(get_session)
):
    crate, track = _crate(session, crate_id), _track(session, track_id)
    added = add_track(session, crate_id, track_id)
    return Response(
        status_code=204,
        headers=_say(
            f"{track.title} {'added to' if added else 'is already in'} {crate.name}"
        ),
    )
