from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status

logger = logging.getLogger(__name__)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.trivia.config import settings
from backend.trivia.core.security import create_access_token, get_password_hash, verify_password
from backend.trivia.services.rate_limit import check_rate_limit, get_client_ip
from backend.trivia.db.models import User
from backend.trivia.deps import get_current_user, get_db
from backend.trivia.schemas.auth import (
    EmailVerificationResponse,
    GoogleLoginRequest,
    ResendVerificationRequest,
    Token,
    UserCreate,
    UserLogin,
    UserResponse,
    VerifyEmailRequest,
)
from backend.trivia.services.email import send_verification_email
from backend.trivia.services.identity import (
    BlockhostAuthError,
    blockhost_auth_request,
    upsert_local_user_from_blockhost,
)

router = APIRouter(prefix="/auth", tags=["auth"])

# Dashboard session cookie (httpOnly); mirrors deps.AUTH_COOKIE
AUTH_COOKIE_NAME = "studio_token"


def _throttle(request: Request | None, key: str, limit: int, window_seconds: int) -> None:
    ip = get_client_ip(request)
    check_rate_limit(f"{key}:{ip}", limit=limit, window_seconds=window_seconds)


def _count_failed_otp_attempt(email: str) -> None:
    """Per-ACCOUNT cap on failed verification-code guesses.

    Unlike per-IP throttling this cannot be rotated by spoofing client IPs,
    and because it only counts failures it never locks a legitimate user out
    (their successful attempt doesn't touch the bucket). 10 wrong codes per
    day makes brute-forcing the 1,000,000-combination OTP space infeasible.
    """
    check_rate_limit(
        f"studio:auth:verify-fail:{email.lower().strip()}",
        limit=10,
        window_seconds=86400,
    )


def _generate_email_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _verification_otp_hash(*, email: str, otp: str) -> str:
    normalized_email = email.lower().strip()
    return hashlib.sha256(f"{normalized_email}:{otp}".encode("utf-8")).hexdigest()


def _is_expired(expires_at: datetime | None) -> bool:
    if expires_at is None:
        return True
    now = datetime.now(timezone.utc)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at < now


def _build_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        name=user.name or user.nickname or "",
        plan=user.plan or "free",
        is_active=user.is_active if user.is_active is not None else True,
        blockcoin_balance=user.blockcoin_balance or 0,
        email_verified=user.email_verified_at is not None,
        created_at=user.created_at or datetime.now(timezone.utc),
    )


def _set_auth_cookie(response: Response, token: str) -> None:
    """Dashboard session cookie: HttpOnly so page JS (including preview frames
    on other origins) can never read it; Bearer stays accepted for transition."""
    response.set_cookie(
        AUTH_COOKIE_NAME,
        token,
        max_age=settings.JWT_ACCESS_TOKEN_EXPIRE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=bool(settings.PRODUCTION_MODE),
        path="/",
    )


async def _token_from_blockhost_auth(db: AsyncSession, data: dict, response: Response) -> Token:
    bh_user = data.get("user") or {}
    access_token = data.get("access_token")
    if not access_token or not bh_user:
        raise HTTPException(status_code=502, detail="Identity provider returned an incomplete auth response")
    user = await upsert_local_user_from_blockhost(db, bh_user, access_token=access_token)
    _set_auth_cookie(response, access_token)
    return Token(access_token=access_token, token_type="bearer", user=_build_user_response(user))


def _raise_from_blockhost(err: BlockhostAuthError) -> None:
    raise HTTPException(status_code=err.status_code, detail=err.detail)


