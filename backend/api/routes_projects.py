"""
Project Dashboard API routes — Phase 10.
Full CRUD for projects + detection/telemetry/gallery endpoints.
"""

import json
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import crud
from backend.database.session import get_db
from backend.inspection.project_builder import ProjectBuilder

logger = logging.getLogger(__name__)

router = APIRouter()

_builder = ProjectBuilder()
_reconstruction_scheduler = None

def init_routes(scheduler):
    global _reconstruction_scheduler
    _reconstruction_scheduler = scheduler

# ── Request Models ──────────────────────────────────────────────

class CreateProjectRequest(BaseModel):
    mission_id: str
    name: str
    description: str = ""


# ── Endpoints ───────────────────────────────────────────────────

@router.post("/")
async def create_project(req: CreateProjectRequest, db: AsyncSession = Depends(get_db)):
    """Create a new project from a completed mission."""
    try:
        result = await _builder.build_from_mission(
            mission_id=req.mission_id,
            name=req.name,
            description=req.description,
        )
    except FileNotFoundError as e:
        raise HTTPException(status_code=400, detail=f"No video data found for this mission. Did the GStreamer feed send any frames? {str(e)}")
    except Exception as e:
        logger.error("Failed to build project: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to build project: {e}")

    # Persist project
    project = await crud.create_project(db, result["project"])

    # Persist detections in batch
    if result["detections"]:
        await crud.create_project_detections_batch(db, result["detections"])

    # Auto-trigger 3D reconstruction for the entire project video
    job_id = None
    if _reconstruction_scheduler:
        from backend.config.settings import settings
        video_abs_path = str(Path(settings.data_dir) / "projects" / project.id / "video.mp4")
        try:
            job_id = _reconstruction_scheduler.add_job(
                structure_id=project.id,
                clip_path=video_abs_path,
                priority=0.5,
                mission_id=req.mission_id
            )
        except Exception as e:
            logger.error("Failed to queue auto-reconstruction: %s", e)

    return {
        "status": "ok",
        "project": project.to_dict(),
        "detection_count": len(result["detections"]),
        "reconstruction_job_id": job_id
    }


@router.get("/")
async def list_projects(db: AsyncSession = Depends(get_db)):
    """List all projects."""
    projects = await crud.list_projects(db)
    result = []
    for p in projects:
        d = p.to_dict()
        
        # Load and deduplicate to get accurate summary
        detections = await crud.get_project_detections(db, p.id)
        raw_dicts = [det.to_dict() for det in detections]
        deduped = _deduplicate_detections(raw_dicts)
        
        summary = {}
        for det in deduped:
            cls = det.get("class_name", "unknown")
            summary[cls] = summary.get(cls, 0) + 1
            
        d["detection_summary"] = summary
        d["total_detections"] = len(deduped)
        result.append(d)
    return result


def _calculate_iou(boxA, boxB):
    if not boxA or not boxB or len(boxA) < 4 or len(boxB) < 4:
        return 0.0
    xA = max(boxA[0], boxB[0])
    yA = max(boxA[1], boxB[1])
    xB = min(boxA[2], boxB[2])
    yB = min(boxA[3], boxB[3])

    interArea = max(0, xB - xA) * max(0, yB - yA)
    if interArea == 0:
        return 0.0

    boxAArea = (boxA[2] - boxA[0]) * (boxA[3] - boxA[1])
    boxBArea = (boxB[2] - boxB[0]) * (boxB[3] - boxB[1])
    unionArea = boxAArea + boxBArea - interArea

    return interArea / float(unionArea) if unionArea > 0 else 0.0

def _deduplicate_detections(detections_dicts: list[dict]) -> list[dict]:
    detections_dicts.sort(key=lambda d: d.get("video_timestamp_sec", 0))
    deduped = []
    
    for det in detections_dicts:
        bbox = det.get("bbox") or [det.get("bbox_x1", 0), det.get("bbox_y1", 0), det.get("bbox_x2", 0), det.get("bbox_y2", 0)]
        cls = det.get("class_name")
        matched_idx = -1
        
        for i, existing in enumerate(deduped):
            if existing.get("class_name") == cls:
                e_bbox = existing.get("bbox") or [existing.get("bbox_x1", 0), existing.get("bbox_y1", 0), existing.get("bbox_x2", 0), existing.get("bbox_y2", 0)]
                iou = _calculate_iou(e_bbox, bbox)
                if iou > 0.80:
                    matched_idx = i
                    break
                    
        if matched_idx >= 0:
            old = deduped[matched_idx]
            if not det.get("thumbnail_path") and old.get("thumbnail_path"):
                det["thumbnail_path"] = old["thumbnail_path"]
            if not det.get("issue_id") and old.get("issue_id"):
                det["issue_id"] = old["issue_id"]
            if old.get("nim_analysis") and not det.get("nim_analysis"):
                det["nim_analysis"] = old["nim_analysis"]
            deduped[matched_idx] = det
        else:
            deduped.append(det)
            
    return deduped


