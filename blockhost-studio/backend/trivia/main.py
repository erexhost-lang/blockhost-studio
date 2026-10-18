import asyncio
import time
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import Counter, Histogram
from backend.trivia.api import auth, health, projects, chat, credits, preview, assets
from backend.trivia.config import settings
from backend.trivia.core.production import validate_production_settings
from backend.trivia.sandbox.manager import sandbox_manager
from backend.trivia.services.snapshot_store import snapshot_store

logger = logging.getLogger(__name__)

async def _idle_sandbox_reaper_loop():
    logger.info("Starting automated idle sandbox reaper task (15-min TTL)...")
    last_gc = 0.0
    while True:
        try:
            await asyncio.sleep(60)
            reaped = sandbox_manager.reap_idle_sandboxes(idle_timeout_seconds=900)
            if reaped:
                logger.info("Automated reaper cleaned up idle sandboxes: %s", reaped)
            # Hourly snapshot-blob GC: drop blobs no version references anymore.
            if time.time() - last_gc >= 3600:
                last_gc = time.time()
                stats = await snapshot_store.prune_orphan_blobs(
                    min_age_days=settings.SNAPSHOT_GC_MIN_AGE_DAYS
                )
                if stats.get("deleted"):
                    logger.info("Snapshot GC deleted %d orphan blobs (%d scanned)", stats["deleted"], stats["scanned"])
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error("Error in idle sandbox reaper loop: %s", e)

async def _pending_credit_spend_retry_loop():
    logger.info("Starting pending credit spend retry task (60s interval)...")
    from backend.trivia.services.credits import _pending_spend_retry_loop
    await _pending_spend_retry_loop(interval_seconds=60.0)

@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_production_settings(settings)    # Best-effort: add Blockhost link columns on existing SQLite DBs without a migration run.
    try:
        from sqlalchemy import text
        from backend.trivia.db.session import engine
        from backend.trivia.config import settings as _settings

        if "sqlite" in _settings.DATABASE_URL:
            async with engine.begin() as conn:
                for col in (
                    "blockhost_project_id",
                    "blockhost_deployment_id",
                    "blockhost_database_id",
                ):
                    try:
                        await conn.execute(text(f"ALTER TABLE projects ADD COLUMN {col} VARCHAR(36)"))
                    except Exception:
                        pass
                try:
                    await conn.execute(text(
                        "CREATE TABLE IF NOT EXISTS pending_credit_spends ("
                        "id CHAR(32) NOT NULL PRIMARY KEY, "
                        "user_id CHAR(32) NOT NULL, "
                        "model VARCHAR(120) NOT NULL, "
                        "prompt_tokens INTEGER DEFAULT '0' NOT NULL, "
                        "completion_tokens INTEGER DEFAULT '0' NOT NULL, "
                        "idempotency_key VARCHAR(160) NOT NULL UNIQUE, "
                        "product VARCHAR(40) DEFAULT 'trivia' NOT NULL, "
                        "created_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL)"
                    ))
                except Exception:
                    pass
    except Exception as e:
        logger.warning("Could not ensure Blockhost link columns: %s", e)

    reaper_task = asyncio.create_task(_idle_sandbox_reaper_loop())
    spend_retry_task = asyncio.create_task(_pending_credit_spend_retry_loop())
    yield
    reaper_task.cancel()
    spend_retry_task.cancel()
    try:
        await reaper_task
    except asyncio.CancelledError:
        pass
    try:
        await spend_retry_task
    except asyncio.CancelledError:
        pass

app = FastAPI(title="Blockhost Studio API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # Log the traceback server-side; never echo exception text to the client.
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"error": {"code": 500, "message": "Internal server error"}},
    )

REQUESTS = Counter(
    "studio_http_requests_total", "HTTP requests", ["method", "endpoint", "status"]
)
LATENCY = Histogram(
    "studio_http_request_seconds", "Request latency", ["method", "endpoint"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30),
)


@app.middleware("http")
async def _metrics_middleware(request: Request, call_next):
    route = request.scope.get("route")
    path = route.path if route else "unmatched_route"
    start = time.perf_counter()
    try:
        response = await call_next(request)
        status_code = response.status_code
    except Exception:
        REQUESTS.labels(request.method, path, 500).inc()
        raise
    REQUESTS.labels(request.method, path, status_code).inc()
    LATENCY.labels(request.method, path).observe(time.perf_counter() - start)
    return response


@app.get("/metrics", include_in_schema=False)
async def metrics(request: Request):
    from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
    from fastapi.responses import Response

    # Traffic/latency/error breakdown — internal-only in production: require
    # the shared ecosystem token (Prometheus scrape config) and answer 404
    # otherwise so the endpoint's existence isn't advertised at the edge.
    if settings.PRODUCTION_MODE:
        auth = request.headers.get("authorization", "")
        token = settings.BLOCKHOST_INTERNAL_TOKEN
        import secrets as _secrets

        if (
            not token
            or not auth.startswith("Bearer ")
            or not _secrets.compare_digest(auth[len("Bearer "):], token)
        ):
            return JSONResponse(status_code=404, content={"detail": "Not Found"})

    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


app.include_router(auth.router, prefix="/api")
app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(projects.router, prefix="/api")
app.include_router(assets.router, prefix="/api")
app.include_router(chat.router, prefix="/api/projects", tags=["chat"])
app.include_router(credits.router)
app.include_router(preview.router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.trivia.main:app", host="0.0.0.0", port=8000, reload=True, reload_dirs=["backend/trivia"])
