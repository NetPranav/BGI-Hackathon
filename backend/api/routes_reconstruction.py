"""
API routes for Phase 4 reconstruction and digital twins.
"""

import asyncio
import logging

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from backend.websocket.manager import WSChannel, ws_manager

logger = logging.getLogger(__name__)
router = APIRouter()

world_model = None
reconstruction_scheduler = None
twin_registry = None
clip_recorder = None


def init_routes(wm, scheduler, registry, recorder=None):
    global world_model, reconstruction_scheduler, twin_registry, clip_recorder
    world_model = wm
    reconstruction_scheduler = scheduler
    twin_registry = registry
    clip_recorder = recorder


class ReconstructionJobRequest(BaseModel):
    structure_id: str
    clip_path: str
    priority: float = 0.5
    mission_id: str | None = None


@router.get("/jobs")
async def get_reconstruction_jobs():
    if not reconstruction_scheduler:
        raise HTTPException(status_code=500, detail="Scheduler not initialized")
    return {"jobs": reconstruction_scheduler.get_jobs()}


@router.post("/jobs")
async def create_reconstruction_job(payload: ReconstructionJobRequest):
    if not reconstruction_scheduler:
        raise HTTPException(status_code=500, detail="Scheduler not initialized")
    try:
        job_id = reconstruction_scheduler.add_job(
            structure_id=payload.structure_id,
            clip_path=payload.clip_path,
            priority=payload.priority,
            mission_id=payload.mission_id,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"status": "queued", "job_id": job_id}


class ClipRequest(BaseModel):
    structure_id: str
    duration_seconds: float = 10.0
    prompt: str = "pillar. wall. beam. pipe."


@router.post("/clip")
async def record_masked_clip(payload: ClipRequest):
    """Record a timed clip from live feed, mask with SAM2, and queue COLMAP reconstruction."""
    if not clip_recorder:
        raise HTTPException(status_code=500, detail="Clip recorder not initialized")
    if clip_recorder.is_recording:
        raise HTTPException(status_code=409, detail="Already recording a clip")

    # Record the masked clip
    result = await clip_recorder.record_masked_clip(
        structure_id=payload.structure_id,
        duration_seconds=payload.duration_seconds,
        prompt=payload.prompt,
    )

    if result.get("status") != "completed":
        raise HTTPException(status_code=500, detail=result.get("message", "Recording failed"))

    # Preprocess the masked frames
    from backend.reconstruction.preprocessing.masked_preprocessor import MaskedPreprocessor
    preprocessor = MaskedPreprocessor()
    prep_result = preprocessor.prepare_masked_frames(
        images_dir=result["images_dir"],
        workspace_dir=result["workspace_dir"],
        structure_id=payload.structure_id,
    )

    # Queue the COLMAP reconstruction job
    if reconstruction_scheduler and prep_result.get("selected_frames", 0) > 0:
        job_id = reconstruction_scheduler.add_job(
            structure_id=payload.structure_id,
            clip_path=result["workspace_dir"],  # workspace dir containing images/
            priority=0.9,
        )
        result["reconstruction_job_id"] = job_id
        result["preprocessing"] = prep_result

    return result


@router.get("/clip/status")
async def get_clip_status():
    """Check if a clip is currently being recorded."""
    if not clip_recorder:
        return {"recording": False}
    return {"recording": clip_recorder.is_recording}


@router.post("/clip/stop")
async def stop_clip_recording():
    """Cancel an in-progress clip recording."""
    if clip_recorder:
        clip_recorder.stop()
    return {"status": "stopped"}


