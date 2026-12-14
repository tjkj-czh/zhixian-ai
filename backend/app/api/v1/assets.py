"""资产 API v1：音频/文件下载（严格按租户 + 用户归属鉴权）。

修复点：原实现只有在资产记录存在时才校验，且仅校验租户，
导致任意登录用户凭存储键即可下载他人文件。现在：
- 资产必须存在且可归属
- 普通用户只能下载自己作品下的资产
- 无归属资产仅管理员可下载
"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ...core.auth import AuthContext, get_auth_context
from ...core.database import get_db
from ...domain.models import MusicAsset, MusicProject
from ...gateways import storage

router = APIRouter(prefix="/assets", tags=["资产"])


@router.get("/{key:path}")
def download_asset(key: str, ctx: AuthContext = Depends(get_auth_context),
                   db: Session = Depends(get_db)):
    if ".." in key or key.startswith("/") or "\\" in key:
        raise HTTPException(400, "非法路径")
    asset = db.query(MusicAsset).filter_by(storage_key=key).first()
    if not asset:
        raise HTTPException(404, "文件不存在")

    if ctx.role != "admin":
        if asset.tenant_id != ctx.tenant_id:
            raise HTTPException(403, "无权访问")
        project = db.get(MusicProject, asset.project_id) if asset.project_id else None
        if not project or project.user_id != ctx.user_id:
            raise HTTPException(403, "无权访问")

    path = storage.path(key)
    if not path.exists():
        raise HTTPException(404, "文件不存在")
    media = {".wav": "audio/wav", ".mid": "audio/midi"}.get(path.suffix, "application/octet-stream")
    return FileResponse(str(path), media_type=media, filename=path.name,
                        headers={"Cache-Control": "private, no-store"})
