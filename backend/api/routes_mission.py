"""
Mission recording API routes — Phase 1.
"""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import crud
from backend.database.session import get_db
from backend.mission.recorder import MissionRecorder

router = APIRouter(prefix="/api/mission", tags=["mission"])

_recorder: MissionRecorder | None = None
_registry = None
_tracker = None
_world_model = None

def set_mission_recorder(recorder: MissionRecorder):
    global _recorder
    _recorder = recorder

def set_issue_registry(registry):
    global _registry
    _registry = registry

def set_issue_tracker(tracker):
    global _tracker
    _tracker = tracker

def set_world_model(world_model):
    global _world_model
    _world_model = world_model

@router.post("/start")
async def start_mission(db: AsyncSession = Depends(get_db)):
    """Start recording a new mission."""
    if _recorder is None:
        return {"error": "Mission recorder not initialized"}
    
    if _registry:
        _registry.reset()
    if _tracker:
        _tracker.reset()
    if _world_model:
        _world_model.clear_ai_state()
    result = _recorder.start()
    if result.get("mission_id") and result.get("status") != "already_recording":
        await crud.create_mission(db, {
            "id": result["mission_id"],
            "start_time": datetime.now(timezone.utc),
            "status": "recording",
            "data_path": result.get("data_path"),
        })
    return result


@router.post("/stop")
async def stop_mission(db: AsyncSession = Depends(get_db)):
    """Stop the current mission recording."""
    if _recorder is None:
        return {"error": "Mission recorder not initialized"}
    result = _recorder.stop()
    if result.get("mission_id"):
        await crud.update_mission(db, result["mission_id"], {
            "end_time": datetime.now(timezone.utc),
            "status": "completed",
            "frame_count": result.get("frame_count", 0),
        })
    return result


@router.get("/current")
async def current_mission():
    """Get current mission state."""
    if _recorder is None:
        return {"recording": False}
    return _recorder.get_status()


@router.get("/status")
async def mission_status():
    """Get current mission recording status."""
    if _recorder is None:
        return {"recording": False}
    return _recorder.get_status()


@router.get("/list")
async def list_missions(db: AsyncSession = Depends(get_db)):
    """List all recorded missions."""
    missions = await crud.list_missions(db)
    return [m.to_dict() for m in missions]
