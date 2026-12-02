"""知弦 AI 音乐创作平台 V2.0 —— FastAPI 应用入口。"""
from __future__ import annotations
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .core.config import settings
from .core.database import Base, engine
from .core.errors import ApiError
from .api import v1_router
import uuid


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 建表（生产用 Alembic；此处保证开箱即用）
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="闻弦知意，为你成歌 —— 智能音乐创作平台 API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(v1_router, prefix=settings.API_PREFIX)


@app.exception_handler(ApiError)
async def handle_api_error(request: Request, exc: ApiError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message,
                           "trace_id": uuid.uuid4().hex, "retryable": exc.retryable,
                           "details": exc.details or {}}},
    )


@app.get("/api/health")
def health():
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}


@app.get("/")
def root():
    return {"name": settings.APP_NAME, "slogan": "闻弦知意，为你成歌",
            "version": settings.APP_VERSION, "api": settings.API_PREFIX}
