"""
Asynchronous reconstruction scheduler for Phase 4.

The scheduler owns background structure-level reconstruction jobs. It never
sends drone commands; it consumes completed inspection clips and produces
digital twin assets while the live inspection pipeline continues running.
"""

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class JobStatus(str, Enum):
    QUEUED = "queued"
    PREPROCESSING = "preprocessing"
    COLMAP_RUNNING = "colmap_running"
    DENSE_RECONSTRUCTION = "dense_reconstruction"
    GAUSSIAN_TRAINING = "gaussian_training"
    PROJECTING_ISSUES = "projecting_issues"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ReconstructionJob:
    job_id: str
    structure_id: str
    clip_path: str
    priority: float = 0.5
    status: JobStatus = JobStatus.QUEUED
    progress: float = 0.0
    retries: int = 0
    max_retries: int = 1
    mission_id: str | None = None
    error_message: str | None = None
    workspace_dir: str | None = None
    assets: dict[str, Any] = field(default_factory=dict)
    validation: dict[str, Any] = field(default_factory=dict)
    recent_logs: list[str] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "structure_id": self.structure_id,
            "clip_path": self.clip_path,
            "priority": self.priority,
            "status": self.status.value,
            "progress": self.progress,
            "retries": self.retries,
            "max_retries": self.max_retries,
            "mission_id": self.mission_id,
            "error_message": self.error_message,
            "workspace_dir": self.workspace_dir,
            "assets": self.assets,
            "validation": self.validation,
            "recent_logs": self.recent_logs,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class GPUScheduler:
    """Small GPU gate for heavy reconstruction phases."""

    def __init__(self, min_free_vram_mb: int = 1500):
        self._lock = asyncio.Lock()
        self._is_heavy_task_running = False
        self.min_free_vram_mb = min_free_vram_mb

    async def acquire_for_background_task(self, label: str = "reconstruction"):
        await self._lock.acquire()
        self._is_heavy_task_running = True
        logger.info("GPU acquired for %s", label)

    def release_from_background_task(self):
        self._is_heavy_task_running = False
        if self._lock.locked():
            self._lock.release()
        logger.info("GPU released from background reconstruction task")

    def get_status(self) -> dict:
        status = {
            "heavy_task_running": self._is_heavy_task_running,
            "min_free_vram_mb": self.min_free_vram_mb,
        }
        try:
            import torch
            if torch.cuda.is_available():
                free, total = torch.cuda.mem_get_info()
                status.update({
                    "cuda_available": True,
                    "free_vram_mb": round(free / 1024**2, 1),
                    "total_vram_mb": round(total / 1024**2, 1),
                })
            else:
                status["cuda_available"] = False
        except Exception:
            status["cuda_available"] = False
        return status

    @property
    def is_heavy_task_running(self) -> bool:
        return self._is_heavy_task_running