@router.get("/{project_id}")
async def get_project(project_id: str, db: AsyncSession = Depends(get_db)):
    """Get full project details."""
    project = await crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    detections = await crud.get_project_detections(db, project_id)
    raw_dicts = [d.to_dict() for d in detections]
    deduped_detections = _deduplicate_detections(raw_dicts)
    
    # Recalculate summary dynamically
    summary = {}
    for d in deduped_detections:
        cls = d.get("class_name", "unknown")
        summary[cls] = summary.get(cls, 0) + 1

    # Load telemetry from file if available
    from backend.config.settings import settings
    telemetry = []
    telem_path = Path(settings.data_dir) / "projects" / project_id / "telemetry.json"
    if telem_path.exists():
        with open(telem_path, "r") as f:
            telemetry = json.load(f)

    # Check for 3D model presence
    has_3d_model = False
    reconstructions_base = Path(settings.reconstructions_dir) / project_id
    if reconstructions_base.exists():
        dense_ply_files = list(reconstructions_base.rglob("dense.ply"))
        if dense_ply_files:
            has_3d_model = True

    project_dict = project.to_dict()
    project_dict["has_3d_model"] = has_3d_model
    project_dict["total_detections"] = len(deduped_detections)

    return {
        "project": project_dict,
        "detections": deduped_detections,
        "detection_summary": summary,
        "telemetry": telemetry,
    }


@router.get("/{project_id}/detections")
async def get_project_detections(
    project_id: str,
    class_filter: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Get all detections for a project."""
    detections = await crud.get_project_detections(db, project_id, class_filter)
    raw_dicts = [d.to_dict() for d in detections]
    deduped = _deduplicate_detections(raw_dicts)
    
    if class_filter:
        deduped = [d for d in deduped if d.get("class_name") == class_filter]
        
    return deduped


@router.get("/{project_id}/telemetry")
async def get_project_telemetry(project_id: str):
    """Get telemetry timeline data for a project."""
    from backend.config.settings import settings
    telem_path = Path(settings.data_dir) / "projects" / project_id / "telemetry.json"
    if not telem_path.exists():
        return []
    with open(telem_path, "r") as f:
        return json.load(f)


@router.get("/{project_id}/gallery")
async def get_project_gallery(
    project_id: str,
    class_filter: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Get all defect snapshots for the gallery."""
    detections = await crud.get_project_detections(db, project_id, class_filter)
    raw_dicts = [d.to_dict() for d in detections]
    deduped = _deduplicate_detections(raw_dicts)
    
    if class_filter:
        deduped = [d for d in deduped if d.get("class_name") == class_filter]

    gallery = []
    for d in deduped:
        if d.get("thumbnail_path"):
            gallery.append(d)
    return gallery


@router.delete("/{project_id}")
async def delete_project(project_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a project and its data."""
    deleted = await crud.delete_project(db, project_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Project not found")

    # Optionally clean up project files on disk
    from backend.config.settings import settings
    project_dir = Path(settings.data_dir) / "projects" / project_id
    if project_dir.exists():
        import shutil
        shutil.rmtree(project_dir, ignore_errors=True)

    return {"status": "ok", "deleted": project_id}


@router.get("/missions/available")
async def list_available_missions(db: AsyncSession = Depends(get_db)):
    """List missions that can be turned into projects."""
    missions = await crud.list_missions(db)
    # Also scan the missions directory for missions without DB records
    from backend.config.settings import settings
    missions_dir = Path(settings.missions_dir)
    result = []

    # DB missions
    db_mission_ids = set()
    for m in missions:
        db_mission_ids.add(m.id)
        result.append(m.to_dict())

    # Filesystem missions not in DB
    if missions_dir.exists():
        for d in missions_dir.iterdir():
            if d.is_dir() and d.name not in db_mission_ids:
                meta_path = d / "metadata.json"
                has_snapshots = (d / "snapshots").exists()
                result.append({
                    "id": d.name,
                    "start_time": None,
                    "end_time": None,
                    "status": "completed" if has_snapshots else "unknown",
                    "frame_count": 0,
                    "data_path": str(d),
                    "has_snapshots": has_snapshots,
                })

    return result
