"""
Mission recorder — Phase 1 Rebuilt.
Saves raw video, frames, and metadata for future reconstruction.
Writes mission state to the world model.

Mission data is CRITICAL for:
    - Future 3D reconstruction (Phase 4)
    - Gaussian splatting (Phase 4)
    - Recurring inspections (Phase 6)
"""

import json
import logging
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

from backend.config.settings import settings
from backend.world_model.core import MissionState, WorldModel

logger = logging.getLogger(__name__)


class MissionRecorder:
    """
    Records a mission's raw video, selected frames as JPEGs,
    and telemetry for later reconstruction.

    Mission folder structure:
        data/missions/mission_001/
        ├── full_recording.mp4
        ├── metadata.json
        ├── telemetry.json
        └── snapshots/
    """

    def __init__(self, world_model: WorldModel):
        self._world = world_model
        self._recording = False
        self._mission_id: str | None = None
        self._mission_dir: Path | None = None
        self._video_writer: cv2.VideoWriter | None = None
        self._frame_count = 0
        self._frame_interval = settings.mission_frame_interval
        self._video_fps = settings.mission_video_fps
        self._video_codec = settings.mission_video_codec
        self._lock = threading.Lock()
        self._telemetry_file = None

    # ── Public API ──────────────────────────────────────────────

    @property
    def is_recording(self) -> bool:
        return self._recording

    @property
    def mission_id(self) -> str | None:
        return self._mission_id

    @property
    def frame_count(self) -> int:
        return self._frame_count

    def start(self) -> dict:
        """Start a new mission recording. Returns mission metadata."""
        with self._lock:
            if self._recording:
                return {"status": "already_recording", "mission_id": self._mission_id}

            self._mission_id = str(uuid.uuid4())[:8]
            self._mission_dir = Path(settings.missions_dir) / self._mission_id
            os.makedirs(self._mission_dir / "snapshots", exist_ok=True)

            self._recording = True
            self._frame_count = 0

            # Metadata file
            meta = {
                "mission_id": self._mission_id,
                "start_time": datetime.now(timezone.utc).isoformat(),
                "inspection_state": self._world.get_inspection(),
            }
            with open(self._mission_dir / "metadata.json", "w") as f:
                json.dump(meta, f, indent=2)

            # JSONL file for per-frame telemetry
            self._telemetry_file = open(self._mission_dir / "telemetry.json", "w")

            # Update world model
            import time
            self._world.set_mission(
                mission_id=self._mission_id,
                state=MissionState.RECORDING,
                start_time=time.time(),
                frame_count=0,
            )

            logger.info("Mission recording started: %s", self._mission_id)
            return {
                "status": "recording",
                "mission_id": self._mission_id,
                "data_path": str(self._mission_dir),
            }

    def stop(self) -> dict:
        """Stop the current mission recording."""
        with self._lock:
            if not self._recording:
                return {"status": "not_recording"}

            self._recording = False

            if self._video_writer:
                self._video_writer.release()
                self._video_writer = None

            if self._telemetry_file:
                self._telemetry_file.close()
                self._telemetry_file = None

            result = {
                "status": "completed",
                "mission_id": self._mission_id,
                "frame_count": self._frame_count,
                "data_path": str(self._mission_dir),
            }

            # Update metadata
            meta_path = self._mission_dir / "metadata.json"
            if meta_path.exists():
                with open(meta_path, "r") as f:
                    meta = json.load(f)
                meta["end_time"] = datetime.now(timezone.utc).isoformat()
                meta["frame_count"] = self._frame_count
                meta["final_inspection_state"] = self._world.get_inspection()
                with open(meta_path, "w") as f:
                    json.dump(meta, f, indent=2)

            # Update world model
            self._world.set_mission(
                mission_id=None,
                state=MissionState.IDLE,
                frame_count=0,
            )

            logger.info("Mission recording stopped: %s (%d frames)",
                        self._mission_id, self._frame_count)
            self._mission_id = None
            self._mission_dir = None
            return result

    def record_frame(
        self,
        frame: np.ndarray,
        frame_number: int,
        telemetry: dict | None = None,
    ) -> str | None:
        """
        Record a frame to the mission.
        Returns the saved frame path if it was a keyframe, else None.
        """
        if not self._recording or self._mission_dir is None:
            return None

        self._frame_count += 1

        # Initialize video writer on first frame
        if self._video_writer is None:
            h, w = frame.shape[:2]
            fourcc = cv2.VideoWriter_fourcc(*self._video_codec)
            video_path = str(self._mission_dir / "full_recording.mp4")
            
            # Use CAP_MSMF on Windows to ensure native H.264 encoding works
            api_preference = cv2.CAP_MSMF if os.name == 'nt' else cv2.CAP_ANY
            
            self._video_writer = cv2.VideoWriter(
                video_path, api_preference, fourcc, self._video_fps, (w, h)
            )

        # Write every frame to video
        self._video_writer.write(frame)

        # Write telemetry
        if self._telemetry_file and telemetry:
            telem_entry = {"frame": frame_number, **telemetry}
            self._telemetry_file.write(json.dumps(telem_entry) + "\n")
            self._telemetry_file.flush()

        # Update world model frame count
        self._world.update_mission_frames(self._frame_count)

        # Save keyframe JPEG at configured interval (snapshots/)
        frame_path = None
        if self._frame_count % self._frame_interval == 0:
            filename = f"frame_{frame_number:06d}.jpg"
            filepath = self._mission_dir / "snapshots" / filename
            cv2.imwrite(str(filepath), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
            frame_path = str(filepath)

        return frame_path

    def get_status(self) -> dict:
        return {
            "recording": self._recording,
            "mission_id": self._mission_id,
            "frame_count": self._frame_count,
        }
