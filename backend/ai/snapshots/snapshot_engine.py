"""
Snapshot Engine — Phase 2
Automatically captures evidence snapshots when significant detections occur.
Saves: annotated image + metadata JSON + telemetry snapshot.
"""
import json
import logging
import os
import time
import cv2
import numpy as np
logger = logging.getLogger(__name__)

class SnapshotEngine:
    def __init__(self, base_dir: str, confidence_threshold: float = 0.65,
                 cooldown: int = 10):
        self._base_dir = base_dir
        self._threshold = confidence_threshold
        self._cooldown = cooldown
        self._last_snap: dict[str, float] = {}
        self._snap_count = 0
        os.makedirs(base_dir, exist_ok=True)
        logger.info("SnapshotEngine initialized (dir=%s)", base_dir)

    def process(self, frame: np.ndarray, detections: list[dict],
                telemetry: dict, mission_id: str | None = None):
        """Check detections and save snapshots for CONFIRMED significant finds."""
        trigger_classes = {"crack", "rust", "leakage", "no_helmet"}
        now = time.time()
        for det in detections:
            # Only snapshot confirmed tracked issues
            if not det.get("confirmed", False):
                continue
            cls = det.get("class_name", "")
            if cls not in trigger_classes:
                continue
            if det.get("confidence", 0) < self._threshold:
                continue
            iid = det.get("issue_id", det.get("detection_id", ""))
            last = self._last_snap.get(iid, 0)
            if now - last < self._cooldown:
                continue
            self._save_snapshot(frame, det, telemetry, mission_id)
            self._last_snap[iid] = now

    def _save_snapshot(self, frame, det, telemetry, mission_id):
        self._snap_count += 1
        cls = det["class_name"]
        iid = det.get("issue_id", f"{cls}_{self._snap_count}")
        # Determine directory
        if mission_id:
            snap_dir = os.path.join(self._base_dir, mission_id, "snapshots")
        else:
            snap_dir = os.path.join(self._base_dir, "snapshots")
        os.makedirs(snap_dir, exist_ok=True)
        base = f"{iid}_{self._snap_count}"
        
        # Save full image
        img_path = os.path.join(snap_dir, f"{base}.jpg")
        cv2.imwrite(img_path, frame)
        
        # Calculate and save zoomed crop
        crop_path = None
        bbox = det.get("bbox")
        if bbox and len(bbox) == 4:
            x1, y1, x2, y2 = map(int, bbox)
            h, w = frame.shape[:2]
            
            # 10% padding
            pad_w = int((x2 - x1) * 0.1)
            pad_h = int((y2 - y1) * 0.1)
            
            cx1 = max(0, x1 - pad_w)
            cy1 = max(0, y1 - pad_h)
            cx2 = min(w, x2 + pad_w)
            cy2 = min(h, y2 + pad_h)
            
            crop = frame[cy1:cy2, cx1:cx2]
            if crop.size > 0:
                c_path = os.path.join(snap_dir, f"{base}_crop.jpg")
                cv2.imwrite(c_path, crop)
                crop_path = c_path

        # Save metadata
        meta = {"issue_id": iid, "class_name": cls,
                "confidence": det.get("confidence"), "bbox": bbox,
                "severity": det.get("severity"), "telemetry": telemetry,
                "timestamp": time.time(), "mission_id": mission_id,
                "crop_path": crop_path}
        meta_path = os.path.join(snap_dir, f"{base}.json")
        with open(meta_path, "w") as f:
            json.dump(meta, f, indent=2)
            
        logger.info("Snapshot saved: %s (crop: %s) (class=%s, conf=%.2f)",
                     img_path, bool(crop_path), cls, det.get("confidence", 0))

        # Enqueue the zoomed-out image for detailed NIM severity analysis
        from backend.ai.evaluation.eval_queue import eval_queue, EvalTask
        eval_queue.enqueue(EvalTask(
            image_path=img_path,
            class_name=cls,
            metadata_path=meta_path
        ))
