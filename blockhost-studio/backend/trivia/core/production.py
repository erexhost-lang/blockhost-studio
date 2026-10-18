"""Fail-closed startup validation for Blockhost Studio production mode.

Mirrors Blockhost's config/production.py: when PRODUCTION_MODE=true the app
refuses to start unless every security-critical setting is explicitly provided.
Dev mode is unaffected.
"""

from __future__ import annotations

_FORBIDDEN_SECRETS = frozenset(
    {
        "change-me",
        "change-me-in-dev",
        "change-me-in-prod",
        "dev-secret",
        # The exact placeholder shipped in .env.example — it is 39 characters,
        # so a naive length check alone would let it through production.
        "dev-jwt-secret-key-change-in-production",
    }
)


def validate_production_settings(settings) -> None:
    """Raise RuntimeError listing every unmet production requirement."""
    if not settings.PRODUCTION_MODE:
        return

    errors: list[str] = []

    if (
        settings.jwt_secret in _FORBIDDEN_SECRETS
        or "change-in-production" in settings.jwt_secret
        or len(settings.jwt_secret) < 32
    ):
        errors.append(
            "JWT_SECRET must be set to a strong secret (32+ characters) and must match "
            "Blockhost's JWT_SECRET_KEY for unified identity"
        )

    if not settings.blockhost_auth_base:
        errors.append("BLOCKHOST_AUTH_URL must point at the Blockhost API (unified identity)")
    if not settings.BLOCKHOST_INTERNAL_TOKEN or len(settings.BLOCKHOST_INTERNAL_TOKEN) < 32:
        errors.append(
            "BLOCKHOST_INTERNAL_TOKEN must be set (32+ characters, matching Blockhost's "
            "INTERNAL_API_TOKEN) — credit settlement must not silently fail open"
        )

    if settings.SANDBOX_EGRESS.strip().lower() == "open":
        errors.append("SANDBOX_EGRESS=open is not allowed in production (use 'proxy' or 'deny')")

    if not settings.cors_origins:
        errors.append("CORS_ORIGINS must list explicit origins in production")

    if not settings.PREVIEW_PUBLIC_ORIGIN or not str(settings.PREVIEW_PUBLIC_ORIGIN).startswith("https://"):
        errors.append(
            "PREVIEW_PUBLIC_ORIGIN must be set to the public https:// preview origin "
            "(preview isolation requires a dedicated origin)"
        )

    if settings.DATABASE_URL.startswith("sqlite"):
        errors.append("DATABASE_URL must be PostgreSQL in production (SQLite cannot serve multiple workers)")

    if settings.SANDBOX_GROUP_GID == 0:
        errors.append(
            "SANDBOX_GROUP_GID must be set to a dedicated sandbox group; without it "
            "workspaces fall back to world-writable 0777 permissions"
        )

    if settings.DB_STUDIO_ALLOW_PRIVATE_HOSTS:
        errors.append(
            "DB_STUDIO_ALLOW_PRIVATE_HOSTS must be false in production — the SQL console "
            "must not reach loopback/private infrastructure (use DB_STUDIO_ALLOWED_HOSTS "
            "to re-allow managed database hosts)"
        )

    if getattr(settings, "USE_DOCKER_SANDBOX", True):
        import subprocess
        try:
            res = subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            if res.returncode != 0:
                errors.append("Docker daemon is not running or not accessible by Blockhost Studio")
            else:
                image_name = getattr(settings, "DOCKER_SANDBOX_IMAGE", "trivia-sandbox:latest")
                inspect_res = subprocess.run(
                    ["docker", "image", "inspect", image_name],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                )
                if inspect_res.returncode != 0:
                    errors.append(
                        f"Required sandbox image '{image_name}' is not found in Docker. "
                        f"Run './scripts/build_sandbox_image.sh' or pre-pull '{image_name}' prior to startup."
                    )
        except Exception as e:
            errors.append(f"Could not verify Docker sandbox environment: {e}")

    if errors:
        raise RuntimeError(
            "Blockhost Studio production validation failed:\n  - " + "\n  - ".join(errors)
        )
