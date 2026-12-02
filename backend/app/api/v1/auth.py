"""认证 API v1：注册 / 登录 / 当前用户。"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.security import hash_password, verify_password, create_access_token, get_current_user_id
from ...domain.models import Tenant, User, QuotaAccount, uid

router = APIRouter(prefix="/auth", tags=["认证"])


class RegisterIn(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6)
    email: str | None = None
    display_name: str | None = None
    tenant_name: str | None = None


class LoginIn(BaseModel):
    username: str
    password: str


def _user_payload(u: User) -> dict:
    return {"id": u.id, "username": u.username, "display_name": u.display_name or u.username,
            "email": u.email, "role": u.role, "tenant_id": u.tenant_id}


@router.post("/register")
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter_by(username=data.username).first():
        raise HTTPException(409, "用户名已存在")
    tenant = Tenant(id=uid(), name=data.tenant_name or f"{data.username}的空间")
    db.add(tenant)
    user = User(
        id=uid(), tenant_id=tenant.id, username=data.username,
        email=data.email, display_name=data.display_name or data.username,
        password_hash=hash_password(data.password),
    )
    db.add(user)
    db.flush()  # 先落 tenant + user，满足 quota_account 外键
    db.add(QuotaAccount(tenant_id=tenant.id, user_id=user.id, quota_type="tokens", balance=10000.0))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "用户名已存在")
    token = create_access_token(user.id)
    return {"token": token, "user": _user_payload(user)}


@router.post("/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(username=data.username).first()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "用户名或密码错误")
    if not user.is_active:
        raise HTTPException(403, "账号已停用")
    return {"token": create_access_token(user.id), "user": _user_payload(user)}


@router.get("/me")
def me(user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    user = db.query(User).get(user_id)
    if not user:
        raise HTTPException(404, "用户不存在")
    return {"user": _user_payload(user)}
