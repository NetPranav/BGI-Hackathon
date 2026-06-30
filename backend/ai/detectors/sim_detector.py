"""
Simulated Infrastructure Detector — Phase 2.1
================================================
Generates STABLE infrastructure structure detections (pillar, wall, beam, pipe)
for hackathon demo purposes. Does NOT generate fake defects (crack/rust/leakage)
since those caused false positives.

In production, these would come from a custom YOLO model trained on infrastructure.
YOLO COCO handles person/vehicle detection (real).
This handles infrastructure overlay (demo).
"""

import math
import random
import time
import uuid

import numpy as np


# Stable structure placements relative to frame
# These represent persistent structures that don't jump around
_STRUCTURE_TEMPLATES = [
    {
        "class_name": "pillar",
        "issue_id": "pillar_001",
        "base_conf": 0.88,
        # Position as fraction of frame: (cx_frac, cy_frac, w_frac, h_frac)
        "region": (0.35, 0.55, 0.12, 0.45),
    },
    {
        "class_name": "pillar",
        "issue_id": "pillar_002",
        "base_conf": 0.82,
        "region": (0.65, 0.50, 0.10, 0.50),
    },
    {
        "class_name": "wall",
        "issue_id": "wall_001",
        "base_conf": 0.90,
        "region": (0.50, 0.40, 0.55, 0.35),
    },
    {
        "class_name": "beam",
        "issue_id": "beam_001",
        "base_conf": 0.85,
        "region": (0.50, 0.18, 0.70, 0.06),
    },
]

# Colors matching yolo_engine
_SIM_COLORS = {
    "pillar": (255, 200, 0),
    "wall": (200, 200, 200),
    "beam": (180, 180, 0),
    "pipe": (0, 200, 200),
}


class SimulatedDefectDetector:
    """
    Generates stable infrastructure detections for demo.
    
    Key design decisions:
    - Only generates INFRASTRUCTURE (pillar, wall, beam, pipe)
    - Does NOT generate defects (crack, rust, leakage) — those were false positives
    - Positions are STABLE with very slight jitter (not wildly moving)
    - Always generates detections (not every 3rd frame) for consistent tracking
    """

    def __init__(self, frame_width: int = 1280, frame_height: int = 720):
        self._width = frame_width
        self._height = frame_height
        self._frame_counter = 0
        self._initialized = False
        # Stable positions for each structure (computed once from frame size)
        self._positions: list[dict] = []

    def _initialize_positions(self, w: int, h: int):
        """Compute stable pixel positions from fractional regions."""
        self._positions = []
        for tmpl in _STRUCTURE_TEMPLATES:
            cx_f, cy_f, w_f, h_f = tmpl["region"]
            bw = w * w_f
            bh = h * h_f
            cx = w * cx_f
            cy = h * cy_f
            self._positions.append({
                "class_name": tmpl["class_name"],
                "issue_id": tmpl["issue_id"],
                "base_conf": tmpl["base_conf"],
                "cx": cx, "cy": cy, "bw": bw, "bh": bh,
            })
        self._initialized = True

    def detect(self, frame: np.ndarray, frame_id: int = 0) -> list[dict]:
        """Generate stable infrastructure detections."""
        self._frame_counter += 1
        h, w = frame.shape[:2]

        if not self._initialized or self._width != w or self._height != h:
            self._width = w
            self._height = h
            self._initialize_positions(w, h)

        now = time.time()
        detections = []

        for pos in self._positions:
            # Very slight jitter (1-2 pixels) to simulate natural tracking
            jx = random.uniform(-2, 2)
            jy = random.uniform(-2, 2)

            cx = pos["cx"] + jx
            cy = pos["cy"] + jy
            bw = pos["bw"]
            bh = pos["bh"]

            x1 = max(0, cx - bw / 2)
            y1 = max(0, cy - bh / 2)
            x2 = min(w, cx + bw / 2)
            y2 = min(h, cy + bh / 2)

            # Stable confidence with tiny fluctuation
            conf = pos["base_conf"] + random.uniform(-0.03, 0.03)
            conf = max(0.6, min(0.99, conf))

            detections.append({
                "detection_id": pos["issue_id"],
                "class_name": pos["class_name"],
                "confidence": round(conf, 3),
                "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                "timestamp": now,
                "frame_id": frame_id,
                "severity": None,
                "color": _SIM_COLORS.get(pos["class_name"], (200, 200, 200)),
                "simulated": True,
            })

        return detections
