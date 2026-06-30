"""
World Model — The Central Intelligence Memory
===============================================
This is the HEART of the inspection platform.

Every subsystem (streaming, telemetry, inspection, mission) reads from
and writes to this single shared state object.  The frontend NEVER consumes
raw subsystem data — it always goes through:

    Backend Services → World Model → Scene State Engine → Frontend

ARCHITECTURAL RULE:
    The backend does NOT control drone navigation.
    The backend RECEIVES data from Jetson/ROS.
    The World Model is the single source of truth.

Thread-safe via RLock for concurrent access from multiple threads.
"""

import copy
import logging
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

import numpy as np

logger = logging.getLogger(__name__)


# ── Enums ───────────────────────────────────────────────────────

class ConnectionState(str, Enum):
    """State of the Jetson/drone connection."""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    LOST = "lost"


class SystemHealth(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    CRITICAL = "critical"


class MissionState(str, Enum):
    IDLE = "idle"
    RECORDING = "recording"
    PAUSED = "paused"


class InspectionState(str, Enum):
    IDLE = "idle"
    IN_PROGRESS = "in_progress"
    ROTATION_SCAN = "rotation_scan"
    DETAIL_SCAN = "detail_scan"
    COMPLETED = "completed"


# ── Data Containers ─────────────────────────────────────────────

@dataclass
class TelemetryData:
    """Current telemetry snapshot from Jetson/Pixhawk."""
    battery: float | None = None
    altitude: float | None = None
    velocity: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    yaw: float | None = None
    gps: dict = field(default_factory=dict)      # {lat, lon, alt, satellites}
    flight_mode: str | None = None
    optical_flow_active: bool = False
    last_updated: float = 0.0

    def to_dict(self) -> dict:
        return {
            "battery": self.battery,
            "altitude": self.altitude,
            "velocity": list(self.velocity),
            "yaw": self.yaw,
            "gps": dict(self.gps),
            "flight_mode": self.flight_mode,
            "optical_flow_active": self.optical_flow_active,
            "last_updated": self.last_updated,
        }


@dataclass
class InspectionData:
    """Current inspection state received from Jetson."""
    target_id: str | None = None
    inspection_state: str = "idle"
    tracking_confidence: float = 0.0
    inspection_mode: str | None = None
    last_updated: float = 0.0

    def to_dict(self) -> dict:
        return {
            "target_id": self.target_id,
            "inspection_state": self.inspection_state,
            "tracking_confidence": self.tracking_confidence,
            "inspection_mode": self.inspection_mode,
            "last_updated": self.last_updated,
        }


@dataclass
class InspectionCompletion:
    """Inspection completion event from Jetson."""
    target_id: str
    status: str                    # "completed"
    video_start: float             # timestamp in mission video
    video_end: float
    inspection_quality: float
    timestamp: float = 0.0

    def to_dict(self) -> dict:
        return {
            "target_id": self.target_id,
            "status": self.status,
            "video_start": self.video_start,
            "video_end": self.video_end,
            "inspection_quality": self.inspection_quality,
            "timestamp": self.timestamp,
        }


@dataclass
class MissionInfo:
    """Current mission state."""
    mission_id: str | None = None
    state: MissionState = MissionState.IDLE
    start_time: float | None = None
    frame_count: int = 0

    def to_dict(self) -> dict:
        return {
            "mission_id": self.mission_id,
            "state": self.state.value,
            "start_time": self.start_time,
            "frame_count": self.frame_count,
        }


@dataclass
class StreamInfo:
    """Current stream state."""
    status: str = "stopped"            # stopped / connecting / connected / reconnecting
    fps: float = 0.0
    total_frames: int = 0
    last_frame_time: float = 0.0
    dropped_frames: int = 0

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "fps": round(self.fps, 1),
            "total_frames": self.total_frames,
            "last_frame_time": self.last_frame_time,
            "dropped_frames": self.dropped_frames,
        }


@dataclass
class ConnectionInfo:
    """Connection state for Jetson/drone."""
    state: ConnectionState = ConnectionState.DISCONNECTED
    last_heartbeat: float = 0.0
    reconnect_attempts: int = 0

    def to_dict(self) -> dict:
        return {
            "state": self.state.value,
            "last_heartbeat": self.last_heartbeat,
            "reconnect_attempts": self.reconnect_attempts,
        }