@router.post("/register")
async def register(
    request: Request,
    user_in: UserCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    _throttle(request, "studio:auth:register", 5, 600)
    email = str(user_in.email).lower().strip()

    if settings.identity_unified:
        try:
            data = await blockhost_auth_request(
                "POST",
                "/api/auth/signup",
                json={
                    "email": email,
                    "password": user_in.password,
                    "nickname": user_in.name or email.split("@")[0],
                },
            )
            return EmailVerificationResponse(
                status=data.get("status", "verification_required"),
                email=data.get("email", email),
                message=data.get("message", "Check your email for your verification code."),
            )
        except BlockhostAuthError as err:
            if err.status_code == 409:
                raise HTTPException(status_code=400, detail="Email already registered") from err
            _raise_from_blockhost(err)
        except HTTPException as exc:
            if exc.status_code == 503:
                logger.warning("Blockhost auth unreachable; falling back to local registration for %s", email)
            else:
                raise

    result = await db.execute(select(User).where(User.email == email))
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    otp = _generate_email_otp()
    otp_hash = _verification_otp_hash(email=email, otp=otp)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
    hashed_password = get_password_hash(user_in.password)

    user = User(
        email=email,
        hashed_password=hashed_password,
        name=user_in.name,
        email_verified_at=None,
        email_verification_otp_hash=otp_hash,
        email_verification_expires_at=expires_at,
        blockcoin_balance=0,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    import asyncio

    asyncio.create_task(
        asyncio.to_thread(
            send_verification_email,
            to_email=user.email,
            name=user.name,
            otp=otp,
        )
    )

    return EmailVerificationResponse(
        status="verification_required",
        email=user.email,
        message="Account created! Check your email for your 6-digit verification code.",
    )


@router.post("/verify-email", response_model=Token)
async def verify_email(
    request: Request,
    payload: VerifyEmailRequest,
    db: AsyncSession = Depends(get_db),
    response: Response = None,
):
    _throttle(request, "studio:auth:verify", 20, 60)
    email = str(payload.email).lower().strip()

    if settings.identity_unified:
        try:
            data = await blockhost_auth_request(
                "POST",
                "/api/auth/verify-email",
                json={"email": email, "otp": payload.otp.strip()},
            )
            return await _token_from_blockhost_auth(db, data, response)
        except BlockhostAuthError as err:
            _raise_from_blockhost(err)
        except HTTPException as exc:
            if exc.status_code == 503:
                logger.warning("Blockhost auth unreachable; falling back to local email verification for %s", email)
            else:
                raise

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=400, detail="Invalid email or verification code")

    otp_hash = _verification_otp_hash(email=email, otp=payload.otp.strip())
    if user.email_verified_at is not None:
        if (
            not user.email_verification_otp_hash
            or user.email_verification_otp_hash != otp_hash
            or _is_expired(user.email_verification_expires_at)
        ):
            raise HTTPException(status_code=400, detail="Email is already verified. Please sign in.")

    if user.email_verification_otp_hash != otp_hash:
        _count_failed_otp_attempt(email)
        raise HTTPException(status_code=400, detail="Invalid verification code")

    if _is_expired(user.email_verification_expires_at):
        _count_failed_otp_attempt(email)
        raise HTTPException(status_code=400, detail="Verification code has expired. Please request a new one.")

    user.email_verified_at = datetime.now(timezone.utc)
    user.email_verification_otp_hash = None
    user.email_verification_expires_at = None

    await db.commit()
    await db.refresh(user)

    access_token = create_access_token(data={"sub": str(user.id)})
    _set_auth_cookie(response, access_token)
    return Token(access_token=access_token, token_type="bearer", user=_build_user_response(user))


@router.post("/resend-verification")
async def resend_verification(
    request: Request,
    payload: ResendVerificationRequest,
    db: AsyncSession = Depends(get_db),
):
    email = str(payload.email).lower().strip()
    _throttle(request, f"studio:auth:resend", 3, 600)

    if settings.identity_unified:
        try:
            data = await blockhost_auth_request(
                "POST",
                "/api/auth/resend-verification",
                json={"email": email},
            )
            return {
                "status": data.get("status", "ok"),
                "message": data.get("message", "If this email is registered, a new code has been sent."),
            }
        except BlockhostAuthError as err:
            _raise_from_blockhost(err)
        except HTTPException as exc:
            if exc.status_code == 503:
                logger.warning("Blockhost auth unreachable; falling back to local resend-verification for %s", email)
            else:
                raise

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if not user:
        return {"status": "ok", "message": "If this email is registered, a new code has been sent."}

    if user.email_verified_at is not None:
        return {"status": "ok", "message": "Account is already verified. You can log in directly."}

    otp = _generate_email_otp()
    user.email_verification_otp_hash = _verification_otp_hash(email=email, otp=otp)
    user.email_verification_expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
    await db.commit()

    import asyncio

    asyncio.create_task(
        asyncio.to_thread(
            send_verification_email,
            to_email=user.email,
            name=user.name,
            otp=otp,
        )
    )

    return {"status": "ok", "message": "A new verification code has been sent to your email."}


@router.post("/login", response_model=Token)
async def login(
    request: Request,
    user_in: UserLogin,
    db: AsyncSession = Depends(get_db),
    response: Response = None,
):
    _throttle(request, "studio:auth:login", 10, 60)
    email = str(user_in.email).lower().strip()

    if settings.identity_unified:
        try:
            data = await blockhost_auth_request(
                "POST",
                "/api/auth/login",
                json={"email": email, "password": user_in.password},
            )
            return await _token_from_blockhost_auth(db, data, response)
        except BlockhostAuthError as err:
            _raise_from_blockhost(err)
        except HTTPException as exc:
            if exc.status_code == 503:
                logger.warning("Blockhost auth unreachable; falling back to local login for %s", email)
            else:
                raise

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(user_in.password, user.hashed_password or user.auth_hash):
        raise HTTPException(status_code=400, detail="Incorrect email or password")

    if user.email_verified_at is None:
        if not user.email_verification_otp_hash or _is_expired(user.email_verification_expires_at):
            otp = _generate_email_otp()
            user.email_verification_otp_hash = _verification_otp_hash(email=email, otp=otp)
            user.email_verification_expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
            await db.commit()

            import asyncio

            asyncio.create_task(
                asyncio.to_thread(
                    send_verification_email,
                    to_email=user.email,
                    name=user.name,
                    otp=otp,
                )
            )

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "status": "verification_required",
                "email": user.email,
                "message": "Email not verified. A 6-digit verification code has been sent to your email.",
            },
        )

    access_token = create_access_token(data={"sub": str(user.id)})
    _set_auth_cookie(response, access_token)
    return Token(access_token=access_token, token_type="bearer", user=_build_user_response(user))


