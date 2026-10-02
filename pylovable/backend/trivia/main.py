import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from backend.trivia.api import auth, health, projects, chat, preview, credits
from backend.trivia.sandbox.manager import sandbox_manager

logger = logging.getLogger(__name__)

async def _idle_sandbox_reaper_loop():
    logger.info("Starting automated idle sandbox reaper task (15-min TTL)...")
    while True:
        try:
            await asyncio.sleep(60)
            reaped = sandbox_manager.reap_idle_sandboxes(idle_timeout_seconds=900)
            if reaped:
                logger.info("Automated reaper cleaned up idle sandboxes: %s", reaped)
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
    # Best-effort: add Blockhost link columns on existing SQLite DBs without a migration run.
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
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://localhost:8001",
        "http://127.0.0.1:8000",
        "http://127.0.0.1:8001",
    ],
    allow_origin_regex=r"^https?://.*$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"error": {"code": 500, "message": str(exc)}},
    )

app.include_router(auth.router, prefix="/api")
app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(projects.router, prefix="/api")
app.include_router(chat.router, prefix="/api/projects", tags=["chat"])
app.include_router(preview.router)
app.include_router(credits.router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.trivia.main:app", host="0.0.0.0", port=8000, reload=True, reload_dirs=["backend/trivia"])
