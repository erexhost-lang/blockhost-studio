from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

_PYLOVABLE_ROOT = Path(__file__).resolve().parent.parent.parent
_DEFAULT_DB_PATH = _PYLOVABLE_ROOT / "trivia.db"


class Settings(BaseSettings):
    DATABASE_URL: str = f"sqlite+aiosqlite:///{_DEFAULT_DB_PATH}"
    # Prefer JWT_SECRET; JWT_SECRET_KEY is accepted as an alias so Blockhost Studio and
    # Blockhost can share one env value (`JWT_SECRET_KEY` on Blockhost).
    JWT_SECRET: str = "8c2f634c0376a44b487ef856e47e3f42"
    JWT_SECRET_KEY: Optional[str] = None
    JWT_ACCESS_TOKEN_EXPIRE_SECONDS: int = 60 * 60 * 24
    GOOGLE_CLIENT_ID: str = "264249625264-0it828liska1emqu72ebb26s6u6krnmu.apps.googleusercontent.com"
    OPENAI_API_KEY: str = ""
    LLM_MODEL: str = "gpt-4o"
    LLM_BASE_URL: Optional[str] = None

    # When set, the Studio backend proxies signup/login/verify/google to Blockhost so one
    # account works across Blockhost Studio, Blockhost Cloud, and the Blockhost CLI.
    BLOCKHOST_AUTH_URL: Optional[str] = None
    BLOCKHOST_API_URL: Optional[str] = None

    # Docker sandbox configuration
    USE_DOCKER_SANDBOX: bool = True
    DOCKER_SANDBOX_IMAGE: str = "trivia-sandbox:latest"
    SANDBOX_MEMORY_LIMIT: str = "512m"
    SANDBOX_CPU_LIMIT: str = "1.0"
    SANDBOX_PIDS_LIMIT: int = 100

    # Shared worker token (matches WORKER_AGENT_TOKEN on Blockhost) used to
    # settle per-prompt credit spends against /api/internal/credits/spend.
    BLOCKHOST_INTERNAL_TOKEN: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def jwt_secret(self) -> str:
        return (self.JWT_SECRET_KEY or self.JWT_SECRET or "").strip()

    @property
    def blockhost_auth_base(self) -> Optional[str]:
        raw = (self.BLOCKHOST_AUTH_URL or self.BLOCKHOST_API_URL or "").strip().rstrip("/")
        return raw or None

    @property
    def identity_unified(self) -> bool:
        return bool(self.blockhost_auth_base)


settings = Settings()
