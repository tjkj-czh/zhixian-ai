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
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import update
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
                           domain=settings.COOKIE_DOMAIN, httponly=True,
                           secure=settings.cookie_secure, samesite=settings.COOKIE_SAMESITE)


def _check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if request.headers.get("sec-fetch-site") == "cross-site" or (
        origin and origin not in settings.CORS_ORIGINS and origin != str(request.base_url).rstrip("/")
    ):
        raise HTTPException(403, "非法来源")


def _refresh_error(status_code: int, message: str, token_error: str | None = None):
    response = JSONResponse({"detail": message}, status_code=status_code)
    if token_error:
        response.headers["X-Token-Error"] = token_error
    _clear_refresh_cookie(response)
    _no_store(response)
    return response


def _issue_tokens(user: User, session: AuthSession) -> tuple[str, datetime, str]:
    """签发 Refresh Token 并写入会话哈希；Access Token 由调用方按需签发。

    返回 (refresh, expires_at, jti)。jti 写入 replaced_by 作为轮换链追踪依据：
    旧凭证在轮换后短时间内再次出现，可据此判定为并发重试而非泄露。
    """
    refresh, refresh_exp = create_refresh_token(user.id, session.id, user.role, user.tenant_id)
    session.refresh_hash = refresh_token_hash(refresh)
    session.expires_at = refresh_exp.replace(tzinfo=None)
    session.last_used_at = now()
    jti = decode_token(refresh, "refresh").get("jti") or ""
    return refresh, refresh_exp, jti


@router.post("/register")
def register(data: RegisterIn, request: Request, response: Response,
             db: Session = Depends(get_db)):
    _check_origin(request)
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
        refresh, _, _ = _issue_tokens(user, session)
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
            "session_id": session.id,
            "user": _user_payload(user)}


@router.post("/login")
def login(data: LoginIn, request: Request, response: Response,
          db: Session = Depends(get_db)):
    _check_origin(request)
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
    refresh, _, _ = _issue_tokens(user, session)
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
            "session_id": session.id,
            "user": _user_payload(user)}


