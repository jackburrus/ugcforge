"""
Text-to-Speech Provider Interface

Defines the contract for TTS plugins (ElevenLabs, Coqui, OpenAI, etc.)
"""

from abc import abstractmethod
from pathlib import Path
from typing import AsyncIterator, Optional

from pydantic import BaseModel

from plugins.base import BaseModelProvider, ModelCapability, ModelInfo


class Voice(BaseModel):
    """Represents a voice option"""
    id: str
    name: str
    language: str
    gender: Optional[str] = None
    accent: Optional[str] = None
    preview_url: Optional[str] = None
    is_cloned: bool = False
    metadata: dict = {}


class TTSRequest(BaseModel):
    """Input for TTS generation"""
    text: str
    voice_id: str

    # Optional parameters (providers may ignore unsupported ones)
    speed: float = 1.0               # 0.5-2.0
    pitch: float = 1.0               # 0.5-2.0
    emotion: Optional[str] = None    # "happy", "sad", "neutral", etc.
    language: Optional[str] = None   # ISO code override

    # Output settings
    output_format: str = "mp3"       # mp3, wav, ogg, pcm
    sample_rate: int = 44100


class TTSResult(BaseModel):
    """Output from TTS generation"""
    audio_path: Path
    duration_seconds: float
    sample_rate: int
    format: str

    # Optional metadata
    word_timestamps: Optional[list[dict]] = None  # For caption alignment

    class Config:
        arbitrary_types_allowed = True


class TTSProvider(BaseModelProvider):
    """Interface for Text-to-Speech models"""

    @classmethod
    def get_info(cls) -> ModelInfo:
        """Subclasses must override this"""
        raise NotImplementedError("Subclasses must implement get_info()")

    @abstractmethod
    async def generate(
        self,
        request: TTSRequest,
        output_path: Path
    ) -> TTSResult:
        """Generate speech audio from text"""
        pass

    async def generate_stream(
        self,
        request: TTSRequest
    ) -> AsyncIterator[bytes]:
        """
        Stream audio chunks as they're generated.
        Not all providers support this.
        """
        raise NotImplementedError("Streaming not supported by this provider")

    @abstractmethod
    async def list_voices(
        self,
        language: Optional[str] = None
    ) -> list[Voice]:
        """List available voices, optionally filtered by language"""
        pass

    async def clone_voice(
        self,
        name: str,
        audio_samples: list[Path],
        description: Optional[str] = None
    ) -> Voice:
        """
        Clone a voice from audio samples.
        Not all providers support this.
        """
        raise NotImplementedError("Voice cloning not supported by this provider")
