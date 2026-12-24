"""Two decks, side by side, for pairing records against each other mid-set.

Deck state lives in the database rather than the browser (ADR-011) so this
page can sit in its own window — on a second screen, or beside the library —
while tracks are loaded into it from wherever you happen to be browsing. The
page polls for changes, so loading a track in the library window shows up
here without touching this one.
"""

import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from sqlmodel import Session, select

from db.models import DeckSlot, Track
from db.session import get_session

router = APIRouter()

DECKS = (1, 2)

# How far a 1210's pitch fader goes, either way. Mirrored by REACH in
# web/static/crate.js.
MAX_PITCH = 8

# "B2" -> side B, track 2. Some positions are a bare side ("A"), and a few
# releases number straight through without a side at all.
_POSITION_PATTERN = re.compile(r"^\s*([A-Za-z]+)?\s*(\d+)?")


class DeckLoad(BaseModel):
    track_id: int


def split_position(position: Optional[str]) -> dict:
    """Split a Discogs track position into the side and number printed on the
    label, which is what you actually look for when cueing up a record."""
    if not position:
        return {"side": None, "number": None}
    match = _POSITION_PATTERN.match(position)
    if not match:
        return {"side": None, "number": None}
    side, number = match.groups()
    return {"side": side.upper() if side else None, "number": number or None}


def pitch_percent(from_bpm: Optional[float], to_bpm: Optional[float]) -> Optional[float]:
    """How far the pitch fader has to move to take `from_bpm` to `to_bpm`.

    The number a 1210's fader is calibrated in, so it's directly actionable:
    122 against 126 gives +3.3. web/static/crate.js has the same sum, for each
    track in the crate against the live deck; change them together.
    """
    if not from_bpm or not to_bpm:
        return None
    return (to_bpm / from_bpm - 1) * 100


def pitch_text(percent: float) -> str:
    """Signed, to one decimal place, and never "-0.0%"."""
    return f"{round(percent, 1) + 0:+.1f}%"


def live_deck(session: Session) -> int:
    """The deck being matched to. Deck 1 until the user says otherwise."""
    second = session.get(DeckSlot, 2)
    return 2 if second and second.live else 1


def _deck_view(session: Session, deck: int) -> dict:
    slot = session.get(DeckSlot, deck)
    track = session.get(Track, slot.track_id) if slot and slot.track_id else None
    if not track:
        return {"deck": deck, "track": None}

    release = track.release
    data = track.bpm_key
    return {
        "deck": deck,
        "track": track,
        "release": release,
        "title": track.title,
        "artists": track.artists or (release.artists if release else ""),
        "release_title": release.title if release else "",
        "cover_image_url": release.cover_image_url if release else None,
        "position": track.position,
        "duration": track.duration,
        "bpm": data.bpm if data else None,
        "camelot_key": (data.camelot_key or data.key) if data else None,
        **split_position(track.position),
    }


def decks_context(session: Session) -> dict:
    left, right = (_deck_view(session, deck) for deck in DECKS)
    live = live_deck(session)
    live_bpm = (left if live == 1 else right).get("bpm")
    for view in (left, right):
        view["live"] = view["deck"] == live
        # The live deck is the one being matched to, so it has nothing to move.
        view["pitch"] = (
            None if view["live"] else pitch_percent(view.get("bpm"), live_bpm)
        )
        view["out_of_reach"] = (
            view["pitch"] is not None and abs(view["pitch"]) > MAX_PITCH
        )
    return {
        "decks": [left, right],
        "live": live,
        "live_bpm": live_bpm,
        "bpm_delta": (
            abs(left["bpm"] - right["bpm"])
            if left.get("bpm") and right.get("bpm")
            else None
        ),
        "pitch_left_to_right": pitch_percent(left.get("bpm"), right.get("bpm")),
        "pitch_right_to_left": pitch_percent(right.get("bpm"), left.get("bpm")),
    }


def _panel(request: Request, session: Session) -> HTMLResponse:
    return request.app.state.templates.TemplateResponse(
        request, "partials/decks_panel.html", decks_context(session)
    )


def _check_deck(deck: int) -> None:
    if deck not in DECKS:
        raise HTTPException(status_code=404, detail="There are only two decks")


@router.get("/decks", response_class=HTMLResponse)
def decks_index(request: Request, session: Session = Depends(get_session)):
    return request.app.state.templates.TemplateResponse(
        request, "decks.html", decks_context(session)
    )


@router.get("/decks/panel", response_class=HTMLResponse)
def decks_panel(request: Request, session: Session = Depends(get_session)):
    """Polled by the decks page so a track loaded from another window appears
    here without a reload."""
    return _panel(request, session)


@router.get("/decks/strip", response_class=HTMLResponse)
def decks_strip(request: Request, session: Session = Depends(get_session)):
    """The same decks, as the strip under the crate. Polled by the library."""
    return request.app.state.templates.TemplateResponse(
        request, "partials/decks_strip.html", decks_context(session)
    )


@router.post("/decks/{deck}/load", response_class=HTMLResponse)
def load_deck(
    deck: int,
    load: DeckLoad,
    request: Request,
    session: Session = Depends(get_session),
):
    _check_deck(deck)
    if not session.get(Track, load.track_id):
        raise HTTPException(status_code=404, detail="Track not found")

    slot = session.get(DeckSlot, deck) or DeckSlot(deck=deck)
    slot.track_id = load.track_id
    slot.loaded_at = datetime.now(timezone.utc).isoformat()
    session.add(slot)
    session.commit()
    return _panel(request, session)


@router.post("/decks/{deck}/clear", response_class=HTMLResponse)
def clear_deck(deck: int, request: Request, session: Session = Depends(get_session)):
    _check_deck(deck)
    slot = session.get(DeckSlot, deck)
    if slot:
        slot.track_id = None
        slot.loaded_at = None
        session.add(slot)
        session.commit()
    return _panel(request, session)


def _slots(session: Session) -> dict:
    """Both slots, made if they've never been used."""
    slots = {slot.deck: slot for slot in session.exec(select(DeckSlot)).all()}
    for deck in DECKS:
        slots.setdefault(deck, DeckSlot(deck=deck))
    return slots


def _set_live(slots: dict, live: int) -> None:
    for deck, slot in slots.items():
        slot.live = deck == live


@router.post("/decks/{deck}/live", response_class=HTMLResponse)
def make_live(deck: int, request: Request, session: Session = Depends(get_session)):
    _check_deck(deck)
    slots = _slots(session)
    _set_live(slots, deck)
    session.add_all(slots.values())
    session.commit()
    return _panel(request, session)


@router.post("/decks/swap", response_class=HTMLResponse)
def swap_decks(request: Request, session: Session = Depends(get_session)):
    slots = _slots(session)
    # The live marker follows the record that's playing.
    _set_live(slots, 2 if live_deck(session) == 1 else 1)

    slots[1].track_id, slots[2].track_id = slots[2].track_id, slots[1].track_id
    slots[1].loaded_at, slots[2].loaded_at = slots[2].loaded_at, slots[1].loaded_at
    session.add_all(slots.values())
    session.commit()
    return _panel(request, session)
