"""
Video Generation Pipeline

Orchestrates the complete UGC video generation workflow:
1. Generate TTS audio from script
2. Apply lip-sync to avatar
3. Enhance face (optional)
4. Generate captions (optional)
5. Compose final video
"""

import asyncio
import logging
import shutil
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional
from uuid import uuid4

from plugins.base import ModelCapability
from plugins.interfaces.enhance import EnhanceRequest, EnhanceTarget
from plugins.interfaces.lipsync import LipSyncRequest
from plugins.interfaces.tts import TTSRequest
from plugins.registry import PluginRegistry

logger = logging.getLogger(__name__)


@dataclass
class PipelineConfig:
    """Configuration for a video generation pipeline"""
    # Plugin overrides (use defaults if None)
    tts_plugin: Optional[str] = None
    lipsync_plugin: Optional[str] = None
    enhance_plugin: Optional[str] = None
    caption_plugin: Optional[str] = None

    # Quality settings
    prefer_quality: bool = True  # vs speed
    enable_enhancement: bool = True
    enable_captions: bool = True

    # Caption settings
    caption_style: str = "tiktok_bold"

    # Output settings
    output_format: str = "mp4"
    fps: int = 25
    resolution: Optional[tuple[int, int]] = None


@dataclass
class PipelineProgress:
    """Progress tracking for pipeline execution"""
    total_steps: int = 5
    current_step: int = 0
    current_step_name: str = ""
    progress_percent: float = 0.0
    error: Optional[str] = None


class VideoPipeline:
    """
    Orchestrates video generation using available plugins.

    Automatically selects best plugins based on availability and preference.
    """

    def __init__(self, registry: PluginRegistry):
        self.registry = registry

    async def generate_ugc_video(
        self,
        script: str,
        avatar_id: str,
        voice_id: str,
        avatar_source: Path,
        output_path: Path,
        config: Optional[PipelineConfig] = None,
        progress_callback: Optional[Callable[[PipelineProgress], None]] = None,
    ) -> Path:
        """
        Generate a UGC-style talking head video.

        Steps:
        1. Generate TTS audio
        2. Apply lip-sync to avatar
        3. Enhance face (optional)
        4. Generate captions (optional)
        5. Compose final video

        Args:
            script: The text script to convert to speech
            avatar_id: ID of the avatar to use
            voice_id: ID of the voice to use
            avatar_source: Path to the avatar image/video
            output_path: Where to save the final video
            config: Pipeline configuration
            progress_callback: Callback for progress updates

        Returns:
            Path to the generated video
        """
        config = config or PipelineConfig()
        progress = PipelineProgress()

        def update_progress(step: int, name: str):
            progress.current_step = step
            progress.current_step_name = name
            progress.progress_percent = (step / progress.total_steps) * 100
            if progress_callback:
                progress_callback(progress)

        work_dir = Path(tempfile.mkdtemp(prefix="ugcforge_"))

        try:
            # Step 1: TTS
            update_progress(1, "Generating speech audio")

            # Parse voice_id to extract provider (format: "provider:voice_id" or just "voice_id")
            tts_plugin_override = config.tts_plugin
            actual_voice_id = voice_id

            if ":" in voice_id:
                provider_id, actual_voice_id = voice_id.split(":", 1)
                # Use the provider from the voice ID unless explicitly overridden
                if not tts_plugin_override:
                    tts_plugin_override = provider_id
                logger.info(f"Routing TTS to provider '{provider_id}' for voice '{actual_voice_id}'")

            tts_provider = self._get_provider(
                ModelCapability.TTS,
                tts_plugin_override,
                config.prefer_quality,
            )

            audio_path = work_dir / "speech.mp3"
            tts_result = await tts_provider.generate(
                TTSRequest(text=script, voice_id=actual_voice_id),
                audio_path,
            )

            # Step 2: Lip-sync
            update_progress(2, "Applying lip-sync")
            lipsync_provider = self._get_provider(
                ModelCapability.LIP_SYNC,
                config.lipsync_plugin,
                config.prefer_quality,
            )

            lipsync_path = work_dir / "lipsync.mp4"
            lipsync_result = await lipsync_provider.generate(
                LipSyncRequest(
                    source_image=avatar_source,
                    audio_path=audio_path,
                    enhance_face=False,  # We'll do enhancement separately
                    fps=config.fps,
                ),
                lipsync_path,
            )

            current_video = lipsync_path

            # Step 3: Face Enhancement (optional)
            if config.enable_enhancement:
                update_progress(3, "Enhancing face quality")
                try:
                    enhance_provider = self._get_provider(
                        ModelCapability.FACE_ENHANCE,
                        config.enhance_plugin,
                        config.prefer_quality,
                    )

                    enhanced_path = work_dir / "enhanced.mp4"
                    await enhance_provider.enhance(
                        EnhanceRequest(
                            input_path=current_video,
                            target=EnhanceTarget.FACE,
                        ),
                        enhanced_path,
                    )
                    current_video = enhanced_path
                except Exception as e:
                    # Enhancement is optional, continue without it
                    pass
            else:
                update_progress(3, "Skipping face enhancement")

            # Step 4: Captions (optional)
            if config.enable_captions:
                update_progress(4, "Generating captions")
                # TODO: Implement caption generation with Whisper
                # For now, skip captions
                pass
            else:
                update_progress(4, "Skipping captions")

            # Step 5: Final composition
            update_progress(5, "Composing final video")

            # Copy final video to output path
            output_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(current_video, output_path)

            progress.progress_percent = 100.0
            if progress_callback:
                progress_callback(progress)

            return output_path

        except Exception as e:
            progress.error = str(e)
            if progress_callback:
                progress_callback(progress)
            raise

        finally:
            # Cleanup work directory
            shutil.rmtree(work_dir, ignore_errors=True)

    def _get_provider(
        self,
        capability: ModelCapability,
        plugin_id: Optional[str],
        prefer_quality: bool,
    ):
        """Get the appropriate plugin for a capability"""
        if plugin_id:
            provider = self.registry.get_plugin(plugin_id)
            if provider:
                return provider
            raise ValueError(f"Plugin not found: {plugin_id}")

        provider = self.registry.get_best_plugin(capability, prefer_quality)
        if not provider:
            raise RuntimeError(f"No plugin available for {capability}")

        return provider

    def get_available_options(self) -> dict:
        """Get all available plugins grouped by capability"""
        options = {}

        for capability in ModelCapability:
            plugins = self.registry.get_plugins_for_capability(capability)
            options[capability.value] = [
                {
                    "id": p.get_info().id,
                    "name": p.get_info().name,
                    "quality": p.get_info().quality_score,
                    "speed": p.get_info().speed_score,
                }
                for p in plugins
            ]

        return options


async def create_pipeline(registry: PluginRegistry) -> VideoPipeline:
    """Factory function to create a configured pipeline"""
    return VideoPipeline(registry)
