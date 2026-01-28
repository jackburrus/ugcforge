"""
UGCForge Plugin System - Base Classes

This module defines the core abstractions for the plugin architecture:
- ModelCapability: What a model can do
- ModelInfo: Metadata about a model
- PluginConfig: Configuration for a plugin instance
- BaseModelProvider: Abstract base class for all providers
"""

from abc import ABC, abstractmethod
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel


class ModelCapability(str, Enum):
    """What a model can do"""
    TTS = "tts"                      # Text to speech
    VOICE_CLONE = "voice_clone"      # Clone voices
    LIP_SYNC = "lip_sync"            # Lip synchronization
    TALKING_HEAD = "talking_head"    # Image to talking video
    FACE_ENHANCE = "face_enhance"    # Face restoration
    FACE_SWAP = "face_swap"          # Face swapping
    CAPTION = "caption"              # Speech to text
    VIDEO_GEN = "video_gen"          # Text/image to video
    IMAGE_GEN = "image_gen"          # Text to image
    BACKGROUND_REMOVE = "bg_remove"  # Remove background


class ModelInfo(BaseModel):
    """Metadata about a model"""
    id: str                          # Unique identifier
    name: str                        # Display name
    version: str                     # Model version
    capabilities: list[ModelCapability]
    description: str

    # Source info
    source: str                      # "huggingface", "local", "api", "replicate"
    source_id: Optional[str] = None  # e.g., "OpenTalker/SadTalker"

    # Requirements
    requires_gpu: bool = True
    min_vram_gb: float = 4.0
    supports_streaming: bool = False

    # Quality/speed tradeoffs
    quality_score: float = 0.8       # 0-1, subjective quality rating
    speed_score: float = 0.5         # 0-1, relative speed

    # Pricing (for API-based models)
    cost_per_call: Optional[float] = None
    cost_unit: Optional[str] = None  # "character", "second", "image"


class PluginConfig(BaseModel):
    """Configuration for a plugin instance"""
    enabled: bool = True
    priority: int = 0                # Higher = preferred when multiple can do the job
    settings: dict[str, Any] = {}    # Model-specific settings

    # Resource limits
    max_concurrent: int = 1
    timeout_seconds: int = 300

    # Fallback behavior
    fallback_to: Optional[str] = None  # Plugin ID to fall back to on failure


class BaseModelProvider(ABC):
    """
    Base class for all model providers.

    To create a new plugin:
    1. Inherit from this class (or a specialized subclass)
    2. Implement the abstract methods
    3. Register with @register_plugin decorator
    4. Drop the file in the appropriate /plugins/ subdirectory
    """

    def __init__(self, config: PluginConfig):
        self.config = config
        self._initialized = False

    @classmethod
    @abstractmethod
    def get_info(cls) -> ModelInfo:
        """Return metadata about this model"""
        pass

    async def initialize(self) -> None:
        """
        Called once when the plugin is first loaded.
        Use for downloading weights, warming up models, etc.
        """
        self._initialized = True

    async def cleanup(self) -> None:
        """Called when the plugin is unloaded"""
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Check if the model is ready to process requests"""
        pass

    def get_settings_schema(self) -> dict:
        """
        Return JSON schema for model-specific settings.
        Used to generate UI forms and validate config.
        """
        return {}


# Plugin registry for automatic discovery
_plugin_registry: dict[str, type[BaseModelProvider]] = {}


def register_plugin(cls: type[BaseModelProvider]) -> type[BaseModelProvider]:
    """Decorator to register a plugin with the global registry"""
    info = cls.get_info()
    _plugin_registry[info.id] = cls
    return cls


def get_registered_plugins() -> dict[str, type[BaseModelProvider]]:
    """Get all registered plugins"""
    return _plugin_registry.copy()


def clear_registry() -> None:
    """Clear the plugin registry (useful for testing)"""
    _plugin_registry.clear()
