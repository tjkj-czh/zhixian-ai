"""资产 API v1：音频/文件下载（带租户鉴权，不暴露内部路径）。"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.security import get_current_user_id
from ...domain.models import User, MusicAsset
from ...gateways import storage

router = APIRouter(prefix="/assets", tags=["资产"])


@router.get("/{key:path}")
def download_asset(key: str, user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    """下载资产，校验租户归属。"""
    if ".." in key or key.startswith("/"):
        raise HTTPException(400, "非法路径")
    asset = db.query(MusicAsset).filter_by(storage_key=key).first()
    if asset:
        if asset.tenant_id != db.query(User).get(user_id).tenant_id:
            raise HTTPException(403, "无权访问")
    path = storage.path(key)
    if not path.exists():
        raise HTTPException(404, "文件不存在")
    media = "audio/wav" if key.endswith(".wav") else "application/octet-stream"
    return FileResponse(str(path), media_type=media, filename=path.name)
