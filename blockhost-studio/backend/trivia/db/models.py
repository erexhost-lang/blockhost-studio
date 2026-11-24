import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Boolean, DateTime, func, JSON, Integer, BigInteger
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"
    
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String, unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column("auth_hash", String, default="")
    name: Mapped[str] = mapped_column("nickname", String)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    referrer_code: Mapped[Optional[str]] = mapped_column(String(16), unique=True, index=True, nullable=True)
    # Cached BlockHost wallet balance in cents (100 credits = USD $1.00).
    blockcoin_balance: Mapped[int] = mapped_column(BigInteger, default=0)
    ai_credits_balance: Mapped[int] = mapped_column(Integer, default=0)
    auth_provider: Mapped[str] = mapped_column(String(32), default="local")
    google_sub: Mapped[Optional[str]] = mapped_column(String(128), unique=True, index=True, nullable=True)
    email_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    email_verification_otp_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    email_verification_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    plan: Mapped[str] = mapped_column(String, default="free")
    plan_tier: Mapped[str] = mapped_column(String, default="SANDBOX")

    @property
    def auth_hash(self) -> str:
        return self.hashed_password

    @property
    def nickname(self) -> str:
        return self.name

class Project(Base):
    __tablename__ = "projects"
    
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(index=True) # Will be FK to User
    name: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="idle")
    sandbox_port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sandbox_pid: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    workspace_path: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    # Linked Blockhost PaaS resources (same user JWT owns these).
    blockhost_project_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    blockhost_deployment_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    blockhost_database_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class Message(Base):
    __tablename__ = "messages"
    
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(index=True) # Will be FK to Project
    role: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(String)
    tool_calls: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    token_usage: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PendingCreditSpend(Base):
    """Spends that failed to settle with Blockhost; retried by a background task.

    Rows persist until Blockhost confirms the deduction (idempotent by
    idempotency_key), so a transient Blockhost outage never loses revenue.
    """

    __tablename__ = "pending_credit_spends"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(index=True)
    model: Mapped[str] = mapped_column(String(120))
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    idempotency_key: Mapped[str] = mapped_column(String(160), unique=True)
    product: Mapped[str] = mapped_column(String(40), default="trivia")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class File(Base):
    __tablename__ = "files"
    
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(index=True) # Will be FK to Project
    path: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(String)
    language: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class Version(Base):
    __tablename__ = "versions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(index=True) # Will be FK to Project
    # Legacy inline payload (rows predating blob storage). New rows reference
    # blob_hash only and leave this NULL.
    snapshot: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    # sha256 of the snapshot tar.gz in the SnapshotStore (services/snapshot_store.py)
    blob_hash: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    # Content fingerprint (sha256 over per-file content hashes) used to skip
    # re-snapshotting an unchanged workspace.
    fingerprint: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    file_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    payload_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    message: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(nullable=True)

class Session(Base):
    __tablename__ = "sessions"
    
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(index=True) # Will be FK to User
    token: Mapped[str] = mapped_column(String)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
