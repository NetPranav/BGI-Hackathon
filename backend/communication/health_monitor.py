"""
Health Monitor — tracks freshness of all subsystems.
Runs as an asyncio background task, broadcasting health via WebSocket.

Monitors:
    - Video stream freshness
    - Telemetry freshness
    - Jetson connection state
    - Inspection state freshness
"""

import asyncio
import logging
import time

from backend.world_model.core import SystemHealth, WorldModel

logger = logging.getLogger(__name__)


class HealthMonitor:
    """
    Periodically checks the freshness of video stream, telemetry,
    and Jetson connection.  Computes an overall system health level
    and updates the world model.
    """

    def __init__(
        self,
        world_model: WorldModel,
        stream_threshold: float = 5.0,
        telemetry_threshold: float = 5.0,
        connection_timeout: float = 10.0,
        check_interval: float = 2.0,
    ):
        self._world = world_model
        self._stream_threshold = stream_threshold
        self._telemetry_threshold = telemetry_threshold
        self._connection_timeout = connection_timeout
        self._check_interval = check_interval
        self._task: asyncio.Task | None = None

    async def start(self):
        """Start the monitoring loop."""
        self._task = asyncio.create_task(self._monitor_loop())
        logger.info("HealthMonitor started (interval=%.1fs)", self._check_interval)

    async def stop(self):
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _monitor_loop(self):
        while True:
            try:
                self._check_health()
                await asyncio.sleep(self._check_interval)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.error("HealthMonitor error: %s", exc)
                await asyncio.sleep(self._check_interval)

    def _check_health(self):
        now = time.time()
        details: dict[str, str] = {}

        # Stream freshness
        stream = self._world.get_stream()
        stream_age = now - stream["last_frame_time"] if stream["last_frame_time"] > 0 else 999
        if stream["status"] == "connected" and stream_age < self._stream_threshold:
            details["stream"] = "healthy"
        elif stream["status"] in ("connecting", "reconnecting"):
            details["stream"] = "degraded"
        else:
            details["stream"] = "critical"

        # Telemetry freshness
        telem = self._world.get_telemetry()
        telem_age = now - telem["last_updated"] if telem["last_updated"] > 0 else 999
        if telem_age < self._telemetry_threshold:
            details["telemetry"] = "healthy"
        elif telem_age < self._telemetry_threshold * 3:
            details["telemetry"] = "degraded"
        else:
            details["telemetry"] = "critical"

        # Jetson connection
        conn = self._world.get_connection()
        conn_age = now - conn["last_heartbeat"] if conn["last_heartbeat"] > 0 else 999
        if conn["state"] == "connected" and conn_age < self._connection_timeout:
            details["connection"] = "healthy"
        elif conn["state"] in ("connecting",):
            details["connection"] = "degraded"
        else:
            details["connection"] = "critical"

        # Overall health
        statuses = list(details.values())
        if all(s == "healthy" for s in statuses):
            overall = SystemHealth.HEALTHY
        elif any(s == "critical" for s in statuses):
            overall = SystemHealth.CRITICAL
        else:
            overall = SystemHealth.DEGRADED

        self._world.set_system_health(overall, details)

    def get_health(self) -> dict:
        return self._world.get_health()
