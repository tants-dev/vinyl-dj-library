"""Enrichment pipeline: fills in the BPM/key a track is still missing.

Tries sources in priority order per docs/DECISIONS.md ADR-003:
Beatport -> GetSongBPM -> (manual local audio analysis is user-triggered,
see enrich/audio_analysis.py, not run automatically by this pipeline).

Two rules govern what it's allowed to write (ADR-012):

- It fills gaps, per field. A track with a BPM you counted yourself but no
  key will have its key filled in and its BPM left alone — the two fields
  carry separate provenance for exactly this reason.
- It never overwrites a manual value. When a source disagrees with one, the
  proposal is parked in `BpmKeyConflict` for review on /conflicts rather than
  being applied or thrown away.
"""

import logging
from datetime import datetime, timezone
from typing import List, Optional

import httpx
from sqlmodel import Session, select

from db.models import BpmKeyConflict, BpmKeyData, Track
from enrich.camelot import parse_key
from enrich.sources import beatport, getsongbpm
from enrich.sources.base import Match

logger = logging.getLogger(__name__)

SOURCES_IN_PRIORITY_ORDER = [beatport, getsongbpm]

# Sources report whole-number BPMs, so anything under this is rounding noise
# rather than a real disagreement worth asking the user about.
BPM_TOLERANCE = 0.5


def _find_match(artist: str, title: str) -> "Match | None":
    for source in SOURCES_IN_PRIORITY_ORDER:
        if not source.is_configured():
            continue
        try:
            match = source.lookup(artist, title)
        except httpx.HTTPError:
            # A network blip or bad response from one source shouldn't abort
            # enrichment for every other track in the batch — log and move
            # on to the next source / track.
            logger.warning(
                "BPM/key lookup failed via %s for %r", source.__name__, title,
                exc_info=True,
            )
            continue
        if match:
            return match
    return None


def _record_conflict(
    session: Session,
    track_id: int,
    field: str,
    existing_value: str,
    existing_source: Optional[str],
    proposed_value: str,
    proposed_source: Optional[str],
) -> None:
    """Park a disagreement for review, unless this exact proposal has been
    seen before.

    Matching on the proposed value regardless of status is what stops a
    rejected proposal reappearing on every subsequent sync.
    """
    already_seen = session.exec(
        select(BpmKeyConflict).where(
            BpmKeyConflict.track_id == track_id,
            BpmKeyConflict.field == field,
            BpmKeyConflict.proposed_value == proposed_value,
        )
    ).first()
    if already_seen:
        return

    session.add(
        BpmKeyConflict(
            track_id=track_id,
            field=field,
            existing_value=existing_value,
            existing_source=existing_source,
            proposed_value=proposed_value,
            proposed_source=proposed_source,
            detected_at=datetime.now(timezone.utc).isoformat(),
        )
    )


def _apply_match(session: Session, data: BpmKeyData, match: Match) -> bool:
    """Fill whichever of `data`'s fields are empty. Returns whether anything
    was written."""
    key, camelot_key = parse_key(match.key)
    changed = False

    if match.bpm is not None:
        if data.bpm is None:
            data.bpm = match.bpm
            data.bpm_source = match.source
            changed = True
        elif (
            data.bpm_source == "manual"
            and abs(data.bpm - match.bpm) > BPM_TOLERANCE
        ):
            _record_conflict(
                session, data.track_id, "bpm",
                f"{data.bpm:g}", data.bpm_source,
                f"{match.bpm:g}", match.source,
            )

    if key is not None:
        if data.key is None:
            data.key = key
            data.camelot_key = camelot_key
            data.key_source = match.source
            changed = True
        elif data.key_source == "manual" and data.camelot_key != camelot_key:
            _record_conflict(
                session, data.track_id, "key",
                data.camelot_key or data.key, data.key_source,
                camelot_key, match.source,
            )

    if changed and data.confidence is None:
        data.confidence = match.confidence
    return changed


def enrich_unmatched_tracks(session: Session) -> int:
    """Run the pipeline over every track missing a BPM, a key, or both.
    Returns the number of tracks that gained a value.
    """
    tracks: List[Track] = session.exec(
        select(Track).where(
            ~Track.bpm_key.has()
            | Track.bpm_key.has(BpmKeyData.bpm.is_(None))
            | Track.bpm_key.has(BpmKeyData.key.is_(None))
        )
    ).all()

    enriched = 0
    for track in tracks:
        # Most vinyl isn't a various-artists compilation, so Track.artists
        # is None and the real credit lives on the release (same fallback
        # api/routes/search.py already uses for display).
        artist = track.artists or (track.release.artists if track.release else "")
        match = _find_match(artist or "", track.title)
        if not match:
            continue

        data = track.bpm_key or BpmKeyData(track_id=track.id)
        if _apply_match(session, data, match):
            session.add(data)
            enriched += 1

    session.commit()
    return enriched