# ── World Model ─────────────────────────────────────────────────

class WorldModel:
    """
    Central shared memory for the entire inspection platform.

    ALL subsystems read from and write to this object.
    Thread-safe via RLock for concurrent access.

    Shape:
        {
            "mission": {},
            "telemetry": {},
            "inspection": {},
            "structures": {},
            "stream": {},
            "connection": {}
        }
    """

    def __init__(self):
        self._lock = threading.RLock()
        self._listeners: list[Callable[[str, Any], None]] = []

        # ── Current frame (numpy array NOT stored — too large) ──
        self._current_frame_id: int = 0
        self._current_frame_time: float = 0.0

        # ── Subsystem states ────────────────────────────────────
        self._telemetry = TelemetryData()
        self._inspection = InspectionData()
        self._connection = ConnectionInfo()
        self._stream = StreamInfo()
        self._mission = MissionInfo()

        # ── System health ───────────────────────────────────────
        self._system_health = SystemHealth.CRITICAL
        self._health_details: dict[str, str] = {
            "stream": "unknown",
            "telemetry": "unknown",
            "connection": "unknown",
        }

        # ── Structure registry (from Jetson) ────────────────────
        self._structures: dict[str, dict] = {}

        # ── Inspection completion queue ─────────────────────────
        self._completion_queue: list[InspectionCompletion] = []

        # ── AI Intelligence State (Phase 2) ────────────────────────
        self._ai_detections: list[dict] = []
        self._ai_tracked_issues: list[dict] = []
        self._ai_scene_summary: str = ""
        self._ai_alerts: list[dict] = []
        self._ai_frame_id: int = 0

        # ── Reconstruction & Digital Twins (Phase 4) ────────────────
        self._reconstruction_queue: dict[str, dict] = {}
        self._digital_twins: dict[str, dict] = {}
        self._gaussian_models: dict[str, dict] = {}
        self._mesh_registry: dict[str, dict] = {}
        self._projection_registry: dict[str, dict] = {}

        # ── Infrastructure Understanding (Grounding DINO + SAM2) ────
        self._structure_masks: dict[str, dict] = {}
        self._clip_embeddings: dict[str, list] = {}
        self._structure_tracking: dict[str, dict] = {}
        self._structure_matching: dict[str, dict] = {}

        # ── Global Digital Twin (Phase 5) ───────────────────────────
        self._global_scene: dict[str, dict] = {}
        self._spatial_registry: dict[str, dict] = {}
        self._gaussian_scene: dict[str, dict] = {}
        self._scene_graph: dict[str, dict] = {}
        self._issue_projection: dict[str, dict] = {}
        self._interaction_state: dict[str, dict] = {}

        logger.info("WorldModel initialized — central intelligence memory active")

    def hard_reset(self):
        """
        Phase 7: Full Inference Reset Pipeline.
        Completely purges all AI memory, tracking states, and persistent issues.
        Used when the user clicks 'Retry' on the video to ensure deterministic replay without stale data.
        """
        with self._lock:
            # Clear AI State (Phase 2)
            self._ai_detections.clear()
            self._ai_tracked_issues.clear()
            self._ai_scene_summary = ""
            self._ai_alerts.clear()
            self._ai_frame_id = 0
            
            # Clear Structure Registry
            self._structures.clear()
            
            # Clear Infrastructure Understanding (Phase 4)
            self._structure_masks.clear()
            self._clip_embeddings.clear()
            self._structure_tracking.clear()
            self._structure_matching.clear()
            
            # Clear Reconstruction / Digital Twins (Phase 4)
            self._reconstruction_queue.clear()
            self._digital_twins.clear()
            self._gaussian_models.clear()
            self._mesh_registry.clear()
            self._projection_registry.clear()
            
            # Clear Phase 5 Twin State
            self._global_scene.clear()
            self._spatial_registry.clear()
            self._gaussian_scene.clear()
            self._scene_graph.clear()
            self._issue_projection.clear()
            
            # Reset Stream Status to reconnecting so the receiver loop restarts
            self._stream.status = "connecting"
            self._current_frame_id = -1
            self._current_frame_time = 0.0

        self._notify("hard_reset")
        logger.warning("WorldModel performed HARD RESET. All AI memory purged.")

    # ── Listener / Observer Pattern ─────────────────────────────

    def add_listener(self, callback: Callable[[str, Any], None]):
        """Register a callback for state changes. callback(event_name, data)."""
        self._listeners.append(callback)

    def _notify(self, event: str, data: Any = None):
        for cb in self._listeners:
            try:
                cb(event, data)
            except Exception:
                pass

    # ── Telemetry ───────────────────────────────────────────────

    def update_telemetry(
        self,
        battery: float | None = None,
        altitude: float | None = None,
        velocity: list[float] | None = None,
        yaw: float | None = None,
        gps: dict | None = None,
        flight_mode: str | None = None,
        optical_flow_active: bool | None = None,
    ):
        with self._lock:
            t = self._telemetry
            if battery is not None:
                t.battery = battery
            if altitude is not None:
                t.altitude = altitude
            if velocity is not None:
                t.velocity = velocity
            if yaw is not None:
                t.yaw = yaw
            if gps is not None:
                t.gps = gps
            if flight_mode is not None:
                t.flight_mode = flight_mode
            if optical_flow_active is not None:
                t.optical_flow_active = optical_flow_active
            t.last_updated = time.time()
        self._notify("telemetry_updated", self.get_telemetry())

    def get_telemetry(self) -> dict:
        with self._lock:
            return self._telemetry.to_dict()

    def get_telemetry_for_frame(self) -> dict:
        """Return a frozen telemetry snapshot for frame synchronization."""
        with self._lock:
            return self._telemetry.to_dict()

    # ── Inspection ──────────────────────────────────────────────

    def update_inspection(
        self,
        target_id: str | None = None,
        inspection_state: str | None = None,
        tracking_confidence: float | None = None,
        inspection_mode: str | None = None,
    ):
        """Update current inspection state from Jetson."""
        with self._lock:
            i = self._inspection
            if target_id is not None:
                i.target_id = target_id
            if inspection_state is not None:
                i.inspection_state = inspection_state
            if tracking_confidence is not None:
                i.tracking_confidence = tracking_confidence
            if inspection_mode is not None:
                i.inspection_mode = inspection_mode
            i.last_updated = time.time()
        self._notify("inspection_updated", self.get_inspection())

    def complete_inspection(self, completion: InspectionCompletion):
        """Record a completed inspection from Jetson."""
        with self._lock:
            completion.timestamp = time.time()
            self._completion_queue.append(completion)
        logger.info(
            "Inspection completed: %s (quality=%.2f)",
            completion.target_id, completion.inspection_quality,
        )
        self._notify("inspection_completed", completion.to_dict())

    def get_inspection(self) -> dict:
        with self._lock:
            return self._inspection.to_dict()

    def get_inspection_for_frame(self) -> dict:
        """Return a frozen inspection snapshot for frame synchronization."""
        with self._lock:
            return self._inspection.to_dict()

    def get_completion_queue(self) -> list[dict]:
        """Get pending reconstruction completions."""
        with self._lock:
            return [c.to_dict() for c in self._completion_queue]

    def pop_completion(self) -> InspectionCompletion | None:
        """Pop oldest completion from queue (for reconstruction)."""
        with self._lock:
            if self._completion_queue:
                return self._completion_queue.pop(0)
            return None

    # ── Connection ──────────────────────────────────────────────

    def set_connection_state(self, state: ConnectionState):
        with self._lock:
            prev = self._connection.state
            self._connection.state = state
            if state == ConnectionState.CONNECTED:
                self._connection.last_heartbeat = time.time()
                self._connection.reconnect_attempts = 0
        if prev != state:
            logger.info("Connection state: %s → %s", prev.value, state.value)
            self._notify("connection_state_changed", state.value)

    def connection_heartbeat(self):
        """Record a heartbeat from Jetson."""
        with self._lock:
            self._connection.last_heartbeat = time.time()
            if self._connection.state != ConnectionState.CONNECTED:
                self._connection.state = ConnectionState.CONNECTED
                self._connection.reconnect_attempts = 0

    def increment_reconnect_attempts(self):
        with self._lock:
            self._connection.reconnect_attempts += 1

    def get_connection(self) -> dict:
        with self._lock:
            return self._connection.to_dict()

    def get_connection_state(self) -> str:
        with self._lock:
            return self._connection.state.value

    # ── Structures ──────────────────────────────────────────────

    def update_structure(self, structure_id: str, data: dict):
        """Register or update a structure from Jetson tracking."""
        with self._lock:
            if structure_id in self._structures:
                self._structures[structure_id].update(data)
                self._structures[structure_id]["last_updated"] = time.time()
            else:
                data["first_seen"] = time.time()
                data["last_updated"] = time.time()
                self._structures[structure_id] = data
                logger.info("New structure registered: %s (%s)",
                           structure_id, data.get("type", "unknown"))
        self._notify("structure_updated", {"id": structure_id, **data})

    def get_structures(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._structures)

    def get_structure(self, structure_id: str) -> dict | None:
        with self._lock:
            s = self._structures.get(structure_id)
            return copy.deepcopy(s) if s else None

    # ── Stream ──────────────────────────────────────────────────

    def update_stream(
        self,
        status: str | None = None,
        fps: float | None = None,
        total_frames: int | None = None,
        dropped_frames: int | None = None,
    ):
        with self._lock:
            if status is not None:
                self._stream.status = status
            if fps is not None:
                self._stream.fps = fps
            if total_frames is not None:
                self._stream.total_frames = total_frames
            if dropped_frames is not None:
                self._stream.dropped_frames = dropped_frames
            self._stream.last_frame_time = time.time()

    def get_stream(self) -> dict:
        with self._lock:
            return self._stream.to_dict()

    # ── Frame tracking ──────────────────────────────────────────

    def set_current_frame(self, frame_id: int):
        with self._lock:
            self._current_frame_id = frame_id
            self._current_frame_time = time.time()

    def get_current_frame_id(self) -> int:
        with self._lock:
            return self._current_frame_id

    # ── Mission ─────────────────────────────────────────────────

    def set_mission(
        self,
        mission_id: str | None = None,
        state: MissionState = MissionState.IDLE,
        start_time: float | None = None,
        frame_count: int = 0,
    ):
        with self._lock:
            self._mission.mission_id = mission_id
            self._mission.state = state
            self._mission.start_time = start_time
            self._mission.frame_count = frame_count
        self._notify("mission_changed", self.get_mission())

    def update_mission_frames(self, count: int):
        with self._lock:
            self._mission.frame_count = count

    def get_mission(self) -> dict:
        with self._lock:
            return self._mission.to_dict()

    # ── System Health ───────────────────────────────────────────

    def set_system_health(self, health: SystemHealth, details: dict[str, str]):
        with self._lock:
            self._system_health = health
            self._health_details = details
        self._notify("health_changed", self.get_health())

    def get_health(self) -> dict:
        with self._lock:
            return {
                "overall": self._system_health.value,
                "subsystems": dict(self._health_details),
            }

    # ── AI Intelligence State (Phase 2) ─────────────────────────

    def update_ai_state(self, detections: list[dict] = None,
                        tracked_issues: list[dict] = None,
                        scene_summary: str = None,
                        alerts: list[dict] = None):
        """Update all AI outputs atomically."""
        with self._lock:
            if detections is not None:
                self._ai_detections = detections
            if tracked_issues is not None:
                self._ai_tracked_issues = tracked_issues
            if scene_summary is not None:
                self._ai_scene_summary = scene_summary
            if alerts is not None:
                self._ai_alerts.extend(alerts)
                # Keep last 100 alerts
                self._ai_alerts = self._ai_alerts[-100:]
            self._ai_frame_id = self._current_frame_id

    def get_detections(self) -> list[dict]:
        with self._lock:
            return list(self._ai_detections)

    def get_tracked_issues(self) -> list[dict]:
        with self._lock:
            return list(self._ai_tracked_issues)

    def get_scene_summary(self) -> str:
        with self._lock:
            return self._ai_scene_summary

    def get_alerts(self) -> list[dict]:
        with self._lock:
            return list(self._ai_alerts)

    def get_ai_state(self) -> dict:
        with self._lock:
            return {
                "detections": list(self._ai_detections),
                "tracked_issues": list(self._ai_tracked_issues),
                "scene_summary": self._ai_scene_summary,
                "alerts": self._ai_alerts[-20:],
                "ai_frame_id": self._ai_frame_id,
                "detection_count": len(self._ai_detections),
                "issue_count": len(self._ai_tracked_issues),
            }

    def clear_ai_state(self):
        """Reset all AI memory when a new video/mission starts."""
        with self._lock:
            self._ai_detections = []
            self._ai_tracked_issues = []
            self._ai_scene_summary = ""
            self._ai_alerts = []
            self._ai_frame_id = 0
            self._structures.clear()
        self._notify("ai_state_cleared", {})

    # ── Reconstruction & Digital Twins (Phase 4) ────────────────

    def update_reconstruction_job(self, job_id: str, data: dict):
        with self._lock:
            if job_id not in self._reconstruction_queue:
                self._reconstruction_queue[job_id] = data
            else:
                self._reconstruction_queue[job_id].update(data)
        self._notify("reconstruction_updated", {"job_id": job_id, **self._reconstruction_queue[job_id]})

    def get_reconstruction_queue(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._reconstruction_queue)

    def register_digital_twin(self, structure_id: str, data: dict):
        with self._lock:
            if structure_id not in self._digital_twins:
                self._digital_twins[structure_id] = data
            else:
                self._digital_twins[structure_id].update(data)
        self._notify("digital_twin_updated", {"structure_id": structure_id, **self._digital_twins[structure_id]})

    def register_gaussian_model(self, structure_id: str, data: dict):
        with self._lock:
            self._gaussian_models[structure_id] = {
                **self._gaussian_models.get(structure_id, {}),
                **data,
            }
        self._notify("gaussian_model_updated", {"structure_id": structure_id, **self._gaussian_models[structure_id]})

    def register_mesh_asset(self, structure_id: str, data: dict):
        with self._lock:
            self._mesh_registry[structure_id] = {
                **self._mesh_registry.get(structure_id, {}),
                **data,
            }
        self._notify("mesh_asset_updated", {"structure_id": structure_id, **self._mesh_registry[structure_id]})

    def register_issue_projection(self, structure_id: str, data: dict):
        with self._lock:
            self._projection_registry[structure_id] = {
                **self._projection_registry.get(structure_id, {}),
                **data,
            }
        self._notify("issue_projection_updated", {"structure_id": structure_id, **self._projection_registry[structure_id]})

    def get_digital_twins(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._digital_twins)

    def get_digital_twin(self, structure_id: str) -> dict | None:
        with self._lock:
            twin = self._digital_twins.get(structure_id)
            return copy.deepcopy(twin) if twin else None

    def get_gaussian_models(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._gaussian_models)

    def get_mesh_registry(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._mesh_registry)

    def get_projection_registry(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._projection_registry)

    # ── Full Snapshot ───────────────────────────────────────────

    def get_snapshot(self) -> dict:
        """Return a complete frozen snapshot of the world model state."""
        with self._lock:
            return {
                "mission": self._mission.to_dict(),
                "telemetry": self._telemetry.to_dict(),
                "inspection": self._inspection.to_dict(),
                "structures": {k: copy.deepcopy(v) for k, v in self._structures.items()},
                "stream": self._stream.to_dict(),
                "connection": self._connection.to_dict(),
                "health": {
                    "overall": self._system_health.value,
                    "subsystems": dict(self._health_details),
                },
                "ai": {
                    "detection_count": len(self._ai_detections),
                    "issue_count": len(self._ai_tracked_issues),
                    "scene_summary": self._ai_scene_summary,
                    "alert_count": len(self._ai_alerts),
                },
                "reconstruction": {
                    "queue_size": len(self._reconstruction_queue),
                    "twins_count": len(self._digital_twins),
                    "gaussian_models": len(self._gaussian_models),
                    "mesh_assets": len(self._mesh_registry),
                    "projected_structures": len(self._projection_registry),
                },
                "infrastructure_ai": {
                    "masks_count": len(self._structure_masks),
                    "tracked_count": len(self._structure_tracking),
                },
                "global_twin": {
                    "scene_nodes": len(self._scene_graph),
                    "projected_issues": len(self._issue_projection)
                },
                "frame_id": self._current_frame_id,
                "frame_time": self._current_frame_time,
                "structures_count": len(self._structures),
                "pending_reconstructions": len(self._completion_queue),
            }
