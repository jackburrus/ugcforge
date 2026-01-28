"""
Avatar API Endpoints
"""

from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from app.services.avatar_store import get_avatar_store

router = APIRouter()


class AvatarResponse(BaseModel):
    """Avatar information"""
    id: str
    name: str
    description: Optional[str] = None
    thumbnail_url: Optional[str] = None
    source_type: str = "image"  # "image" or "video"
    is_default: bool = False


class AvatarUploadResponse(BaseModel):
    """Response from avatar upload"""
    id: str
    name: str
    message: str


@router.get("/", response_model=list[AvatarResponse])
async def list_avatars():
    """
    List all available avatars.

    Returns both user-uploaded and sample avatars.
    """
    avatar_store = get_avatar_store()
    avatars = avatar_store.list_avatars()

    return [
        AvatarResponse(
            id=a.id,
            name=a.name,
            thumbnail_url=a.thumbnail_url,
            source_type="image",
            is_default=a.is_default,
        )
        for a in avatars
    ]


@router.get("/sample")
async def download_sample_avatar(avatar_id: str = "sample"):
    """
    Download a sample avatar for testing.

    This downloads a royalty-free portrait image from Unsplash.
    """
    avatar_store = get_avatar_store()
    avatar = await avatar_store.download_sample_avatar(avatar_id)

    if not avatar:
        raise HTTPException(
            status_code=500,
            detail="Failed to download sample avatar",
        )

    return AvatarResponse(
        id=avatar.id,
        name=avatar.name,
        thumbnail_url=avatar.thumbnail_url,
        source_type="image",
        is_default=avatar.is_default,
    )


@router.get("/{avatar_id}", response_model=AvatarResponse)
async def get_avatar(avatar_id: str):
    """Get details for a specific avatar"""
    avatar_store = get_avatar_store()
    avatar = avatar_store.get_avatar(avatar_id)

    if not avatar:
        raise HTTPException(status_code=404, detail=f"Avatar {avatar_id} not found")

    return AvatarResponse(
        id=avatar.id,
        name=avatar.name,
        thumbnail_url=avatar.thumbnail_url,
        source_type="image",
        is_default=avatar.is_default,
    )


@router.post("/upload", response_model=AvatarUploadResponse)
async def upload_avatar(
    name: str,
    file: UploadFile = File(...),
):
    """
    Upload a new avatar image.

    Accepts JPG, PNG images.
    """
    # Validate file type
    allowed_types = ["image/jpeg", "image/png", "image/jpg"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {allowed_types}",
        )

    # Read file data
    data = await file.read()

    # Max file size: 10MB
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail="File too large. Max size: 10MB",
        )

    # Generate avatar ID
    avatar_id = str(uuid4())[:8]

    # Save avatar
    avatar_store = get_avatar_store()
    avatar = await avatar_store.save_avatar(
        avatar_id=avatar_id,
        name=name,
        image_data=data,
        filename=file.filename or "avatar.jpg",
    )

    return AvatarUploadResponse(
        id=avatar.id,
        name=avatar.name,
        message=f"Avatar '{name}' uploaded successfully",
    )


@router.delete("/{avatar_id}")
async def delete_avatar(avatar_id: str):
    """Delete a user-uploaded avatar"""
    avatar_store = get_avatar_store()
    success = avatar_store.delete_avatar(avatar_id)

    if not success:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete avatar {avatar_id}. It may be a default avatar or doesn't exist.",
        )

    return {"message": f"Avatar {avatar_id} deleted"}
