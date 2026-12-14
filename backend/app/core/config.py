"""应用配置：环境变量驱动，密钥不硬编码。

三套环境：development / test / production，数据库统一 PostgreSQL。
- development：本地开发，允许默认密钥与 DEBUG
- test：由测试夹具注入独立测试库与测试密钥
- production：启动时强校验密钥强度、数据库口令、DEBUG、CORS，不合法直接拒绝启动
"""
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

# 已知弱密钥，生产环境一律拒绝
WEAK_SECRETS = {
    "zhixian-dev-secret-change-me-32bytes!!",
    "change-this-in-production",
    "change-this-jwt-in-production",
    "secret",
    "changeme",
    "test-secret-key-for-pytest-only-32bytes",
    "please-generate-with-python-secrets-token-hex-32",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
    )

    # 应用
    APP_NAME: str = "知弦 AI 音乐创作平台"
    APP_VERSION: str = "2.1.0"
    ENV: Literal["development", "test", "production"] = "development"
    DEBUG: bool = True
    API_PREFIX: str = "/api/v1"

    # 安全 / JWT
    SECRET_KEY: str = "zhixian-dev-secret-change-me-32bytes!!"
    JWT_ALGORITHM: str = "HS256"
    JWT_ISSUER: str = "zhixian"
    JWT_AUDIENCE: str = "zhixian-web"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    # Refresh 轮换宽限期：旧凭证被本会话轮换后，在此窗口内再次出现视为
    # 多标签页并发重试（幂等拒绝，不撤销会话）；超出窗口才判定为泄露。
    REFRESH_ROTATION_GRACE_SECONDS: float = 30.0

    # Refresh Token Cookie（HttpOnly + SameSite；生产强制 Secure）
    REFRESH_COOKIE_NAME: str = "zx_refresh"
    COOKIE_SECURE: bool | None = None  # None -> 按环境推导
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    COOKIE_DOMAIN: str | None = None

    # 登录防护
    LOGIN_MAX_ATTEMPTS: int = 5
    LOGIN_WINDOW_SECONDS: int = 900
    LOGIN_LOCK_SECONDS: int = 300
    PASSWORD_MIN_LENGTH: int = 8
    PASSWORD_MAX_LENGTH: int = 128
    # 限流容量与清理：进程内降级模式下限制键数量并惰性清理，防止无界增长
    LOGIN_LIMITER_MAX_KEYS: int = 10000
    LOGIN_LIMITER_CLEANUP_EVERY: int = 200
    # 全局请求维度限流窗口内的最大失败数（防爆破跨账号 dispersed 攻击）
    LOGIN_GLOBAL_MAX_ATTEMPTS: int = 200
    # 可信代理：只有来源 IP 在此白名单内且 TRUST_PROXY 开启时才采信 X-Forwarded-For
    TRUST_PROXY: bool = False
    TRUSTED_PROXY_IPS: list[str] = []
    # Redis 共享限流（可选）：配置后多实例共享；不可达时降级到进程内并记录
    REDIS_URL: str | None = None
    MULTI_INSTANCE: bool = False

    # 数据库：PostgreSQL 为唯一真源
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/zhixian"
    DB_ECHO: bool = False

    # 对象存储（本地目录兜底，可切 S3）
    STORAGE_BACKEND: Literal["local"] = "local"
    STORAGE_ROOT: str = "storage"

    # LLM Gateway（OpenAI 兼容）
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.deepseek.com/v1"
    LLM_MODEL: str = "deepseek-chat"
    LLM_TIMEOUT: int = 60
    LLM_MAX_RETRIES: int = 2
    LLM_PROVIDER_SECRET: str = ""
    CREATION_QUEUE_MAX_PER_USER: int = 6

    # 器乐样带音源。未提供时使用内置合成器。
    MUSIC_SOUNDFONT: str = ""
    MUSIC_FLUIDSYNTH: str = "fluidsynth"
    MUSIC_VOCAL_PORT: int | None = None
    MUSIC_VOCAL_API_KEY: str = ""
    MUSIC_VOCAL_LM_MODEL_PATH: str = "acestep-5Hz-lm-0.6B"
    MUSIC_VOCAL_BATCH_SIZE: int = 2
    MUSIC_VOCAL_ASR_MODEL_PATH: str = ""

    # 声音模块：上传/时长/分析资源全部可配置，前后端共用同一套标准
    VOICE_MAX_PROFILES: int = 20
    AUDIO_MAX_UPLOAD_MB: int = 20
    AUDIO_MIN_SECONDS: float = 3.0
    AUDIO_MAX_SECONDS: float = 60.0
    AUDIO_MAX_DECODED_SAMPLES: int = 3_000_000
    AUDIO_UPLOAD_CHUNK_BYTES: int = 1024 * 1024
    AUDIO_ANALYSIS_WORKERS: int = 2
    AUDIO_ANALYSIS_CONCURRENCY: int = 2
    AUDIO_ANALYSIS_TIMEOUT_SECONDS: float = 25.0
    AUDIO_ANALYSIS_QUEUE_TIMEOUT_SECONDS: float = 10.0
    # 等待队列硬上限（P0-12）：排队中的请求超过该值直接拒绝，防止在途许可
    # 长时间被占时内存与连接被无界排队拖垮。
    AUDIO_ANALYSIS_QUEUE_MAX_DEPTH: int = 32
    AUDIO_ANALYSIS_GLOBAL_CONCURRENCY: int = 4
    AUDIO_ANALYSIS_HARD_TIMEOUT_SECONDS: float = 30.0
    AUDIO_ANALYSIS_WORKER_MEMORY_MB: int = 384
    AUDIO_SHUTDOWN_TIMEOUT_SECONDS: float = 5.0
    UPLOAD_DEDUP_WINDOW_SECONDS: int = 600
    RANGE_MIN_CONFIDENCE: float = 0.6
    RANGE_MIN_DURATION: float = 0.25
    RANGE_DEVIATION_TOLERANCE_CENTS: float = 50.0
    RANGE_MAX_DEVIATION_CENTS: float = 60.0
    MAX_REQUEST_BYTES: int = 21 * 1024 * 1024
    UPLOAD_MAX_IN_FLIGHT: int = 4

    # 前端 / CORS / 安全响应头
    CORS_ORIGINS: list[str] = [
        "http://127.0.0.1:5180", "http://localhost:5180",
        "http://127.0.0.1:5173", "http://localhost:5173",
    ]
    TRUSTED_HOSTS: list[str] = ["127.0.0.1", "localhost", "testserver"]
    FORCE_HTTPS: bool = False
    SECURITY_HEADERS: bool = True
    FRONTEND_DIST: str = "../frontend/dist"

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")

    @property
    def is_production(self) -> bool:
        return self.ENV == "production"

    @property
    def cookie_secure(self) -> bool:
        if self.COOKIE_SECURE is not None:
            return self.COOKIE_SECURE
        return self.is_production

    @model_validator(mode="after")
    def _validate(self) -> "Settings":
        if not self.is_postgres:
            raise ValueError(
                "DATABASE_URL 必须指向 PostgreSQL（postgresql+psycopg://...），项目已移除 SQLite 支持"
            )
        if not self.STORAGE_ROOT.strip():
            raise ValueError("STORAGE_ROOT 不能为空")
        if not 1 <= self.LLM_TIMEOUT <= 120 or not 0 <= self.LLM_MAX_RETRIES <= 4:
            raise ValueError("LLM 超时须为 1–120 秒，重试次数须为 0–4")
        if self.CREATION_QUEUE_MAX_PER_USER < 1 or not 1 <= self.MUSIC_VOCAL_BATCH_SIZE <= 2:
            raise ValueError("CREATION_QUEUE_MAX_PER_USER 必须为正数，MUSIC_VOCAL_BATCH_SIZE 须为 1–2")
        if self.ACCESS_TOKEN_EXPIRE_MINUTES <= 0 or self.ACCESS_TOKEN_EXPIRE_MINUTES > 120:
            raise ValueError("ACCESS_TOKEN_EXPIRE_MINUTES 必须在 1~120 分钟之间")
        if self.REFRESH_TOKEN_EXPIRE_DAYS <= 0 or self.REFRESH_TOKEN_EXPIRE_DAYS > 30:
            raise ValueError("REFRESH_TOKEN_EXPIRE_DAYS 必须在 1~30 天之间")
        if min(self.UPLOAD_MAX_IN_FLIGHT, self.AUDIO_ANALYSIS_GLOBAL_CONCURRENCY,
               self.AUDIO_ANALYSIS_WORKER_MEMORY_MB, self.AUDIO_SHUTDOWN_TIMEOUT_SECONDS,
               self.AUDIO_ANALYSIS_HARD_TIMEOUT_SECONDS) <= 0:
            raise ValueError("音频资源上限必须为正数")

        if not self.is_production:
            return self

        errors: list[str] = []
        if self.MULTI_INSTANCE and not self.REDIS_URL:
            errors.append("多实例生产环境必须配置 REDIS_URL")
        secret = (self.SECRET_KEY or "").strip()
        if secret.lower() in WEAK_SECRETS or len(secret) < 32:
            errors.append("SECRET_KEY 生产环境必须为 >=32 位的随机字符串，且不得使用默认值")
        if self.DEBUG:
            errors.append("生产环境禁止 DEBUG=true")
        database = make_url(self.DATABASE_URL)
        if not database.password or database.password.lower() in {
            "postgres", "password", "strong-password", "replace-me", "changeme"
        }:
            errors.append("生产环境数据库口令必须配置且不得使用样例")
        for origin in self.CORS_ORIGINS:
            parsed = urlsplit(origin)
            if (parsed.scheme != "https" or not parsed.hostname or parsed.path or parsed.query
                    or parsed.fragment or parsed.username or "*" in origin):
                errors.append("生产环境 CORS 来源必须为完整的 HTTPS Origin")
                break
        if not self.TRUSTED_HOSTS or "*" in self.TRUSTED_HOSTS:
            errors.append("生产环境必须配置明确的 TRUSTED_HOSTS")
        if self.COOKIE_SECURE is False:
            errors.append("生产环境 Refresh Cookie 必须启用 Secure")
        if self.COOKIE_SAMESITE == "none" and not self.cookie_secure:
            errors.append("SameSite=None 必须同时启用 Secure")
        if errors:
            raise ValueError("生产配置校验失败：\n- " + "\n- ".join(errors))
        return self


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
