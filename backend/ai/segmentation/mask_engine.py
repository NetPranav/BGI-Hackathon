"""
Contour-Based Mask Engine — Phase 2
Lightweight segmentation using OpenCV adaptive thresholding.
"""

import logging
import cv2
import numpy as np

logger = logging.getLogger(__name__)

class MaskEngine:
    def __init__(self, method: str = "contour"):
        self._method = method
        logger.info("MaskEngine initialized (method=%s)", method)

    def generate_mask(self, frame: np.ndarray, bbox: list[float],
                      class_name: str, issue_id: str = "") -> dict | None:
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        if x2 - x1 < 5 or y2 - y1 < 5:
            return None
        roi = frame[y1:y2, x1:x2]
        try:
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY) if len(roi.shape) == 3 else roi
            thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                           cv2.THRESH_BINARY_INV, 11, 2)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
            thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel, iterations=2)
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if not contours:
                return None
            largest = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest)
            if area < 20:
                return None
            epsilon = 0.02 * cv2.arcLength(largest, True)
            approx = cv2.approxPolyDP(largest, epsilon, True)
            polygon = [[int(p[0][0] + x1), int(p[0][1] + y1)] for p in approx]
            return {"issue_id": issue_id, "area": float(area), "polygon": polygon,
                    "bbox": [x1, y1, x2, y2], "class_name": class_name}
        except Exception as e:
            logger.warning("Mask generation failed: %s", e)
            return None

    def batch_generate(self, frame: np.ndarray, detections: list[dict]) -> list[dict]:
        from backend.ai.detectors.yolo_engine import DEFECT_CLASSES
        masks = []
        for det in detections:
            if det["class_name"] not in DEFECT_CLASSES:
                continue
            mask = self.generate_mask(frame, det["bbox"], det["class_name"],
                                      issue_id=det.get("issue_id", det.get("detection_id", "")))
            if mask:
                masks.append(mask)
        return masks
