"""
Face Enhancement Provider Interface

Defines the contract for face enhancement plugins (GFPGAN, CodeFormer, etc.)
"""

from abc import abstractmethod
from enum import Enum
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from plugins.base import BaseModelProvider, ModelInfo


class EnhanceTarget(str, Enum):
    FACE = "face"                # Face restoration
    FULL_FRAME = "full_frame"    # Entire image/frame
    BACKGROUND = "background"    # Background only


class EnhanceRequest(BaseModel):
    """Input for enhancement"""
    input_path: Path             # Image or video
    target: EnhanceTarget = EnhanceTarget.FACE

    # Quality vs speed tradeoff
    fidelity: float = 0.7        # 0-1, higher = more faithful to original
    strength: float = 0.8        # 0-1, enhancement intensity

    # Face-specific options
    face_upsample: bool = True
    skin_enhance: bool = True

    # Video options
    temporal_consistency: bool = True  # Reduce flickering between frames

    class Config:
        arbitrary_types_allowed = True


class EnhanceResult(BaseModel):
    """Output from enhancement"""
    output_path: Path
    faces_detected: int
    faces_enhanced: int

    class Config:
        arbitrary_types_allowed = True


class EnhanceProvider(BaseModelProvider):
    """Interface for enhancement models (face restoration, upscaling, etc.)"""

    @classmethod
    def get_info(cls) -> ModelInfo:
        """Subclasses must override this"""
        raise NotImplementedError("Subclasses must implement get_info()")

    @abstractmethod
    async def enhance(
        self,
        request: EnhanceRequest,
        output_path: Path
    ) -> EnhanceResult:
        """Enhance image or video"""
        pass

    def supports_video(self) -> bool:
        """Whether this enhancer can process video directly"""
        return False
