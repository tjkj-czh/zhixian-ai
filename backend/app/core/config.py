"""应用配置：环境变量驱动，密钥不硬编码。"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # 应用
    APP_NAME: str = "知弦 AI 音乐创作平台"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = True
    API_PREFIX: str = "/api/v1"

    # 安全
    SECRET_KEY: str = "zhixian-dev-secret-change-me-32bytes!!"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7

    # 数据库（PostgreSQL 为真源；无密码时可用 SQLite 兜底便于离线开发）
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/zhixian"
    DB_ECHO: bool = False

    # 对象存储（本地目录兜底，可切 S3）
    STORAGE_BACKEND: str = "local"
    STORAGE_ROOT: str = "storage"

    # LLM Gateway（OpenAI 兼容）
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.deepseek.com/v1"
    LLM_MODEL: str = "deepseek-chat"
    LLM_TIMEOUT: int = 60
    LLM_MAX_RETRIES: int = 2

    # 前端
    CORS_ORIGINS: list[str] = ["http://127.0.0.1:5180", "http://localhost:5180",
                               "http://127.0.0.1:5173", "http://localhost:5173"]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