@router.post("/refresh")
def refresh_session(request: Request, response: Response,
                    data: RefreshIn | None = None, db: Session = Depends(get_db)):
    # 请求到达时间：用于区分「并发重试」与「顺序复用」。
    # 真正并发：请求 B 在 A 完成轮换前已到达并排队等锁 → arrived_at <= last_used_at。
    # 顺序复用：请求在轮换完成后才发出 → arrived_at > last_used_at（判为泄露）。
    # 到达时刻由最外层 ASGI 中间件（OperationLogMiddleware）在 scope 中记录，
    # 而不是在本路由函数入口记录——后者受 GIL 调度影响，并发线程进入路由的
    # 先后顺序不稳定，会把并发重试误判成顺序重放并撤销整个会话家族。
    # query_params/body 解析、依赖注入、DB 连接获取都发生在到达之后，不计入。
    arrived_at = request.state.arrived_at if hasattr(request.state, "arrived_at") else now()
    _check_origin(request)

    token = (request.cookies.get(settings.REFRESH_COOKIE_NAME)
             or (data.refresh_token if data else None))
    if not token:
        raise HTTPException(401, "缺少刷新凭证，请重新登录")

    try:
        payload = decode_token(token, "refresh")
    except TokenError as exc:
        return _refresh_error(401, exc.message, exc.code)

    expected_session = request.headers.get("x-zx-session")
    if expected_session and payload["sid"] != expected_session:
        raise HTTPException(409, "刷新凭证已切换会话")


    # 事务级行锁：校验旧凭证→生成新凭证→更新哈希在同一事务内串行完成。
    # 同一会话的并发刷新在此排队，保证旧令牌至多产生一个有效后继。
    session = db.query(AuthSession).filter(AuthSession.id == payload.get("sid")) \
        .with_for_update(nowait=False).first()
    if not session or session.revoked_at is not None or session.expires_at < now():
        db.rollback()
        return _refresh_error(401, "登录已失效，请重新登录")

    user = db.get(User, session.user_id)
    if not user or not user.is_active:
        session.revoked_at = now()
        session.revoked_reason = "account_disabled"
        db.commit()
        return _refresh_error(403, "账号已停用，请联系管理员")

    # Token 与会话/租户强绑定，防止跨账号、跨租户重放
    if (payload.get("sub") != user.id or payload.get("tid") != user.tenant_id):
        db.rollback()
        return _refresh_error(401, "登录凭证与会话不匹配")

    old_hash = session.refresh_hash
    token_hash = refresh_token_hash(token)
    current_jti = payload.get("jti") or ""

    if token_hash == old_hash:
        # 正常轮换：持有当前有效凭证。纯 Core 条件更新（行锁已串行，条件更新双保险）：
        # 只有 refresh_hash 仍等于 old_hash 且会话未撤销时才写入，杜绝并发重入。
        # replaced_by 记录本凭证的 jti，供宽限期内识别并发重试。
        refresh, refresh_exp = create_refresh_token(
            user.id, session.id, user.role, user.tenant_id)
        updated = db.execute(
            update(AuthSession)
            .where(AuthSession.id == session.id,
                   AuthSession.refresh_hash == old_hash,
                   AuthSession.revoked_at.is_(None))
            .values(refresh_hash=refresh_token_hash(refresh),
                    expires_at=refresh_exp.replace(tzinfo=None),
                    last_used_at=now(), replaced_by=current_jti)
        )
        if updated.rowcount != 1:
            # 理论上行锁下不会发生；保守回滚并要求重试，绝不放宽安全语义
            db.rollback()
            raise HTTPException(409, "会话正在刷新，请重试")
        write_audit(db, tenant_id=user.tenant_id, actor_id=user.id,
                    action="auth.refresh", target=session.id, details={"ip": client_ip(request)})
        db.commit()
        access, _ = create_access_token(user.id, session.id, user.role, user.tenant_id)
        _set_refresh_cookie(response, refresh, session.expires_at)
        _no_store(response)
        return {"token": access, "token_type": "bearer",
                "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                "session_id": session.id,
                "user": _user_payload(user)}

    # hash 不匹配：区分「并发重试」与「凭证泄露」
    # 并发重试的判据（三者同时满足）：
    #   1. 本会话上一代凭证 jti 正好是本次 token（同一凭证的轮换链）；
    #   2. 本请求在轮换完成前就已到达（arrived_at <= 上一轮 last_used_at），
    #      说明它是排队等锁的并发请求，而非事后重放；
    #   3. 轮换发生在宽限期内（相对当前服务端时间，兜底防御时钟漂移与极端排队）。
    # P0-06 修复：旧实现 grace_start = last_used_at - Δ 恒成立（同源相减永真），
    # 现改为 now() - Δ 作为窗口起点，宽限期判断具备真实约束力。
    grace_start = now() - timedelta(seconds=settings.REFRESH_ROTATION_GRACE_SECONDS)
    if (session.replaced_by == current_jti
            and arrived_at <= session.last_used_at
            and session.last_used_at >= grace_start):
        write_audit(db, tenant_id=user.tenant_id, actor_id=user.id,
                    action="auth.refresh_concurrent", target=session.id,
                    details={"ip": client_ip(request)})
        db.commit()
        access, _ = create_access_token(user.id, session.id, user.role, user.tenant_id)
        _no_store(response)
        return {"token": access, "token_type": "bearer",
                "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                "session_id": session.id,
                "user": _user_payload(user),
                "refresh_deferred": True}

    # 真正的凭证复用：旧凭证被撤销/停用/非本会话上一代，撤销该用户全部会话
    db.query(AuthSession).filter(AuthSession.user_id == user.id,
                                 AuthSession.revoked_at.is_(None)) \
        .update({"revoked_at": now(), "revoked_reason": "token_reuse"},
                synchronize_session=False)
    write_audit(db, tenant_id=user.tenant_id, actor_id=user.id,
                action="auth.refresh_reuse", target=session.id,
                details={"ip": client_ip(request)})
    db.commit()
    return _refresh_error(401, "登录状态异常，请重新登录")


@router.get("/me")
def me(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    # 权限与菜单由服务端从 sys_user_role / sys_role_menu 实时解析，不信任本地缓存
    return {
        "user": _user_payload(ctx.user), "session_id": ctx.session_id,
        "roles": ctx.roles, "permissions": sorted(ctx.permissions),
        "menus": resolve_menu_codes(db, ctx.user_id),
    }


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    _check_origin(request)
    expected = request.headers.get("x-zx-session")
    token = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    payload = None
    if token:
        try:
            payload = decode_token(token, "refresh")
        except TokenError:
            pass
    cookie_session = payload.get("sid") if payload else None
    if not payload or (expected and cookie_session != expected):
        authorization = request.headers.get("authorization", "")
        if authorization.lower().startswith("bearer "):
            try:
                payload = decode_token(authorization[7:], "access")
            except TokenError:
                payload = None
        else:
            payload = None
    if not payload:
        return _refresh_error(401, "登录已失效，请重新登录") if not cookie_session else JSONResponse(
            {"detail": "注销凭证已切换会话"}, status_code=409)
    if expected and expected != payload["sid"]:
        raise HTTPException(409, "注销凭证已切换会话")
    session = db.query(AuthSession).filter_by(id=payload["sid"]).with_for_update().first()
    if (session and session.user_id == payload["sub"] and session.tenant_id == payload["tid"]
            and (payload["typ"] != "refresh" or session.refresh_hash == refresh_token_hash(token))):
        if session.revoked_at is None:
            session.revoked_at = now()
            session.revoked_reason = "logout"
            write_audit(db, tenant_id=session.tenant_id, actor_id=session.user_id,
                        action="auth.logout", target=session.id)
        db.commit()
    if not cookie_session or cookie_session == payload["sid"]:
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
