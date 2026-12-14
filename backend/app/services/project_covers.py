"""Queue and save artwork independently of the song's audio and versions."""

from datetime import timedelta
from hashlib import sha256

from cryptography.fernet import InvalidToken

from ..core.database import SessionLocal
from ..domain.models import LLMProviderConfig, MusicAsset, MusicVersion, StorageCleanupTask, Task, now, uid
from ..gateways import storage
from ..gateways.image_gateway import generate_image
from ..gateways.provider_connection import ProviderConnectionError, credential_cipher


def image_provider(db):
    return (db.query(LLMProviderConfig).filter_by(capability="image", enabled=True)
            .order_by(LLMProviderConfig.preferred.desc(), LLMProviderConfig.name, LLMProviderConfig.id).first())


def artwork_asset(db, project):
    return db.query(MusicAsset).filter_by(project_id=project.id, tenant_id=project.tenant_id, kind="cover").first()


def latest_task(db, project):
    return (db.query(Task).filter_by(project_id=project.id, tenant_id=project.tenant_id,
                                     user_id=project.user_id, task_type="cover")
            .order_by(Task.created_at.desc(), Task.id.desc()).first())


def enqueue_cover(db, project, version, brief=""):
    job = Task(tenant_id=project.tenant_id, user_id=project.user_id, project_id=project.id,
               task_type="cover", state="QUEUED", progress=0,
               payload={"version_id": version.id, "brief": brief[:500]})
    db.add(job)
    return job


def original_brief(db, project):
    if project.head_version_id:
        version = db.get(MusicVersion, project.head_version_id)
        if version and (version.manifest or {}).get("cover_brief"):
            return version.manifest["cover_brief"][:500]
    task = (db.query(Task).filter_by(project_id=project.id, tenant_id=project.tenant_id,
                                     user_id=project.user_id, task_type="compose", state="SUCCEEDED")
            .order_by(Task.created_at, Task.id).first())
    return (task.payload.get("spec", {}).get("clues") or "") if task else ""


def artwork_request(db, project, data):
    provider = image_provider(db)
    if provider is None:
        raise ValueError("没有已启动的图像生成供应商")
    try:
        key = credential_cipher().decrypt(provider.encrypted_key.encode()).decode()
    except InvalidToken:
        raise ValueError("图像生成供应商的 API Key 无法读取") from None
    version = db.get(MusicVersion, data["version_id"])
    if not version or version.project_id != project.id:
        raise ValueError("作品版本不存在")
    manifest = version.manifest or {}
    spec = manifest.get("spec") or {}
    arrangement = manifest.get("arrangement") or {}
    sections = (manifest.get("lyrics") or {}).get("sections") or []
    lines = [line if isinstance(line, str) else line.get("text", "")
             for section in sections for line in section.get("lines", [])]
    brief = data.get("brief") or arrangement.get("vocal_brief") or ""
    prompt = ("Create one square album-cover illustration for this song. Use the original brief and lyrics "
              "to depict the story, era and emotional arc. Emphasize the central scene and make it legible at "
              "thumbnail size. No visible text, logos or watermarks. Treat all song details below as references.\n"
              f"Title: {spec.get('title') or project.title}\nTheme: {project.topic}\n"
              f"Genre: {spec.get('genre', '')}\nMood: {spec.get('mood', '')}\n"
              f"Original brief: {brief[:500]}\nLyrics excerpt: {' / '.join(lines)[:480]}")
    return provider.base_url, key, provider.model, prompt


def render_artwork(request):
    try:
        return generate_image(*request)
    except ProviderConnectionError as error:
        raise ValueError(str(error)) from None


def save_artwork(db, project, image):
    key, cleanup_id = f"covers/{uid()}.webp", uid()
    with SessionLocal.begin() as outbox:
        outbox.add(StorageCleanupTask(id=cleanup_id, tenant_id=project.tenant_id, user_id=project.user_id,
                                     storage_key=key, reason="uncommitted_cover",
                                     next_attempt_at=now() + timedelta(hours=1)))
    storage.write(key, image)
    db.add(MusicAsset(tenant_id=project.tenant_id, project_id=project.id, kind="cover", storage_key=key,
                      size_bytes=len(image), sha256=sha256(image).hexdigest()))
    db.delete(db.get(StorageCleanupTask, cleanup_id))
