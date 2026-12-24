from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

router = APIRouter()


@router.get("/track-id", response_class=HTMLResponse)
def track_id_index(request: Request):
    """Placeholder for the Track ID domain.

    Phase T0 ships the front door only -- the queue, candidate list and
    review UI arrive in Phase T5 (docs/ROADMAP.md Part 2).
    """
    return request.app.state.templates.TemplateResponse(request, "track_id.html", {})
