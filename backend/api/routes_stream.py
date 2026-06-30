"""
Stream status and WebSocket endpoints for live video — Phase 1.
Reads state from the world model.
"""

import asyncio
import base64
import logging

import cv2
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.websocket.manager import WSChannel, ws_manager

logger = logging.getLogger(__name__)

router = APIRouter(tags=["stream"])

_stream_receiver = None
_frame_buffer = None
_world_model = None


def set_stream_components(receiver, frame_buffer, world_model):
    global _stream_receiver, _frame_buffer, _world_model
    _stream_receiver = receiver
    _frame_buffer = frame_buffer
    _world_model = world_model


@router.get("/api/stream/status")
async def stream_status():
    if _world_model:
        return _world_model.get_stream()
    return {"status": "not_started"}


@router.websocket("/ws/video")
async def ws_video(websocket: WebSocket):
    await ws_manager.connect(websocket, WSChannel.VIDEO)
    try:
        while True:
            if _frame_buffer is None:
                await asyncio.sleep(0.5)
                continue
            packet = _frame_buffer.get_latest()
            if packet is None:
                await asyncio.sleep(0.05)
                continue
            
            try:
                frame = packet.frame
                
                # Phase 7: Loss-minimized frame pipeline
                # STOP repeatedly downscaling frames, as it destroys crack visibility.
                # Increase JPEG quality to preserve detail.
                _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                b64 = base64.b64encode(buffer.tobytes()).decode("utf-8")
                await websocket.send_json({
                    "type": "frame",
                    "data": b64,
                    "frame_id": packet.frame_id,
                })
            except Exception as send_err:
                logger.error("WS video send error: %s", send_err)
                break
            
            await asyncio.sleep(0.12)  # ~8 FPS to dashboard
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.error("WS video error: %s", exc)
    finally:
        ws_manager.disconnect(websocket, WSChannel.VIDEO)


@router.websocket("/ws/telemetry")
async def ws_telemetry(websocket: WebSocket):
    await ws_manager.connect(websocket, WSChannel.TELEMETRY)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(websocket, WSChannel.TELEMETRY)
