"""Store provider-reported token usage independently of the calling business transaction."""
import logging
from contextlib import contextmanager

from sqlalchemy import func, update
from sqlalchemy.exc import SQLAlchemyError

from ..core.database import SessionLocal
from ..domain.models import AuditLog, QuotaAccount
from ..gateways import llm_gateway

log = logging.getLogger(__name__)


@contextmanager
def track_usage(tenant_id: str, user_id: str, operation: str):
    def record(event):
        try:
            with SessionLocal.begin() as db:
                tokens = event.get("total_tokens") or 0
                if tokens:
                    db.execute(update(QuotaAccount).where(
                        QuotaAccount.tenant_id == tenant_id, QuotaAccount.user_id == user_id,
                        QuotaAccount.quota_type == "tokens",
                    ).values(used=func.coalesce(QuotaAccount.used, 0) + tokens))
                db.add(AuditLog(tenant_id=tenant_id, actor_id=user_id, action="llm." + operation,
                                target=event.get("model"), details=event))
        except SQLAlchemyError:
            log.error("Model usage write failed for operation %s", operation)
    with llm_gateway.observe(record):
        yield
