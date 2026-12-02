"""认证 API：注册 / 登录 / 刷新 / 退出 / 会话撤销 / 当前用户。

安全要点：
- 用户名 NFKC 规范化 + 全局唯一（数据库唯一索引），并发注册由约束兜底
- 注册时 租户 + 用户 + 配额 + 会话 在同一事务内完成，失败整体回滚
- Access Token 15 分钟；Refresh Token 仅存 HttpOnly Cookie，服务端保存哈希并一次性轮换
- 账号停用 / 会话撤销后，旧 Access Token 立即失效（由统一认证依赖校验）
"""
from __future__ import annotations

import unicodedata
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from ...core.auth import AuthContext, client_ip, get_auth_context, log_login, write_audit
from ...core.config import settings
from ...core.database import get_db
from ...core.rate_limit import login_limiter
from ...core.membership import ensure_free_subscription, ensure_member_seed
from ...core.rbac import assign_role, resolve_menu_codes
from ...core.security import (
    TokenError, create_access_token, create_refresh_token, decode_token,
    hash_password, password_issue, refresh_token_hash, verify_password,
)
from ...domain.models import AuthSession, QuotaAccount, Tenant, User, now, uid

router = APIRouter(prefix="/auth", tags=["认证"])

COOKIE_PATH = f"{settings.API_PREFIX}/auth"


class RegisterIn(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=1, max_length=256)
    email: str | None = Field(default=None, max_length=120)
    display_name: str | None = Field(default=None, max_length=64)
    tenant_name: str | None = Field(default=None, max_length=120)


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class RefreshIn(BaseModel):
    refresh_token: str | None = None


def normalize_username(raw: str) -> str:
    """统一用户名规范：NFKC、去首尾空白、转小写。"""
    return unicodedata.normalize("NFKC", raw or "").strip().lower()


def _user_payload(u: User) -> dict:
    return {
        "id": u.id, "username": u.username,
        "display_name": u.display_name or u.username,
        "email": u.email, "role": u.role,
        "tenant_id": u.tenant_id, "is_active": bool(u.is_active),
    }


def _no_store(resp: Response) -> None:
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Pragma"] = "no-cache"


def _set_refresh_cookie(response: Response, token: str, expires_at: datetime) -> None:
    max_age = max(0, int((expires_at - datetime.now(timezone.utc).replace(tzinfo=None)).total_seconds()))
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=token,
        max_age=max_age,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
        domain=settings.COOKIE_DOMAIN,
        path=COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(settings.REFRESH_COOKIE_NAME, path=COOKIE_PATH,
                           domain=settings.COOKIE_DOMAIN)


def _issue_tokens(user: User, session: AuthSession) -> tuple[str, datetime]:
    """签发 Refresh Token 并写入会话哈希；Access Token 由调用方按需签发。"""
    refresh, refresh_exp = create_refresh_token(user.id, session.id, user.role, user.tenant_id)
    session.refresh_hash = refresh_token_hash(refresh)
    session.expires_at = refresh_exp.replace(tzinfo=None)
    session.last_used_at = now()
    return refresh, refresh_exp


