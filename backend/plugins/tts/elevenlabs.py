"""
ElevenLabs TTS Plugin

Premium text-to-speech using ElevenLabs API.
Supports 32 languages, voice cloning, and streaming.
"""

import asyncio
import os
from pathlib import Path
from typing import AsyncIterator, Optional

import httpx

from plugins.base import ModelCapability, ModelInfo, PluginConfig, register_plugin
from plugins.interfaces.tts import TTSProvider, TTSRequest, TTSResult, Voice


@register_plugin
class ElevenLabsTTS(TTSProvider):
    """
    ElevenLabs TTS implementation.

    Features:
    - High-quality multilingual TTS (32 languages)
    - Voice cloning from audio samples
    - Streaming audio generation
    - Multiple voice models (eleven_multilingual_v2, eleven_turbo_v2)
    """

    API_BASE = "https://api.elevenlabs.io/v1"

    def __init__(self, config: PluginConfig):
        super().__init__(config)
        self.api_key = config.settings.get("api_key") or os.getenv("ELEVENLABS_API_KEY")
        self.model_id = config.settings.get("model_id", "eleven_multilingual_v2")
        self.client: Optional[httpx.AsyncClient] = None

    @classmethod
    def get_info(cls) -> ModelInfo:
        return ModelInfo(
            id="elevenlabs",
            name="ElevenLabs TTS",
            version="1.0.0",
            capabilities=[
                ModelCapability.TTS,
                ModelCapability.VOICE_CLONE,
            ],
            description=(
                "Premium text-to-speech with natural-sounding voices. "
                "Supports 32 languages and voice cloning."
            ),
            source="api",
            source_id="elevenlabs",
            requires_gpu=False,
            min_vram_gb=0,
            supports_streaming=True,
            quality_score=0.95,
            speed_score=0.85,
            cost_per_call=0.00003,  # ~$0.03 per 1000 characters
            cost_unit="character",
        )

    async def initialize(self) -> None:
        """Set up HTTP client"""
        if not self.api_key:
            raise ValueError("ElevenLabs API key is required")

        self.client = httpx.AsyncClient(
            base_url=self.API_BASE,
            headers={"xi-api-key": self.api_key},
            timeout=60.0,
        )

        await super().initialize()

    async def cleanup(self) -> None:
        """Close HTTP client"""
        if self.client:
            await self.client.aclose()

    async def health_check(self) -> bool:
        """Check API availability"""
        if not self.client:
            return False

        try:
            response = await self.client.get("/user")
            return response.status_code == 200
        except Exception:
            return False

    def get_settings_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "api_key": {
                    "type": "string",
                    "description": "ElevenLabs API key",
                },
                "model_id": {
                    "type": "string",
                    "enum": [
                        "eleven_multilingual_v2",
                        "eleven_turbo_v2",
                        "eleven_monolingual_v1",
                    ],
                    "default": "eleven_multilingual_v2",
                    "description": "TTS model to use",
                },
                "stability": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 1,
                    "default": 0.5,
                    "description": "Voice stability (lower = more expressive)",
                },
                "similarity_boost": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 1,
                    "default": 0.75,
                    "description": "How closely to match original voice",
                },
            },
        }

    async def generate(
        self,
        request: TTSRequest,
        output_path: Path,
    ) -> TTSResult:
        """Generate speech audio from text"""
        if not self.client:
            raise RuntimeError("Plugin not initialized")

        # Build request body
        body = {
            "text": request.text,
            "model_id": self.model_id,
            "voice_settings": {
                "stability": self.config.settings.get("stability", 0.5),
                "similarity_boost": self.config.settings.get("similarity_boost", 0.75),
            },
        }

        # Add optional parameters
        if request.language:
            body["language_code"] = request.language

        # Make API request
        response = await self.client.post(
            f"/text-to-speech/{request.voice_id}",
            json=body,
            headers={"Accept": f"audio/{request.output_format}"},
        )
        response.raise_for_status()

        # Save audio to file
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(response.content)

        # Get duration from response or calculate
        duration = await self._get_audio_duration(output_path)

        return TTSResult(
            audio_path=output_path,
            duration_seconds=duration,
            sample_rate=request.sample_rate,
            format=request.output_format,
        )

    async def generate_stream(
        self,
        request: TTSRequest,
    ) -> AsyncIterator[bytes]:
        """Stream audio chunks as they're generated"""
        if not self.client:
            raise RuntimeError("Plugin not initialized")

        body = {
            "text": request.text,
            "model_id": self.model_id,
            "voice_settings": {
                "stability": self.config.settings.get("stability", 0.5),
                "similarity_boost": self.config.settings.get("similarity_boost", 0.75),
            },
        }

        async with self.client.stream(
            "POST",
            f"/text-to-speech/{request.voice_id}/stream",
            json=body,
        ) as response:
            response.raise_for_status()
            async for chunk in response.aiter_bytes():
                yield chunk

    async def list_voices(
        self,
        language: Optional[str] = None,
    ) -> list[Voice]:
        """List available voices"""
        if not self.client:
            raise RuntimeError("Plugin not initialized")

        response = await self.client.get("/voices")
        response.raise_for_status()

        data = response.json()
        voices = []

        for v in data.get("voices", []):
            # Filter by language if specified
            voice_languages = v.get("labels", {}).get("language", "")
            if language and language.lower() not in voice_languages.lower():
                continue

            voices.append(Voice(
                id=v["voice_id"],
                name=v["name"],
                language=voice_languages or "en",
                gender=v.get("labels", {}).get("gender"),
                accent=v.get("labels", {}).get("accent"),
                preview_url=v.get("preview_url"),
                is_cloned=v.get("category") == "cloned",
                metadata={
                    "category": v.get("category"),
                    "description": v.get("description"),
                },
            ))

        return voices

    async def clone_voice(
        self,
        name: str,
        audio_samples: list[Path],
        description: Optional[str] = None,
    ) -> Voice:
        """Clone a voice from audio samples"""
        if not self.client:
            raise RuntimeError("Plugin not initialized")

        # Build multipart form data
        files = []
        for sample in audio_samples:
            files.append(
                ("files", (sample.name, sample.read_bytes(), "audio/mpeg"))
            )

        data = {
            "name": name,
            "description": description or f"Cloned voice: {name}",
        }

        response = await self.client.post(
            "/voices/add",
            data=data,
            files=files,
        )
        response.raise_for_status()

        result = response.json()

        return Voice(
            id=result["voice_id"],
            name=name,
            language="en",  # Default, can be updated
            is_cloned=True,
        )

    async def _get_audio_duration(self, audio_path: Path) -> float:
        """Calculate audio duration using ffprobe"""
        try:
            proc = await asyncio.create_subprocess_exec(
                "ffprobe",
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(audio_path),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            return float(stdout.decode().strip())
        except Exception:
            # Estimate from file size if ffprobe fails
            # Rough estimate: ~16KB per second for MP3
            return audio_path.stat().st_size / 16000
