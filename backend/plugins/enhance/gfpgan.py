"""
GFPGAN Face Enhancement Plugin

High-quality face restoration for AI-generated videos.
Supports local execution and cloud APIs (Replicate).
"""

import asyncio
import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from plugins.base import ModelCapability, ModelInfo, PluginConfig, register_plugin
from plugins.interfaces.enhance import EnhanceProvider, EnhanceRequest, EnhanceResult, EnhanceTarget


@register_plugin
class GFPGANEnhance(EnhanceProvider):
    """
    GFPGAN face enhancement implementation.

    Features:
    - Face restoration and enhancement
    - Background upscaling with Real-ESRGAN
    - Configurable fidelity vs enhancement tradeoff

    Supports two modes:
    - Local: Direct PyTorch execution
    - Cloud: Replicate API
    """

    def __init__(self, config: PluginConfig):
        super().__init__(config)
        self.mode = config.settings.get("mode", "cloud")  # local or cloud
        self.replicate_token = config.settings.get("replicate_token") or os.getenv("REPLICATE_API_TOKEN")
        self.model_path = config.settings.get("model_path")
        self.upscale = config.settings.get("upscale", 2)

    @classmethod
    def get_info(cls) -> ModelInfo:
        return ModelInfo(
            id="gfpgan",
            name="GFPGAN",
            version="1.4",
            capabilities=[
                ModelCapability.FACE_ENHANCE,
            ],
            description=(
                "Face restoration using GAN-based enhancement. "
                "Improves face quality in AI-generated videos."
            ),
            source="huggingface",
            source_id="TencentARC/GFPGAN",
            requires_gpu=True,
            min_vram_gb=2.0,
            quality_score=0.90,
            speed_score=0.75,
        )

    async def initialize(self) -> None:
        """Initialize based on mode"""
        if self.mode == "cloud" and not self.replicate_token:
            raise ValueError("Replicate API token required for cloud mode")

        if self.mode == "local":
            if self.model_path and not Path(self.model_path).exists():
                raise ValueError(f"GFPGAN model not found at {self.model_path}")

        await super().initialize()

    async def health_check(self) -> bool:
        """Check if the model is ready"""
        if self.mode == "cloud":
            return bool(self.replicate_token)
        else:
            return self.model_path is not None and Path(self.model_path).exists()

    def supports_video(self) -> bool:
        """GFPGAN can process video frame by frame"""
        return True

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
                "model_path": {
                    "type": "string",
                    "description": "Path to GFPGAN model weights (for local mode)",
                },
                "upscale": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 4,
                    "default": 2,
                    "description": "Upscaling factor",
                },
                "bg_upsampler": {
                    "type": "string",
                    "enum": ["realesrgan", "none"],
                    "default": "realesrgan",
                    "description": "Background upsampler",
                },
            },
        }

    async def enhance(
        self,
        request: EnhanceRequest,
        output_path: Path,
    ) -> EnhanceResult:
        """Enhance image or video"""
        input_path = request.input_path

        # Check if input is video or image
        is_video = input_path.suffix.lower() in [".mp4", ".mov", ".avi", ".mkv", ".webm"]

        if is_video:
            return await self._enhance_video(request, output_path)
        else:
            return await self._enhance_image(request, output_path)

    async def _enhance_image(
        self,
        request: EnhanceRequest,
        output_path: Path,
    ) -> EnhanceResult:
        """Enhance a single image"""
        if self.mode == "cloud":
            return await self._enhance_image_cloud(request, output_path)
        else:
            return await self._enhance_image_local(request, output_path)

    async def _enhance_image_cloud(
        self,
        request: EnhanceRequest,
        output_path: Path,
    ) -> EnhanceResult:
        """Enhance image using Replicate API"""
        import base64

        import httpx

        with open(request.input_path, "rb") as f:
            image_b64 = base64.b64encode(f.read()).decode()

        ext = request.input_path.suffix.lower()
        mime = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
        }.get(ext, "image/jpeg")

        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(
                "https://api.replicate.com/v1/models/tencentarc/gfpgan/predictions",
                headers={
                    "Authorization": f"Bearer {self.replicate_token}",
                    "Content-Type": "application/json",
                    "Prefer": "wait",
                },
                json={
                    "input": {
                        "img": f"data:{mime};base64,{image_b64}",
                        "scale": self.upscale,
                        "version": "v1.4",
                    },
                },
            )
            response.raise_for_status()

            prediction = response.json()
            prediction_id = prediction["id"]

            # Check if already completed (Prefer: wait)
            if prediction.get("status") == "succeeded" and prediction.get("output"):
                image_url = prediction["output"]
            elif prediction.get("status") == "failed":
                raise RuntimeError(f"GFPGAN failed: {prediction.get('error')}")
            else:
                # Poll for completion
                while True:
                    await asyncio.sleep(1)

                    status_response = await client.get(
                        f"https://api.replicate.com/v1/predictions/{prediction_id}",
                        headers={"Authorization": f"Bearer {self.replicate_token}"},
                    )
                    status_response.raise_for_status()

                    status = status_response.json()

                    if status["status"] == "succeeded":
                        image_url = status["output"]
                        break
                    elif status["status"] == "failed":
                        raise RuntimeError(f"GFPGAN failed: {status.get('error')}")

            # Download result
            image_response = await client.get(image_url)
            image_response.raise_for_status()

            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(image_response.content)

        return EnhanceResult(
            output_path=output_path,
            faces_detected=1,
            faces_enhanced=1,
        )

    async def _enhance_image_local(
        self,
        request: EnhanceRequest,
        output_path: Path,
    ) -> EnhanceResult:
        """Enhance image using local GFPGAN"""
        cmd = [
            "python", "inference_gfpgan.py",
            "-i", str(request.input_path),
            "-o", str(output_path.parent),
            "-v", "1.4",
            "-s", str(self.upscale),
        ]

        if self.config.settings.get("bg_upsampler") == "realesrgan":
            cmd.extend(["--bg_upsampler", "realesrgan"])

        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=self.model_path,
        )
        stdout, stderr = await process.communicate()

        if process.returncode != 0:
            raise RuntimeError(f"GFPGAN failed: {stderr.decode()}")

        # Find and move output
        restored_dir = Path(self.model_path) / "results" / "restored_imgs"
        result_files = list(restored_dir.glob("*"))
        if result_files:
            shutil.copy(result_files[0], output_path)

        return EnhanceResult(
            output_path=output_path,
            faces_detected=1,
            faces_enhanced=1,
        )

    async def _enhance_video(
        self,
        request: EnhanceRequest,
        output_path: Path,
    ) -> EnhanceResult:
        """Enhance video by processing frame by frame"""
        # Extract frames, enhance each, recompose
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            frames_dir = temp_path / "frames"
            enhanced_dir = temp_path / "enhanced"
            frames_dir.mkdir()
            enhanced_dir.mkdir()

            # Extract frames
            extract_cmd = [
                "ffmpeg", "-i", str(request.input_path),
                "-qscale:v", "2",
                str(frames_dir / "frame_%04d.png"),
            ]

            process = await asyncio.create_subprocess_exec(
                *extract_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await process.communicate()

            # Enhance each frame
            frames = sorted(frames_dir.glob("*.png"))
            faces_detected = 0
            faces_enhanced = 0

            for frame in frames:
                output_frame = enhanced_dir / frame.name
                frame_request = EnhanceRequest(
                    input_path=frame,
                    target=request.target,
                    fidelity=request.fidelity,
                    strength=request.strength,
                )

                try:
                    result = await self._enhance_image(frame_request, output_frame)
                    faces_detected += result.faces_detected
                    faces_enhanced += result.faces_enhanced
                except Exception:
                    # Copy original if enhancement fails
                    shutil.copy(frame, output_frame)

            # Get original video properties
            fps = await self._get_video_fps(request.input_path)

            # Recompose video
            compose_cmd = [
                "ffmpeg", "-y",
                "-framerate", str(fps),
                "-i", str(enhanced_dir / "frame_%04d.png"),
                "-i", str(request.input_path),
                "-map", "0:v",
                "-map", "1:a?",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-c:a", "copy",
                str(output_path),
            ]

            process = await asyncio.create_subprocess_exec(
                *compose_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await process.communicate()

        return EnhanceResult(
            output_path=output_path,
            faces_detected=faces_detected,
            faces_enhanced=faces_enhanced,
        )

    async def _get_video_fps(self, video_path: Path) -> int:
        """Get video FPS using ffprobe"""
        import json

        cmd = [
            "ffprobe", "-v", "quiet",
            "-print_format", "json",
            "-show_streams",
            str(video_path),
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

        if video_stream:
            fps_str = video_stream.get("r_frame_rate", "25/1")
            if "/" in fps_str:
                num, den = fps_str.split("/")
                return int(float(num) / float(den))

        return 25
