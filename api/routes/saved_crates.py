"""Saved crates: a mix, in playing order with notes between tracks, or a set,
played in any order and listed by BPM. Either can be split into sections.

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
from db.models import (
    SavedCrate,
    SavedCrateNote,
    SavedCrateSection,
    SavedCrateTrack,
    Track,
)
from db.session import get_session

router = APIRouter()

Pair = Tuple[int, int]

_SECTION_FIELD = re.compile(r"^section-(\d+)$")
_PAIR_FIELD = re.compile(r"^pair-(\d+)-(\d+)$")
# (value, label), in the order they're offered. The first is the default.
KINDS = (("mix", "Mix, in order"), ("set", "Set, any order"))
_KIND_VALUES = {value for value, _ in KINDS}
# Offered as a one-press start for a crate with no sections.
STARTER_SECTIONS = ("Openers", "Middle Bridge", "Core", "Drivers", "Closers")
NAME_NEEDED = "A crate needs a name."


# --- Storage ---------------------------------------------------------------


def _places(session: Session, crate_id: int) -> List[SavedCrateTrack]:
    return session.exec(
        select(SavedCrateTrack)
        .where(SavedCrateTrack.crate_id == crate_id)
        .order_by(SavedCrateTrack.position)
    ).all()


def crate_sections(session: Session, crate_id: int) -> List[SavedCrateSection]:
    return session.exec(
        select(SavedCrateSection)
        .where(SavedCrateSection.crate_id == crate_id)
        .order_by(SavedCrateSection.position)
    ).all()


def _by_section(session: Session, crate_id: int) -> Dict[Optional[int], list]:
    """Each section's tracks in order, with those in no section last."""
    groups = {section.id: [] for section in crate_sections(session, crate_id)}
    groups[None] = []
    for place in _places(session, crate_id):
        groups[place.section_id].append(place)
    return groups


def _store(session: Session, groups: Dict[Optional[int], list]) -> None:
    """Save which section each track is in, and number them all in one run."""
    position = 0
    for section_id, places in groups.items():
        for place in places:
            position += 1
            place.section_id = section_id
            place.position = position
            session.add(place)
    session.commit()


def add_track(
    session: Session, crate_id: int, track_id: int, section_id: Optional[int] = None
) -> bool:
    """Add a track at the end of a section, or of the crate. False if the
    crate already holds it."""
    groups = _by_section(session, crate_id)
    if any(p.track_id == track_id for places in groups.values() for p in places):
        return False
    if section_id not in groups:
        section_id = None
    groups[section_id].append(
        SavedCrateTrack(crate_id=crate_id, track_id=track_id, position=0)
    )
    _store(session, groups)
    return True


def _take(groups: Dict[Optional[int], list], track_id: int):
    """Lift a track out: (its place, its section, where it was in that)."""
    for section_id, places in groups.items():
        for at, place in enumerate(places):
            if place.track_id == track_id:
                return places.pop(at), section_id, at
    return None, None, 0


def remove_track(session: Session, crate_id: int, track_id: int) -> None:
    """Take a track out. Its notes stay, in case it goes back in."""
    groups = _by_section(session, crate_id)
    place, _, _ = _take(groups, track_id)
    if place:
        session.delete(place)
        _store(session, groups)


def move_track(session: Session, crate_id: int, track_id: int, by: int) -> None:
    """Move a track one earlier (negative) or later, on into the neighbouring
    section at either end of its own. It never moves out of the last section
    into none, which would look like falling off the end."""
    groups = _by_section(session, crate_id)
    place, section_id, at = _take(groups, track_id)
    if not place:
        return
    order = list(groups)
    here = order.index(section_id)
    if by < 0 and at == 0 and here > 0:
        groups[order[here - 1]].append(place)
    elif by > 0 and at == len(groups[section_id]) and here + 1 < len(order) - 1:
        groups[order[here + 1]].insert(0, place)
    else:
        groups[section_id].insert(max(0, at + (1 if by > 0 else -1)), place)
    _store(session, groups)


def put_in_section(
    session: Session, crate_id: int, track_id: int, section_id: Optional[int]
) -> None:
    """Move a track to the end of a section, or of those in none."""
    groups = _by_section(session, crate_id)
    place, was_in, at = _take(groups, track_id)
    if not place:
        return
    if section_id == was_in or section_id not in groups:
        groups[was_in].insert(at, place)
    else:
        groups[section_id].append(place)
    _store(session, groups)


def add_sections(session: Session, crate_id: int, names: List[str]) -> None:
    count = len(crate_sections(session, crate_id))
    for position, name in enumerate(names, start=count + 1):
        session.add(SavedCrateSection(crate_id=crate_id, name=name, position=position))
    session.commit()
    _store(session, _by_section(session, crate_id))


