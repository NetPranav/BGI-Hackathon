"""
Inspection API routes — Phase 1.
Receives inspection state and completion events from Jetson.
Serves inspection state to frontend.
"""

import asyncio
import logging

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import crud
from backend.database.session import get_db
from backend.inspection.service import InspectionService
from backend.websocket.manager import WSChannel, ws_manager
from backend.world_model.core import WorldModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/inspection", tags=["inspection"])

_inspection_service: InspectionService | None = None
_world_model: WorldModel | None = None


def set_inspection_deps(service: InspectionService, world_model: WorldModel):
    global _inspection_service, _world_model
    _inspection_service = service
    _world_model = world_model


class InspectionStatePayload(BaseModel):
    target_id: str | None = None
    inspection_state: str | None = None
    tracking_confidence: float | None = None
    inspection_mode: str | None = None


class InspectionCompletePayload(BaseModel):
    target_id: str
    status: str = "completed"
    video_start: float = 0.0
    video_end: float = 0.0
    inspection_quality: float = 0.0


@router.post("/state")
async def receive_inspection_state(
    payload: InspectionStatePayload,
    db: AsyncSession = Depends(get_db),
):
    """Receive inspection state update from Jetson."""
    assert _inspection_service is not None
    result = _inspection_service.update_state(payload.model_dump())

    await crud.create_inspection_event(db, payload.model_dump())
    await ws_manager.broadcast_json(WSChannel.INSPECTION, result)

    return {"status": "ok"}


@router.post("/complete")
async def receive_inspection_complete(
    payload: InspectionCompletePayload,
    db: AsyncSession = Depends(get_db),
):
    """Receive inspection completion event from Jetson."""
    assert _inspection_service is not None
    result = _inspection_service.complete_inspection(payload.model_dump())

    await crud.create_inspection_event(db, {
        **payload.model_dump(),
        "inspection_state": "completed",
    })
    await ws_manager.broadcast_json(WSChannel.INSPECTION, result)

    return {"status": "ok", "completion": result}


@router.get("/state")
async def get_inspection_state():
    """Get current inspection state for frontend."""
    assert _inspection_service is not None
    return _inspection_service.get_current()


@router.get("/completions")
async def get_completions():
    """Get all inspection completions in this session."""
    assert _inspection_service is not None
    return _inspection_service.get_completion_history()


@router.get("/events")
async def get_inspection_events(
    target_id: str | None = None,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
):
    """Get inspection event history."""
    events = await crud.get_inspection_events(db, target_id=target_id, limit=limit)
    return [e.to_dict() for e in events]


@router.websocket("/ws/inspection")
async def ws_inspection(websocket: WebSocket):
    """WebSocket for real-time inspection state updates."""
    await ws_manager.connect(websocket, WSChannel.INSPECTION)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(websocket, WSChannel.INSPECTION)


# ── Structure endpoints ────────────────────────────────────────


class StructureUpdatePayload(BaseModel):
    structure_id: str
    structure_type: str | None = None
    data: dict | None = None


@router.post("/structures/update")
async def receive_structure_update(
    payload: StructureUpdatePayload,
    db: AsyncSession = Depends(get_db),
):
    """Receive structure tracking update from Jetson."""
    assert _world_model is not None
    _world_model.update_structure(payload.structure_id, {
        "type": payload.structure_type,
        **(payload.data or {}),
    })

    await crud.create_structure_update(db, payload.model_dump())
    return {"status": "ok"}


@router.get("/structures")
async def get_structures():
    """Get all registered structures."""
    assert _world_model is not None
    return _world_model.get_structures()
