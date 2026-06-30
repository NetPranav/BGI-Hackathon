"""
Inspection Service — receives and manages inspection states from Jetson/ROS.

The backend does NOT execute inspections.
Jetson handles autonomous inspection execution.
This service RECEIVES inspection state updates and completion events.
"""

import logging
import time
from datetime import datetime, timezone

from backend.world_model.core import InspectionCompletion, WorldModel

logger = logging.getLogger(__name__)


class InspectionService:
    """
    Manages inspection state received from Jetson/ROS.

    Responsibilities:
        - Receive active inspection state updates
        - Receive inspection completion events
        - Track inspection timeline
        - Queue completions for future reconstruction (Phase 4)
    """

    def __init__(self, world_model: WorldModel):
        self._world = world_model
        self._last_updated: float = 0.0
        self._active_target: str | None = None
        self._completion_history: list[dict] = []

    # ── Receive State Updates ───────────────────────────────────

    def update_state(self, data: dict) -> dict:
        """
        Receive inspection state update from Jetson.

        Expected data:
        {
            "target_id": "pillar_001",
            "inspection_state": "in_progress",
            "tracking_confidence": 0.91,
            "inspection_mode": "rotation_scan"
        }
        """
        self._world.update_inspection(
            target_id=data.get("target_id"),
            inspection_state=data.get("inspection_state"),
            tracking_confidence=data.get("tracking_confidence"),
            inspection_mode=data.get("inspection_mode"),
        )

        self._active_target = data.get("target_id")
        self._last_updated = time.time()

        logger.debug(
            "Inspection state: target=%s state=%s confidence=%.2f",
            data.get("target_id"),
            data.get("inspection_state"),
            data.get("tracking_confidence", 0),
        )

        return self._world.get_inspection()

    # ── Receive Completion Events ───────────────────────────────

    def complete_inspection(self, data: dict) -> dict:
        """
        Receive inspection completion event from Jetson.

        Expected data:
        {
            "target_id": "pillar_001",
            "status": "completed",
            "video_start": 120.1,
            "video_end": 145.8,
            "inspection_quality": 0.87
        }

        This queues the completion for future reconstruction (Phase 4).
        """
        completion = InspectionCompletion(
            target_id=data["target_id"],
            status=data.get("status", "completed"),
            video_start=data.get("video_start", 0.0),
            video_end=data.get("video_end", 0.0),
            inspection_quality=data.get("inspection_quality", 0.0),
        )

        self._world.complete_inspection(completion)

        # Update inspection state to completed
        self._world.update_inspection(
            target_id=data["target_id"],
            inspection_state="completed",
        )

        # Track history
        self._completion_history.append({
            **completion.to_dict(),
            "completed_at": datetime.now(timezone.utc).isoformat(),
        })

        self._active_target = None

        logger.info(
            "Inspection completed: %s (quality=%.2f, video=%.1f-%.1fs)",
            data["target_id"],
            data.get("inspection_quality", 0),
            data.get("video_start", 0),
            data.get("video_end", 0),
        )

        return completion.to_dict()

    # ── Getters ─────────────────────────────────────────────────

    def get_current(self) -> dict:
        """Get current inspection state."""
        state = self._world.get_inspection()
        state["active"] = state.get("inspection_state") not in ("idle", "completed", None)
        return state

    def get_active_target(self) -> str | None:
        """Get the currently active inspection target ID."""
        return self._active_target

    def get_completion_history(self) -> list[dict]:
        """Get all completion events in this session."""
        return list(self._completion_history)

    def get_pending_reconstructions(self) -> list[dict]:
        """Get completions queued for reconstruction."""
        return self._world.get_completion_queue()

    def is_stale(self, threshold: float = 5.0) -> bool:
        """Check if inspection data is stale."""
        if self._last_updated == 0:
            return True
        return time.time() - self._last_updated > threshold