def move_section(session: Session, crate_id: int, section_id: int, by: int) -> None:
    """Move a section, and the tracks in it, one place earlier or later."""
    sections = crate_sections(session, crate_id)
    moving = next((s for s in sections if s.id == section_id), None)
    if not moving:
        return
    to = min(len(sections) - 1, max(0, sections.index(moving) + (1 if by > 0 else -1)))
    sections.remove(moving)
    sections.insert(to, moving)
    for position, section in enumerate(sections, start=1):
        section.position = position
        session.add(section)
    session.commit()
    _store(session, _by_section(session, crate_id))


def remove_section(session: Session, crate_id: int, section_id: int) -> None:
    """Remove a section. Its tracks stay in the crate, in no section."""
    groups = _by_section(session, crate_id)
    if section_id is None or section_id not in groups:
        return
    groups[None] = groups.pop(section_id) + groups.pop(None)
    _store(session, groups)
    session.delete(session.get(SavedCrateSection, section_id))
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


def crate_groups(session: Session, crate: SavedCrate) -> List[dict]:
    """The crate as it's shown: a group for each section, then one for tracks
    in none if there are any. A set's groups are each listed by BPM, unknown
    ones last, and its tracks have no next one to mix into."""
    rows = {row["track"].id: row for row in crate_tracks(session, crate.id)}
    sections = {section.id: section for section in crate_sections(session, crate.id)}

    def by_bpm(row):
        data = row["track"].bpm_key
        bpm = data.bpm if data else None
        return (not bpm, bpm or 0, row["track"].title.casefold())

    groups = []
    for section_id, places in _by_section(session, crate.id).items():
        shown = [{**rows[p.track_id], "number": p.position} for p in places]
        if crate.kind == "set":
            shown = sorted(
                ({**row, "next": None, "note": None} for row in shown), key=by_bpm
            )
        if section_id is not None or shown:
            groups.append({"section": sections.get(section_id), "rows": shown})

    # Which way each track can still go; see move_track().
    placed = [g for g in groups if g["section"]]
    for group in groups:
        for at, row in enumerate(group["rows"]):
            row["first"] = at == 0 and group is groups[0]
            row["last"] = at == len(group["rows"]) - 1 and (
                not group["section"] or group is placed[-1]
            )
    return groups


def crates_by_release(session: Session) -> Dict[int, int]:
    """How many crates each record is in, for records in at least one. Two
    tracks from a record in the same crate count once."""
    return dict(
        session.exec(
            select(Track.release_id, func.count(SavedCrateTrack.crate_id.distinct()))
            .join(SavedCrateTrack, SavedCrateTrack.track_id == Track.id)
            .group_by(Track.release_id)
        ).all()
    )


def crates_label(count: int) -> str:
    return f"in {count} crate{'s' if count != 1 else ''}" if count else ""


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


def _section_id(value: Optional[str]) -> Optional[int]:
    return int(value) if value and value.isdigit() else None


async def crate_form(request: Request) -> dict:
    """What the edit form holds. Whatever a request leaves out is None or
    empty, and is left alone."""
    form = await request.form()
    notes, sections = {}, {}
    for field, value in form.items():
        pair = _PAIR_FIELD.match(field)
        section = _SECTION_FIELD.match(field)
        if section and value.strip():
            sections[int(section[1])] = value.strip()
        if pair:
            notes[(int(pair[1]), int(pair[2]))] = value
    kind = form.get("kind")
    return {
        "name": form.get("name"),
        "kind": kind if kind in _KIND_VALUES else None,
        "note": form.get("note"),
        "notes": notes,
        "sections": sections,
        # The section picked for the next track added, and for a track moved.
        "add_to": _section_id(form.get("add_to")),
        "form": form,
    }


def _save_form(session: Session, crate: SavedCrate, form: dict) -> bool:
    """Save everything on the form. False if the name was blank, in which case
    the old name stays and the rest is still saved."""
    name = (form["name"] or "").strip()
    if name:
        crate.name = name
    if form["kind"]:
        crate.kind = form["kind"]
    if form["note"] is not None:
        crate.note = form["note"].strip() or None
    session.add(crate)
    for section in crate_sections(session, crate.id):
        section.name = form["sections"].get(section.id, section.name)
        session.add(section)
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


def _say(message: str, **events) -> Dict[str, str]:
    """Headers that show a message on the page (web/static/toast.js), and raise
    any other events."""
    return {"HX-Trigger": json.dumps({"say": message, **events})}


def _render(request: Request, template: str, context: dict, **kwargs) -> HTMLResponse:
    return request.app.state.templates.TemplateResponse(
        request, template, context, **kwargs
    )


def _tracks_context(
    session: Session, crate: SavedCrate, add_to: Optional[int] = None
) -> dict:
    groups = crate_groups(session, crate)
    return {
        "groups": groups,
        "count": sum(len(group["rows"]) for group in groups),
        "sections": crate_sections(session, crate.id),
        "starter": STARTER_SECTIONS,
        "add_to": add_to,
    }


