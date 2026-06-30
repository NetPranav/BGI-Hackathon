"""
Telemetry service — receives, normalizes, and writes telemetry to the world model.

The backend RECEIVES telemetry from Jetson/Pixhawk.
It does NOT control the drone.

New fields:
    - velocity: [x, y, z] vector
    - yaw: float
    - gps: {lat, lon, alt, satellites}
    - flight_mode: str
    - optical_flow_active: bool
"""

import logging
import time
from datetime import datetime, timezone

from backend.world_model.core import WorldModel

logger = logging.getLogger(__name__)


class TelemetryService:
    """
    Maintains the latest telemetry state.
    Writes all updates directly to the world model.
    """

    def __init__(self, world_model: WorldModel):
        self._world = world_model
        self._last_updated: float = 0.0
        self._telemetry_buffer: list[dict] = []
        import threading
        self._buffer_lock = threading.Lock()

    def update(self, data: dict) -> dict:
        """
        Update telemetry state from incoming Jetson data.

        Expected format:
        {
            "battery": float,
            "altitude": float,
            "velocity": [x, y, z],
            "yaw": float,
            "gps": {"lat": ..., "lon": ..., "alt": ..., "satellites": ...},
            "flight_mode": str,
            "optical_flow_active": bool
        }

        Also supports legacy format:
        {
            "battery": float,
            "gps": [lat, lon],
            "altitude": float,
            "speed": float,
            "heading": float,
            "mode": str
        }
        """
        # Handle GPS — support both structured and legacy formats
        gps = data.get("gps")
        if isinstance(gps, (list, tuple)) and len(gps) >= 2:
            # Legacy format: [lat, lon]
            gps = {"lat": gps[0], "lon": gps[1]}
        elif isinstance(gps, dict):
            pass  # Already structured
        else:
            gps = data.get("gps")  # pass through

        # Handle velocity — support legacy "speed" field
        velocity = data.get("velocity")
        if velocity is None and "speed" in data:
            speed = data["speed"] or 0.0
            velocity = [speed, 0.0, 0.0]

        # Handle yaw — support legacy "heading" field
        yaw = data.get("yaw", data.get("heading"))

        # Handle flight_mode — support legacy "mode" field
        flight_mode = data.get("flight_mode", data.get("mode"))

        self._world.update_telemetry(
            battery=data.get("battery"),
            altitude=data.get("altitude"),
            velocity=velocity,
            yaw=yaw,
            gps=gps,
            flight_mode=flight_mode,
            optical_flow_active=data.get("optical_flow_active"),
        )

        self._last_updated = time.time()
        
        # Buffer for batch processing
        telem_data = self._world.get_telemetry()
        # Create a deep copy to avoid mutation issues
        import copy
        buffered_data = copy.deepcopy(telem_data)
        if not buffered_data.get("timestamp"):
            buffered_data["timestamp"] = datetime.now(timezone.utc)
            
        with self._buffer_lock:
            self._telemetry_buffer.append(buffered_data)
            
        return telem_data

    def get_latest(self) -> dict | None:
        """Return the most recent telemetry snapshot."""
        telem = self._world.get_telemetry()
        if telem.get("last_updated", 0) == 0:
            return None
        result = {**telem}
        result["timestamp"] = datetime.now(timezone.utc).isoformat()
        return result

    def is_stale(self, threshold: float = 5.0) -> bool:
        """Check if telemetry data is stale."""
        if self._last_updated == 0:
            return True
        return time.time() - self._last_updated > threshold

    def pop_buffer(self) -> list[dict]:
        """Atomically pop the telemetry buffer for batch database insertion."""
        with self._buffer_lock:
            buffer_copy = self._telemetry_buffer[:]
            self._telemetry_buffer.clear()
            return buffer_copy
