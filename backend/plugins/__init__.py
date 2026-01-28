"""
UGCForge Plugin System

A modular plugin architecture for ML model composability.
Supports TTS, lip-sync, face enhancement, and more.
"""

from .base import (
    BaseModelProvider,
    ModelCapability,
    ModelInfo,
    PluginConfig,
    get_registered_plugins,
    register_plugin,
)
from .registry import PluginRegistry

__all__ = [
    "BaseModelProvider",
    "ModelCapability",
    "ModelInfo",
    "PluginConfig",
    "PluginRegistry",
    "get_registered_plugins",
    "register_plugin",
]
