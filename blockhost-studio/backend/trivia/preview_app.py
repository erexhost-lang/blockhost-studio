"""Dedicated preview origin: a second FastAPI app serving ONLY the preview proxy.

Generated apps must never share an origin with the Studio dashboard — the
dashboard holds the auth token and user LLM keys in localStorage, so a
same-origin preview would let any generated app read them. Run this app on its
own port/origin (dev: 127.0.0.1:$PREVIEW_PORT via scripts/dev.sh, prod: the
PREVIEW_PUBLIC_ORIGIN route in Caddy). Access is granted only via the signed
?pt= bootstrap token minted by the owner's dashboard, exchanged for an
HttpOnly SameSite=None cookie scoped to /preview/{project_id}.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend.trivia.api import preview

app = FastAPI(title="Blockhost Studio Preview", docs_url=None, redoc_url=None, openapi_url=None)

app.include_router(preview.router)


@app.get("/healthz")
async def healthz():
    return {"ok": True}


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # Never echo exception text to the client on the preview origin.
    logger = __import__("logging").getLogger(__name__)
    logger.exception("Preview app error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
