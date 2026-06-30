"""
System API routes — Phase 1.
System health, world model snapshot, connection monitoring.
"""

import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.frontend_bridge.scene_state import SceneStateEngine
from backend.websocket.manager import WSChannel, ws_manager
from backend.world_model.core import WorldModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/system", tags=["system"])

_world_model: WorldModel | None = None
_scene_engine: SceneStateEngine | None = None


def set_system_deps(world_model: WorldModel, scene_engine: SceneStateEngine):
    global _world_model, _scene_engine
    _world_model = world_model
    _scene_engine = scene_engine


@router.get("/health")
async def system_health():
    """Overall system health summary."""
    assert _scene_engine is not None
    return _scene_engine.get_health_summary()


@router.get("/dashboard")
async def dashboard_state():
    """Full dashboard state snapshot — single endpoint for the frontend."""
    assert _scene_engine is not None
    return _scene_engine.get_dashboard_state()


@router.get("/world")
async def world_snapshot():
    """Full world model snapshot (debug / development endpoint)."""
    assert _world_model is not None
    return _world_model.get_snapshot()


@router.websocket("/ws/system")
async def ws_system(websocket: WebSocket):
    """WebSocket for real-time system health updates."""
    await ws_manager.connect(websocket, WSChannel.SYSTEM)
    try:
        while True:
            if _scene_engine:
                health = _scene_engine.get_health_summary()
                await websocket.send_json(health)
            await asyncio.sleep(2.0)
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.error("WS system error: %s", exc)
    finally:
        ws_manager.disconnect(websocket, WSChannel.SYSTEM)
