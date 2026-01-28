"""
Specialized plugin interfaces for different model types.
"""

from .enhance import EnhanceProvider, EnhanceRequest, EnhanceResult, EnhanceTarget
from .lipsync import LipSyncInputType, LipSyncProvider, LipSyncRequest, LipSyncResult
from .tts import TTSProvider, TTSRequest, TTSResult, Voice

__all__ = [
    # TTS
    "TTSProvider",
    "TTSRequest",
    "TTSResult",
    "Voice",
    # LipSync
    "LipSyncProvider",
    "LipSyncRequest",
    "LipSyncResult",
    "LipSyncInputType",
    # Enhance
    "EnhanceProvider",
    "EnhanceRequest",
    "EnhanceResult",
    "EnhanceTarget",
]
