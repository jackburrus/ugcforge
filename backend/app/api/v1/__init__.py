"""
API v1 Routes
"""

from fastapi import APIRouter

from .avatars import router as avatars_router
from .videos import router as videos_router
from .voices import router as voices_router

router = APIRouter()

router.include_router(videos_router, prefix="/videos", tags=["videos"])
router.include_router(voices_router, prefix="/voices", tags=["voices"])
router.include_router(avatars_router, prefix="/avatars", tags=["avatars"])
