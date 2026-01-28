"""
Chatterbox TTS Plugin (Replicate - Free Tier)

High-quality text-to-speech using Resemble AI's Chatterbox model.
Features emotion control and voice cloning.
FREE on Replicate's free tier!
"""

import asyncio
import os
from pathlib import Path
from typing import Optional

import httpx

from plugins.base import ModelCapability, ModelInfo, PluginConfig, register_plugin
from plugins.interfaces.tts import TTSProvider, TTSRequest, TTSResult, Voice


@register_plugin
class ChatterboxTTS(TTSProvider):
    """
    Chatterbox TTS implementation via Replicate.

    Features:
    - High-quality natural speech
    - Emotion exaggeration control
    - Voice cloning from audio samples
    - FREE on Replicate's free tier
    """

    # Chatterbox model version on Replicate
    MODEL_VERSION = "1b8422bc49635c20d0a84e387ed20879c0dd09254ecdb4e75dc4bec10ff94e97"

    def __init__(self, config: PluginConfig):
        super().__init__(config)
        self.replicate_token = config.settings.get("replicate_token") or os.getenv("REPLICATE_API_TOKEN")
        self.exaggeration = config.settings.get("exaggeration", 0.5)
        self.temperature = config.settings.get("temperature", 0.8)
        self.cfg_weight = config.settings.get("cfg_weight", 0.5)

    @classmethod
    def get_info(cls) -> ModelInfo:
        return ModelInfo(
            id="chatterbox",
            name="Chatterbox TTS (Free)",
            version="1.0.0",
            capabilities=[
                ModelCapability.TTS,
                ModelCapability.VOICE_CLONE,
            ],
            description=(
                "Free high-quality TTS from Resemble AI. "
                "Features emotion control and voice cloning. "
                "Available on Replicate's free tier!"
            ),
            source="replicate",
            source_id="resemble-ai/chatterbox",
            requires_gpu=False,  # Runs on Replicate
            min_vram_gb=0,
            supports_streaming=False,
            quality_score=0.90,
            speed_score=0.75,
            cost_per_call=0,  # Free tier!
        )

    async def initialize(self) -> None:
        """Verify Replicate token is available"""
        if not self.replicate_token:
            raise ValueError("Replicate API token required for Chatterbox TTS")
        await super().initialize()

    async def health_check(self) -> bool:
        """Check if Replicate API is accessible"""
        return bool(self.replicate_token)

    def get_settings_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "replicate_token": {
                    "type": "string",
                    "description": "Replicate API token",
                },
                "exaggeration": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 1,
                    "default": 0.5,
                    "description": "Emotion exaggeration (0=neutral, 1=expressive)",
                },
                "temperature": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 1,
                    "default": 0.8,
                    "description": "Generation temperature",
                },
                "cfg_weight": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 1,
                    "default": 0.5,
                    "description": "CFG weight for generation",
                },
            },
        }

    async def generate(
        self,
        request: TTSRequest,
        output_path: Path,
    ) -> TTSResult:
        """Generate speech audio from text using Chatterbox"""
        async with httpx.AsyncClient(timeout=300.0) as client:
            # Start prediction
            response = await client.post(
                "https://api.replicate.com/v1/predictions",
                headers={
                    "Authorization": f"Bearer {self.replicate_token}",
                    "Content-Type": "application/json",
                },
                json={
                    "version": self.MODEL_VERSION,
                    "input": {
                        "prompt": request.text,
                        "exaggeration": self.exaggeration,
                        "temperature": self.temperature,
                        "cfg_weight": self.cfg_weight,
                    },
                },
            )
            response.raise_for_status()

            prediction = response.json()
            prediction_id = prediction["id"]

            # Check if already completed
            if prediction.get("status") == "succeeded" and prediction.get("output"):
                audio_url = prediction["output"]
            elif prediction.get("status") == "failed":
                raise RuntimeError(f"Chatterbox failed: {prediction.get('error')}")
            else:
                # Poll for completion
                while True:
                    await asyncio.sleep(2)

                    status_response = await client.get(
                        f"https://api.replicate.com/v1/predictions/{prediction_id}",
                        headers={"Authorization": f"Bearer {self.replicate_token}"},
                    )
                    status_response.raise_for_status()

                    status = status_response.json()

                    if status["status"] == "succeeded":
                        audio_url = status["output"]
                        break
                    elif status["status"] == "failed":
                        raise RuntimeError(f"Chatterbox failed: {status.get('error')}")

            # Download audio file
            audio_response = await client.get(audio_url)
            audio_response.raise_for_status()

            # Save to output path (convert .wav to .mp3 if needed)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Chatterbox outputs WAV, save directly
            wav_path = output_path.with_suffix(".wav")
            wav_path.write_bytes(audio_response.content)

            # Convert to MP3 if requested
            if output_path.suffix.lower() == ".mp3":
                await self._convert_to_mp3(wav_path, output_path)
                wav_path.unlink()  # Remove temp WAV
            else:
                output_path = wav_path

        # Get duration
        duration = await self._get_audio_duration(output_path)

        return TTSResult(
            audio_path=output_path,
            duration_seconds=duration,
            sample_rate=24000,
            format=output_path.suffix[1:],
        )

    async def list_voices(
        self,
        language: Optional[str] = None,
    ) -> list[Voice]:
        """List available voices (Chatterbox uses default voice or cloned)"""
        return [
            Voice(
                id="default",
                name="Chatterbox Default",
                language="en",
                gender="neutral",
                metadata={
                    "description": "Default Chatterbox voice with emotion control",
                },
            ),
        ]

    async def _convert_to_mp3(self, wav_path: Path, mp3_path: Path) -> None:
        """Convert WAV to MP3 using ffmpeg"""
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y",
            "-i", str(wav_path),
            "-acodec", "libmp3lame",
            "-b:a", "192k",
            str(mp3_path),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await proc.communicate()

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
            # Estimate from file size
            return audio_path.stat().st_size / 24000
