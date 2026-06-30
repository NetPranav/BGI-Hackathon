"""
Structure tracking engine.

Tracks infrastructure masks across frames using class-aware association,
IoU, centroid distance, and mask overlap. This replaces the earlier
"keep last box" interpolation with stable IDs suitable for inspection memory.
"""

import logging
import time
from dataclasses import dataclass, field
from typing import Dict, List

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class StructureTrack:
    track_id: int
    structure_id: str
    class_name: str
    bbox: list[float]
    confidence: float
    mask: np.ndarray | None = None
    polygon: list[list[int]] = field(default_factory=list)
    mask_area: float = 0.0
    frames_visible: int = 1
    frames_lost: int = 0
    first_seen: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    velocity: tuple[float, float] = (0.0, 0.0)

    def center(self) -> tuple[float, float]:
        return ((self.bbox[0] + self.bbox[2]) / 2.0, (self.bbox[1] + self.bbox[3]) / 2.0)

    def to_dict(self) -> dict:
        return {
            "tracking_id": self.track_id,
            "structure_id": self.structure_id,
            "class_name": self.class_name,
            "bbox": [round(v, 1) for v in self.bbox],
            "confidence": round(self.confidence, 3),
            "tracking_confidence": round(max(0.1, self.confidence - self.frames_lost * 0.06), 3),
            "mask": self.mask,
            "polygon": self.polygon,
            "mask_area": self.mask_area,
            "frames_visible": self.frames_visible,
            "frames_lost": self.frames_lost,
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "source": "structure_tracker",
        }


