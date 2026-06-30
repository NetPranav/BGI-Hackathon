"""
WebSocket connection manager for real-time dashboard updates.
Phase 1: VIDEO, TELEMETRY, INSPECTION, SYSTEM channels.
"""

import logging
from enum import Enum
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class WSChannel(str, Enum):
    VIDEO = "video"
    TELEMETRY = "telemetry"
    INSPECTION = "inspection"
    SYSTEM = "system"
    DETECTIONS = "detections"
    SCENE_SUMMARY = "scene_summary"
    ALERTS = "alerts"
    ISSUES = "issues"
    RECONSTRUCTION = "reconstruction"
    DIGITAL_TWINS = "digital_twins"
    GAUSSIAN_PROGRESS = "gaussian_progress"
    GLOBAL_SCENE = "global_scene"
    SPATIAL_UPDATES = "spatial_updates"
    INTERACTION = "interaction"


class WebSocketManager:
    """Manages multiple WebSocket connections across channels."""

    def __init__(self):
        self._connections: dict[WSChannel, list[WebSocket]] = {
            ch: [] for ch in WSChannel
        }

    async def connect(self, websocket: WebSocket, channel: WSChannel):
        await websocket.accept()
        self._connections[channel].append(websocket)
        logger.info("WS connected [%s] — total: %d",
                     channel, len(self._connections[channel]))

    def disconnect(self, websocket: WebSocket, channel: WSChannel):
        try:
            self._connections[channel].remove(websocket)
        except ValueError:
            pass
        logger.info("WS disconnected [%s] — remaining: %d",
                     channel, len(self._connections[channel]))

    async def broadcast_json(self, channel: WSChannel, data: dict):
        dead: list[WebSocket] = []
        for ws in self._connections[channel]:
            try:
                await ws.send_json(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws, channel)

    async def broadcast_bytes(self, channel: WSChannel, data: bytes):
        dead: list[WebSocket] = []
        for ws in self._connections[channel]:
            try:
                await ws.send_bytes(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws, channel)

    def client_count(self, channel: WSChannel) -> int:
        return len(self._connections[channel])

    @property
    def total_clients(self) -> int:
        return sum(len(c) for c in self._connections.values())


ws_manager = WebSocketManager()
