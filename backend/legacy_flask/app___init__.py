"""Flask 应用工厂。"""
import os
from flask import Flask, jsonify
from .config import Config
from .extensions import db, jwt, cors
from .models import User, VoiceProfile, Song, SongVersion  # noqa: F401 确保建表
from .api import register_blueprints


def create_app(config_class=Config):
    Config.init_dirs()
    app = Flask(__name__, static_folder=os.path.join(Config.BASE_DIR, "static"))
    app.config.from_object(config_class)

    db.init_app(app)
    jwt.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": "*"}})

    register_blueprints(app)

    @app.route("/api/health")
    def health():
        return jsonify({"status": "ok", "message": "音乐创作智能体后端运行中"})

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "资源不存在"}), 404

    @app.errorhandler(413)
    def too_large(e):
        return jsonify({"error": "文件过大，上限 20MB"}), 413

    @app.errorhandler(500)
    def internal(e):
        app.logger.exception("服务器内部错误")
        return jsonify({"error": "服务器内部错误"}), 500

    with app.app_context():
        db.create_all()

    return app
