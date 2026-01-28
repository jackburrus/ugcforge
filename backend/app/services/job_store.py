"""
In-memory job store for tracking video generation jobs.

In production, this would be backed by Redis or a database.
"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional


class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class VideoJob:
    """Represents a video generation job"""
    job_id: str
    status: JobStatus = JobStatus.PENDING
    progress: float = 0.0
    current_step: str = "Waiting to start"

    # Request data
    script: str = ""
    avatar_id: str = ""
    voice_id: str = ""

    # Settings
    enhance_face: bool = True
    enable_captions: bool = True

    # Results
    video_path: Optional[Path] = None
    video_url: Optional[str] = None
    error: Optional[str] = None

    # Timestamps
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class JobStore:
    """
    In-memory storage for video generation jobs.

    Thread-safe using asyncio locks.
    """

    def __init__(self):
        self._jobs: dict[str, VideoJob] = {}
        self._lock = asyncio.Lock()

    async def create_job(
        self,
        job_id: str,
        script: str,
        avatar_id: str,
        voice_id: str,
        enhance_face: bool = True,
        enable_captions: bool = True,
    ) -> VideoJob:
        """Create a new job"""
        async with self._lock:
            job = VideoJob(
                job_id=job_id,
                script=script,
                avatar_id=avatar_id,
                voice_id=voice_id,
                enhance_face=enhance_face,
                enable_captions=enable_captions,
            )
            self._jobs[job_id] = job
            return job

    async def get_job(self, job_id: str) -> Optional[VideoJob]:
        """Get a job by ID"""
        return self._jobs.get(job_id)

    async def update_job(
        self,
        job_id: str,
        status: Optional[JobStatus] = None,
        progress: Optional[float] = None,
        current_step: Optional[str] = None,
        video_path: Optional[Path] = None,
        video_url: Optional[str] = None,
        error: Optional[str] = None,
    ) -> Optional[VideoJob]:
        """Update a job's status"""
        async with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None

            if status is not None:
                job.status = status
                if status == JobStatus.PROCESSING and not job.started_at:
                    job.started_at = datetime.now()
                elif status in (JobStatus.COMPLETED, JobStatus.FAILED):
                    job.completed_at = datetime.now()

            if progress is not None:
                job.progress = progress
            if current_step is not None:
                job.current_step = current_step
            if video_path is not None:
                job.video_path = video_path
            if video_url is not None:
                job.video_url = video_url
            if error is not None:
                job.error = error

            return job

    async def list_jobs(self, limit: int = 50) -> list[VideoJob]:
        """List recent jobs"""
        jobs = sorted(
            self._jobs.values(),
            key=lambda j: j.created_at,
            reverse=True,
        )
        return jobs[:limit]


# Global job store instance
_job_store: Optional[JobStore] = None


def get_job_store() -> JobStore:
    """Get or create the global job store"""
    global _job_store
    if _job_store is None:
        _job_store = JobStore()
    return _job_store
