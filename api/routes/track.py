from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, field_validator
from sqlmodel import Session

from db.models import BpmKeyData, Track
from db.session import get_session
from api.routes.crate import in_playing_order
from enrich.camelot import parse_key

router = APIRouter()


class BpmKeyUpdate(BaseModel):
    """A partial update: whichever of BPM/key is supplied gets written, and
    the other is left exactly as it was.

    Requiring both at once meant a record whose BPM you'd counted but whose
    key you hadn't worked out couldn't be saved at all. Because a blank field
    now means "leave this alone", there's deliberately no way to *clear* a
    stored value through this endpoint — overwrite it instead.
    """

    bpm: Optional[float] = None
    key: Optional[str] = None
    source: str = "manual"
    # Where each value came from, when they differ: a key corrected by hand
    # after a clip analysis is manual even though its BPM is not. Either falls
    # back to `source`.
    bpm_source: Optional[str] = None
    key_source: Optional[str] = None

    @field_validator("bpm", "key", mode="before")
    @classmethod
    def _blank_means_omitted(cls, value):
        """HTML inputs submit "" for untouched fields, which would otherwise
        fail float parsing rather than reading as "not supplied"."""
        if isinstance(value, str) and not value.strip():
            return None
        return value


@router.get("/track/{track_id}", response_class=HTMLResponse)
def track_detail(track_id: int, request: Request, session: Session = Depends(get_session)):
    track = session.get(Track, track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")

    release = track.release
    tracks = in_playing_order(release.tracks)

    return request.app.state.templates.TemplateResponse(
        request,
        "release.html",
        {"release": release, "tracks": tracks, "featured_track": track},
    )


@router.patch("/track/{track_id}/bpm-key")
def update_bpm_key(
    track_id: int,
    update: BpmKeyUpdate,
    request: Request,
    session: Session = Depends(get_session),
):
    track = session.get(Track, track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")

    if update.bpm is None and update.key is None:
        raise HTTPException(
            status_code=400, detail="Enter a BPM, a key, or both."
        )

    key, camelot_key = parse_key(update.key)
    if update.key is not None and key is None:
        # Storing whatever was typed is how unconverted Camelot codes ended up
        # in the `key` column in the first place (ADR-009); reject instead.
        raise HTTPException(
            status_code=400, detail=f"Couldn't read {update.key!r} as a musical key."
        )

    data = session.get(BpmKeyData, track_id)
    if not data:
        data = BpmKeyData(track_id=track_id)

    if update.bpm is not None:
        data.bpm = update.bpm
        data.bpm_source = update.bpm_source or update.source
    if key is not None:
        data.key = key
        data.camelot_key = camelot_key
        data.key_source = update.key_source or update.source

    session.add(data)
    session.commit()

    if request.headers.get("hx-request"):
        session.refresh(track)
        return request.app.state.templates.TemplateResponse(
            request, "partials/bpm_key_cell.html", {"track": track}
        )

    session.refresh(data)
    return {
        "track_id": track_id,
        "bpm": data.bpm,
        "key": data.key,
        "camelot_key": data.camelot_key,
        "bpm_source": data.bpm_source,
        "key_source": data.key_source,
    }
