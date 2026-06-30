"""
IoU-Based Issue Tracker — Phase 2
===================================
Maintains persistent tracking IDs across frames using IoU matching.
Lightweight alternative to ByteTrack/DeepSORT that works well
for infrastructure inspection where objects move slowly.
"""

import logging
import time
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class TrackedObject:
    """A single tracked issue across frames."""
    tracking_id: int
    class_name: str
    bbox: list[float]
    confidence: float
    frames_visible: int = 1
    frames_lost: int = 0
    first_seen: float = 0.0
    last_seen: float = 0.0
    confirmed: bool = False       # True after min_hits frames
    issue_id: str = ""            # e.g. "crack_001"

    def to_dict(self) -> dict:
        return {
            "tracking_id": self.tracking_id,
            "issue_id": self.issue_id,
            "class_name": self.class_name,
            "bbox": self.bbox,
            "confidence": round(self.confidence, 3),
            "frames_visible": self.frames_visible,
            "frames_lost": self.frames_lost,
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "confirmed": self.confirmed,
        }


def _iou(box_a: list[float], box_b: list[float]) -> float:
    """Compute Intersection over Union between two [x1, y1, x2, y2] boxes."""
    x1 = max(box_a[0], box_b[0])
    y1 = max(box_a[1], box_b[1])
    x2 = min(box_a[2], box_b[2])
    y2 = min(box_a[3], box_b[3])
    intersection = max(0, x2 - x1) * max(0, y2 - y1)
    if intersection == 0:
        return 0.0
    area_a = (box_a[2] - box_a[0]) * (box_a[3] - box_a[1])
    area_b = (box_b[2] - box_b[0]) * (box_b[3] - box_b[1])
    union = area_a + area_b - intersection
    return intersection / union if union > 0 else 0.0