def _crate_page(
    request: Request, session: Session, crate: SavedCrate, editing: bool, error: str = ""
) -> HTMLResponse:
    return _render(
        request,
        "saved_crate.html",
        {
            "crate": crate,
            "created": _created(crate),
            **_tracks_context(session, crate),
            "kinds": KINDS,
            "editing": editing,
            "error": error,
        },
        status_code=400 if error else 200,
    )


def _edited_tracks(
    request: Request,
    session: Session,
    crate: SavedCrate,
    form: dict,
    message: Optional[str] = None,
) -> HTMLResponse:
    return _render(
        request,
        "partials/saved_crate_edited.html",
        {
            "crate": crate,
            **_tracks_context(session, crate, form["add_to"]),
            "editing": True,
        },
        headers=_say(message) if message else None,
    )


def _crates_page(request: Request, session: Session, error: str = "") -> HTMLResponse:
    crates = [{**row, "created": _created(row["crate"])} for row in list_crates(session)]
    return _render(
        request,
        "saved_crates.html",
        {"crates": crates, "kinds": KINDS, "error": error},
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
    crate = SavedCrate(
        name=name,
        kind=form["kind"] or "mix",
        created_at=datetime.now(timezone.utc).isoformat(),
    )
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


@router.post("/crates/{crate_id}/kind", response_class=HTMLResponse)
def change_kind(
    crate_id: int,
    request: Request,
    form: dict = Depends(crate_form),
    session: Session = Depends(get_session),
):
    """Save the form and redraw the tracks, which a mix and a set show
    differently."""
    crate = _crate(session, crate_id)
    _save_form(session, crate, form)
    return _edited_tracks(request, session, crate, form)


@router.post("/crates/{crate_id}/delete")
def delete_crate(crate_id: int, session: Session = Depends(get_session)):
    crate = _crate(session, crate_id)
    session.execute(delete(SavedCrateNote).where(SavedCrateNote.crate_id == crate_id))
    session.execute(delete(SavedCrateTrack).where(SavedCrateTrack.crate_id == crate_id))
    session.execute(
        delete(SavedCrateSection).where(SavedCrateSection.crate_id == crate_id)
    )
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
    added = add_track(session, crate_id, track_id, form["add_to"])
    return _edited_tracks(
        request,
        session,
        crate,
        form,
        f"{track.title} {'added' if added else 'is already here'}",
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
    return _edited_tracks(request, session, crate, form)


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
    return _edited_tracks(request, session, crate, form)


@router.post("/crates/{crate_id}/tracks/{track_id}/section", response_class=HTMLResponse)
def choose_section(
    crate_id: int,
    track_id: int,
    request: Request,
    form: dict = Depends(crate_form),
    session: Session = Depends(get_session),
):
    crate = _crate(session, crate_id)
    _save_form(session, crate, form)
    chosen = _section_id(form["form"].get(f"section-of-{track_id}"))
    put_in_section(session, crate_id, track_id, chosen)
    return _edited_tracks(request, session, crate, form)


@router.post("/crates/{crate_id}/sections", response_class=HTMLResponse)
def create_section(
    crate_id: int,
    request: Request,
    form: dict = Depends(crate_form),
    session: Session = Depends(get_session),
):
    crate = _crate(session, crate_id)
    _save_form(session, crate, form)
    if form["form"].get("starter"):
        names = [] if crate_sections(session, crate_id) else list(STARTER_SECTIONS)
    else:
        names = [form["form"].get("new_section", "").strip()]
    message = None if all(names) else "A section needs a name."
    if names and not message:
        add_sections(session, crate_id, names)
    return _edited_tracks(request, session, crate, form, message)


@router.post("/crates/{crate_id}/sections/{section_id}/move", response_class=HTMLResponse)
def move_crate_section(
    crate_id: int,
    section_id: int,
    by: int,
    request: Request,
    form: dict = Depends(crate_form),
    session: Session = Depends(get_session),
):
    crate = _crate(session, crate_id)
    _save_form(session, crate, form)
    move_section(session, crate_id, section_id, by)
    return _edited_tracks(request, session, crate, form)


@router.post("/crates/{crate_id}/sections/{section_id}/remove", response_class=HTMLResponse)
def remove_crate_section(
    crate_id: int,
    section_id: int,
    request: Request,
    form: dict = Depends(crate_form),
    session: Session = Depends(get_session),
):
    crate = _crate(session, crate_id)
    _save_form(session, crate, form)
    remove_section(session, crate_id, section_id)
    return _edited_tracks(request, session, crate, form)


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
    count = crates_by_release(session)[track.release_id]
    return Response(
        status_code=204,
        headers=_say(
            f"{track.title} {'added to' if added else 'is already in'} {crate.name}",
            crates={"release": track.release_id, "label": crates_label(count)},
        ),
    )
