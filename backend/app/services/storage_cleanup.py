"""Persistent outbox for audio object deletion."""
import asyncio
import logging
from datetime import timedelta, timezone

from sqlalchemy import select

from ..core.database import SessionLocal
from ..domain.models import StorageCleanupTask, VoiceSample, now
from ..gateways import storage

log = logging.getLogger(__name__)
MAX_ATTEMPTS = 8


def enqueue(db, key, reason, ctx, error=None):
    task = StorageCleanupTask(tenant_id=ctx.tenant_id, user_id=ctx.user_id, storage_key=key,
                              reason=reason, last_error=str(error)[:500] if error else None)
    db.add(task)
    return task


def process_cleanup(*, ids=None, limit=50, tenant_id=None):
    done = failed = 0
    for _ in range(limit):
        with SessionLocal.begin() as db:
            q = select(StorageCleanupTask)
            if tenant_id:
                q = q.where(StorageCleanupTask.tenant_id == tenant_id,
                            StorageCleanupTask.status.in_(("pending", "failed")),
                            (~StorageCleanupTask.reason.in_(("uncommitted_composition", "uncommitted_cover")))
                            | (StorageCleanupTask.next_attempt_at <= now()))
            else:
                q = q.where(StorageCleanupTask.status == "pending", StorageCleanupTask.next_attempt_at <= now())
            if ids is not None:
                q = q.where(StorageCleanupTask.id.in_(ids))
            task = db.scalars(q.order_by(StorageCleanupTask.next_attempt_at, StorageCleanupTask.id)
                              .limit(1).with_for_update(skip_locked=True)).first()
            if task is None:
                break
            if ids is not None:
                ids = [task_id for task_id in ids if task_id != task.id]
            task.attempts += 1
            try:
                storage.delete(task.storage_key)
            except OSError as error:
                failed += 1
                task.last_error = str(error)[:500]
                task.next_attempt_at = now() + timedelta(seconds=min(3600, 5 * 2 ** min(task.attempts, 10)))
                if task.attempts >= MAX_ATTEMPTS:
                    task.status = "failed"
                    log.error("Storage cleanup exhausted retries: task=%s reason=%s", task.id, task.last_error)
                if tenant_id:
                    break
            else:
                task.status = "done"
                task.last_error = None
                done += 1
    return {"retried": done + failed, "done": done, "failed": failed}


def check_orphaned_samples():
    folder = storage.root / "voice-samples"
    if not folder.is_dir():
        return
    cutoff = (now() - timedelta(hours=24)).replace(tzinfo=timezone.utc).timestamp()
    with SessionLocal() as db:
        for path in folder.glob("*.wav"):
            try:
                if path.stat().st_mtime > cutoff:
                    continue
            except FileNotFoundError:
                continue
            key = "voice-samples/" + path.name
            live = db.scalar(select(VoiceSample.id).where(VoiceSample.storage_key == key).limit(1))
            pending = db.scalar(select(StorageCleanupTask.id)
                                .where(StorageCleanupTask.storage_key == key,
                                       StorageCleanupTask.status != "done").limit(1))
            if not live and not pending:
                log.error("Untracked audio object: %s", key)


async def cleanup_loop():
    rounds = 0
    while True:
        try:
            await asyncio.to_thread(process_cleanup)
            if rounds % 120 == 0:
                await asyncio.to_thread(check_orphaned_samples)
        except Exception:
            log.exception("Storage cleanup cycle failed")
        rounds += 1
        await asyncio.sleep(5)