@router.api_route("/models/{structure_id}/pointcloud", methods=["GET", "HEAD"])
async def get_pointcloud(structure_id: str):
    """Serve the latest PLY point cloud for a given structure ID.

    Search order:
      1. In-memory mesh registry (ply_path)
      2. Twin registry (gaussian_model_path / mesh_path)
      3. Disk scan for sparse.ply / dense.ply / point_cloud.ply
    """
    from pathlib import Path
    from backend.config.settings import settings

    ply_path = None

    # 1. Check the live mesh registry
    if world_model:
        registry = world_model.get_mesh_registry()
        if structure_id in registry:
            candidate = Path(registry[structure_id].get("ply_path", ""))
            if candidate.exists():
                ply_path = candidate

    # 2. Check the twin registry
    if not ply_path and twin_registry:
        twin = twin_registry.get_twin(structure_id)
        if twin:
            for key in ("gaussian_model_path", "mesh_path"):
                candidate = twin.get(key)
                if candidate and Path(candidate).exists():
                    ply_path = Path(candidate)
                    break

    # 3. Fallback: scan disk for any PLY file
    if not ply_path or not ply_path.exists():
        base_dir = Path(settings.reconstructions_dir) / structure_id
        if base_dir.exists():
            for pattern in ["sparse.ply", "dense.ply", "point_cloud.ply"]:
                candidates = sorted(
                    base_dir.rglob(pattern),
                    key=lambda p: p.stat().st_mtime, reverse=True,
                )
                if candidates:
                    ply_path = candidates[0]
                    break

    if not ply_path or not ply_path.exists():
        raise HTTPException(404, f"No PLY file found for {structure_id}")

    from fastapi.responses import FileResponse
    return FileResponse(
        str(ply_path),
        media_type="application/octet-stream",
        filename=f"{structure_id}.ply",
        headers={"Cache-Control": "no-cache"},
    )


@router.post("/jobs/mock")
async def create_mock_job(structure_id: str, clip_path: str):
    if not reconstruction_scheduler:
        raise HTTPException(status_code=500, detail="Scheduler not initialized")
    job_id = reconstruction_scheduler.add_job(
        structure_id=structure_id,
        clip_path=clip_path,
        priority=0.8,
    )
    return {"status": "queued", "job_id": job_id}


@router.get("/progress")
async def get_reconstruction_progress():
    if not reconstruction_scheduler:
        raise HTTPException(status_code=500, detail="Scheduler not initialized")
    return reconstruction_scheduler.get_progress()


@router.get("/digital-twins")
async def get_digital_twins():
    if not twin_registry:
        raise HTTPException(status_code=500, detail="Registry not initialized")
    return {"twins": twin_registry.get_frontend_manifest()}


@router.get("/digital-twins/{structure_id}")
async def get_digital_twin(structure_id: str):
    if not twin_registry:
        raise HTTPException(status_code=500, detail="Registry not initialized")
    twin = twin_registry.get_twin(structure_id)
    if not twin:
        raise HTTPException(status_code=404, detail="Digital twin not found")
    return twin


@router.get("/meshes")
async def get_meshes():
    if not world_model:
        raise HTTPException(status_code=500, detail="World model not initialized")
    return {"meshes": world_model.get_mesh_registry()}


@router.get("/gaussian-models")
async def get_gaussian_models():
    if not world_model:
        raise HTTPException(status_code=500, detail="World model not initialized")
    return {"gaussian_models": world_model.get_gaussian_models()}


@router.websocket("/ws/reconstruction")
async def ws_reconstruction_progress(websocket: WebSocket):
    await ws_manager.connect(websocket, WSChannel.RECONSTRUCTION)
    try:
        while True:
            if reconstruction_scheduler:
                await websocket.send_json({
                    "type": "reconstruction_progress",
                    "data": reconstruction_scheduler.get_progress(),
                })
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(websocket, WSChannel.RECONSTRUCTION)


@router.websocket("/ws/digital-twins")
async def ws_digital_twins(websocket: WebSocket):
    await ws_manager.connect(websocket, WSChannel.DIGITAL_TWINS)
    try:
        while True:
            if twin_registry:
                await websocket.send_json({
                    "type": "digital_twins",
                    "data": twin_registry.get_frontend_manifest(),
                })
            await asyncio.sleep(2.0)
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(websocket, WSChannel.DIGITAL_TWINS)


@router.websocket("/ws/gaussian-progress")
async def ws_gaussian_progress(websocket: WebSocket):
    await ws_manager.connect(websocket, WSChannel.GAUSSIAN_PROGRESS)
    try:
        while True:
            progress = reconstruction_scheduler.get_progress() if reconstruction_scheduler else {}
            gaussian_jobs = {
                job_id: job for job_id, job in progress.get("jobs", {}).items()
                if job.get("status") == "gaussian_training"
            }
            await websocket.send_json({"type": "gaussian_progress", "jobs": gaussian_jobs})
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(websocket, WSChannel.GAUSSIAN_PROGRESS)
