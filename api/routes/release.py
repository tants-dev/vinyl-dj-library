from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlmodel import Session

from db.models import Release
from db.session import get_session
from api.routes.crate import in_playing_order

router = APIRouter()


@router.get("/release/{release_id}", response_class=HTMLResponse)
def release_detail(
    release_id: int, request: Request, session: Session = Depends(get_session)
):
    release = session.get(Release, release_id)
    if not release:
        raise HTTPException(status_code=404, detail="Release not found")

    tracks = in_playing_order(release.tracks)

    return request.app.state.templates.TemplateResponse(
        request,
        "release.html",
        {"release": release, "tracks": tracks, "featured_track": None},
    )
