"""
SadTalker Lip-Sync Plugin

Generates realistic talking head videos from a single image.
Supports local execution and cloud APIs (Replicate).
"""

import asyncio
import json
import os
import tempfile
from pathlib import Path
from typing import Optional

from plugins.base import ModelCapability, ModelInfo, PluginConfig, register_plugin
from plugins.interfaces.lipsync import (
    LipSyncInputType,
    LipSyncProvider,
    LipSyncRequest,
    LipSyncResult,
)


@register_plugin
class SadTalkerLipSync(LipSyncProvider):
    """
    SadTalker lip-sync implementation.

    Features:
    - Single image to talking video
    - Realistic facial expressions
    - Head pose control
    - Compatible with GFPGAN enhancement

    Supports two modes:
    - Local: Direct PyTorch execution
    - Cloud: Replicate API
    """

    def __init__(self, config: PluginConfig):
        super().__init__(config)
        self.mode = config.settings.get("mode", "cloud")  # local or cloud
        self.replicate_token = config.settings.get("replicate_token") or os.getenv("REPLICATE_API_TOKEN")
        self.local_path = config.settings.get("local_path")

    @classmethod
    def get_info(cls) -> ModelInfo:
        return ModelInfo(
            id="sadtalker",
            name="SadTalker",
            version="1.0.0",
            capabilities=[
                ModelCapability.LIP_SYNC,
                ModelCapability.TALKING_HEAD,
            ],
            description=(
                "Generates realistic talking head videos from a single image. "
                "Best for creating avatar-style content from portrait photos."
            ),
            source="huggingface",
            source_id="OpenTalker/SadTalker",
            requires_gpu=True,
            min_vram_gb=4.0,
            quality_score=0.85,
            speed_score=0.6,
        )

    async def initialize(self) -> None:
        """Initialize based on mode"""
        if self.mode == "cloud" and not self.replicate_token:
            raise ValueError("Replicate API token required for cloud mode")

        if self.mode == "local":
            # Verify local installation
            if self.local_path and not Path(self.local_path).exists():
                raise ValueError(f"SadTalker not found at {self.local_path}")

        await super().initialize()

    async def health_check(self) -> bool:
        """Check if the model is ready"""
        if self.mode == "cloud":
            return bool(self.replicate_token)
        else:
            # Check local installation
            return self.local_path is not None and Path(self.local_path).exists()

    def supports_input_type(self, input_type: LipSyncInputType) -> bool:
        """SadTalker works best with single images"""
        return input_type in [LipSyncInputType.IMAGE, LipSyncInputType.AVATAR_ID]

    def get_supported_enhancers(self) -> list[str]:
        """Compatible face enhancers"""
        return ["gfpgan", "codeformer", "restoreformer"]

    def get_settings_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": ["local", "cloud"],
                    "default": "cloud",
                    "description": "Execution mode",
                },
                "replicate_token": {
                    "type": "string",
                    "description": "Replicate API token (for cloud mode)",
                },
                "local_path": {
                    "type": "string",
                    "description": "Path to SadTalker installation (for local mode)",
                },
                "preprocess": {
                    "type": "string",
                    "enum": ["crop", "resize", "full"],
                    "default": "crop",
                    "description": "How to preprocess the input image",
                },
                "still_mode": {
                    "type": "boolean",
                    "default": False,
                    "description": "Reduce head motion for more static output",
                },
            },
        }

    async def generate(
        self,
        request: LipSyncRequest,
        output_path: Path,
    ) -> LipSyncResult:
        """Generate lip-synced video"""
        if self.mode == "cloud":
            return await self._generate_cloud(request, output_path)
        else:
            return await self._generate_local(request, output_path)

    async def _generate_cloud(
        self,
        request: LipSyncRequest,
        output_path: Path,
    ) -> LipSyncResult:
        """Generate using Replicate API"""
        import httpx

        # Determine source image
        if request.source_image:
            source_path = request.source_image
        else:
            raise ValueError("source_image is required for cloud mode")

        # Read files as base64
        import base64

        with open(source_path, "rb") as f:
            source_b64 = base64.b64encode(f.read()).decode()

        with open(request.audio_path, "rb") as f:
            audio_b64 = base64.b64encode(f.read()).decode()

        # Determine file types
        source_ext = source_path.suffix.lower()
        audio_ext = request.audio_path.suffix.lower()

        source_mime = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
        }.get(source_ext, "image/jpeg")

        audio_mime = {
            ".mp3": "audio/mpeg",
            ".wav": "audio/wav",
            ".m4a": "audio/m4a",
        }.get(audio_ext, "audio/mpeg")

        # Build Replicate request using version-based endpoint (cjwbw/sadtalker)
        SADTALKER_VERSION = "a519cc0cfebaaeade068b23899165a11ec76aaa1d2b313d40d214f204ec957a3"

        async with httpx.AsyncClient(timeout=600.0) as client:
            response = await client.post(
                "https://api.replicate.com/v1/predictions",
                headers={
                    "Authorization": f"Bearer {self.replicate_token}",
                    "Content-Type": "application/json",
                },
                json={
                    "version": SADTALKER_VERSION,
                    "input": {
                        "source_image": f"data:{source_mime};base64,{source_b64}",
                        "driven_audio": f"data:{audio_mime};base64,{audio_b64}",
                        "preprocess": self.config.settings.get("preprocess", "crop"),
                        "still": self.config.settings.get("still_mode", False),
                    },
                },
            )
            response.raise_for_status()

            prediction = response.json()
            prediction_id = prediction["id"]

            # Check if already completed (Prefer: wait)
            if prediction.get("status") == "succeeded" and prediction.get("output"):
                video_url = prediction["output"]
            elif prediction.get("status") == "failed":
                raise RuntimeError(f"SadTalker failed: {prediction.get('error')}")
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
                        raise RuntimeError(f"SadTalker failed: {status.get('error')}")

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
            sync_confidence=0.85,
        )

    async def _generate_local(
        self,
        request: LipSyncRequest,
        output_path: Path,
    ) -> LipSyncResult:
        """Generate using local SadTalker installation"""
        if not self.local_path:
            raise ValueError("local_path is required for local mode")

        # Determine source
        if request.source_image:
            source = request.source_image
        else:
            raise ValueError("source_image is required")

        # Build command
        cmd = [
            "python", "inference.py",
            "--driven_audio", str(request.audio_path),
            "--source_image", str(source),
            "--result_dir", str(output_path.parent),
            "--expression_scale", str(request.expression_scale),
            "--pose_style", str(request.pose_style),
            "--preprocess", self.config.settings.get("preprocess", "crop"),
        ]

        if self.config.settings.get("still_mode"):
            cmd.append("--still")

        if request.enhance_face:
            enhancer = request.face_enhancer or "gfpgan"
            cmd.extend(["--enhancer", enhancer])

        # Run inference
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=self.local_path,
        )
        stdout, stderr = await process.communicate()

        if process.returncode != 0:
            raise RuntimeError(f"SadTalker failed: {stderr.decode()}")

        # Find output file
        result_video = self._find_output_video(output_path.parent)
        if result_video != output_path:
            result_video.rename(output_path)

        # Get video info
        duration, fps, resolution = await self._get_video_info(output_path)

        return LipSyncResult(
            video_path=output_path,
            duration_seconds=duration,
            fps=fps,
            resolution=resolution,
            sync_confidence=0.85,
        )

    def _find_output_video(self, result_dir: Path) -> Path:
        """Find the generated video in SadTalker's output"""
        videos = list(result_dir.glob("**/*.mp4"))
        if not videos:
            raise FileNotFoundError("No output video found")
        return max(videos, key=lambda p: p.stat().st_mtime)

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
