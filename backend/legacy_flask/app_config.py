"""应用配置：所有密钥/路径通过环境变量注入，禁止硬编码。"""
import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


class Config:
    BASE_DIR = BASE_DIR
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret-change-me-please-32bytes!")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-only-jwt-secret-change-me-32bytes!!")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=7)

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "instance", "music_studio.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", os.path.join(BASE_DIR, "static", "uploads"))
    AUDIO_FOLDER = os.environ.get("AUDIO_FOLDER", os.path.join(BASE_DIR, "static", "audio"))
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024  # 20MB

    # LLM: OpenAI 兼容协议（DeepSeek / 豆包方舟 / OpenAI 均可）
    LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
    LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com/v1")
    LLM_MODEL = os.environ.get("LLM_MODEL", "deepseek-chat")
    LLM_TIMEOUT = int(os.environ.get("LLM_TIMEOUT", "60"))

    @staticmethod
    def init_dirs():
        for path in (BASE_DIR, Config.UPLOAD_FOLDER, Config.AUDIO_FOLDER,
                     os.path.join(BASE_DIR, "instance")):
            os.makedirs(path, exist_ok=True)
