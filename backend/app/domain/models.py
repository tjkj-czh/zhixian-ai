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
    # 全局用户名登录：username 为规范化后的值，必须全局唯一（DB 级约束，不依赖先查后插）
    username: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(120), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(64))
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="user")  # user / admin
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    __table_args__ = (
        UniqueConstraint("tenant_id", "username", name="uq_tenant_user"),
        Index("ux_sys_user_username", "username", unique=True),
    )


class AuthSession(Base):
    """服务端会话：Access/Refresh 均绑定 sid，撤销后旧令牌立即失效。"""
    __tablename__ = "auth_session"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), ForeignKey("tenant.id"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_user.id"), nullable=False, index=True)
    refresh_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    user_agent: Mapped[str | None] = mapped_column(String(300))
    ip: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    last_used_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(String(40))
    replaced_by: Mapped[str | None] = mapped_column(String(32))

    __table_args__ = (Index("ix_auth_session_user_revoked", "user_id", "revoked_at"),)


class VoiceProfile(Base):
    __tablename__ = "voice_profile"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), ForeignKey("tenant.id"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_user.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), default="我的声音")
    profile_version: Mapped[str] = mapped_column(String(20), default="1.0")
    # 兼容字段：upload / test。规范来源见 measurement_source。
    source: Mapped[str] = mapped_column(String(20), default="upload")
    measurement_source: Mapped[str | None] = mapped_column(String(32))
    algorithm_version: Mapped[str | None] = mapped_column(String(40))
    min_midi: Mapped[float] = mapped_column(Float, default=60.0)
    max_midi: Mapped[float] = mapped_column(Float, default=72.0)
    comfort_min_midi: Mapped[float | None] = mapped_column(Float)
    comfort_max_midi: Mapped[float | None] = mapped_column(Float)
    voice_type: Mapped[str | None] = mapped_column(String(60))
    confidence: Mapped[float | None] = mapped_column(Float)
    features: Mapped[dict] = mapped_column(JSON, default=dict)
    data_quality: Mapped[dict] = mapped_column(JSON, default=dict)
    consent_scope: Mapped[dict] = mapped_column(JSON, default=dict)  # 分析/合成/训练分别授权
    measured_at: Mapped[datetime | None] = mapped_column(DateTime)
    assessed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class VoiceSample(Base):
    __tablename__ = "voice_sample"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_user.id"), nullable=False)
    profile_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("voice_profile.id"))
    filename: Mapped[str] = mapped_column(String(300))
    storage_key: Mapped[str] = mapped_column(String(500))
    sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    duration: Mapped[float | None] = mapped_column(Float)
    quality_flags: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class StorageCleanupTask(Base):
    """文件清理待办：数据库已提交但对象存储删除失败时落库，支持重试与核查。"""
    __tablename__ = "storage_cleanup_task"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    user_id: Mapped[str | None] = mapped_column(String(32))
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    reason: Mapped[str] = mapped_column(String(60), default="delete_profile")
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/done/failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime, default=now)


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

    __table_args__ = (
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_tenant_idem"),
        Index("ix_task_owner_history", "tenant_id", "user_id", "created_at", "id"),
    )


class LLMProviderConfig(Base):
    __tablename__ = "llm_provider_config"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(80))
    base_url: Mapped[str] = mapped_column(String(300))
    encrypted_key: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(150))
    json_output: Mapped[bool] = mapped_column(Boolean)
    capability: Mapped[str] = mapped_column(String(12), default="chat", server_default="chat")
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    preferred: Mapped[bool] = mapped_column(Boolean, default=False)
    revision: Mapped[str] = mapped_column(String(32), default=uid)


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


# ===================== RBAC：角色 / 菜单权限 / 关联 =====================

class Role(Base):
    """角色。tenant_id 为空表示平台内置角色，所有租户可用。"""
    __tablename__ = "sys_role"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("tenant.id"), nullable=True, index=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    description: Mapped[str | None] = mapped_column(String(200))
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    sort: Mapped[int] = mapped_column(Integer, default=100)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Menu(Base):
    """菜单 / 按钮权限。type: M=目录 C=菜单 F=按钮。perms 形如 admin:user:list。"""
    __tablename__ = "sys_menu"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    parent_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("sys_menu.id"), nullable=True, index=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    type: Mapped[str] = mapped_column(String(2), default="C")  # M/C/F
    perms: Mapped[str | None] = mapped_column(String(100), index=True)
    path: Mapped[str | None] = mapped_column(String(200))
    icon: Mapped[str | None] = mapped_column(String(40))
    sort: Mapped[int] = mapped_column(Integer, default=100)
    visible: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class RoleMenu(Base):
    __tablename__ = "sys_role_menu"
    role_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_role.id", ondelete="CASCADE"), primary_key=True)
    menu_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_menu.id", ondelete="CASCADE"), primary_key=True)


class UserRole(Base):
    __tablename__ = "sys_user_role"
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_user.id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_role.id", ondelete="CASCADE"), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    __table_args__ = (Index("ix_user_role_user", "user_id", "tenant_id"),)


# ===================== 日志：登录日志 / 操作日志 =====================

class LoginLog(Base):
    __tablename__ = "sys_login_log"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str | None] = mapped_column(String(32), index=True)
    username: Mapped[str] = mapped_column(String(64), index=True)
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20), default="success")  # success/failed/blocked
    reason: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class OperLog(Base):
    __tablename__ = "sys_oper_log"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str | None] = mapped_column(String(32), index=True)
    user_id: Mapped[str | None] = mapped_column(String(32), index=True)
    module: Mapped[str] = mapped_column(String(60), default="")
    action: Mapped[str] = mapped_column(String(80), default="")
    method: Mapped[str] = mapped_column(String(10), default="")
    path: Mapped[str] = mapped_column(String(300), default="")
    status_code: Mapped[int] = mapped_column(Integer, default=200)
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(300))
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


# ===================== 会员：等级 / 订阅 / 订单 =====================

class MemberLevel(Base):
    __tablename__ = "mem_level"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    price_cents: Mapped[int] = mapped_column(Integer, default=0)
    period_days: Mapped[int] = mapped_column(Integer, default=30)
    benefits: Mapped[list] = mapped_column(JSON, default=list)
    quota_tokens: Mapped[int] = mapped_column(Integer, default=10000)
    quota_compose: Mapped[int] = mapped_column(Integer, default=10)
    sort: Mapped[int] = mapped_column(Integer, default=100)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class MemberSubscription(Base):
    __tablename__ = "mem_subscription"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_user.id"), nullable=False, index=True)
    level_id: Mapped[str] = mapped_column(String(32), ForeignKey("mem_level.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active/expired/canceled
    start_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    end_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    auto_renew: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)

    __table_args__ = (Index("ix_member_sub_user_status", "user_id", "status"),)


class MemberOrder(Base):
    __tablename__ = "mem_order"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("sys_user.id"), nullable=False, index=True)
    level_id: Mapped[str] = mapped_column(String(32), ForeignKey("mem_level.id"), nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/paid/canceled/refunded
    out_trade_no: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
