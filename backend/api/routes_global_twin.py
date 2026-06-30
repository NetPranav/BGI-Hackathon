"""
API Routes for Phase 5 Global Digital Twin & Spatial Platform
"""

import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from backend.websocket.manager import ws_manager, WSChannel

logger = logging.getLogger(__name__)
router = APIRouter()

# Global references (set by main.py)
world_model = None
scene_manager = None
gaussian_manager = None
issue_projector = None

def init_routes(wm, scene_mgr, g_mgr, projector):
    global world_model, scene_manager, gaussian_manager, issue_projector
    world_model = wm
    scene_manager = scene_mgr
    gaussian_manager = g_mgr
    issue_projector = projector

@router.get("/scene-graph")
def get_scene_graph():
    """Returns the hierarchical global infrastructure scene graph."""
    if not scene_manager:
        return {"error": "Scene manager not initialized"}
    return scene_manager.get_full_graph()

@router.get("/structures/spatial")
def get_spatial_structures():
    """Returns all structures and their global alignments."""
    if not world_model:
        return {}
    return world_model._spatial_registry

@router.get("/issues/spatial")
def get_spatial_issues():
    """Returns all issues mapped to their 3D global coordinates."""
    if not world_model:
        return {}
    return world_model._issue_projection

@router.get("/gaussian-manifest")
def get_gaussian_manifest():
    """Returns the manifest of available 3D Gaussian models for streaming."""
    if not gaussian_manager:
        return {}
    return gaussian_manager.generate_streaming_manifest()

@router.get("/structures/{structure_id}/details")
def get_structure_details(structure_id: str):
    """Returns detailed AI intelligence and issue data for a specific structure."""
    if not world_model:
        raise HTTPException(status_code=500, detail="World Model not active")
        
    structure = world_model.get_structure(structure_id)
    if not structure:
        raise HTTPException(status_code=404, detail="Structure not found")
        
    return {
        "structure_id": structure_id,
        "type": structure.get("type", "unknown"),
        "issue_count": len(structure.get("issues", [])),
        "history": structure.get("inspection_history", []),
        "last_inspection": structure.get("last_seen"),
    }

@router.websocket("/ws/global-scene")
async def ws_global_scene(websocket: WebSocket):
    """Streams live spatial updates to the 3D frontend viewer."""
    await ws_manager.connect(websocket, WSChannel.GLOBAL_SCENE)
    try:
        # Send initial state
        if scene_manager:
            await websocket.send_json({"type": "init", "graph": scene_manager.get_full_graph()})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, WSChannel.GLOBAL_SCENE)
    except Exception as e:
        logger.error(f"Global Scene WS error: {e}")
        ws_manager.disconnect(websocket, WSChannel.GLOBAL_SCENE)
