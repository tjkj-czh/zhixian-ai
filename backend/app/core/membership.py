"""会员体系：等级种子、订阅查询、订单与订阅激活。

所有私有数据均按已认证的 user_id / tenant_id 过滤，不信任前端传入的身份。
订单确认接口未接第三方支付网关，仅用于离线/人工确认，接口文档已明确标注。
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from ..domain.models import (
    MemberLevel, MemberOrder, MemberSubscription, QuotaAccount, User, now, uid,
)

# code, name, price_cents, period_days, benefits, quota_tokens, quota_compose, sort
MEMBER_LEVEL_SEED: list[tuple] = [
    ("free", "知音·免费版", 0, 3650,
     ["基础创作", "声音测评", "作品管理"], 10000, 10, 10),
    ("pro", "知音·专业版", 2900, 30,
     ["高音质导出", "无限作品", "优先生成队列", "专属音色"], 100000, 200, 20),
    ("studio", "知音·工作室版", 9900, 30,
     ["多席位协作", "商业授权", "最高优先级", "专属客服"], 500000, 1000, 30),
]

FREE_LEVEL_CODE = "free"


def ensure_member_seed(db: Session, commit: bool = True) -> None:
    """幂等补齐会员等级，不覆盖已有配置。

    commit=False 用于注册等外层事务，避免中途提交破坏事务原子性。
    """
    codes = {r[0] for r in db.query(MemberLevel.code).all()}
    created = False
    for code, name, price, days, benefits, tokens, compose, sort in MEMBER_LEVEL_SEED:
        if code in codes:
            continue
        db.add(MemberLevel(
            id=f"level_{code}", code=code, name=name, price_cents=price,
            period_days=days, benefits=list(benefits), quota_tokens=tokens,
            quota_compose=compose, sort=sort, enabled=True,
        ))
        created = True
    if commit:
        if created:
            db.commit()
        else:
            db.rollback()


def free_level(db: Session) -> MemberLevel | None:
    return db.query(MemberLevel).filter(MemberLevel.code == FREE_LEVEL_CODE).first()


def ensure_free_subscription(db: Session, user_id: str, tenant_id: str) -> None:
    """注册即开通免费版，保证每个用户都有明确的会员等级。"""
    level = free_level(db)
    if not level or db.query(MemberSubscription.id).filter(
        MemberSubscription.user_id == user_id,
        MemberSubscription.status == "active",
    ).first():
        return
    db.add(MemberSubscription(
        id=uid(), tenant_id=tenant_id, user_id=user_id, level_id=level.id,
        status="active", start_at=now(), end_at=now() + timedelta(days=level.period_days),
    ))


def current_subscription(db: Session, user_id: str) -> dict | None:
    sub = db.query(MemberSubscription).filter(
        MemberSubscription.user_id == user_id,
        MemberSubscription.status == "active",
        MemberSubscription.end_at > now(),
    ).order_by(MemberSubscription.end_at.desc()).first()
    if not sub:
        return None
    level = db.get(MemberLevel, sub.level_id)
    return {
        "id": sub.id, "status": sub.status,
        "level_code": level.code if level else None,
        "level_name": level.name if level else None,
        "start_at": sub.start_at.isoformat() if sub.start_at else None,
        "end_at": sub.end_at.isoformat() if sub.end_at else None,
        "auto_renew": bool(sub.auto_renew),
    }


def create_order(db: Session, user_id: str, tenant_id: str, level_id: str) -> MemberOrder:
    level = db.get(MemberLevel, level_id)
    if not level or not level.enabled or level.code == FREE_LEVEL_CODE:
        raise ValueError("会员等级不可购买")
    order = MemberOrder(
        id=uid(), tenant_id=tenant_id, user_id=user_id, level_id=level.id,
        amount_cents=level.price_cents, status="pending",
        out_trade_no="ZX" + uid().replace("-", "").upper()[:26],
    )
    db.add(order)
    return order


def confirm_order(db: Session, order_id: str) -> MemberOrder:
    """确认订单并激活/续期订阅；幂等，重复确认不重复充值配额。"""
    order = db.get(MemberOrder, order_id, with_for_update=True)
    if not order:
        raise ValueError("订单不存在")
    if order.status == "paid":
        return order
    if order.status != "pending":
        raise ValueError("订单状态不可确认")
    level = db.get(MemberLevel, order.level_id)
    if not level:
        raise ValueError("会员等级不存在")
    db.query(User.id).filter(User.id == order.user_id).with_for_update().one()

    order.status = "paid"
    order.paid_at = now()
    active = db.query(MemberSubscription).filter(
        MemberSubscription.user_id == order.user_id,
        MemberSubscription.status == "active",
        MemberSubscription.end_at > now(),
    ).order_by(MemberSubscription.end_at.desc()).first()
    if active:
        active.level_id = level.id
        active.end_at = max(active.end_at, now()) + timedelta(days=level.period_days)
    else:
        db.add(MemberSubscription(
            id=uid(), tenant_id=order.tenant_id, user_id=order.user_id,
            level_id=level.id, status="active", start_at=now(),
            end_at=now() + timedelta(days=level.period_days),
        ))
    quota = db.query(QuotaAccount).filter_by(user_id=order.user_id, tenant_id=order.tenant_id,
                                             quota_type="tokens").with_for_update().first()
    if quota:
        quota.balance = (quota.balance or 0) + level.quota_tokens
    return order


def adjust_user_level(db: Session, user_id: str, tenant_id: str, level_code: str) -> None:
    """管理员直接调整会员等级（不产生订单）。"""
    level = db.query(MemberLevel).filter(MemberLevel.code == level_code).first()
    if not level:
        raise ValueError("会员等级不存在")
    db.query(MemberSubscription).filter(
        MemberSubscription.user_id == user_id,
        MemberSubscription.status == "active",
    ).update({"status": "canceled"}, synchronize_session=False)
    db.add(MemberSubscription(
        id=uid(), tenant_id=tenant_id, user_id=user_id, level_id=level.id,
        status="active", start_at=now(), end_at=now() + timedelta(days=level.period_days),
    ))
