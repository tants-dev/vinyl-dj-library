"""Local copies of record covers, so pages show them without a connection.

Each cover is one file named after its Discogs release id. The file being
there *is* the record that it was saved, so there's no database column to
fall out of step with the folder (docs/DECISIONS.md ADR-015).
"""

import os
from pathlib import Path
from typing import Optional

import httpx

COVERS_DIR = Path(__file__).resolve().parent.parent / "covers"
USER_AGENT = "vinyl-dj-library/0.1"


def cover_path(release_id: int) -> Path:
    # Discogs serves covers as JPEG.
    return COVERS_DIR / f"{release_id}.jpg"


def cover_src(release_id: int, remote_url: Optional[str]) -> Optional[str]:
    """What to put in an <img src>: the local copy if there is one, else the
    Discogs URL, else None."""
    try:
        saved_at = int(cover_path(release_id).stat().st_mtime)
    except FileNotFoundError:
        return remote_url
    # The version makes the browser drop its copy when a cover is replaced.
    return f"/covers/{release_id}.jpg?v={saved_at}"


def save_cover(
    release_id: int, url: Optional[str], previous_url: Optional[str] = None
) -> bool:
    """Make sure the cover at `url` is saved. Returns whether a local copy
    exists afterwards.

    Never raises for a failed download: a missing cover isn't worth losing a
    sync over, and because nothing is left on disk the next sync tries again.
    """
    path = cover_path(release_id)
    if not url:
        return path.exists()
    if path.exists():
        if url == previous_url:
            return True
        # Out of date. Remove it before downloading, not after: if the
        # download fails, a leftover file would look like a finished one and
        # never be retried.
        path.unlink()

    try:
        resp = httpx.get(
            url, headers={"User-Agent": USER_AGENT}, timeout=15, follow_redirects=True
        )
        resp.raise_for_status()
        if not resp.headers.get("content-type", "").startswith("image/"):
            return False
        path.parent.mkdir(exist_ok=True)
        # Written aside then moved, so an interrupted write can't leave half
        # an image that passes for a saved cover.
        partial = path.with_suffix(".part")
        partial.write_bytes(resp.content)
        os.replace(partial, path)
    except (httpx.HTTPError, httpx.InvalidURL, OSError):
        return False
    return True
