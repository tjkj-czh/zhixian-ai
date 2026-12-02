"""工具函数。"""
from functools import wraps
from flask import jsonify, g
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..models import User


def admin_or_self_required(fn):
    """JWT 鉴权别名（当前所有资源均需登录）。"""
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        uid = get_jwt_identity()
        g.current_user = User.query.get(int(uid))
        if g.current_user is None:
            return jsonify({"error": "用户不存在或已失效"}), 401
        return fn(*args, **kwargs)
    return wrapper
