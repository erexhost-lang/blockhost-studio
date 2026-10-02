from typing import AsyncGenerator
import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.trivia.config import settings
from backend.trivia.core.security import ALGORITHM
from backend.trivia.db.models import User
from backend.trivia.db.session import AsyncSessionLocal
from backend.trivia.services.identity import fetch_blockhost_me, upsert_local_user_from_blockhost

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
        user_id_raw = payload.get("sub")
        if user_id_raw is None:
            raise credentials_exception
        # Blockhost tokens set type=access; legacy pre-rebrand tokens omit type.
        token_type = payload.get("type")
        if token_type is not None and token_type != "access":
            raise credentials_exception
        user_id = uuid.UUID(str(user_id_raw))
    except (JWTError, ValueError):
        raise credentials_exception

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None and settings.identity_unified:
        # Token was issued by Blockhost; hydrate the local mirror on first use.
        bh_user = await fetch_blockhost_me(token)
        if bh_user:
            user = await upsert_local_user_from_blockhost(db, bh_user, access_token=token)

    if user is None or user.deleted_at is not None:
        raise credentials_exception
    return user
