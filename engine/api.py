"""Séance HTTP API: the engine behind the board and the seance-mcp server.

    GET  /                         the Ouija board (board/index.html)

    uvicorn engine.api:app --host 0.0.0.0 --port 8000

Open endpoints (repo programs and translations only):
    GET  /health
    GET  /api/programs
    POST /api/pic                  {"pic": "S9(5)V99"}
    POST /api/record               {"program": "payroll"}
    POST /api/cobol/run            {"program": "payroll", "record": "EMP0010001005"}
    POST /api/python/run           {"translation": "programs/planted/p2_bankers.py", "record": "..."}
    POST /api/diff                 {"program": "payroll", "translation": "...", "examples": 200}
    GET  /api/diff/stream?program=payroll&translation=...&examples=1000   (Server-Sent Events)
    POST /api/diff/stream          same body as /api/diff; streams the same events (uploads need the token)

Uploaded source (a "cobol" or "python" field instead of a repo name) and the MCP
endpoint at /mcp need `Authorization: Bearer <SEANCE_TOKEN>`. Without
SEANCE_TOKEN set, uploads and /mcp are switched off (set SEANCE_ALLOW_UPLOADS=1
for local development only).
"""

from __future__ import annotations

import asyncio
import hmac
import json
import os
import shutil
import subprocess
import threading
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from engine import service
from engine.diff_tester import ROOT
from engine.ghost import COBC
from engine.service import BadRequest

TOKEN = os.environ.get("SEANCE_TOKEN", "")
ALLOW_UNAUTHENTICATED_UPLOADS = os.environ.get("SEANCE_ALLOW_UPLOADS") == "1"
CORS_ORIGINS = [o.strip() for o in os.environ.get("SEANCE_CORS_ORIGINS", "*").split(",") if o.strip()]
_diff_slots = service.diff_slots


def token_ok(header: str | None) -> bool:
    if ALLOW_UNAUTHENTICATED_UPLOADS:
        return True
    if not TOKEN or not header or not header.startswith("Bearer "):
        return False
    return hmac.compare_digest(header.removeprefix("Bearer ").encode(), TOKEN.encode())


def require_token_for_uploads(request: Request, *uploads: str | None) -> None:
    if any(uploads) and not token_ok(request.headers.get("authorization")):
        raise HTTPException(
            status_code=401,
            detail="uploaded source needs an access token (Authorization: Bearer ...)",
        )


# -- MCP ------------------------------------------------------------------------

from mcp_server.server import http_app, mcp  # noqa: E402

mcp_http_app = http_app()  # creates mcp.session_manager, used by the lifespan below


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Séance engine",
    description="Let the old code keep the new code honest.",
    version="0.2.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def guard_mcp(request: Request, call_next):
    if request.url.path.startswith("/mcp") and not token_ok(request.headers.get("authorization")):
        return JSONResponse({"detail": "the MCP endpoint needs Authorization: Bearer <SEANCE_TOKEN>"}, 401)
    return await call_next(request)


@app.exception_handler(BadRequest)
async def bad_request(_: Request, exc: BadRequest):
    return JSONResponse({"detail": str(exc)}, status_code=400)


# -- models ---------------------------------------------------------------------

class PicIn(BaseModel):
    pic: str = Field(max_length=40, examples=["S9(5)V99"])


class SourceIn(BaseModel):
    program: str | None = Field(None, examples=["payroll"])
    cobol: str | None = Field(None, description="COBOL source text (needs a token)")


class CobolRunIn(SourceIn):
    record: str = Field(examples=["EMP0010001005"])


class PythonRunIn(BaseModel):
    translation: str | None = Field(None, examples=["programs/planted/p2_bankers.py"])
    python: str | None = Field(None, description="Python source text (needs a token)")
    record: str = Field(examples=["EMP0010001005"])


class DiffIn(SourceIn):
    translation: str | None = Field(None, examples=["programs/planted/p2_bankers.py"])
    python: str | None = Field(None, description="Python source text (needs a token)")
    examples: int = Field(200, ge=1, le=service.MAX_EXAMPLES)
    seed: int | None = None


# -- routes ---------------------------------------------------------------------

def _cobc_version() -> str | None:
    if shutil.which(COBC) is None:
        return None
    out = subprocess.run([COBC, "--version"], capture_output=True, text=True, timeout=10).stdout
    return out.splitlines()[0] if out else None


BOARD = ROOT / "board" / "index.html"


@app.get("/", include_in_schema=False)
def board() -> FileResponse:
    """The Ouija board UI (a single static page that calls this API)."""
    return FileResponse(BOARD, media_type="text/html")


@app.get("/health")
def health() -> dict:
    return {"status": "THE SPIRITS ARE LISTENING", "cobc": _cobc_version(), "uploads": bool(TOKEN) or ALLOW_UNAUTHENTICATED_UPLOADS}


