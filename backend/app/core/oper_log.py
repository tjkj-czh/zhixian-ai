"""操作日志：请求级落库，写日志失败绝不影响主流程。

只记录 /api/ 业务请求，排除健康检查、文档、静态资源；不记录请求体，避免敏感信息入库。
"""
from __future__ import annotations

from datetime import datetime

from ..domain.models import OperLog, now, uid
from .database import SessionLocal

SKIP_PREFIXES = (
    "/api/health", "/api/ready", "/api/docs", "/api/openapi.json",
    "/assets/", "/favicon",
)


def should_log(path: str) -> bool:
    return path.startswith("/api/") and not any(path.startswith(p) for p in SKIP_PREFIXES)


def module_of(path: str) -> str:
    parts = [p for p in path.split("/") if p]
    if len(parts) >= 3:
        return parts[2]
    return parts[-1] if parts else "api"


def write_log(data: dict) -> None:
    """同步写库，由中间件在线程池中调用。"""
    db = SessionLocal()
    try:
        db.add(OperLog(
            id=uid(), tenant_id=data.get("tenant_id"), user_id=data.get("user_id"),
            module=module_of(data.get("path", "")),
            action=f"{data.get('method', '')} {data.get('path', '')}"[:80],
            method=(data.get("method") or "")[:10],
            path=(data.get("path") or "")[:300],
            status_code=int(data.get("status_code", 200)),
            success=bool(data.get("success", True)),
            ip=data.get("ip"), user_agent=data.get("user_agent"),
            duration_ms=int(data.get("duration_ms", 0)),
            detail=data.get("detail") or {},
        ))
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


def build_entry(request, status_code: int, started_at: float, duration_ms: int) -> dict:
    actor = getattr(request.state, "actor", None) or {}
    return {
        "tenant_id": actor.get("tenant_id"),
        "user_id": actor.get("user_id"),
        "method": request.method,
        "path": request.url.path,
        "status_code": status_code,
        "success": status_code < 400,
        "ip": (request.headers.get("x-forwarded-for", "").split(",")[0].strip()
               or (request.client.host if request.client else "unknown"))[:64],
        "user_agent": (request.headers.get("user-agent") or "")[:300],
        "duration_ms": duration_ms,
        "detail": {"query_keys": sorted(request.query_params.keys())},
        "started_at": started_at,
    }


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")
