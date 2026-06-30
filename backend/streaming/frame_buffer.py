"""
Thread-safe frame buffer for the video pipeline.

The FramePacket is the UNIVERSAL FRAME OBJECT used by ALL systems.
Every frame carries synchronized telemetry and inspection snapshots
captured at the exact moment the frame was received.

Future AI phases (YOLO, SAM2, VLM) will consume this exact structure.
"""

import threading
import time
from collections import deque
from dataclasses import dataclass, field

import numpy as np


@dataclass
class FramePacket:
    """
    A single captured frame with synchronized metadata.

    This is the universal frame object — ALL future AI systems
    will receive and process this exact structure.
    """
    frame_id: int
    timestamp: float
    frame: np.ndarray
    telemetry_snapshot: dict = field(default_factory=dict)
    inspection_snapshot: dict = field(default_factory=dict)
    mission_id: str | None = None


class FrameBuffer:
    """
    Thread-safe circular buffer for video frames.
    Producers push frames; consumers read the latest or pop for inference.
    """

    def __init__(self, maxlen: int = 60):
        self._buffer: deque[FramePacket] = deque(maxlen=maxlen)
        self._lock = threading.Lock()
        self._frame_count = 0
        self._dropped_frames = 0

    def push(
        self,
        frame: np.ndarray,
        telemetry_snapshot: dict | None = None,
        inspection_snapshot: dict | None = None,
        mission_id: str | None = None,
    ) -> FramePacket:
        """Add a new frame to the buffer. Returns the created packet."""
        with self._lock:
            self._frame_count += 1

            # Track drops if buffer is full
            if len(self._buffer) == self._buffer.maxlen:
                self._dropped_frames += 1

            packet = FramePacket(
                frame_id=self._frame_count,
                timestamp=time.time(),
                frame=frame,
                telemetry_snapshot=telemetry_snapshot or {},
                inspection_snapshot=inspection_snapshot or {},
                mission_id=mission_id,
            )
            self._buffer.append(packet)
            return packet

    def get_latest(self) -> FramePacket | None:
        """Get the most recent frame without removing it."""
        with self._lock:
            if self._buffer:
                return self._buffer[-1]
            return None

    def get_for_inference(self) -> FramePacket | None:
        """Get the latest frame for AI processing (non-destructive)."""
        return self.get_latest()

    @property
    def size(self) -> int:
        with self._lock:
            return len(self._buffer)

    @property
    def total_frames(self) -> int:
        return self._frame_count

    @property
    def dropped_frames(self) -> int:
        return self._dropped_frames

    def clear(self):
        with self._lock:
            self._buffer.clear()
