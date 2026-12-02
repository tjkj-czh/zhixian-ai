"""API v1 路由汇总。"""
from fastapi import APIRouter

from . import auth, voice, projects, assets, assistant, admin, membership, rbac_admin

router = APIRouter()
router.include_router(auth.router)
router.include_router(voice.router)
router.include_router(projects.router)
router.include_router(assets.router)
router.include_router(assistant.router)
router.include_router(admin.router)
router.include_router(membership.router)
router.include_router(rbac_admin.router)
