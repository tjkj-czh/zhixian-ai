"""知弦 AI 音乐创作平台 —— FastAPI 应用入口。

生产环境说明：
- 配置在导入期即完成校验（默认密钥 / 默认库口令 / DEBUG / CORS 不合法直接拒绝启动）
- 表结构由 Alembic 管理；仅 development/test 允许 create_all 兜底
- 启动时幂等补齐 RBAC 角色/菜单、会员等级与历史用户回填
- 若存在前端构建产物，自动挂载 SPA 并对历史路由回退 index.html
"""
from __future__ import annotations

import asyncio
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request as StarletteRequest

from .core import oper_log
from .core.config import settings
from .core.database import Base, SessionLocal, engine
from .core.errors import ApiError
from .core.readiness import check_database_contract, refresh_database_contract, validate_startup
from .core.readiness import checks as readiness_checks
from .core.request_limits import RequestLimits
from .domain.models import now
from .api import v1_router
from .services.storage_cleanup import cleanup_loop

DIST_DIR = (Path(__file__).resolve().parents[1] / settings.FRONTEND_DIST).resolve()


def _bootstrap_standard_data() -> None:
    """幂等补齐标准权限体系与会员基础数据；失败直接暴露，不静默降级。"""
    from .core.membership import ensure_free_subscription, ensure_member_seed
    from .core.rbac import backfill_user_roles, ensure_rbac_seed
    from .domain.models import User

    # Keep the startup lock on a dedicated transaction while the seed helpers
    # commit on their own session. Workers sharing a database seed in turn.
    with engine.begin() as startup, SessionLocal() as db:
        startup.exec_driver_sql("SET LOCAL lock_timeout = '30s'")
        startup.exec_driver_sql("SELECT pg_advisory_xact_lock(1515733587, 1)")
        ensure_rbac_seed(db)
        backfill_user_roles(db)
        ensure_member_seed(db)
        for user_id, tenant_id in db.query(User.id, User.tenant_id).all():
            ensure_free_subscription(db, user_id, tenant_id)
        db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    from .services.analysis_pool import shutdown, start
    if not settings.is_production:
        # 开发/测试兜底；生产必须通过 `alembic upgrade head` 建表
        Base.metadata.create_all(bind=engine)
    else:
        await run_in_threadpool(validate_startup)
    _bootstrap_standard_data()
    app.state.database_contract = await run_in_threadpool(check_database_contract)
    start()
    app.state.initialized = True
    cleanup = asyncio.create_task(cleanup_loop())
    contract_refresh = asyncio.create_task(refresh_database_contract(app.state))
    try:
        yield
    finally:
        app.state.initialized = False
        app.state.database_contract = None
        cleanup.cancel()
        contract_refresh.cancel()
        await asyncio.gather(cleanup, contract_refresh, return_exceptions=True)
        shutdown()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="闻弦知意，为你成歌 —— 智能音乐创作平台 API",
    lifespan=lifespan,
    docs_url="/api/docs" if not settings.is_production else None,
    redoc_url=None,
    openapi_url="/api/openapi.json" if not settings.is_production else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With", "X-ZX-Session", "Idempotency-Key"],
    expose_headers=["X-Token-Error"],
    max_age=600,
)

if settings.TRUSTED_HOSTS:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.TRUSTED_HOSTS)


app.add_middleware(RequestLimits)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    if settings.SECURITY_HEADERS:
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "microphone=(self), camera=()")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
            "style-src 'self' 'unsafe-inline'; font-src 'self' data:; "
            "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'",
        )
        if settings.is_production or settings.FORCE_HTTPS:
            response.headers.setdefault("Strict-Transport-Security",
                                        "max-age=31536000; includeSubDomains")
    return response


class OperationLogMiddleware:
    """纯 ASGI 中间件：不包装 receive，避免破坏 multipart / 流式上传请求体。"""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            # 请求到达服务器的最早时刻，供 refresh 并发/重放判据使用。
            # 必须在最外层 ASGI 中间件记录：若放到路由函数入口，多线程并发下
            # 受 GIL 调度影响，后进入路由的请求时间戳会晚于先完成轮换者的
            # last_used_at，从而被误判为「凭证泄露」并撤销整个会话家族。
            scope.setdefault("state", {})["arrived_at"] = now()
        if scope["type"] != "http" or not oper_log.should_log(scope.get("path", "")):
            await self.app(scope, receive, send)
            return
        t0 = time.perf_counter()
        status = {"code": 500}

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            await self._write(scope, 500, t0)
            raise
        await self._write(scope, status["code"], t0)

    @staticmethod
    async def _write(scope, status_code, t0):
        duration_ms = int((time.perf_counter() - t0) * 1000)
        request = StarletteRequest(scope)
        await run_in_threadpool(
            oper_log.write_log,
            oper_log.build_entry(request, status_code, t0, duration_ms),
        )


app.add_middleware(OperationLogMiddleware)


app.include_router(v1_router, prefix=settings.API_PREFIX)


@app.exception_handler(ApiError)
async def handle_api_error(request: Request, exc: ApiError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message,
                           "trace_id": uuid.uuid4().hex, "retryable": exc.retryable,
                           "details": exc.details or {}}},
    )


@app.exception_handler(Exception)
async def handle_unexpected(request: Request, exc: Exception):
    # 不向客户端泄露堆栈与配置；trace_id 供服务端日志关联
    trace_id = uuid.uuid4().hex
    if settings.DEBUG:
        import traceback
        traceback.print_exc()
    return JSONResponse(status_code=500, content={
        "error": {"code": "internal_error", "message": "服务暂时不可用，请稍后重试",
                  "trace_id": trace_id, "retryable": True, "details": {}},
    })


@app.get("/api/health")
def health():
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION,
            "env": settings.ENV}


@app.get("/api/ready")
def ready(request: Request):
    state = request.app.state
    failures = readiness_checks(getattr(state, "initialized", False), getattr(state, "database_contract", None))
    if failures:
        return JSONResponse({"status": "not_ready", "failed": failures}, status_code=503)
    return {"status": "ready"}


# ===== 生产 SPA：静态资源 + 前端路由回退 =====
if DIST_DIR.is_dir():
    assets_dir = DIST_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="spa-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
        candidate = (DIST_DIR / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(DIST_DIR)):
            return FileResponse(candidate)
        index = DIST_DIR / "index.html"
        if index.exists():
            return FileResponse(index, headers={"Cache-Control": "no-cache"})
        return JSONResponse(status_code=404, content={"detail": "前端产物不存在"})


@app.get("/")
def root():
    if (DIST_DIR / "index.html").exists():
        return FileResponse(DIST_DIR / "index.html", headers={"Cache-Control": "no-cache"})
    return {"name": settings.APP_NAME, "slogan": "闻弦知意，为你成歌",
            "version": settings.APP_VERSION, "api": settings.API_PREFIX}
