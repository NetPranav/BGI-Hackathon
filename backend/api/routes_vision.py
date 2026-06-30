"""
Vision API Routes — Phase 2
AI detection, tracking, alerts, scene summary, and snapshot endpoints.
"""
import asyncio
import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.websocket.manager import WSChannel, ws_manager
from backend.world_model.core import WorldModel

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["vision"])

_world_model: WorldModel | None = None
_pipeline = None


def set_vision_deps(world_model: WorldModel, pipeline=None):
    global _world_model, _pipeline
    _world_model = world_model
    _pipeline = pipeline


@router.get("/detections/live")
async def get_live_detections():
    """Latest frame detections."""
    return _world_model.get_detections() if _world_model else []


@router.get("/issues")
async def get_issues():
    """All tracked issues."""
    return _world_model.get_tracked_issues() if _world_model else []


@router.get("/alerts")
async def get_alerts():
    """Recent alerts."""
    return _world_model.get_alerts() if _world_model else []


@router.get("/scene-summary")
async def get_scene_summary():
    """Latest AI scene narration."""
    if _world_model:
        return {"summary": _world_model.get_scene_summary()}
    return {"summary": ""}


@router.get("/ai/status")
async def get_ai_status():
    """AI pipeline status."""
    result = {"enabled": _pipeline is not None}
    if _pipeline:
        result.update(_pipeline.get_status())
    return result


@router.get("/ai/state")
async def get_ai_state():
    """Full AI state from world model."""
    return _world_model.get_ai_state() if _world_model else {}


# ── WebSocket endpoints ─────────────────────────────────────────

@router.websocket("/ws/detections")
async def ws_detections(websocket: WebSocket):
    await ws_manager.connect(websocket, WSChannel.DETECTIONS)
    try:
        while True:
            await asyncio.sleep(30)  # keepalive; data pushed by pipeline
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(websocket, WSChannel.DETECTIONS)


@router.websocket("/ws/alerts")
async def ws_alerts(websocket: WebSocket):
    await ws_manager.connect(websocket, WSChannel.ALERTS)
    try:
        while True:
            await asyncio.sleep(30)
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(websocket, WSChannel.ALERTS)


@router.websocket("/ws/scene")
async def ws_scene(websocket: WebSocket):
    await ws_manager.connect(websocket, WSChannel.SCENE_SUMMARY)
    try:
        while True:
            await asyncio.sleep(30)
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(websocket, WSChannel.SCENE_SUMMARY)


@router.websocket("/ws/issues")
async def ws_issues(websocket: WebSocket):
    await ws_manager.connect(websocket, WSChannel.ISSUES)
    try:
        while True:
            await asyncio.sleep(30)
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(websocket, WSChannel.ISSUES)
