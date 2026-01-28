"""
Video Generation API Endpoints
"""

import asyncio
import logging
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel

from app.services.avatar_store import get_avatar_store
from app.services.job_store import JobStatus, get_job_store
from app.services.pipeline import PipelineConfig, PipelineProgress, VideoPipeline

router = APIRouter()
logger = logging.getLogger(__name__)

# Output directory for generated videos
OUTPUT_DIR = Path("./storage/videos")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


class VideoGenerateRequest(BaseModel):
    """Request to generate a UGC video"""
    script: str
    avatar_id: str
    voice_id: str

    # Optional settings
    enhance_face: bool = True
    enable_captions: bool = False  # Disabled by default until implemented

    # Plugin overrides
    tts_plugin: Optional[str] = None
    lipsync_plugin: Optional[str] = None
    enhance_plugin: Optional[str] = None


class VideoGenerateResponse(BaseModel):
    """Response from video generation request"""
    job_id: str
    status: str
    message: str


class VideoStatusResponse(BaseModel):
    """Video job status"""
    job_id: str
    status: str  # pending, processing, completed, failed
    progress: float  # 0-100
    current_step: Optional[str] = None
    video_url: Optional[str] = None
    error: Optional[str] = None


async def run_video_generation(
    job_id: str,
    request: VideoGenerateRequest,
    avatar_path: Path,
):
    """Background task to run video generation"""
    from app.main import get_plugin_registry

    job_store = get_job_store()
    registry = get_plugin_registry()

    if not registry:
        await job_store.update_job(
            job_id,
            status=JobStatus.FAILED,
            error="Plugin registry not available",
        )
        return

    # Update job to processing
    await job_store.update_job(
        job_id,
        status=JobStatus.PROCESSING,
        current_step="Initializing pipeline",
    )

    # Create pipeline
    pipeline = VideoPipeline(registry)

    # Output path
    output_path = OUTPUT_DIR / f"{job_id}.mp4"

    # Progress callback
    async def on_progress(progress: PipelineProgress):
        await job_store.update_job(
            job_id,
            progress=progress.progress_percent,
            current_step=progress.current_step_name,
        )

    # Sync wrapper for async callback
    def sync_progress_callback(progress: PipelineProgress):
        asyncio.create_task(on_progress(progress))

    try:
        # Run the pipeline
        config = PipelineConfig(
            tts_plugin=request.tts_plugin,
            lipsync_plugin=request.lipsync_plugin,
            enhance_plugin=request.enhance_plugin,
            enable_enhancement=request.enhance_face,
            enable_captions=request.enable_captions,
        )

        result_path = await pipeline.generate_ugc_video(
            script=request.script,
            avatar_id=request.avatar_id,
            voice_id=request.voice_id,
            avatar_source=avatar_path,
            output_path=output_path,
            config=config,
            progress_callback=sync_progress_callback,
        )

        # Update job as completed
        video_url = f"/api/v1/videos/{job_id}/download"
        await job_store.update_job(
            job_id,
            status=JobStatus.COMPLETED,
            progress=100.0,
            current_step="Complete",
            video_path=result_path,
            video_url=video_url,
        )

        logger.info(f"Video generation completed: {job_id}")

    except Exception as e:
        logger.error(f"Video generation failed for {job_id}: {e}")
        await job_store.update_job(
            job_id,
            status=JobStatus.FAILED,
            error=str(e),
        )