class StructureTrackingEngine:
    def __init__(
        self,
        method: str = "mask_iou",
        iou_threshold: float = 0.22,
        max_lost: int = 5,
        smoothing: float = 0.68,
    ):
        self.method = method
        self.iou_threshold = iou_threshold
        self.max_lost = max_lost
        self.smoothing = smoothing
        self.active_tracks: dict[int, StructureTrack] = {}
        self.next_track_id = 1
        self._class_counters: dict[str, int] = {}

    def reset(self):
        """Clear all tracking memory when a new project/video starts."""
        self.active_tracks.clear()
        self.next_track_id = 1
        self._class_counters.clear()
        logger.info("StructureTrackingEngine memory cleared.")

    def update_with_detections(self, matched_structures: List[Dict]):
        """Associate fresh structure detections with existing tracks."""
        detections = [d for d in matched_structures if d.get("bbox") and d.get("class_name")]
        now = time.time()
        pairs = []
        for d_idx, det in enumerate(detections):
            for track_id, track in self.active_tracks.items():
                if det.get("class_name") != track.class_name:
                    continue
                score = self._association_score(det, track)
                if score >= self.iou_threshold:
                    pairs.append((score, d_idx, track_id))

        pairs.sort(reverse=True, key=lambda x: x[0])
        used_detections = set()
        used_tracks = set()

        for score, d_idx, track_id in pairs:
            if d_idx in used_detections or track_id in used_tracks:
                continue
            self._update_track(self.active_tracks[track_id], detections[d_idx], now)
            used_detections.add(d_idx)
            used_tracks.add(track_id)

        for d_idx, det in enumerate(detections):
            if d_idx not in used_detections:
                self._create_track(det, now)

        for track_id in list(self.active_tracks.keys()):
            if track_id not in used_tracks and self.active_tracks[track_id].last_seen < now:
                track = self.active_tracks[track_id]
                track.frames_lost += 1
                if track.frames_lost > self.max_lost:
                    del self.active_tracks[track_id]

    def predict_next_frame(self) -> List[Dict]:
        """Return smoothed predicted structure state for intermediate frames."""
        predicted_structures = []
        for track in list(self.active_tracks.values()):
            if track.frames_lost > self.max_lost:
                continue
            if track.frames_lost > 0:
                dx, dy = track.velocity
                track.bbox = [
                    track.bbox[0] + dx,
                    track.bbox[1] + dy,
                    track.bbox[2] + dx,
                    track.bbox[3] + dy,
                ]
                if track.polygon:
                    track.polygon = [[int(x + dx), int(y + dy)] for x, y in track.polygon]
                if track.mask is not None and (abs(dx) >= 1 or abs(dy) >= 1):
                    matrix = np.float32([[1, 0, dx], [0, 1, dy]])
                    mask_uint8 = track.mask.astype(np.uint8)
                    warped = cv2.warpAffine(mask_uint8, matrix, (track.mask.shape[1], track.mask.shape[0]))
                    track.mask = warped.astype(bool)
            predicted_structures.append(track.to_dict())
        return predicted_structures

    def _create_track(self, det: Dict, now: float):
        cls = det.get("class_name", "structure")
        structure_id = det.get("structure_id") or self._next_structure_id(cls)
        track = StructureTrack(
            track_id=self.next_track_id,
            structure_id=structure_id,
            class_name=cls,
            bbox=[float(v) for v in det["bbox"]],
            confidence=float(det.get("confidence", 0.7)),
            mask=det.get("mask"),
            polygon=det.get("polygon", []),
            mask_area=float(det.get("mask_area", 0.0)),
            first_seen=now,
            last_seen=now,
        )
        self.active_tracks[self.next_track_id] = track
        self.next_track_id += 1

    def _update_track(self, track: StructureTrack, det: Dict, now: float):
        old_center = track.center()
        new_bbox = [float(v) for v in det["bbox"]]
        new_center = ((new_bbox[0] + new_bbox[2]) / 2.0, (new_bbox[1] + new_bbox[3]) / 2.0)
        track.velocity = (
            self.smoothing * (new_center[0] - old_center[0]) + (1 - self.smoothing) * track.velocity[0],
            self.smoothing * (new_center[1] - old_center[1]) + (1 - self.smoothing) * track.velocity[1],
        )
        track.bbox = [
            self.smoothing * new_bbox[i] + (1 - self.smoothing) * track.bbox[i]
            for i in range(4)
        ]
        track.confidence = max(track.confidence * 0.85, float(det.get("confidence", track.confidence)))
        track.mask = det.get("mask", track.mask)
        track.polygon = det.get("polygon", track.polygon)
        track.mask_area = float(det.get("mask_area", track.mask_area))
        track.frames_visible += 1
        track.frames_lost = 0
        track.last_seen = now
        if not track.structure_id and det.get("structure_id"):
            track.structure_id = det["structure_id"]

    def _association_score(self, det: Dict, track: StructureTrack) -> float:
        bbox_score = self._bbox_iou(det["bbox"], track.bbox)
        mask_score = self._mask_iou(det.get("mask"), track.mask)
        center_score = self._center_score(det["bbox"], track.bbox)
        confidence = float(det.get("confidence", 0.5))
        return (bbox_score * 0.48) + (mask_score * 0.30) + (center_score * 0.17) + (confidence * 0.05)

    def _next_structure_id(self, class_name: str) -> str:
        idx = self._class_counters.get(class_name, 0) + 1
        self._class_counters[class_name] = idx
        return f"{class_name}_{idx:03d}"

    @staticmethod
    def _bbox_iou(box1, box2) -> float:
        x1 = max(float(box1[0]), float(box2[0]))
        y1 = max(float(box1[1]), float(box2[1]))
        x2 = min(float(box1[2]), float(box2[2]))
        y2 = min(float(box1[3]), float(box2[3]))
        intersection = max(0, x2 - x1) * max(0, y2 - y1)
        if intersection == 0:
            return 0.0
        area1 = max(1.0, (float(box1[2]) - float(box1[0])) * (float(box1[3]) - float(box1[1])))
        area2 = max(1.0, (float(box2[2]) - float(box2[0])) * (float(box2[3]) - float(box2[1])))
        return intersection / (area1 + area2 - intersection)

    @staticmethod
    def _mask_iou(mask1, mask2) -> float:
        if mask1 is None or mask2 is None or mask1.shape != mask2.shape:
            return 0.0
        a = mask1 > 0
        b = mask2 > 0
        inter = np.logical_and(a, b).sum()
        union = np.logical_or(a, b).sum()
        return float(inter / union) if union else 0.0

    @staticmethod
    def _center_score(box1, box2) -> float:
        c1 = ((float(box1[0]) + float(box1[2])) / 2.0, (float(box1[1]) + float(box1[3])) / 2.0)
        c2 = ((float(box2[0]) + float(box2[2])) / 2.0, (float(box2[1]) + float(box2[3])) / 2.0)
        diag = max(
            1.0,
            ((float(box2[2]) - float(box2[0])) ** 2 + (float(box2[3]) - float(box2[1])) ** 2) ** 0.5,
        )
        dist = ((c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2) ** 0.5
        return max(0.0, 1.0 - dist / diag)
