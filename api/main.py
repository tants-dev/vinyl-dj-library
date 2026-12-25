from contextlib import asynccontextmanager
from pathlib import Path
import time

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from db.session import init_db
from api.routes.decks import pitch_text
from api.routes.search import SORT_OPTIONS
from enrich.camelot import KEY_OPTIONS
from sync.covers import COVERS_DIR, cover_src
from api.routes import (
    analyze,
    conflicts,
    crate,
    decks,
    enrich,
    release,
    saved_crates,
    search,
    sync,
    system,
    tap_bpm,
    track,
    track_id,
    vinyl,
)

load_dotenv()

# How each stored source reads in the UI.
SOURCE_LABELS = {
    "getsongbpm": "GetSongBPM",
    "local_analysis": "Analysed",
    "manual": "Manual",
    "beatport": "Beatport",
}


def source_label(source: str) -> str:
    return SOURCE_LABELS.get(source, source)


WEB_DIR = Path(__file__).resolve().parent.parent / "web"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="DJ", lifespan=lifespan)
app.state.templates = Jinja2Templates(directory=str(WEB_DIR / "templates"))
app.state.templates.env.globals["startup_ts"] = int(time.time())
# Every template that renders a BPM/key edit form needs these, so they go
# in as a global rather than being threaded through each route context.
app.state.templates.env.globals["key_options"] = KEY_OPTIONS
app.state.templates.env.globals["sort_options"] = SORT_OPTIONS
app.state.templates.env.globals["source_label"] = source_label
app.state.templates.env.globals["pitch_text"] = pitch_text
app.state.templates.env.globals["cover_src"] = cover_src
app.mount("/static", StaticFiles(directory=str(WEB_DIR / "static")), name="static")
COVERS_DIR.mkdir(exist_ok=True)
app.mount("/covers", StaticFiles(directory=str(COVERS_DIR)), name="covers")

app.include_router(vinyl.router)
app.include_router(crate.router)
app.include_router(saved_crates.router)
app.include_router(conflicts.router)
app.include_router(decks.router)
app.include_router(track_id.router)
app.include_router(analyze.router)
app.include_router(search.router)
app.include_router(release.router)
app.include_router(sync.router)
app.include_router(enrich.router)
app.include_router(track.router)
app.include_router(system.router)
app.include_router(tap_bpm.router)


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    """Landing page -- the front door to both domains."""
    return app.state.templates.TemplateResponse(request, "home.html", {})