class IssueTracker:
    """
    Maintains persistent tracking IDs for detected issues.

    Algorithm:
        1. For each new detection, compute IoU with all active tracks.
        2. Match detections to tracks greedily (highest IoU first).
        3. Unmatched detections become new tracks.
        4. Unmatched tracks increment lost counter; drop after max_lost frames.
    """

    def __init__(
        self,
        iou_threshold: float = 0.3,
        max_lost: int = 30,
        min_hits: int = 3,
    ):
        self._iou_threshold = iou_threshold
        self._max_lost = max_lost
        self._min_hits = min_hits
        self._tracks: dict[int, TrackedObject] = {}
        self._next_id = 1
        self._class_counters: dict[str, int] = {}

    def reset(self):
        """Clear all active tracks and counters for a new mission."""
        self._tracks.clear()
        self._next_id = 1
        self._class_counters.clear()
        logger.info("IssueTracker state cleared.")

    def _generate_issue_id(self, class_name: str) -> str:
        count = self._class_counters.get(class_name, 0) + 1
        self._class_counters[class_name] = count
        return f"{class_name}_{count:03d}"

    def update(self, detections: list[dict]) -> list[dict]:
        """
        Update tracks with new detections.

        Returns list of tracked issue dicts with persistent tracking_id.
        """
        now = time.time()
        matched_track_ids = set()
        matched_det_ids = set()
        results = []

        # Build IoU matrix (detection_idx, track_id, iou)
        pairs = []
        for d_idx, det in enumerate(detections):
            for t_id, track in self._tracks.items():
                iou = _iou(det["bbox"], track.bbox)
                if iou >= self._iou_threshold and det["class_name"] == track.class_name:
                    pairs.append((d_idx, t_id, iou))

        # Sort by IoU descending — greedy matching
        pairs.sort(key=lambda x: x[2], reverse=True)

        for d_idx, t_id, iou in pairs:
            if d_idx in matched_det_ids or t_id in matched_track_ids:
                continue
            matched_det_ids.add(d_idx)
            matched_track_ids.add(t_id)

            # Update existing track
            track = self._tracks[t_id]
            det = detections[d_idx]
            track.bbox = det["bbox"]
            track.confidence = det["confidence"]
            track.frames_visible += 1
            track.frames_lost = 0
            track.last_seen = now
            if not track.confirmed and track.frames_visible >= self._min_hits:
                track.confirmed = True

        # Build det_idx → track_id mapping from primary matches for output phase
        det_to_track_id: dict[int, int] = {}
        for d_idx, t_id, _iou_val in pairs:
            if d_idx in matched_det_ids and t_id in matched_track_ids:
                if d_idx not in det_to_track_id:
                    det_to_track_id[d_idx] = t_id

        # Fallback matching for fast movement / scene cuts
        unmatched_dets = [i for i in range(len(detections)) if i not in matched_det_ids]
        unmatched_tracks = [t_id for t_id in self._tracks.keys() if t_id not in matched_track_ids]

        if unmatched_dets and unmatched_tracks:
            fallback_pairs = []
            for d_idx in unmatched_dets:
                det = detections[d_idx]
                for t_id in unmatched_tracks:
                    track = self._tracks[t_id]
                    if det["class_name"] == track.class_name:
                        cx1 = (det["bbox"][0] + det["bbox"][2]) / 2
                        cy1 = (det["bbox"][1] + det["bbox"][3]) / 2
                        cx2 = (track.bbox[0] + track.bbox[2]) / 2
                        cy2 = (track.bbox[1] + track.bbox[3]) / 2
                        dist = ((cx1 - cx2) ** 2 + (cy1 - cy2) ** 2) ** 0.5
                        fallback_pairs.append((d_idx, t_id, dist))
            
            fallback_pairs.sort(key=lambda x: x[2])
            # Cap fallback distance to 15% of frame diagonal (~220px on 1280x720)
            max_fallback_dist = 220.0
            for d_idx, t_id, dist in fallback_pairs:
                if d_idx in matched_det_ids or t_id in matched_track_ids:
                    continue
                if dist < max_fallback_dist:
                    matched_det_ids.add(d_idx)
                    matched_track_ids.add(t_id)
                    det_to_track_id[d_idx] = t_id
                    track = self._tracks[t_id]
                    det = detections[d_idx]
                    track.bbox = det["bbox"]
                    track.confidence = det["confidence"]
                    track.frames_visible += 1
                    track.frames_lost = 0
                    track.last_seen = now
                    if not track.confirmed and track.frames_visible >= self._min_hits:
                        track.confirmed = True

        # Create new tracks for unmatched detections
        for d_idx, det in enumerate(detections):
            if d_idx in matched_det_ids:
                continue
            t_id = self._next_id
            self._next_id += 1
            issue_id = self._generate_issue_id(det["class_name"])

            track = TrackedObject(
                tracking_id=t_id,
                class_name=det["class_name"],
                bbox=det["bbox"],
                confidence=det["confidence"],
                first_seen=now,
                last_seen=now,
                issue_id=issue_id,
            )
            self._tracks[t_id] = track

        # Increment lost counter for unmatched tracks
        for t_id, track in list(self._tracks.items()):
            if t_id not in matched_track_ids:
                track.frames_lost += 1
                if track.frames_lost > self._max_lost:
                    del self._tracks[t_id]

        # Build output: merge detection data with tracking info
        # Use the det_to_track_id mapping from the matching phase — NOT a re-scan
        for d_idx, det in enumerate(detections):
            matched_t_id = det_to_track_id.get(d_idx)
            track = self._tracks.get(matched_t_id) if matched_t_id is not None else None

            if not track:
                # Unmatched detection — find its newly-created track by bbox identity
                for t in self._tracks.values():
                    if t.bbox == det["bbox"] and t.class_name == det["class_name"] and t.frames_visible == 1:
                        track = t
                        break

            if track:
                results.append({
                    **det,
                    "tracking_id": track.tracking_id,
                    "issue_id": track.issue_id,
                    "frames_visible": track.frames_visible,
                    "confirmed": track.confirmed,
                })
            else:
                results.append({**det, "tracking_id": -1, "issue_id": "", "frames_visible": 1, "confirmed": False})

        return results

    def get_active_tracks(self) -> list[dict]:
        return [t.to_dict() for t in self._tracks.values() if t.frames_lost == 0]

    def get_confirmed_tracks(self) -> list[dict]:
        return [t.to_dict() for t in self._tracks.values() if t.confirmed]

    @property
    def track_count(self) -> int:
        return len(self._tracks)
