"""会员中心 API：等级 / 当前订阅 / 我的订单。

所有私有数据严格按认证上下文的 user_id 过滤，不信任前端传入的用户或租户 ID。
订单确认未接第三方支付网关，仅由管理端离线确认，接口已明确标注。
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ...core.auth import AuthContext, get_auth_context, require_admin
from ...core.database import get_db
from ...core.membership import (
    create_order, current_subscription, ensure_member_seed, free_level,
)
from ...domain.models import MemberLevel, MemberOrder, QuotaAccount

router = APIRouter(prefix="/membership", tags=["会员中心"])


class OrderIn(BaseModel):
    level_id: str


def _level_payload(level: MemberLevel) -> dict:
    return {
        "id": level.id, "code": level.code, "name": level.name,
        "price_cents": level.price_cents, "period_days": level.period_days,
        "benefits": level.benefits or [], "quota_tokens": level.quota_tokens,
        "quota_compose": level.quota_compose, "sort": level.sort,
        "enabled": bool(level.enabled),
    }


@router.get("/levels")
def list_levels(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    ensure_member_seed(db)
    items = db.query(MemberLevel).filter(MemberLevel.enabled.is_(True)) \
        .order_by(MemberLevel.sort).all()
    return {"levels": [_level_payload(x) for x in items]}


@router.get("/me")
def my_membership(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    ensure_member_seed(db)
    quota = db.query(QuotaAccount).filter(QuotaAccount.user_id == ctx.user_id).first()
    return {
        "subscription": current_subscription(db, ctx.user_id),
        "quota": {"balance": quota.balance if quota else 0,
                  "used": quota.used if quota else 0},
        "roles": ctx.roles,
        "permissions": sorted(ctx.permissions),
    }


@router.get("/orders")
def my_orders(limit: int = 50, ctx: AuthContext = Depends(get_auth_context),
              db: Session = Depends(get_db)):
    items = db.query(MemberOrder).filter(MemberOrder.user_id == ctx.user_id) \
        .order_by(MemberOrder.created_at.desc()).limit(max(1, min(limit, 200))).all()
    levels = {x.id: x for x in db.query(MemberLevel).all()}
    return {"orders": [{
        "id": o.id, "out_trade_no": o.out_trade_no,
        "level_code": levels[o.level_id].code if o.level_id in levels else None,
        "level_name": levels[o.level_id].name if o.level_id in levels else None,
        "amount_cents": o.amount_cents, "status": o.status,
        "paid_at": o.paid_at.isoformat() if o.paid_at else None,
        "created_at": o.created_at.isoformat() if o.created_at else None,
    } for o in items]}


@router.post("/orders")
def create_my_order(data: OrderIn, ctx: AuthContext = Depends(get_auth_context),
                    db: Session = Depends(get_db)):
    try:
        order = create_order(db, ctx.user_id, ctx.tenant_id, data.level_id)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(400, str(exc))
    return {"id": order.id, "out_trade_no": order.out_trade_no,
            "amount_cents": order.amount_cents, "status": order.status,
            "note": "订单待确认：项目尚未接入支付网关，需由管理端离线确认后生效"}


@router.post("/orders/{order_id}/cancel")
def cancel_my_order(order_id: str, ctx: AuthContext = Depends(get_auth_context),
                    db: Session = Depends(get_db)):
    order = db.query(MemberOrder).filter(
        MemberOrder.id == order_id, MemberOrder.user_id == ctx.user_id,
        MemberOrder.tenant_id == ctx.tenant_id).with_for_update().first()
    if not order:
        raise HTTPException(404, "订单不存在")
    if order.status != "pending":
        raise HTTPException(400, "仅待确认订单可取消")
    order.status = "canceled"
    db.commit()
    return {"id": order.id, "status": order.status}
