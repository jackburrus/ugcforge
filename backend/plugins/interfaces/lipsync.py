"""
Lip-Sync Provider Interface

Defines the contract for lip-sync plugins (SadTalker, Wav2Lip, etc.)
"""

from abc import abstractmethod
from enum import Enum
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from plugins.base import BaseModelProvider, ModelInfo


class LipSyncInputType(str, Enum):
    IMAGE = "image"          # Single image
    VIDEO = "video"          # Video file
    AVATAR_ID = "avatar_id"  # Reference to stored avatar


class LipSyncRequest(BaseModel):
    """Input for lip-sync generation"""
    # Source (one of these required)
    source_image: Optional[Path] = None
    source_video: Optional[Path] = None
    avatar_id: Optional[str] = None

    # Audio to sync to
    audio_path: Path

    # Quality settings
    enhance_face: bool = True
    face_enhancer: Optional[str] = None  # Specific enhancer to use

    # Expression control (if supported)
    expression_scale: float = 1.0   # 0-2, how expressive
    pose_style: int = 0             # Predefined pose styles
    blink_enabled: bool = True

    # Output settings
    fps: int = 25
    resolution: Optional[tuple[int, int]] = None  # Auto-detect if None

    class Config:
        arbitrary_types_allowed = True


class LipSyncResult(BaseModel):
    """Output from lip-sync generation"""
    video_path: Path
    duration_seconds: float
    fps: int
    resolution: tuple[int, int]

    # Quality metrics (if available)
    sync_confidence: Optional[float] = None  # 0-1

    class Config:
        arbitrary_types_allowed = True


class LipSyncProvider(BaseModelProvider):
    """Interface for lip-sync models"""

    @classmethod
    def get_info(cls) -> ModelInfo:
        """Subclasses must override this"""
        raise NotImplementedError("Subclasses must implement get_info()")

    @abstractmethod
    async def generate(
        self,
        request: LipSyncRequest,
        output_path: Path
    ) -> LipSyncResult:
        """Generate lip-synced video"""
        pass

    def supports_input_type(self, input_type: LipSyncInputType) -> bool:
        """Check if this provider supports a given input type"""
        return True  # Override in subclasses

    def get_supported_enhancers(self) -> list[str]:
        """List compatible face enhancers"""
        return []
