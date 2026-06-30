"""
YOLOv8 Detection Engine — Phase 2
===================================
Centralized detection engine with modular class registry.
Runs on GPU (CUDA) for real-time inference on the RTX 4060.

CLASS REGISTRY:
    Infrastructure: pillar, wall, beam, pipe
    Defects:        crack, rust, leakage
    Safety:         person, helmet, no_helmet

The COCO-pretrained model handles person/vehicle detection.
A custom model can be dropped in for infrastructure classes.
"""

import logging
import time
import uuid
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

# ── Unified Class Registry ──────────────────────────────────────
# Maps our unified class names to COCO class IDs (for pretrained model)
# When a custom model is used, this mapping is updated automatically.
INFRASTRUCTURE_CLASSES = {"pillar", "wall", "beam", "pipe"}
DEFECT_CLASSES = {"crack", "rust", "leakage"}
SAFETY_CLASSES = {"person", "helmet", "no_helmet"}
ALL_CLASSES = INFRASTRUCTURE_CLASSES | DEFECT_CLASSES | SAFETY_CLASSES

# COCO class ID → our class name (subset we care about)
COCO_CLASS_MAP = {
    0: "person",
    2: "car",
    5: "bus",
    7: "truck",
}

# Severity mapping for defect classes
SEVERITY_MAP = {
    "crack": lambda conf: "severe" if conf > 0.75 else "moderate" if conf > 0.5 else "minor",
    "rust": lambda conf: "severe" if conf > 0.7 else "moderate" if conf > 0.45 else "minor",
    "leakage": lambda conf: "severe" if conf > 0.6 else "moderate",
}

# Colors for overlay rendering (BGR)
CLASS_COLORS = {
    "person": (0, 255, 0),
    "helmet": (0, 200, 0),
    "no_helmet": (0, 0, 255),
    "crack": (0, 0, 255),
    "rust": (0, 140, 255),
    "leakage": (255, 100, 0),
    "pillar": (255, 200, 0),
    "wall": (200, 200, 200),
    "beam": (180, 180, 0),
    "pipe": (0, 200, 200),
    "car": (100, 100, 100),
    "bus": (100, 100, 100),
    "truck": (100, 100, 100),
}


class DetectionEngine:
    """
    YOLOv8 detection engine with GPU acceleration.

    Usage:
        engine = DetectionEngine(model_path, confidence=0.35, device="cuda:0")
        detections = engine.detect(frame, frame_id=42)
    """

    def __init__(
        self,
        model_path: str,
        confidence: float = 0.35,
        iou_threshold: float = 0.45,
        max_detections: int = 50,
        device: str = "cuda:0",
    ):
        self._model_path = model_path
        self._confidence = confidence
        self._iou_threshold = iou_threshold
        self._max_detections = max_detections
        self._device = device
        self._model = None
        self._loaded = False
        self._custom_class_map: dict[int, str] | None = None
        self._inference_count = 0
        self._total_time = 0.0

    def load(self):
        """Lazy-load the YOLO model onto GPU."""
        if self._loaded:
            return
        from ultralytics import YOLO
        logger.info("Loading YOLO model: %s → %s", self._model_path, self._device)
        if not Path(self._model_path).exists():
            logger.error("YOLO model not found: %s", self._model_path)
            return
        self._model = YOLO(self._model_path)
        self._model.to(self._device)
        logger.info("YOLO model loaded (%d classes, device=%s)",
                     len(self._model.names), self._device)
        # Build class map from model
        self._build_class_map()
        self._loaded = True

    def _build_class_map(self):
        """Build mapping from model class IDs to our unified class names."""
        if self._model is None:
            return
        model_names = self._model.names  # {0: 'person', 1: 'bicycle', ...}
        # Check if this is a custom model (has our classes)
        model_class_set = set(model_names.values())
        has_custom = bool(model_class_set & (DEFECT_CLASSES | INFRASTRUCTURE_CLASSES))
        if has_custom:
            # Custom model — direct mapping
            self._custom_class_map = {}
            for cid, name in model_names.items():
                name_lower = str(name).lower()
                if name_lower in ALL_CLASSES:
                    self._custom_class_map[cid] = name_lower
                elif name_lower in ["0", "1", "2", "cracks", "damage"]:
                    self._custom_class_map[cid] = "crack"
                else:
                    self._custom_class_map[cid] = name_lower
            logger.info("Custom model detected — mapped %d classes", len(self._custom_class_map))
        else:
            # COCO model — use our subset map
            self._custom_class_map = None
            logger.info("COCO model — using standard class map")

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    @property
    def avg_inference_ms(self) -> float:
        if self._inference_count == 0:
            return 0.0
        return (self._total_time / self._inference_count) * 1000

    def detect(self, frame: np.ndarray, frame_id: int = 0, structure_masks: list[dict] = None) -> list[dict]:
        """
        Run detection on a frame. If structure_masks are provided, 
        defects will only be detected within those masked regions.

        Returns list of detection dicts:
            {detection_id, class_name, confidence, bbox, timestamp, frame_id, severity, color}
        """
        if not self._loaded or self._model is None:
            return []

        t0 = time.time()
        
        import cv2
        # If we have structure masks, apply them so YOLO only sees the structures
        inference_frame = frame
        if structure_masks:
            combined_mask = np.zeros(frame.shape[:2], dtype=np.uint8)
            for struct in structure_masks:
                if "mask" in struct:
                    # Combine all structure masks
                    combined_mask = cv2.bitwise_or(combined_mask, struct["mask"])
            
            # If there's at least some structure, mask the frame
            if np.sum(combined_mask) > 0:
                inference_frame = cv2.bitwise_and(frame, frame, mask=combined_mask)
            else:
                # No structures found, don't waste time looking for defects
                return []

        results = self._model.predict(
            inference_frame,
            conf=self._confidence,
            iou=self._iou_threshold,
            max_det=self._max_detections,
            verbose=False,
        )

        detections = []
        now = time.time()
        class_map = self._custom_class_map or COCO_CLASS_MAP

        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
            for i in range(len(boxes)):
                cls_id = int(boxes.cls[i].item())
                class_name = class_map.get(cls_id)
                if class_name is None:
                    continue

                conf = float(boxes.conf[i].item())
                x1, y1, x2, y2 = boxes.xyxy[i].tolist()

                # Filter out dark shadows that are falsely detected as cracks
                if class_name in ["crack", "defect"]:
                    crop = frame[int(y1):int(y2), int(x1):int(x2)]
                    if crop.size > 0:
                        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
                        # Value channel represents brightness (0-255)
                        avg_brightness = np.mean(hsv[:,:,2])
                        # If average brightness is too low, it's just a shadow
                        if avg_brightness < 40:
                            continue

                severity = None
                if class_name in SEVERITY_MAP:
                    severity = SEVERITY_MAP[class_name](conf)

                detections.append({
                    "detection_id": str(uuid.uuid4())[:8],
                    "class_name": class_name,
                    "confidence": round(conf, 3),
                    "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                    "timestamp": now,
                    "frame_id": frame_id,
                    "severity": severity,
                    "color": CLASS_COLORS.get(class_name, (200, 200, 200)),
                })

        elapsed = time.time() - t0
        self._inference_count += 1
        self._total_time += elapsed

        return detections

    def get_status(self) -> dict:
        return {
            "loaded": self._loaded,
            "model_path": self._model_path,
            "device": self._device,
            "inference_count": self._inference_count,
            "avg_inference_ms": round(self.avg_inference_ms, 1),
            "custom_model": self._custom_class_map is not None,
        }