@app.get("/api/programs")
def programs() -> list[dict]:
    return service.list_programs()


@app.post("/api/pic")
def pic(body: PicIn) -> dict:
    return service.describe_pic(body.pic)


@app.post("/api/record")
def record_layout(body: SourceIn, request: Request) -> dict:
    require_token_for_uploads(request, body.cobol)
    return service.describe_record(body.program, body.cobol)


@app.post("/api/cobol/run")
def cobol_run(body: CobolRunIn, request: Request) -> dict:
    require_token_for_uploads(request, body.cobol)
    return service.run_cobol(body.record, body.program, body.cobol)


@app.post("/api/python/run")
def python_run(body: PythonRunIn, request: Request) -> dict:
    require_token_for_uploads(request, body.python)
    return service.run_python(body.record, body.translation, body.python)


def _busy() -> HTTPException:
    return HTTPException(status_code=429, detail="another séance is in progress; try again in a moment")


@app.post("/api/diff")
def diff(body: DiffIn, request: Request) -> dict:
    require_token_for_uploads(request, body.cobol, body.python)
    if not _diff_slots.acquire(timeout=30):
        raise _busy()
    try:
        return service.run_diff(body.program, body.cobol, body.translation, body.python, body.examples, body.seed)
    finally:
        _diff_slots.release()


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def _stream_diff(
    program: str | None,
    cobol: str | None,
    translation: str | None,
    python: str | None,
    examples: int,
    seed: int | None,
) -> StreamingResponse:
    """Run one séance in a worker thread and stream start/progress/verdict (or error) events."""
    if not _diff_slots.acquire(blocking=False):
        raise _busy()

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[tuple[str, dict]] = asyncio.Queue()

    def progress(tried: int, planned: int) -> None:
        loop.call_soon_threadsafe(queue.put_nowait, ("progress", {"tried": tried, "planned": planned}))

    def work() -> None:
        try:
            verdict = service.run_diff(program, cobol, translation, python, examples, seed, on_progress=progress)
            loop.call_soon_threadsafe(queue.put_nowait, ("verdict", verdict))
        except BadRequest as exc:
            loop.call_soon_threadsafe(queue.put_nowait, ("error", {"detail": str(exc)}))
        except Exception as exc:  # pragma: no cover - surfaced to the board, not swallowed
            loop.call_soon_threadsafe(queue.put_nowait, ("error", {"detail": f"{type(exc).__name__}: {exc}"}))
        finally:
            _diff_slots.release()

    threading.Thread(target=work, daemon=True).start()

    start = {
        "program": program or "<uploaded COBOL>",
        "translation": translation or ("<uploaded Python>" if python else None),
        "planned": examples,
    }

    async def events():
        yield _sse("start", start)
        while True:
            event, data = await queue.get()
            yield _sse(event, data)
            if event in ("verdict", "error"):
                return

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/diff/stream")
async def diff_stream(
    program: str = Query(examples=["payroll"]),
    translation: str | None = Query(None, examples=["programs/planted/p2_bankers.py"]),
    examples: int = Query(1000, ge=1, le=service.MAX_EXAMPLES),
    seed: int | None = None,
):
    """Live séance for the board on repo programs: `progress` events, then one `verdict` (or `error`) event."""
    # Validate before streaming so bad input is a plain 400, not a broken stream.
    service.cobol_path(program)
    if translation:
        service.translation_path(translation)
    return _stream_diff(program, None, translation, None, examples, seed)


@app.post("/api/diff/stream")
async def diff_stream_post(body: DiffIn, request: Request):
    """Live séance for any pair, including uploaded COBOL and Python source (needs the token).

    Same events as the GET stream. Used by the board's "your own pair" panel.
    """
    require_token_for_uploads(request, body.cobol, body.python)
    # Validate before streaming so bad input is a plain 400, not a broken stream.
    if bool(body.program) == bool(body.cobol):
        raise BadRequest("give exactly one of program (a name) or cobol (source text)")
    if body.program:
        service.cobol_path(body.program)
    if body.cobol and len(body.cobol.encode()) > service.MAX_COBOL_BYTES:
        raise BadRequest(f"COBOL source is larger than {service.MAX_COBOL_BYTES} bytes")
    if body.translation and body.python:
        raise BadRequest("give exactly one of translation (a repo path) or python (source text)")
    if not body.translation and not body.python and not body.program:
        raise BadRequest("give translation (a repo path) or python (source text)")
    if body.translation:
        service.translation_path(body.translation)
    if body.python and len(body.python.encode()) > service.MAX_PYTHON_BYTES:
        raise BadRequest(f"Python source is larger than {service.MAX_PYTHON_BYTES} bytes")
    return _stream_diff(body.program, body.cobol, body.translation, body.python, body.examples, body.seed)


# The MCP streamable-HTTP app handles /mcp; FastAPI routes above take priority.
app.mount("/", mcp_http_app)
