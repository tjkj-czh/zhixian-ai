"""V2.0 领域模型（SQLAlchemy 2）。

覆盖：身份授权 / 声音 / 目录 / 工程版本 / 资产 / 智能体 / 模型 / 执行 / 商业审计。
所有用户数据带 tenant_id。
"""
from __future__ import annotations
import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Text, Integer, Float, Boolean, DateTime, JSON, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..core.database import Base


def uid() -> str:
    return uuid.uuid4().hex


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Tenant(Base):
    __tablename__ = "tenant"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    plan: Mapped[str] = mapped_column(String(40), default="free")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class User(Base):
    __tablename__ = "sys_user"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), ForeignKey("tenant.id"), nullable=False, index=True)
    username: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(120), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(64))
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="user")  # user / admin
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    __table_args__ = (UniqueConstraint("tenant_id", "username", name="uq_tenant_user"),)


class VoiceProfile(Base):
    __tablename__ = "voice_profile"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), ForeignKey("tenant.id"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_user.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), default="我的声音")
    profile_version: Mapped[str] = mapped_column(String(20), default="1.0")
    source: Mapped[str] = mapped_column(String(20), default="upload")
    min_midi: Mapped[float] = mapped_column(Float, default=60.0)
    max_midi: Mapped[float] = mapped_column(Float, default=72.0)
    voice_type: Mapped[str | None] = mapped_column(String(60))
    confidence: Mapped[float] = mapped_column(Float, default=0.8)
    features: Mapped[dict] = mapped_column(JSON, default=dict)
    consent_scope: Mapped[dict] = mapped_column(JSON, default=dict)  # 分析/合成/训练分别授权
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class VoiceSample(Base):
    __tablename__ = "voice_sample"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_user.id"), nullable=False)
    profile_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("voice_profile.id"))
    filename: Mapped[str] = mapped_column(String(300))
    storage_key: Mapped[str] = mapped_column(String(500))
    sha256: Mapped[str | None] = mapped_column(String(64))
    duration: Mapped[float | None] = mapped_column(Float)
    quality_flags: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class MusicProject(Base):
    __tablename__ = "music_project"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_user.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), default="未命名作品")
    topic: Mapped[str] = mapped_column(String(40), default="风景")
    head_version_id: Mapped[str | None] = mapped_column(String(32))
    revision: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)

    __table_args__ = (Index("ix_project_tenant_user", "tenant_id", "user_id", "created_at"),)


class MusicVersion(Base):
    __tablename__ = "music_version"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    project_id: Mapped[str] = mapped_column(String(32), ForeignKey("music_project.id"), nullable=False, index=True)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_ids: Mapped[list] = mapped_column(JSON, default=list)
    manifest: Mapped[dict] = mapped_column(JSON, default=dict)  # spec/lyrics/score/arrangement 引用
    change_note: Mapped[str | None] = mapped_column(Text)
    qc_status: Mapped[str] = mapped_column(String(20), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    __table_args__ = (UniqueConstraint("project_id", "version_no", name="uq_project_version"),)


class MusicAsset(Base):
    __tablename__ = "music_asset"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    project_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("music_project.id"))
    version_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("music_version.id"))
    kind: Mapped[str] = mapped_column(String(30))  # audio/midi/image/...
    storage_key: Mapped[str] = mapped_column(String(500))
    sha256: Mapped[str | None] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    source_type: Mapped[str] = mapped_column(String(20), default="generated")  # native/extracted/transcribed/recorded
    rights_id: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class AgentSession(Base):
    __tablename__ = "agent_session"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_user.id"), nullable=False)
    project_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("music_project.id"))
    title: Mapped[str] = mapped_column(String(200), default="新对话")
    messages: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)


class Task(Base):
    __tablename__ = "task"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_user.id"), nullable=False)
    project_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("music_project.id"))
    task_type: Mapped[str] = mapped_column(String(40))
    state: Mapped[str] = mapped_column(String(30), default="QUEUED")
    progress: Mapped[float | None] = mapped_column(Float)
    idempotency_key: Mapped[str | None] = mapped_column(String(100))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(Text)
    events: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)

    __table_args__ = (UniqueConstraint("tenant_id", "idempotency_key", name="uq_tenant_idem"),)


class ModelCapability(Base):
    __tablename__ = "model_capability"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    model_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(40), default="deepseek")
    base_url: Mapped[str | None] = mapped_column(String(300))
    capabilities: Mapped[list] = mapped_column(JSON, default=list)  # json/tool/stream/context
    weight_sha256: Mapped[str | None] = mapped_column(String(64))
    license_id: Mapped[str | None] = mapped_column(String(40))
    health: Mapped[str] = mapped_column(String(20), default="unknown")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    benchmark: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class QuotaAccount(Base):
    __tablename__ = "quota_account"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_user.id"), nullable=False)
    quota_type: Mapped[str] = mapped_column(String(30), default="tokens")
    balance: Mapped[float] = mapped_column(Float, default=0.0)
    used: Mapped[float] = mapped_column(Float, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    actor_id: Mapped[str | None] = mapped_column(String(32))
    action: Mapped[str] = mapped_column(String(80))
    target: Mapped[str | None] = mapped_column(String(200))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