class ReconstructionScheduler:
    def __init__(self, world_model, registry, gpu_scheduler: GPUScheduler, settings, ws_manager=None):
        self._world_model = world_model
        self._registry = registry
        self._gpu_scheduler = gpu_scheduler
        self._settings = settings
        self._ws = ws_manager
        self._queue: asyncio.PriorityQueue = asyncio.PriorityQueue()
        self._jobs: dict[str, ReconstructionJob] = {}
        self._running = False

        from backend.reconstruction.colmap.runner import ColmapRunner
        from backend.reconstruction.gaussian.splatter import GaussianSplatter
        from backend.reconstruction.openmvs.runner import OpenMVSRunner
        from backend.reconstruction.preprocessing.engine import ReconstructionPreprocessor
        from backend.reconstruction.projection.issue_projector import IssueProjector
        from backend.reconstruction.validation.validator import ReconstructionValidator

        self._preprocessor = ReconstructionPreprocessor(
            target_width=settings.reconstruction_frame_width,
            min_frames=settings.reconstruction_min_frames,
        )
        self._colmap = ColmapRunner(settings.colmap_bin, settings.reconstruction_command_timeout)
        self._openmvs = OpenMVSRunner(settings.openmvs_bin_dir, settings.reconstruction_command_timeout)
        self._gaussian = GaussianSplatter(
            repo_dir=settings.gaussian_repo_dir,
            python_env=settings.gaussian_python,
            timeout_seconds=settings.reconstruction_command_timeout,
        )
        self._projector = IssueProjector()
        self._validator = ReconstructionValidator()

    def add_job(
        self,
        structure_id: str,
        clip_path: str,
        priority: float = 0.5,
        mission_id: str | None = None,
    ) -> str:
        if not structure_id:
            raise ValueError("structure_id is required")
        if not clip_path:
            raise ValueError("clip_path is required")

        job_id = f"recon_{uuid.uuid4().hex[:8]}"
        workspace = Path(self._settings.reconstructions_dir) / structure_id / job_id
        job = ReconstructionJob(
            job_id=job_id,
            structure_id=structure_id,
            clip_path=clip_path,
            priority=priority,
            mission_id=mission_id,
            max_retries=self._settings.reconstruction_max_retries,
            workspace_dir=str(workspace),
        )
        self._jobs[job_id] = job
        self._world_model.update_reconstruction_job(job_id, job.to_dict())
        self._registry.update_status(structure_id, "queued", job_id=job_id)
        self._queue.put_nowait((-priority, time.time(), job_id))
        logger.info("Queued reconstruction job %s for %s", job_id, structure_id)
        return job_id

    def get_jobs(self) -> dict[str, dict]:
        return {job_id: job.to_dict() for job_id, job in self._jobs.items()}

    def get_progress(self) -> dict:
        return {
            "jobs": self.get_jobs(),
            "gpu": self._gpu_scheduler.get_status(),
            "queue_size": self._queue.qsize(),
        }

    async def start(self):
        self._running = True
        logger.info("ReconstructionScheduler started")
        while self._running:
            try:
                _, _, job_id = await asyncio.wait_for(self._queue.get(), timeout=1.0)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break

            job = self._jobs.get(job_id)
            if job is None:
                continue
            await self._process_with_retry(job)
            self._queue.task_done()

    def stop(self):
        self._running = False

    async def _process_with_retry(self, job: ReconstructionJob):
        while True:
            try:
                await self._process_job(job)
                return
            except Exception as exc:
                job.error_message = str(exc)
                logger.error("Reconstruction job %s failed: %s", job.job_id, exc, exc_info=True)
                if job.retries < job.max_retries:
                    job.retries += 1
                    await self._update_job_status(job, JobStatus.QUEUED, 0.0)
                    await asyncio.sleep(2.0)
                    continue
                await self._update_job_status(job, JobStatus.FAILED, 0.0)
                self._registry.update_status(job.structure_id, "failed", error_message=job.error_message)
                return

    async def _update_job_status(self, job: ReconstructionJob, status: JobStatus, progress: float):
        job.status = status
        job.progress = progress
        job.updated_at = time.time()
        self._world_model.update_reconstruction_job(job.job_id, job.to_dict())
        if self._ws:
            try:
                from backend.websocket.manager import WSChannel
                await self._ws.broadcast_json(WSChannel.RECONSTRUCTION, {
                    "type": "reconstruction_progress",
                    "job": job.to_dict(),
                })
            except Exception:
                logger.debug("Failed to broadcast reconstruction update", exc_info=True)

    async def _run_blocking(self, fn, *args):
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, fn, *args)

    async def _process_job(self, job: ReconstructionJob):
        workspace = Path(job.workspace_dir or Path(self._settings.reconstructions_dir) / job.structure_id / job.job_id)
        workspace.mkdir(parents=True, exist_ok=True)

        # Check if images/ already exists (from ClipRecorder's masked frames)
        images_dir = workspace / "images"
        if images_dir.exists() and any(images_dir.glob("*.jpg")):
            logger.info("Using pre-existing masked frames from ClipRecorder (%d images)", len(list(images_dir.glob("*.jpg"))))
            job.assets["preprocessing"] = {"source": "clip_recorder", "images_dir": str(images_dir)}
        else:
            # Standard preprocessing from video clip
            await self._update_job_status(job, JobStatus.PREPROCESSING, 0.1)
            preprocessing = await self._run_blocking(
                self._preprocessor.prepare,
                job.clip_path,
                str(workspace),
                job.structure_id,
            )
            job.assets["preprocessing"] = preprocessing

        await self._update_job_status(job, JobStatus.COLMAP_RUNNING, 0.3)
        await self._gpu_scheduler.acquire_for_background_task("COLMAP feature extraction")
        
        last_log_time = time.time()
        loop = asyncio.get_event_loop()
        def _colmap_progress(p: float, log_line: str = None):
            nonlocal last_log_time
            if log_line:
                job.recent_logs.append(log_line)
                if len(job.recent_logs) > 30:
                    job.recent_logs.pop(0)
                    
            now = time.time()
            # Send WS update if there's significant progress or if 0.5s passed (throttling logs)
            if p is not None or now - last_log_time > 0.5:
                # Ensure progress never goes backwards even if COLMAP starts a new sub-model
                new_p = max(job.progress, 0.3 + p * 0.25) if p is not None else job.progress
                asyncio.run_coroutine_threadsafe(
                    self._update_job_status(job, JobStatus.COLMAP_RUNNING, new_p),
                    loop
                )
                last_log_time = now
            
        try:
            await self._run_blocking(self._colmap.run_sparse_reconstruction, str(workspace), _colmap_progress)
        finally:
            self._gpu_scheduler.release_from_background_task()
        job.assets["colmap_dir"] = str(workspace)
        
        # Register the sparse PLY immediately so it can be viewed at 55% progress
        sparse_ply = workspace / "sparse" / "0" / "sparse.ply"
        if sparse_ply.exists():
            self._world_model.register_mesh_asset(job.structure_id, {
                "mesh_dir": str(workspace / "sparse" / "0"),
                "ply_path": str(sparse_ply),
            })
            self._registry.register_twin({
                "structure_id": job.structure_id,
                "clip_path": job.clip_path,
                "mesh_path": str(sparse_ply),
                "reconstruction_status": "running"
            })

        mesh_dir = workspace / "mesh"
        if self._settings.reconstruction_use_openmvs:
            await self._update_job_status(job, JobStatus.DENSE_RECONSTRUCTION, 0.55)
            
            def _openmvs_progress(p: float, log_line: str = None):
                nonlocal last_log_time
                if log_line:
                    job.recent_logs.append(log_line)
                    if len(job.recent_logs) > 30:
                        job.recent_logs.pop(0)
                now = time.time()
                if now - last_log_time > 0.5:
                    asyncio.run_coroutine_threadsafe(
                        self._update_job_status(job, JobStatus.DENSE_RECONSTRUCTION, 0.55),
                        loop
                    )
                    last_log_time = now

            try:
                await self._run_blocking(
                    self._openmvs.run_dense_reconstruction,
                    str(workspace),
                    str(workspace / "dense" / "sparse"),
                    _openmvs_progress
                )
            except FileNotFoundError as exc:
                logger.warning("OpenMVS unavailable, falling back to COLMAP dense meshing: %s", exc)
                await self._gpu_scheduler.acquire_for_background_task("COLMAP dense reconstruction")
                try:
                    await self._run_blocking(self._colmap.run_dense_reconstruction, str(workspace))
                finally:
                    self._gpu_scheduler.release_from_background_task()
            job.assets["mesh_dir"] = str(mesh_dir)
            self._world_model.register_mesh_asset(job.structure_id, {
                "mesh_dir": str(mesh_dir),
                "obj_path": str(mesh_dir / "mesh.obj") if (mesh_dir / "mesh.obj").exists() else None,
                "ply_path": str(mesh_dir / "mesh.ply") if (mesh_dir / "mesh.ply").exists() else None,
            })

        gaussian_dir = workspace / "gaussian"
        if self._settings.reconstruction_use_gaussian:
            await self._update_job_status(job, JobStatus.GAUSSIAN_TRAINING, 0.75)
            await self._gpu_scheduler.acquire_for_background_task("Gaussian Splatting")

            def _gaussian_progress(p: float, log_line: str = None):
                nonlocal last_log_time
                if log_line:
                    job.recent_logs.append(log_line)
                    if len(job.recent_logs) > 30:
                        job.recent_logs.pop(0)
                now = time.time()
                if p is not None or now - last_log_time > 0.5:
                    new_p = 0.75 + p * 0.25 if p is not None else job.progress
                    asyncio.run_coroutine_threadsafe(
                        self._update_job_status(job, JobStatus.GAUSSIAN_TRAINING, new_p),
                        loop
                    )
                    last_log_time = now

            try:
                await self._run_blocking(
                    self._gaussian.train_model,
                    str(workspace),
                    str(workspace / "sparse" / "0"),
                    str(gaussian_dir),
                    self._settings.gaussian_iterations,
                    _gaussian_progress
                )
            finally:
                self._gpu_scheduler.release_from_background_task()
            ply_path = gaussian_dir / "point_cloud" / f"iteration_{self._settings.gaussian_iterations}" / "point_cloud.ply"
            job.assets["gaussian_model_path"] = str(ply_path)
            self._world_model.register_gaussian_model(job.structure_id, {
                "path": str(ply_path),
                "iterations": self._settings.gaussian_iterations,
                "status": "ready",
            })

        await self._update_job_status(job, JobStatus.PROJECTING_ISSUES, 0.9)
        projected = await self._run_blocking(
            self._projector.project_issues,
            job.structure_id,
            str(workspace / "sparse" / "0"),
            self._collect_issue_metadata(job.structure_id),
        )
        projections_dir = workspace / "projections"
        projections_dir.mkdir(exist_ok=True)
        projection_payload = {"structure_id": job.structure_id, "issues": projected}
        job.assets["projections"] = projection_payload
        self._world_model.register_issue_projection(job.structure_id, projection_payload)

        validation = self._validator.validate(
            job.structure_id,
            str(workspace),
            str(gaussian_dir),
            str(mesh_dir),
        )
        job.validation = validation

        twin_data = {
            "structure_id": job.structure_id,
            "reconstruction_status": "completed",
            "job_id": job.job_id,
            "workspace_dir": str(workspace),
            "gaussian_model_path": job.assets.get("gaussian_model_path"),
            "mesh_path": (
                str(mesh_dir / "mesh.obj") if (mesh_dir / "mesh.obj").exists()
                else str(mesh_dir / "mesh.ply") if (mesh_dir / "mesh.ply").exists()
                else None
            ),
            "issues": projected,
            "quality_score": validation.get("overall_score", 0.0),
            "validation": validation,
            "created_at": time.time(),
        }
        self._world_model.register_digital_twin(job.structure_id, twin_data)
        self._registry.register_twin(twin_data)

        await self._update_job_status(job, JobStatus.COMPLETED, 1.0)
        if self._ws:
            try:
                from backend.websocket.manager import WSChannel
                await self._ws.broadcast_json(WSChannel.DIGITAL_TWINS, {
                    "type": "digital_twin_ready",
                    "twin": twin_data,
                })
            except Exception:
                logger.debug("Failed to broadcast twin update", exc_info=True)

    def _collect_issue_metadata(self, structure_id: str) -> list[dict]:
        issues = []
        for issue in self._world_model.get_tracked_issues():
            if issue.get("structure_id") in (None, structure_id):
                issues.append(issue)
        return issues
