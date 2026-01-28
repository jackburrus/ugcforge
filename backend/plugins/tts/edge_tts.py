"""
Edge TTS Plugin

Free text-to-speech using Microsoft Edge's TTS engine.
No API key required.
"""

import asyncio
from pathlib import Path
from typing import Optional

from plugins.base import ModelCapability, ModelInfo, PluginConfig, register_plugin
from plugins.interfaces.tts import TTSProvider, TTSRequest, TTSResult, Voice


@register_plugin
class EdgeTTS(TTSProvider):
    """
    Microsoft Edge TTS implementation.

    Features:
    - Free to use (no API key required)
    - Multiple voices and languages
    - Good quality for testing
    """

    # Default voices for different genders/accents
    VOICE_MAP = {
        "default": "en-US-GuyNeural",
        "female": "en-US-JennyNeural",
        "male": "en-US-GuyNeural",
        "british-female": "en-GB-SoniaNeural",
        "british-male": "en-GB-RyanNeural",
        "australian-female": "en-AU-NatashaNeural",
        "australian-male": "en-AU-WilliamNeural",
    }

    def __init__(self, config: PluginConfig):
        super().__init__(config)
        self.default_voice = config.settings.get("default_voice", "en-US-GuyNeural")

    @classmethod
    def get_info(cls) -> ModelInfo:
        return ModelInfo(
            id="edge-tts",
            name="Edge TTS (Free)",
            version="1.0.0",
            capabilities=[
                ModelCapability.TTS,
            ],
            description=(
                "Free text-to-speech using Microsoft Edge's TTS engine. "
                "Great for testing and development. No API key required."
            ),
            source="local",
            source_id="edge-tts",
            requires_gpu=False,
            min_vram_gb=0,
            supports_streaming=False,
            quality_score=0.80,
            speed_score=0.95,
            cost_per_call=0,  # Free!
        )

    async def initialize(self) -> None:
        """Check if edge-tts is available"""
        try:
            import edge_tts
            self._edge_tts = edge_tts
        except ImportError:
            raise RuntimeError(
                "edge-tts package not installed. Run: pip install edge-tts"
            )

        await super().initialize()

    async def health_check(self) -> bool:
        """Check if edge-tts is working"""
        return hasattr(self, "_edge_tts")

    def get_settings_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "default_voice": {
                    "type": "string",
                    "default": "en-US-GuyNeural",
                    "description": "Default voice to use",
                },
                "rate": {
                    "type": "string",
                    "default": "+0%",
                    "description": "Speech rate adjustment (e.g., +10%, -10%)",
                },
                "volume": {
                    "type": "string",
                    "default": "+0%",
                    "description": "Volume adjustment (e.g., +10%, -10%)",
                },
            },
        }

    async def generate(
        self,
        request: TTSRequest,
        output_path: Path,
    ) -> TTSResult:
        """Generate speech audio from text"""
        # Map voice_id to edge-tts voice
        voice = self.VOICE_MAP.get(request.voice_id, request.voice_id)

        # If it's still not a valid edge voice format, use default
        if not voice.startswith("en-") and not voice.startswith("es-"):
            voice = self.default_voice

        rate = self.config.settings.get("rate", "+0%")
        volume = self.config.settings.get("volume", "+0%")

        # Generate audio using edge-tts
        communicate = self._edge_tts.Communicate(
            text=request.text,
            voice=voice,
            rate=rate,
            volume=volume,
        )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        await communicate.save(str(output_path))

        # Get duration from the generated file
        duration = await self._get_audio_duration(output_path)

        return TTSResult(
            audio_path=output_path,
            duration_seconds=duration,
            sample_rate=24000,  # Edge TTS default
            format="mp3",
        )

    async def list_voices(
        self,
        language: Optional[str] = None,
    ) -> list[Voice]:
        """List available voices"""
        voices_manager = await self._edge_tts.VoicesManager.create()
        voices = voices_manager.voices

        result = []
        for v in voices:
            # Filter by language if specified
            if language:
                voice_lang = v.get("Locale", "").split("-")[0].lower()
                if language.lower() != voice_lang:
                    continue

            result.append(Voice(
                id=v["ShortName"],
                name=v["FriendlyName"],
                language=v.get("Locale", "en-US"),
                gender=v.get("Gender", "").lower(),
                metadata={
                    "locale": v.get("Locale"),
                    "voice_type": v.get("VoiceType"),
                },
            ))

        return result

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
            return audio_path.stat().st_size / 16000
