"""
Wav2Lip Lip-Sync Plugin (Replicate)

Cost-effective lip-sync using Wav2Lip model.
~$0.013 per run - great for high-volume usage.
"""

import asyncio
import base64
import json
import os
from pathlib import Path

import httpx

from plugins.base import ModelCapability, ModelInfo, PluginConfig, register_plugin
from plugins.interfaces.lipsync import (
    LipSyncInputType,
    LipSyncProvider,
    LipSyncRequest,
    LipSyncResult,
)


@register_plugin
class Wav2LipSync(LipSyncProvider):
    """
    Wav2Lip lip-sync implementation via Replicate.

    Features:
    - High-quality lip-sync to any audio
    - Works with both images and videos
    - Temporal smoothing for natural motion
    - Very cost-effective (~$0.013 per run)
    """

    # Wav2Lip model version on Replicate
    MODEL_VERSION = "8d65e3f4f4298520e079198b493c25adfc43c058ffec924f2aefc8010ed25eef"

    def __init__(self, config: PluginConfig):
        super().__init__(config)
        self.replicate_token = config.settings.get("replicate_token") or os.getenv("REPLICATE_API_TOKEN")
        self.smooth = config.settings.get("smooth", True)
        self.fps = config.settings.get("fps", 25)
        self.resize_factor = config.settings.get("resize_factor", 1)
        self.pads = config.settings.get("pads", "0 10 0 0")

    @classmethod
    def get_info(cls) -> ModelInfo:
        return ModelInfo(
            id="wav2lip",
            name="Wav2Lip",
            version="1.0.0",
            capabilities=[
                ModelCapability.LIP_SYNC,
            ],
            description=(
                "Cost-effective lip-sync using Wav2Lip. "
                "Great quality at ~$0.013 per run."
            ),
            source="replicate",
            source_id="devxpy/cog-wav2lip",
            requires_gpu=False,  # Runs on Replicate
            min_vram_gb=0,
            supports_streaming=False,
            quality_score=0.80,
            speed_score=0.85,
            cost_per_call=0.013,  # ~$0.013 per run
        )

    async def initialize(self) -> None:
        """Verify Replicate token is available"""
        if not self.replicate_token:
            raise ValueError("Replicate API token required for Wav2Lip")
        await super().initialize()

    async def health_check(self) -> bool:
        """Check if Replicate API is accessible"""
        return bool(self.replicate_token)

    def supports_input_type(self, input_type: LipSyncInputType) -> bool:
        """Wav2Lip works with both images and videos"""
        return input_type in [
            LipSyncInputType.IMAGE,
            LipSyncInputType.VIDEO,
            LipSyncInputType.AVATAR_ID,
        ]

    def get_supported_enhancers(self) -> list[str]:
        """Compatible face enhancers"""
        return ["gfpgan", "codeformer"]

    def get_settings_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "replicate_token": {
                    "type": "string",
                    "description": "Replicate API token",
                },
                "smooth": {
                    "type": "boolean",
                    "default": True,
                    "description": "Enable temporal smoothing",
                },
                "fps": {
                    "type": "integer",
                    "minimum": 15,
                    "maximum": 60,
                    "default": 25,
                    "description": "FPS for static images",
                },
                "resize_factor": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 4,
                    "default": 1,
                    "description": "Resolution reduction multiplier",
                },
                "pads": {
                    "type": "string",
                    "default": "0 10 0 0",
                    "description": "Bounding box padding (top bottom left right)",
                },
            },
        }

    async def generate(
        self,
        request: LipSyncRequest,
        output_path: Path,
    ) -> LipSyncResult:
        """Generate lip-synced video using Wav2Lip via Replicate"""
        # Determine source (image or video)
        if request.source_image:
            source_path = request.source_image
        elif request.source_video:
            source_path = request.source_video
        else:
            raise ValueError("source_image or source_video is required")

        # Read files as base64
        with open(source_path, "rb") as f:
            face_b64 = base64.b64encode(f.read()).decode()

        with open(request.audio_path, "rb") as f:
            audio_b64 = base64.b64encode(f.read()).decode()

        # Determine MIME types
        source_ext = source_path.suffix.lower()
        audio_ext = request.audio_path.suffix.lower()

        face_mime = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".mp4": "video/mp4",
            ".mov": "video/quicktime",
            ".avi": "video/x-msvideo",
            ".webm": "video/webm",
        }.get(source_ext, "image/jpeg")

        audio_mime = {
            ".mp3": "audio/mpeg",
            ".wav": "audio/wav",
            ".m4a": "audio/m4a",
            ".ogg": "audio/ogg",
        }.get(audio_ext, "audio/mpeg")

        async with httpx.AsyncClient(timeout=600.0) as client:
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
                        "face": f"data:{face_mime};base64,{face_b64}",
                        "audio": f"data:{audio_mime};base64,{audio_b64}",
                        "pads": self.pads,
                        "smooth": self.smooth,
                        "fps": self.fps,
                        "resize_factor": self.resize_factor,
                    },
                },
            )
            response.raise_for_status()

            prediction = response.json()
            prediction_id = prediction["id"]

            # Check if already completed
            if prediction.get("status") == "succeeded" and prediction.get("output"):
                video_url = prediction["output"]
            elif prediction.get("status") == "failed":
                raise RuntimeError(f"Wav2Lip failed: {prediction.get('error')}")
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
                        video_url = status["output"]
                        break
                    elif status["status"] == "failed":
                        raise RuntimeError(f"Wav2Lip failed: {status.get('error')}")

            # Download result video
            video_response = await client.get(video_url)
            video_response.raise_for_status()

            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(video_response.content)

        # Get video info
        duration, fps, resolution = await self._get_video_info(output_path)

        return LipSyncResult(
            video_path=output_path,
            duration_seconds=duration,
            fps=fps,
            resolution=resolution,
            sync_confidence=0.80,
        )

    async def _get_video_info(self, path: Path) -> tuple[float, int, tuple[int, int]]:
        """Get video duration, fps, and resolution using ffprobe"""
        cmd = [
            "ffprobe", "-v", "quiet",
            "-print_format", "json",
            "-show_streams",
            str(path),
        ]

        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
        )
        stdout, _ = await process.communicate()

        data = json.loads(stdout)
        video_stream = next(
            (s for s in data.get("streams", []) if s.get("codec_type") == "video"),
            None,
        )

        if not video_stream:
            return 0.0, 25, (512, 512)

        duration = float(video_stream.get("duration", 0))
        fps_str = video_stream.get("r_frame_rate", "25/1")
        if "/" in fps_str:
            num, den = fps_str.split("/")
            fps = int(float(num) / float(den))
        else:
            fps = int(float(fps_str))
        width = int(video_stream.get("width", 512))
        height = int(video_stream.get("height", 512))

        return duration, fps, (width, height)
