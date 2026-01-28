"""
Avatar storage and management.

Handles avatar uploads, storage, and retrieval.
"""

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import httpx


@dataclass
class Avatar:
    """Represents an avatar"""
    id: str
    name: str
    image_path: Path
    thumbnail_url: Optional[str] = None
    is_default: bool = False


class AvatarStore:
    """
    Manages avatar storage.

    Avatars are stored as images (JPG, PNG) that can be used for lip-sync.
    """

    def __init__(self, storage_dir: Path):
        self.storage_dir = storage_dir
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self._avatars: dict[str, Avatar] = {}
        self._init_default_avatars()

    def _init_default_avatars(self):
        """Initialize default sample avatars"""
        defaults_dir = self.storage_dir / "defaults"
        defaults_dir.mkdir(exist_ok=True)

        # Add placeholder for default avatar (will need actual images)
        self._avatars["default"] = Avatar(
            id="default",
            name="Default Avatar",
            image_path=defaults_dir / "default.jpg",
            is_default=True,
        )

    async def download_sample_avatar(self, avatar_id: str = "sample") -> Optional[Avatar]:
        """Download a sample avatar image for testing"""
        defaults_dir = self.storage_dir / "defaults"
        defaults_dir.mkdir(exist_ok=True)

        # Use a royalty-free portrait image for testing
        sample_urls = [
            "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=512&h=512&fit=crop&crop=face",
            "https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=512&h=512&fit=crop&crop=face",
            "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=512&h=512&fit=crop&crop=face",
        ]

        image_path = defaults_dir / f"{avatar_id}.jpg"

        if not image_path.exists():
            try:
                async with httpx.AsyncClient() as client:
                    for url in sample_urls:
                        try:
                            response = await client.get(url, follow_redirects=True, timeout=30.0)
                            if response.status_code == 200:
                                image_path.write_bytes(response.content)
                                break
                        except Exception:
                            continue
            except Exception:
                return None

        if image_path.exists():
            avatar = Avatar(
                id=avatar_id,
                name=f"Sample Avatar ({avatar_id})",
                image_path=image_path,
                is_default=True,
            )
            self._avatars[avatar_id] = avatar
            return avatar

        return None

    def get_avatar(self, avatar_id: str) -> Optional[Avatar]:
        """Get an avatar by ID"""
        return self._avatars.get(avatar_id)

    async def save_avatar(
        self,
        avatar_id: str,
        name: str,
        image_data: bytes,
        filename: str,
    ) -> Avatar:
        """Save a new avatar from uploaded data"""
        ext = Path(filename).suffix or ".jpg"
        image_path = self.storage_dir / f"{avatar_id}{ext}"
        image_path.write_bytes(image_data)

        avatar = Avatar(
            id=avatar_id,
            name=name,
            image_path=image_path,
        )
        self._avatars[avatar_id] = avatar
        return avatar

    def list_avatars(self) -> list[Avatar]:
        """List all available avatars"""
        return list(self._avatars.values())

    def delete_avatar(self, avatar_id: str) -> bool:
        """Delete an avatar"""
        avatar = self._avatars.get(avatar_id)
        if not avatar or avatar.is_default:
            return False

        if avatar.image_path.exists():
            avatar.image_path.unlink()

        del self._avatars[avatar_id]
        return True


# Global avatar store instance
_avatar_store: Optional[AvatarStore] = None


def get_avatar_store() -> AvatarStore:
    """Get or create the global avatar store"""
    global _avatar_store
    if _avatar_store is None:
        storage_dir = Path("./storage/avatars")
        _avatar_store = AvatarStore(storage_dir)
    return _avatar_store