@router.post("/register")
def register(data: RegisterIn, request: Request, response: Response,
             db: Session = Depends(get_db)):
    username = normalize_username(data.username)
    if len(username) < 2:
        raise HTTPException(422, "用户名至少 2 个字符（不含空白）")
    issue = password_issue(data.password)
    if issue:
        raise HTTPException(422, issue)

    # 快速失败（真正的并发安全由全局唯一索引保证）
    if db.query(User.id).filter(User.username == username).first():
        raise HTTPException(409, "用户名已存在")

    tenant_id, user_id, session_id = uid(), uid(), uid()
    tenant = Tenant(id=tenant_id, name=(data.tenant_name or f"{username}的空间")[:120])
    user = User(
        id=user_id, tenant_id=tenant_id, username=username,
        email=(data.email or None), display_name=(data.display_name or data.username)[:64],
        password_hash=hash_password(data.password), role="user", is_active=True,
    )
    quota = QuotaAccount(tenant_id=tenant_id, user_id=user_id, quota_type="tokens", balance=10000.0)
    session = AuthSession(
        id=session_id, tenant_id=tenant_id, user_id=user_id, refresh_hash="pending",
        user_agent=(request.headers.get("user-agent") or "")[:300], ip=client_ip(request),
        expires_at=now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    try:
        # 分阶段 flush：SQLAlchemy 对无 relationship 的模型不保证按外键排序，
        # 显式按 租户 → 用户 → 配额/会话 落库，整个过程仍在同一事务内。
        db.add(tenant)
        db.flush()
        db.add(user)
        db.flush()
        db.add_all([quota, session])
        db.flush()
        refresh, _ = _issue_tokens(user, session)
        assign_role(db, user_id, tenant_id, "user")
        ensure_member_seed(db, commit=False)
        db.flush()
        ensure_free_subscription(db, user_id, tenant_id)
        write_audit(db, tenant_id=tenant_id, actor_id=user_id,
                    action="auth.register", target=user_id,
                    details={"ip": client_ip(request)})
        log_login(db, username=username, user_id=user_id, request=request,
                  status_text="success")
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "用户名已存在")
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(500, "注册失败，请稍后重试")

    access, _ = create_access_token(user.id, session.id, user.role, user.tenant_id)
    _set_refresh_cookie(response, refresh, session.expires_at)
    _no_store(response)
    return {"token": access, "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user": _user_payload(user)}


