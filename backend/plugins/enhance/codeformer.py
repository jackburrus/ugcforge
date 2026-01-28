"""
CodeFormer Face Enhancement Plugin (Replicate)

High-quality face restoration using CodeFormer model.
Better than GFPGAN for heavily degraded faces.
"""

import asyncio
import base64
import os
import shutil
import tempfile
from pathlib import Path

import httpx

from plugins.base import ModelCapability, ModelInfo, PluginConfig, register_plugin
from plugins.interfaces.enhance import EnhanceProvider, EnhanceRequest, EnhanceResult


@register_plugin
class CodeFormerEnhance(EnhanceProvider):
    """
    CodeFormer face enhancement implementation via Replicate.

    Features:
    - Superior face restoration for degraded faces
    - Configurable fidelity vs quality tradeoff
    - Background enhancement with Real-ESRGAN
    - Face upsampling for high-resolution output
    """

    # CodeFormer model version on Replicate
    MODEL_VERSION = "cc4956dd26fa5a7185d5660cc9100fab1b8070a1d1654a8bb5eb6d443b020bb2"

    def __init__(self, config: PluginConfig):
        super().__init__(config)
        self.replicate_token = config.settings.get("replicate_token") or os.getenv("REPLICATE_API_TOKEN")
        self.fidelity = config.settings.get("codeformer_fidelity", 0.5)
        self.background_enhance = config.settings.get("background_enhance", True)
        self.face_upsample = config.settings.get("face_upsample", True)
        self.upscale = config.settings.get("upscale", 2)

    @classmethod
    def get_info(cls) -> ModelInfo:
        return ModelInfo(
            id="codeformer",
            name="CodeFormer",
            version="1.0.0",
            capabilities=[
                ModelCapability.FACE_ENHANCE,
            ],
            description=(
                "CodeFormer face restoration - superior quality for degraded faces. "
                "Uses transformer-based approach for better identity preservation."
            ),
            source="replicate",
            source_id="sczhou/codeformer",
            requires_gpu=False,  # Runs on Replicate
            min_vram_gb=0,
            supports_streaming=False,
            quality_score=0.95,  # Higher than GFPGAN
            speed_score=0.70,
            cost_per_call=0.005,  # ~$0.005 per run
        )

    async def initialize(self) -> None:
        """Verify Replicate token is available"""
        if not self.replicate_token:
            raise ValueError("Replicate API token required for CodeFormer")
        await super().initialize()

    async def health_check(self) -> bool:
        """Check if Replicate API is accessible"""
        return bool(self.replicate_token)

    def supports_video(self) -> bool:
        """CodeFormer can process video frame by frame"""
        return True

    def get_settings_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "replicate_token": {
                    "type": "string",
                    "description": "Replicate API token",
                },
                "codeformer_fidelity": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 1,
                    "default": 0.5,
                    "description": "Balance quality (0) vs fidelity (1)",
                },
                "background_enhance": {
                    "type": "boolean",
                    "default": True,
                    "description": "Enhance background with Real-ESRGAN",
                },
                "face_upsample": {
                    "type": "boolean",
                    "default": True,
                    "description": "Upsample restored faces",
                },
                "upscale": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 4,
                    "default": 2,
                    "description": "Final upscaling factor",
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
        """Enhance a single image using CodeFormer via Replicate"""
        # Read and encode image
        with open(request.input_path, "rb") as f:
            image_b64 = base64.b64encode(f.read()).decode()

        ext = request.input_path.suffix.lower()
        mime = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
        }.get(ext, "image/jpeg")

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
                        "image": f"data:{mime};base64,{image_b64}",
                        "codeformer_fidelity": request.fidelity if request.fidelity else self.fidelity,
                        "background_enhance": self.background_enhance,
                        "face_upsample": self.face_upsample,
                        "upscale": self.upscale,
                    },
                },
            )
            response.raise_for_status()

            prediction = response.json()
            prediction_id = prediction["id"]

            # Check if already completed
            if prediction.get("status") == "succeeded" and prediction.get("output"):
                image_url = prediction["output"]
            elif prediction.get("status") == "failed":
                raise RuntimeError(f"CodeFormer failed: {prediction.get('error')}")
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
                        image_url = status["output"]
                        break
                    elif status["status"] == "failed":
                        raise RuntimeError(f"CodeFormer failed: {status.get('error')}")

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

    async def _enhance_video(
        self,
        request: EnhanceRequest,
        output_path: Path,
    ) -> EnhanceResult:
        """Enhance video by processing frame by frame"""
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
