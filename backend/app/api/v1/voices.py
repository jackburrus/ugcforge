"""
Voice API Endpoints
"""

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()


class VoiceResponse(BaseModel):
    """Voice information"""
    id: str
    name: str
    language: str
    gender: Optional[str] = None
    accent: Optional[str] = None
    preview_url: Optional[str] = None
    provider: str


@router.get("/", response_model=list[VoiceResponse])
async def list_voices(language: Optional[str] = None):
    """
    List all available voices.

    Aggregates voices from all enabled TTS plugins.
    Voice IDs are prefixed with provider ID for proper routing (e.g., "edge-tts:en-US-GuyNeural").
    """
    from app.main import get_plugin_registry
    from plugins.base import ModelCapability

    registry = get_plugin_registry()
    if not registry:
        raise HTTPException(status_code=503, detail="Plugin registry not initialized")

    tts_plugins = registry.get_plugins_for_capability(ModelCapability.TTS)

    voices = []
    for plugin in tts_plugins:
        try:
            plugin_id = plugin.get_info().id
            plugin_voices = await plugin.list_voices(language=language)
            for voice in plugin_voices:
                # Prefix voice ID with provider for routing
                prefixed_id = f"{plugin_id}:{voice.id}"
                voices.append(VoiceResponse(
                    id=prefixed_id,
                    name=f"{voice.name} ({plugin.get_info().name})",
                    language=voice.language,
                    gender=voice.gender,
                    accent=voice.accent,
                    preview_url=voice.preview_url,
                    provider=plugin_id,
                ))
        except Exception as e:
            # Log but continue with other plugins
            pass

    return voices


@router.get("/{voice_id}")
async def get_voice(voice_id: str):
    """Get details for a specific voice"""
    voices = await list_voices()
    for voice in voices:
        if voice.id == voice_id:
            return voice

    raise HTTPException(status_code=404, detail=f"Voice {voice_id} not found")
