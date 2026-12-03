"""统一认证上下文与授权依赖。

所有受保护接口只能通过 `get_auth_context` 取用户身份：
- 解析 Access Token（签名、过期、签发者、受众、类型）
- 校验服务端会话存在、未撤销、未过期
- 校验用户存在且 is_active
- 返回 user_id / tenant_id / role / is_active / session_id，业务层不得信任前端传入的身份
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ..domain.models import AuditLog, AuthSession, LoginLog, User
from .database import get_db
from .rbac import resolve_permissions, resolve_roles
from .security import TokenError, decode_token

bearer = HTTPBearer(auto_error=False)


@dataclass(slots=True)
class AuthContext:
    user: User
    session: AuthSession
    payload: dict
    roles: list[str] = field(default_factory=list)
    permissions: set[str] = field(default_factory=set)

    def can(self, perm: str) -> bool:
        return "super_admin" in self.roles or perm in self.permissions

    @property
    def user_id(self) -> str:
        return self.user.id

    @property
    def tenant_id(self) -> str:
        return self.user.tenant_id

    @property
    def role(self) -> str:
        return self.user.role

    @property
    def is_active(self) -> bool:
        return bool(self.user.is_active)

    @property
    def session_id(self) -> str:
        return self.session.id


def _unauthorized(message: str, code: str = "unauthenticated") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": code, "message": message},
        headers={"WWW-Authenticate": "Bearer"},
    )


def _session_state(session: AuthSession | None, now: datetime) -> str | None:
    if session is None:
        return "session_not_found"
    if session.revoked_at is not None:
        return "session_revoked"
    if session.expires_at and session.expires_at < now:
        return "session_expired"
    return None


def resolve_auth(credentials: HTTPAuthorizationCredentials | None,
                 db: Session, request: Request | None = None) -> AuthContext:
    if credentials is None or not credentials.credentials:
        raise _unauthorized("请先登录")
    try:
        payload = decode_token(credentials.credentials, "access")
    except TokenError as exc:
        raise _unauthorized(exc.message, exc.code)

    session = db.get(AuthSession, payload.get("sid"))
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    state = _session_state(session, now)
    if state:
        raise _unauthorized("登录已失效，请重新登录", state)
    if session.user_id != payload.get("sub"):
        raise _unauthorized("登录凭证与会话不匹配", "session_mismatch")

    user = db.get(User, session.user_id)
    if not user:
        raise _unauthorized("账号不存在", "user_not_found")
    if user.tenant_id != session.tenant_id:
        raise _unauthorized("登录凭证与租户不匹配", "tenant_mismatch")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail={"code": "account_disabled", "message": "账号已停用，请联系管理员"})

    ctx = AuthContext(
        user=user, session=session, payload=payload,
        roles=resolve_roles(db, user.id),
        permissions=resolve_permissions(db, user.id),
    )
    if request is not None:
        request.state.auth = ctx
        # 中间件在会话关闭后仍需身份：存普通值，避免 detached ORM 对象
        request.state.actor = {"user_id": user.id, "tenant_id": user.tenant_id}
    return ctx


def get_auth_context(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> AuthContext:
    return resolve_auth(credentials, db, request)


def require_admin(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
    if ctx.role != "admin" and not ctx.can("admin:overview"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail={"code": "forbidden", "message": "需要管理员权限"})
    return ctx


def require_permission(perm: str):
    """接口级权限依赖：角色权限来自 sys_role_menu → sys_menu.perms。"""
    def checker(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if not ctx.can(perm):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"code": "permission_denied", "message": f"缺少权限：{perm}"},
            )
        return ctx
    return checker


def log_login(db: Session, *, username: str, user_id: str | None, request: Request,
              status_text: str, reason: str | None = None) -> None:
    try:
        db.add(LoginLog(
            user_id=user_id, username=(username or "")[:64], ip=client_ip(request),
            user_agent=(request.headers.get("user-agent") or "")[:300],
            status=status_text, reason=(reason or "")[:120] or None,
        ))
    except Exception:
        pass


def client_ip(request: Request) -> str:
    """解析来源 IP：默认只信 TCP 对端，绝不直接信客户端提供的 X-Forwarded-For。

    仅当 TRUST_PROXY 开启、且 TCP 对端 IP 显式列入 TRUSTED_PROXY_IPS 白名单时，
    才采信 XFF；并从右向左跳过所有可信代理跳，取第一个不可信地址作为真实 IP，
    防止客户端伪造 XFF 前缀绕过限流。
    """
    from .config import settings

    peer = (request.client.host if request.client else "unknown")[:64]
    if not settings.TRUST_PROXY or peer not in settings.TRUSTED_PROXY_IPS:
        return peer
    forwarded = request.headers.get("x-forwarded-for", "")
    if not forwarded:
        return peer
    hops = [h.strip() for h in forwarded.split(",") if h.strip()]
    # 从右往左：跳过可信代理，取最靠近客户端的第一个不可信地址
    for hop in reversed(hops):
        if hop not in settings.TRUSTED_PROXY_IPS:
            return hop[:64]
    return peer


def write_audit(db: Session, *, tenant_id: str | None, actor_id: str | None,
                action: str, target: str | None = None, details: dict | None = None) -> None:
    """认证审计：审计失败不得影响主流程，但必须尽力落库。"""
    try:
        db.add(AuditLog(tenant_id=tenant_id or "system", actor_id=actor_id,
                        action=action, target=target, details=details or {}))
    except Exception:
        # 审计对象构造失败不应打断主流程；落库异常交由调用方的事务处理
        pass
