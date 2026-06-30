"""
Jetson Connection Manager — monitors heartbeat and connection state.

The backend does NOT control the drone.
This manager tracks whether the Jetson is connected and sending data.
"""

import logging
import time

from backend.world_model.core import ConnectionState, WorldModel

logger = logging.getLogger(__name__)


class JetsonConnectionManager:
    """
    Tracks Jetson connectivity based on telemetry/inspection heartbeats.
    If no data is received within the timeout, Jetson is considered LOST.
    """

    def __init__(self, world_model: WorldModel, timeout: float = 10.0):
        self._world = world_model
        self._timeout = timeout
        self._last_heartbeat: float = 0.0

    def heartbeat(self):
        """Call whenever ANY data is received from Jetson."""
        self._last_heartbeat = time.time()
        self._world.connection_heartbeat()

    def check(self) -> str:
        """
        Check connection freshness. Called periodically by HealthMonitor.
        Returns the current connection state string.
        """
        if self._last_heartbeat == 0:
            state = ConnectionState.DISCONNECTED
        elif time.time() - self._last_heartbeat > self._timeout:
            state = ConnectionState.LOST
        else:
            state = ConnectionState.CONNECTED

        self._world.set_connection_state(state)
        return state.value

    @property
    def is_connected(self) -> bool:
        return self._world.get_connection_state() == ConnectionState.CONNECTED.value

    @property
    def seconds_since_heartbeat(self) -> float:
        if self._last_heartbeat == 0:
            return -1
        return time.time() - self._last_heartbeat
