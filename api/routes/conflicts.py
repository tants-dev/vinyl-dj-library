"""Review queue for BPM/key values an automated source disputes.

Enrichment never overwrites something entered by hand (ADR-012). When a
source disagrees with a manual value the proposal lands here instead of being
applied or discarded, so the call stays with the person who counted the
record.
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlmodel import Session, func, select

from db.models import BpmKeyConflict, BpmKeyData, Track
from db.session import get_session
from enrich.camelot import parse_key

router = APIRouter()


def open_conflict_count(session: Session) -> int:
    """Used by the vinyl page's status bar as well as this one."""
    return session.exec(
        select(func.count())
        .select_from(BpmKeyConflict)
        .where(BpmKeyConflict.status == "open")
    ).one()


def _open_conflicts(session: Session) -> List[dict]:
    conflicts = session.exec(
        select(BpmKeyConflict)
        .where(BpmKeyConflict.status == "open")
        .order_by(BpmKeyConflict.detected_at)
    ).all()

    rows = []
    for conflict in conflicts:
        track = session.get(Track, conflict.track_id)
        if not track:
            continue
        release = track.release
        rows.append(
            {
                "conflict": conflict,
                "track": track,
                "release": release,
                "artists": track.artists or (release.artists if release else ""),
            }
        )
    return rows


@router.get("/conflicts", response_class=HTMLResponse)
def conflicts_index(request: Request, session: Session = Depends(get_session)):
    return request.app.state.templates.TemplateResponse(
        request, "conflicts.html", {"conflicts": _open_conflicts(session)}
    )


def _resolve(session: Session, conflict_id: int, accept: bool) -> BpmKeyConflict:
    conflict = session.get(BpmKeyConflict, conflict_id)
    if not conflict:
        raise HTTPException(status_code=404, detail="Conflict not found")

    if accept:
        data = session.get(BpmKeyData, conflict.track_id)
        if not data:
            raise HTTPException(status_code=404, detail="Track has no BPM/key row")
        if conflict.field == "bpm":
            data.bpm = float(conflict.proposed_value)
            data.bpm_source = conflict.proposed_source
        else:
            key, camelot_key = parse_key(conflict.proposed_value)
            data.key = key
            data.camelot_key = camelot_key
            data.key_source = conflict.proposed_source
        session.add(data)

    conflict.status = "accepted" if accept else "rejected"
    session.add(conflict)
    session.commit()
    return conflict


@router.post("/conflicts/{conflict_id}/accept", response_class=HTMLResponse)
def accept_conflict(
    conflict_id: int, request: Request, session: Session = Depends(get_session)
):
    _resolve(session, conflict_id, accept=True)
    # An empty body swaps the row out of the list it was rendered into.
    return HTMLResponse("")


@router.post("/conflicts/{conflict_id}/reject", response_class=HTMLResponse)
def reject_conflict(
    conflict_id: int, request: Request, session: Session = Depends(get_session)
):
    _resolve(session, conflict_id, accept=False)
    return HTMLResponse("")
