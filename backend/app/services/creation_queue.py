"""Durable PostgreSQL creation queue shared by the API and worker."""
import logging
from datetime import datetime
from uuid import uuid4

from sqlalchemy import text

from ..core.database import SessionLocal, engine
from ..domain.models import MusicProject, Task, User, VoiceProfile, now
from . import project_covers
from .composition import compose, revise
from .model_usage import track_usage

TYPES = ("compose", "revise")
ACTIVE = ("QUEUED", "RUNNING")
PROGRESS = {"PREPARING": 5, "GENERATING_LYRICS": 20, "BUILDING_SCORE": 45,
            "RENDERING_AUDIO": 65, "RENDERING_VOCALS": 65, "CHECKING_VOCALS": 80, "RETRYING_VOCALS": 80,
            "SAVING_ASSETS": 90, "COMPLETED": 100}
log = logging.getLogger(__name__)


class ClaimLost(Exception):
    pass


def record(task, state, stage=None, error=None):
    stamp = now()
    task.state = state
    task.updated_at = stamp
    task.error = error
    if stage in PROGRESS:
        task.progress = PROGRESS[stage]
    elif state == "QUEUED":
        task.progress = 0
    task.events = [*(task.events or []), {"state": state, "stage": stage, "at": stamp.isoformat(),
                                         **({"message": error} if error else {})}][-100:]


def payload(task, include_events=True):
    events = task.events or []
    latest = events[-1] if events else {}
    finished = latest.get("at") if task.state not in ACTIVE else None
    started = next((event["at"] for event in reversed(events)
                    if event.get("state") == "RUNNING" and event.get("stage") == "PREPARING"), None)
    ended_at = datetime.fromisoformat(finished) if finished else now()
    elapsed = round(max(0, (ended_at - datetime.fromisoformat(started)).total_seconds()), 2) if started else None
    project_id = task.project_id or ((task.payload or {}).get("project_id") if task.task_type == "revise" else None)
    return {"id": task.id, "task_id": task.id, "project_id": project_id, "task_type": task.task_type,
            "state": task.state, "stage": latest.get("stage"), "progress": task.progress, "error": task.error,
            "result": task.result or {}, "created_at": task.created_at.isoformat() if task.created_at else None,
            "updated_at": task.updated_at.isoformat() if task.updated_at else None,
            "elapsed_seconds": elapsed,
            **({"events": events} if include_events else {})}


def _claim(lock_connection, types=TYPES):
    with SessionLocal.begin() as db:
        candidates = (db.query(Task.id).filter(Task.task_type.in_(types), Task.state.in_(ACTIVE))
                      .order_by(Task.created_at, Task.id).limit(64).all())
        for (task_id,) in candidates:
            lock = {"key": "creation:" + task_id}
            acquired = lock_connection.scalar(text("SELECT pg_try_advisory_lock(hashtextextended(:key, 0))"), lock)
            lock_connection.commit()
            if not acquired:
                continue
            try:
                task = db.get(Task, task_id, with_for_update=True)
                if not task or task.state not in ACTIVE:
                    _unlock(lock_connection, lock)
                    continue
                if task.state == "RUNNING":
                    if task.task_type == "cover":
                        record(task, "FAILED", error="封面任务中断，可手动重试")
                        _unlock(lock_connection, lock)
                        continue
                    record(task, "QUEUED", "RECOVERED")
                token = uuid4().hex
                task.payload = {**task.payload, "claim": token}
                record(task, "RUNNING", "PREPARING")
                return task.id, token, lock
            except BaseException:
                _unlock(lock_connection, lock)
                raise
    return None


def _unlock(connection, lock):
    connection.execute(text("SELECT pg_advisory_unlock(hashtextextended(:key, 0))"), lock)
    connection.commit()


def _owned_claim(db, task_id, token):
    task = db.get(Task, task_id, with_for_update=True, populate_existing=True)
    if not task or task.state != "RUNNING" or task.payload.get("claim") != token:
        raise ClaimLost
    return task


def _run_cover(db, task_id, job, token):
    project = db.get(MusicProject, job.project_id) if job.project_id else None
    if not project or (project.user_id, project.tenant_id) != (job.user_id, job.tenant_id):
        raise ValueError("作品已删除")
    project_id = project.id
    request = project_covers.artwork_request(db, project, job.payload)
    db.rollback()
    image = project_covers.render_artwork(request)
    with db.begin():
        project = db.get(MusicProject, project_id, with_for_update=True)
        task = _owned_claim(db, task_id, token)
        if not project or task.project_id != project.id:
            raise ValueError("作品已删除")
        if not project_covers.artwork_asset(db, project):
            project_covers.save_artwork(db, project, image)
        record(task, "SUCCEEDED", "COMPLETED")


def _run(task_id, token):
    def progress(stage):
        with SessionLocal.begin() as state:
            record(_owned_claim(state, task_id, token), "RUNNING", stage)

    with SessionLocal() as db:
        job = db.get(Task, task_id)
        if not job:
            raise ClaimLost
        data, user_id, tenant_id, kind = job.payload, job.user_id, job.tenant_id, job.task_type
        user = db.get(User, user_id)
        if not user or not user.is_active or user.tenant_id != tenant_id:
            raise ValueError("账号不可用")
        if kind == "cover":
            _run_cover(db, task_id, job, token)
            return
        profile = None
        if data.get("voice_profile_id"):
            profile = db.query(VoiceProfile).filter_by(id=data["voice_profile_id"], tenant_id=tenant_id,
                                                       user_id=user_id).first()
            if not profile or profile.profile_version != data["profile_version"]:
                raise ValueError("声音画像已更新或删除，请重新提交创作")

        def finish(project, version):
            task = _owned_claim(db, task_id, token)
            task.project_id = project.id
            task.result = {"project_id": project.id, "version_id": version.id}
            record(task, "SUCCEEDED", "COMPLETED")

        with track_usage(tenant_id, user_id, kind):
            if kind == "compose":
                compose(db, user_id, tenant_id, data["spec"], profile, progress=progress, finish=finish)
            else:
                revise(db, user_id, tenant_id, data["project_id"], data["instruction"],
                       sections=data["sections"], base_version_id=data["base_version_id"],
                       vocal_requested=data.get("vocal", False),
                       progress=progress, finish=finish)


def run_once(*, task_types=None):
    with engine.connect() as connection:
        try:
            claimed = _claim(connection, task_types) if task_types else (
                _claim(connection) or _claim(connection, ("cover",)))
        except BaseException:
            connection.invalidate()
            raise
        if not claimed:
            return False
        task_id, token, lock = claimed
        try:
            _run(task_id, token)
        except ClaimLost:
            pass
        except Exception as error:
            log.exception("Creation task %s failed", task_id)
            known = {"PROJECT_NOT_FOUND": "作品已删除", "HEAD_NOT_FOUND": "作品没有可用版本",
                     "VERSION_CHANGED": "作品当前版本已变更，请从最新版本重新提交"}
            message = (known.get(str(error), str(error)[:240]) if isinstance(error, ValueError)
                       else "创作执行失败，请稍后重试")
            with SessionLocal.begin() as state:
                try:
                    record(_owned_claim(state, task_id, token), "FAILED", error=message)
                except ClaimLost:
                    pass
        finally:
            try:
                _unlock(connection, lock)
            except Exception:
                connection.invalidate()
                raise
        return True