@router.post("/google", response_model=Token)
async def google_login(
    payload: GoogleLoginRequest,
    db: AsyncSession = Depends(get_db),
    response: Response = None,
):
    if settings.identity_unified:
        body: dict = {"id_token": payload.id_token}
        if payload.referrer_code:
            body["referrer_code"] = payload.referrer_code
        try:
            data = await blockhost_auth_request("POST", "/api/auth/google", json=body)
            return await _token_from_blockhost_auth(db, data, response)
        except BlockhostAuthError as err:
            _raise_from_blockhost(err)
        except HTTPException as exc:
            if exc.status_code == 503:
                logger.warning("Blockhost auth unreachable; falling back to local Google verification")
            else:
                raise

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": payload.id_token},
            )
            if resp.status_code != 200:
                raise HTTPException(status_code=401, detail="Invalid Google token")
            token_info = resp.json()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Google token verification failed: {e}")

    expected_client_id = settings.GOOGLE_CLIENT_ID
    if expected_client_id and token_info.get("aud") != expected_client_id:
        raise HTTPException(status_code=401, detail="Google token client ID mismatch")
    # Google may issue ID tokens for accounts whose email is NOT verified.
    # Binding those to an existing local account (matched by email below)
    # would let an attacker take it over, so require verification. tokeninfo
    # returns "true"/"false" as STRINGS, so normalize before trusting it.
    if str(token_info.get("email_verified", "")).lower() not in ("true", "1"):
        raise HTTPException(status_code=401, detail="Google email not verified")

    sub = token_info.get("sub")
    email = token_info.get("email")
    if not sub or not email:
        raise HTTPException(status_code=401, detail="Incomplete Google token payload")

    email = str(email).lower().strip()
    name = token_info.get("name") or email.split("@")[0]

    result = await db.execute(select(User).where(User.google_sub == sub))
    user = result.scalar_one_or_none()

    if user is None:
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()

        if user is not None:
            user.google_sub = sub
            if not user.auth_provider or user.auth_provider == "local":
                user.auth_provider = "google"
            if user.email_verified_at is None:
                user.email_verified_at = datetime.now(timezone.utc)
            await db.commit()
            await db.refresh(user)
        else:
            ref_code = secrets.token_hex(4)
            user = User(
                email=email,
                name=name,
                hashed_password="",
                google_sub=sub,
                auth_provider="google",
                referrer_code=ref_code,
                blockcoin_balance=100,
                email_verified_at=datetime.now(timezone.utc),
                is_active=True,
                plan="free",
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)

    if user.deleted_at is not None or (user.is_active is False):
        raise HTTPException(status_code=403, detail="Account is suspended or deactivated")

    access_token = create_access_token(data={"sub": str(user.id)})
    _set_auth_cookie(response, access_token)
    return Token(access_token=access_token, token_type="bearer", user=_build_user_response(user))


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie(AUTH_COOKIE_NAME, path="/")
    return {"msg": "Successfully logged out."}


@router.get("/me", response_model=UserResponse)
async def read_users_me(current_user: User = Depends(get_current_user)):
    return _build_user_response(current_user)
