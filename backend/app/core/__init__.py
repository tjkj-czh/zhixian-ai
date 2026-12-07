from .config import settings, get_settings
from .database import Base, SessionLocal, engine, get_db
from .security import (
    hash_password, verify_password, password_issue,
    create_access_token, create_refresh_token, decode_token, TokenError,
)
from .errors import ApiError, error_response


def __getattr__(name: str):
    if name in {"AuthContext", "get_auth_context", "require_admin"}:
        from . import auth
        return getattr(auth, name)
    raise AttributeError(name)

__all__ = [
    "settings", "get_settings", "Base", "SessionLocal", "engine", "get_db",
    "hash_password", "verify_password", "password_issue",
    "create_access_token", "create_refresh_token", "decode_token", "TokenError",
    "AuthContext", "get_auth_context", "require_admin",
    "ApiError", "error_response",
]
