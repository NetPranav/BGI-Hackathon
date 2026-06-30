"""
Scene State Engine — transforms world model data into frontend-ready state.

Enforces the architectural rule:
    Backend Services → World Model → Scene State Engine → Frontend

The frontend NEVER directly accesses raw subsystem data.
"""

import time
from backend.world_model.core import WorldModel


class SceneStateEngine:
    """Transforms raw world model state into polished frontend displays."""

    def __init__(self, world_model: WorldModel):
        self._world = world_model

    def get_dashboard_state(self) -> dict:
        """Full dashboard snapshot — the single endpoint the frontend polls."""
        snapshot = self._world.get_snapshot()
        return {
            "telemetry": self._format_telemetry(snapshot["telemetry"]),
            "inspection": self._format_inspection(snapshot["inspection"]),
            "stream_state": snapshot["stream"],
            "mission_state": snapshot["mission"],
            "connection_state": snapshot["connection"],
            "health": snapshot["health"],
            "frame_id": snapshot["frame_id"],
            "structures_count": snapshot["structures_count"],
            "pending_reconstructions": snapshot["pending_reconstructions"],
        }

    def get_health_summary(self) -> dict:
        """System health for the status bar."""
        health = self._world.get_health()
        conn = self._world.get_connection()
        return {
            "overall": health["overall"],
            "subsystems": health["subsystems"],
            "jetson_connected": conn["state"] == "connected",
            "connection_state": conn["state"],
        }

    def get_telemetry_display(self) -> dict:
        """Formatted telemetry for UI panels."""
        return self._format_telemetry(self._world.get_telemetry())

    def get_inspection_display(self) -> dict:
        """Formatted inspection state for UI panels."""
        return self._format_inspection(self._world.get_inspection())

    # ── Formatters ──────────────────────────────────────────────

    def _format_telemetry(self, telem: dict) -> dict:
        battery = telem.get("battery")
        vel = telem.get("velocity", [0, 0, 0])
        speed = (vel[0]**2 + vel[1]**2 + vel[2]**2) ** 0.5 if vel else 0
        gps = telem.get("gps", {})
        return {
            **telem,
            "battery_display": f"{battery:.0f}%" if battery is not None else "N/A",
            "battery_level": self._battery_level(battery),
            "altitude_display": f"{telem.get('altitude', 0):.1f}m"
                if telem.get("altitude") is not None else "N/A",
            "speed": round(speed, 2),
            "speed_display": f"{speed:.1f}m/s",
            "yaw_display": f"{telem.get('yaw', 0):.0f}°"
                if telem.get("yaw") is not None else "N/A",
            "gps_display": self._format_gps(gps.get("lat"), gps.get("lon")),
            "fresh": (time.time() - telem.get("last_updated", 0)) < 5.0
                if telem.get("last_updated", 0) > 0 else False,
        }

    def _format_inspection(self, insp: dict) -> dict:
        return {
            **insp,
            "active": insp.get("inspection_state") not in ("idle", "completed", None),
            "target_display": insp.get("target_id") or "No target",
            "state_display": (insp.get("inspection_state") or "idle").replace("_", " ").title(),
            "confidence_display": f"{insp.get('tracking_confidence', 0):.0%}",
            "fresh": (time.time() - insp.get("last_updated", 0)) < 5.0
                if insp.get("last_updated", 0) > 0 else False,
        }

    @staticmethod
    def _battery_level(battery: float | None) -> str:
        if battery is None:
            return "unknown"
        if battery > 60:
            return "good"
        if battery > 30:
            return "warning"
        return "critical"

    @staticmethod
    def _format_gps(lat: float | None, lon: float | None) -> str:
        if lat is None or lon is None:
            return "N/A"
        return f"{lat:.6f}, {lon:.6f}"