@router.post("/generate", response_model=VideoGenerateResponse)
async def generate_video(
    request: VideoGenerateRequest,
    background_tasks: BackgroundTasks,
):
    """
    Start a UGC video generation job.

    Pipeline:
    1. Generate TTS audio from script
    2. Apply lip-sync to avatar
    3. Enhance face (optional)
    4. Generate captions (optional)
    5. Compose final video
    """
    # Validate avatar exists
    avatar_store = get_avatar_store()
    avatar = avatar_store.get_avatar(request.avatar_id)

    if not avatar:
        # Try to download a sample avatar for testing
        avatar = await avatar_store.download_sample_avatar(request.avatar_id)

    if not avatar:
        raise HTTPException(
            status_code=404,
            detail=f"Avatar '{request.avatar_id}' not found. Available avatars: {[a.id for a in avatar_store.list_avatars()]}",
        )

    if not avatar.image_path.exists():
        # Download sample avatar if needed
        avatar = await avatar_store.download_sample_avatar(request.avatar_id)
        if not avatar or not avatar.image_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Avatar image not found for '{request.avatar_id}'",
            )

    # Create job
    job_id = str(uuid4())
    job_store = get_job_store()
    await job_store.create_job(
        job_id=job_id,
        script=request.script,
        avatar_id=request.avatar_id,
        voice_id=request.voice_id,
        enhance_face=request.enhance_face,
        enable_captions=request.enable_captions,
    )

    # Start background generation
    background_tasks.add_task(
        run_video_generation,
        job_id,
        request,
        avatar.image_path,
    )

    return VideoGenerateResponse(
        job_id=job_id,
        status="queued",
        message=f"Video generation job {job_id} has been started",
    )


@router.get("/{job_id}/status", response_model=VideoStatusResponse)
async def get_video_status(job_id: str):
    """Get the status of a video generation job"""
    job_store = get_job_store()
    job = await job_store.get_job(job_id)

    if not job:
        raise HTTPException(
            status_code=404,
            detail=f"Job {job_id} not found",
        )

    return VideoStatusResponse(
        job_id=job.job_id,
        status=job.status.value,
        progress=job.progress,
        current_step=job.current_step,
        video_url=job.video_url,
        error=job.error,
    )


@router.get("/{job_id}")
async def get_video(job_id: str):
    """Get a completed video's details"""
    job_store = get_job_store()
    job = await job_store.get_job(job_id)

    if not job:
        raise HTTPException(
            status_code=404,
            detail=f"Video {job_id} not found",
        )

    return {
        "job_id": job.job_id,
        "status": job.status.value,
        "script": job.script,
        "avatar_id": job.avatar_id,
        "voice_id": job.voice_id,
        "video_url": job.video_url,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


@router.get("/{job_id}/download")
async def download_video(job_id: str):
    """Download a completed video"""
    from fastapi.responses import FileResponse

    job_store = get_job_store()
    job = await job_store.get_job(job_id)

    if not job:
        raise HTTPException(
            status_code=404,
            detail=f"Video {job_id} not found",
        )

    if job.status != JobStatus.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail=f"Video not ready. Status: {job.status.value}",
        )

    if not job.video_path or not job.video_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Video file not found",
        )

    return FileResponse(
        job.video_path,
        media_type="video/mp4",
        filename=f"ugcforge_{job_id}.mp4",
    )


@router.get("/")
async def list_videos():
    """List recent video jobs"""
    job_store = get_job_store()
    jobs = await job_store.list_jobs(limit=50)

    return {
        "videos": [
            {
                "job_id": job.job_id,
                "status": job.status.value,
                "progress": job.progress,
                "script": job.script[:100] + "..." if len(job.script) > 100 else job.script,
                "avatar_id": job.avatar_id,
                "voice_id": job.voice_id,
                "created_at": job.created_at.isoformat() if job.created_at else None,
            }
            for job in jobs
        ]
    }


@router.post("/tts-test")
async def test_tts(text: str = "Hello, this is a test.", voice_id: str = "default"):
    """Test TTS generation (for development)"""
    from app.main import get_plugin_registry
    from plugins.base import ModelCapability

    registry = get_plugin_registry()
    if not registry:
        raise HTTPException(status_code=503, detail="Plugin registry not initialized")

    tts_plugin = registry.get_best_plugin(ModelCapability.TTS)
    if not tts_plugin:
        raise HTTPException(status_code=503, detail="No TTS plugin available")

    return {
        "message": "TTS test endpoint",
        "plugin": tts_plugin.get_info().id,
        "text": text,
        "voice_id": voice_id,
    }