@router.post("/login")
def login(data: LoginIn, request: Request, response: Response,
          db: Session = Depends(get_db)):
    username = normalize_username(data.username)
    ip = client_ip(request)
    limiter_key = f"{ip}|{username}"
    wait = login_limiter.retry_after(limiter_key)
    if wait:
        raise HTTPException(429, f"登录尝试过于频繁，请 {wait} 秒后再试",
                            headers={"Retry-After": str(wait)})

    user = db.query(User).filter(User.username == username).first()
    if not user or not verify_password(data.password, user.password_hash):
        locked = login_limiter.record_failure(limiter_key)
        write_audit(db, tenant_id=user.tenant_id if user else None,
                    actor_id=user.id if user else None, action="auth.login_failed",
                    target=username, details={"ip": ip, "locked": bool(locked)})
        log_login(db, username=username, user_id=user.id if user else None,
                  request=request, status_text="failed", reason="用户名或密码错误")
        db.commit()
        if locked:
            raise HTTPException(429, f"登录失败次数过多，请 {locked} 秒后再试",
                                headers={"Retry-After": str(locked)})
        raise HTTPException(401, "用户名或密码错误")

    if not user.is_active:
        write_audit(db, tenant_id=user.tenant_id, actor_id=user.id,
                    action="auth.login_blocked", target=user.id, details={"ip": ip})
        log_login(db, username=username, user_id=user.id, request=request,
                  status_text="blocked", reason="账号已停用")
        db.commit()
        raise HTTPException(403, "账号已停用，请联系管理员")

    login_limiter.reset(limiter_key)
    session = AuthSession(
        id=uid(), tenant_id=user.tenant_id, user_id=user.id, refresh_hash="pending",
        user_agent=(request.headers.get("user-agent") or "")[:300], ip=ip,
        expires_at=now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(session)
    refresh, _ = _issue_tokens(user, session)
    write_audit(db, tenant_id=user.tenant_id, actor_id=user.id,
                action="auth.login", target=user.id, details={"ip": ip})
    log_login(db, username=username, user_id=user.id, request=request,
              status_text="success")
    db.commit()

    access, _ = create_access_token(user.id, session.id, user.role, user.tenant_id)
    _set_refresh_cookie(response, refresh, session.expires_at)
    _no_store(response)
    return {"token": access, "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user": _user_payload(user)}


@router.post("/refresh")
def refresh_session(request: Request, response: Response,
                    data: RefreshIn | None = None, db: Session = Depends(get_db)):
    # CSRF：Cookie 认证只接受同源请求
    origin = request.headers.get("origin")
    if origin and origin not in settings.CORS_ORIGINS:
        raise HTTPException(403, "非法来源")

    token = (request.cookies.get(settings.REFRESH_COOKIE_NAME)
             or (data.refresh_token if data else None))
    if not token:
        raise HTTPException(401, "缺少刷新凭证，请重新登录")

    try:
        payload = decode_token(token, "refresh")
    except TokenError as exc:
        _clear_refresh_cookie(response)
        raise HTTPException(401, exc.message, headers={"X-Token-Error": exc.code})

    session = db.get(AuthSession, payload.get("sid"))
    if not session or session.revoked_at is not None or session.expires_at < now():
        _clear_refresh_cookie(response)
        raise HTTPException(401, "登录已失效，请重新登录")

    user = db.get(User, session.user_id)
    if not user or not user.is_active:
        session.revoked_at = now()
        session.revoked_reason = "account_disabled"
        db.commit()
        _clear_refresh_cookie(response)
        raise HTTPException(403, "账号已停用，请联系管理员")

    if session.refresh_hash != refresh_token_hash(token):
        # 旧令牌被复用：视为泄露，撤销该用户全部会话
        db.query(AuthSession).filter(AuthSession.user_id == user.id,
                                     AuthSession.revoked_at.is_(None)) \
            .update({"revoked_at": now(), "revoked_reason": "token_reuse"},
                    synchronize_session=False)
        write_audit(db, tenant_id=user.tenant_id, actor_id=user.id,
                    action="auth.refresh_reuse", target=session.id,
                    details={"ip": client_ip(request)})
        db.commit()
        _clear_refresh_cookie(response)
        raise HTTPException(401, "登录状态异常，请重新登录")

    refresh, _ = _issue_tokens(user, session)
    write_audit(db, tenant_id=user.tenant_id, actor_id=user.id,
                action="auth.refresh", target=session.id, details={"ip": client_ip(request)})
    db.commit()

    access, _ = create_access_token(user.id, session.id, user.role, user.tenant_id)
    _set_refresh_cookie(response, refresh, session.expires_at)
    _no_store(response)
    return {"token": access, "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user": _user_payload(user)}


@router.get("/me")
def me(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    # 权限与菜单由服务端从 sys_user_role / sys_role_menu 实时解析，不信任本地缓存
    return {
        "user": _user_payload(ctx.user), "session_id": ctx.session_id,
        "roles": ctx.roles, "permissions": sorted(ctx.permissions),
        "menus": resolve_menu_codes(db, ctx.user_id),
    }


@router.post("/logout")
def logout(response: Response, ctx: AuthContext = Depends(get_auth_context),
           db: Session = Depends(get_db)):
    session = db.get(AuthSession, ctx.session_id)
    if session and session.revoked_at is None:
        session.revoked_at = now()
        session.revoked_reason = "logout"
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id,
                action="auth.logout", target=ctx.session_id)
    db.commit()
    _clear_refresh_cookie(response)
    _no_store(response)
    return {"message": "已退出登录"}


@router.post("/logout-all")
def logout_all(response: Response, ctx: AuthContext = Depends(get_auth_context),
               db: Session = Depends(get_db)):
    db.query(AuthSession).filter(AuthSession.user_id == ctx.user_id,
                                 AuthSession.revoked_at.is_(None)) \
        .update({"revoked_at": now(), "revoked_reason": "logout_all"},
                synchronize_session=False)
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id, action="auth.logout_all")
    db.commit()
    _clear_refresh_cookie(response)
    return {"message": "已撤销全部会话"}


@router.get("/sessions")
def list_sessions(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    items = db.query(AuthSession).filter(
        AuthSession.user_id == ctx.user_id,
        AuthSession.revoked_at.is_(None),
        AuthSession.expires_at > now(),
    ).order_by(AuthSession.last_used_at.desc()).all()
    return {"sessions": [{
        "id": s.id, "ip": s.ip, "user_agent": s.user_agent,
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "last_used_at": s.last_used_at.isoformat() if s.last_used_at else None,
        "current": s.id == ctx.session_id,
    } for s in items]}


@router.delete("/sessions/{session_id}")
def revoke_session(session_id: str, ctx: AuthContext = Depends(get_auth_context),
                   db: Session = Depends(get_db)):
    s = db.get(AuthSession, session_id)
    if not s or s.user_id != ctx.user_id:
        raise HTTPException(404, "会话不存在")
    if s.revoked_at is None:
        s.revoked_at = now()
        s.revoked_reason = "revoked"
    write_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.user_id,
                action="auth.session_revoke", target=session_id)
    db.commit()
    return {"revoked": session_id}
