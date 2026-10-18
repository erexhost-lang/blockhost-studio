from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

_PYLOVABLE_ROOT = Path(__file__).resolve().parent.parent.parent
_DEFAULT_DB_PATH = _PYLOVABLE_ROOT / "trivia.db"
_DEFAULT_SNAPSHOTS_DIR = _PYLOVABLE_ROOT / "snapshots"
_DEFAULT_WORKSPACES_DIR = _PYLOVABLE_ROOT / "workspaces"


class Settings(BaseSettings):
    DATABASE_URL: str = f"sqlite+aiosqlite:///{_DEFAULT_DB_PATH}"
    # Content-addressed version snapshot blobs (tar.gz per version).
    SNAPSHOTS_DIR: Path = _DEFAULT_SNAPSHOTS_DIR
    WORKSPACES_DIR: Path = _DEFAULT_WORKSPACES_DIR
    # Prefer JWT_SECRET; JWT_SECRET_KEY is accepted as an alias so Blockhost Studio and
    # Blockhost can share one env value (`JWT_SECRET_KEY` on Blockhost).
    # No default on purpose: dev.sh generates one into .env, and production validation
    # fails closed when it is missing (core/production.py).
    JWT_SECRET: str = ""
    JWT_SECRET_KEY: Optional[str] = None
    JWT_ACCESS_TOKEN_EXPIRE_SECONDS: int = 60 * 60 * 24
    GOOGLE_CLIENT_ID: str = "264249625264-0it828liska1emqu72ebb26s6u6krnmu.apps.googleusercontent.com"
    OPENAI_API_KEY: str = ""
    LLM_MODEL: str = "gpt-4o"
    LLM_BASE_URL: Optional[str] = None

    # Production mode enables fail-closed startup validation (core/production.py).
    PRODUCTION_MODE: bool = False

    # Preview isolation: previews are served by a second FastAPI app on their own
    # origin (dev: http://127.0.0.1:$PREVIEW_PORT, prod: https://$PREVIEW_PUBLIC_ORIGIN
    # via Caddy) so generated apps never share an origin with the Studio dashboard.
    PREVIEW_PORT: int = 8001
    # Public origin of the preview app as the browser sees it (used for CORS and
    # postMessage origin checks). Falls back to http://127.0.0.1:$PREVIEW_PORT in dev.
    PREVIEW_PUBLIC_ORIGIN: Optional[str] = None
    # Short-lived signed token the editor mints (owner-only) to bootstrap preview
    # access; exchanged for an HttpOnly preview cookie on the preview origin.
    PREVIEW_TOKEN_EXPIRE_SECONDS: int = 300
    PREVIEW_COOKIE_MAX_AGE_SECONDS: int = 60 * 60 * 12

    # Explicit CORS allowlist for the main Studio API (no wildcard regex).
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # When set, the Studio backend proxies signup/login/verify/google to Blockhost so one
    # account works across Blockhost Studio, Blockhost Cloud, and the Blockhost CLI.
    BLOCKHOST_AUTH_URL: Optional[str] = None
    BLOCKHOST_API_URL: Optional[str] = None
    # JWKS endpoint for RS256 unified-identity verification (derived from
    # BLOCKHOST_AUTH_URL when unset) — replaces the shared HS256 secret.
    BLOCKHOST_JWKS_URL: Optional[str] = None

    # Docker sandbox configuration
    USE_DOCKER_SANDBOX: bool = True
    DOCKER_SANDBOX_IMAGE: str = "trivia-sandbox:latest"
    SANDBOX_MEMORY_LIMIT: str = "512m"
    SANDBOX_CPU_LIMIT: str = "1.0"
    SANDBOX_PIDS_LIMIT: int = 100
    # Egress policy for preview sandboxes:
    #   proxy = internal-only network, outbound via an allowlist proxy (default)
    #   deny  = internal-only network, no outbound at all
    #   open  = default bridge network, unrestricted egress (dev escape hatch)
    SANDBOX_EGRESS: str = "proxy"
    # Comma-separated domains the proxy lets through (exact + subdomains).
    SANDBOX_EGRESS_ALLOWLIST: str = "registry.npmjs.org,nodejs.org,pypi.org,files.pythonhosted.org"
    # Group ownership for sandbox workspaces (0770 instead of world-writable 0777).
    # Set to the GID of a dedicated sandbox group; 0 disables chown (single-user hosts).
    SANDBOX_GROUP_GID: int = 0

    # Redis (sandbox-start gate). Empty = in-process fallback (single worker).
    REDIS_URL: str = ""
    # Max sandboxes starting/started concurrently across ALL workers.
    SANDBOX_START_CONCURRENCY: int = 8

    # S3 snapshot blob storage. When S3_BUCKET is set, version blobs go to S3
    # instead of the local SNAPSHOTS_DIR (enables multi-host Studio).
    S3_BUCKET: str = ""
    S3_REGION: str = "us-east-1"
    S3_ENDPOINT_URL: str = ""
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""
    # Delete orphan blobs older than this many days during GC.
    SNAPSHOT_GC_MIN_AGE_DAYS: int = 7

    # Shared internal token (matches INTERNAL_API_TOKEN on Blockhost) used to
    # settle per-prompt credit spends against /api/internal/credits/spend.
    BLOCKHOST_INTERNAL_TOKEN: str = ""

    # Client IPs the backend trusts to set X-Forwarded-For (the Caddy edge).
    # Requests from any other peer have their XFF header ignored, so callers
    # cannot rotate fake IPs to defeat rate limits.
    TRUSTED_PROXY_IPS: str = "127.0.0.1,::1"

    # SQL console (database studio): the project's DATABASE_URL comes from an
    # owner-writable .env. When false (production), loopback/private/metadata
    # hosts are rejected; DB_STUDIO_ALLOWED_HOSTS re-allows specific managed
    # hosts via fnmatch patterns (e.g. "db-*.blockhost.internal").
    DB_STUDIO_ALLOW_PRIVATE_HOSTS: bool = True
    DB_STUDIO_ALLOWED_HOSTS: str = ""

    # Tenant resource caps (each project can auto-start a 512MB sandbox).
    MAX_PROJECTS_PER_USER: int = 20
    # Upload cap for POST /projects/{id}/sync tar.gz bundles.
    MAX_SYNC_BUNDLE_MB: int = 200

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def jwt_secret(self) -> str:
        return (self.JWT_SECRET_KEY or self.JWT_SECRET or "").strip()

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def preview_public_origin(self) -> str:
        return (
            (self.PREVIEW_PUBLIC_ORIGIN or "").strip().rstrip("/")
            or f"http://127.0.0.1:{self.PREVIEW_PORT}"
        )

    @property
    def blockhost_auth_base(self) -> Optional[str]:
        raw = (self.BLOCKHOST_AUTH_URL or self.BLOCKHOST_API_URL or "").strip().rstrip("/")
        return raw or None

    @property
    def identity_unified(self) -> bool:
        return bool(self.blockhost_auth_base)


settings = Settings()
