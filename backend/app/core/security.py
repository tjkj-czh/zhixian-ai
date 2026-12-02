"""密码哈希与 JWT 令牌。

- 密码使用 bcrypt_sha256：先做 SHA-256 预哈希，规避 bcrypt 72 字节截断；
  同时保留 bcrypt 校验能力，兼容历史哈希。
- Access Token 短有效期（默认 15 分钟），携带 sid 绑定服务端会话；
  Refresh Token 独立类型、最长 7 天、一次性轮换。
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from jose import JWTError, jwt
from passlib.context import CryptContext

from .config import settings

pwd_context = CryptContext(schemes=["bcrypt_sha256", "bcrypt"], deprecated="auto")

TokenType = Literal["access", "refresh"]


class TokenError(Exception):
    """令牌解析失败，code 用于区分过期 / 无效 / 类型不符。"""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _check_password_complexity(password: str) -> None:
    if not isinstance(password, str) or not password:
        raise ValueError("密码不能为空")
    if len(password) < settings.PASSWORD_MIN_LENGTH:
        raise ValueError(f"密码至少 {settings.PASSWORD_MIN_LENGTH} 位")
    if len(password) > settings.PASSWORD_MAX_LENGTH:
        raise ValueError(f"密码最长 {settings.PASSWORD_MAX_LENGTH} 位")
    if not any(c.isalpha() for c in password):
        raise ValueError("密码必须包含字母")
    if not any(c.isdigit() for c in password):
        raise ValueError("密码必须包含数字")


def hash_password(password: str) -> str:
    _check_password_complexity(password)
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    if not plain or not hashed or len(plain) > settings.PASSWORD_MAX_LENGTH * 4:
        return False
    try:
        return pwd_context.verify(plain, hashed)
    except Exception:
        return False


def password_issue(password: str) -> str | None:
    """返回密码不合规原因，合规返回 None（供接口做 400 提示）。"""
    try:
        _check_password_complexity(password)
        return None
    except ValueError as exc:
        return str(exc)


def _base_payload(sub: str, sid: str, typ: TokenType, seconds: int,
                  role: str, tenant_id: str) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    return {
        "sub": str(sub),
        "sid": sid,
        "typ": typ,
        "role": role,
        "tid": tenant_id,
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "iat": now,
        "nbf": now,
        "exp": now + timedelta(seconds=seconds),
        "jti": secrets.token_urlsafe(16),
    }


def create_access_token(user_id: str, session_id: str, role: str = "user",
                        tenant_id: str = "", minutes: int | None = None) -> tuple[str, datetime]:
    expires_in = (minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES) * 60
    now = datetime.now(timezone.utc)
    payload = _base_payload(user_id, session_id, "access", expires_in, role, tenant_id)
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, now + timedelta(seconds=expires_in)


def create_refresh_token(user_id: str, session_id: str, role: str = "user",
                         tenant_id: str = "", days: int | None = None) -> tuple[str, datetime]:
    expires_in = (days or settings.REFRESH_TOKEN_EXPIRE_DAYS) * 86400
    now = datetime.now(timezone.utc)
    payload = _base_payload(user_id, session_id, "refresh", expires_in, role, tenant_id)
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, now + timedelta(seconds=expires_in)


def decode_token(token: str, expected: TokenType = "access") -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            audience=settings.JWT_AUDIENCE,
            issuer=settings.JWT_ISSUER,
            options={"require_exp": True, "require_sub": True},
        )
    except jwt.ExpiredSignatureError:
        raise TokenError("token_expired", "登录已过期，请重新登录")
    except JWTError:
        raise TokenError("token_invalid", "登录凭证无效")
    if payload.get("typ") != expected:
        raise TokenError("token_type_mismatch", "令牌类型不正确")
    if not payload.get("sid"):
        raise TokenError("token_invalid", "登录凭证缺少会话标识")
    return payload


def refresh_token_hash(token: str) -> str:
    """Refresh Token 仅以哈希形式落库，数据库泄露也无法直接复用。"""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
