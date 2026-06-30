"""
OpenCV Infrastructure Detector — Phase 2
==========================================
Detects structural elements (pillars, beams, walls) and defects (cracks)
using classical computer vision techniques.

This runs ALONGSIDE YOLO (which handles people/vehicles).
No ML model needed — uses color segmentation, edge detection, and contour analysis.

Detection Strategy:
    Pillars  → Tall, narrow, concrete-colored contours with strong vertical edges
    Beams    → Wide, horizontal, concrete-colored contours
    Walls    → Large concrete-colored regions
    Cracks   → Fine, branching edge patterns on concrete surfaces
"""

import logging
import time
import uuid

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Colors for overlay rendering (BGR)
INFRA_COLORS = {
    "pillar": (255, 200, 0),     # Cyan-ish
    "beam": (180, 180, 0),       # Teal
    "wall": (200, 200, 200),     # Gray
    "pipe": (0, 200, 200),       # Yellow
    "crack": (0, 0, 255),        # Red
}

STRUCTURE_CLASSES = {"pillar", "beam", "wall", "pipe"}


class InfrastructureDetector:
    """
    OpenCV-based detector for concrete infrastructure elements.
    
    Uses a multi-stage approach:
        1. Concrete Surface Isolation (HSV color segmentation)
        2. Structural Element Classification (contour geometry)
        3. Crack Detection (Canny + morphological analysis)
    """

    def __init__(
        self,
        min_structure_area_ratio: float = 0.008,
        crack_sensitivity: float = 0.6,
        min_confidence: float = 0.52,
    ):
        """
        Args:
            min_structure_area_ratio: Minimum contour area as fraction of frame area
            crack_sensitivity: 0.0 (low) to 1.0 (high) crack detection sensitivity
        """
        self._min_area_ratio = min_structure_area_ratio
        self._crack_sensitivity = crack_sensitivity
        self._min_confidence = min_confidence
        self._inference_count = 0
        self._total_time = 0.0
        logger.info("InfrastructureDetector initialized (min_area=%.3f, crack_sens=%.1f)",
                    min_structure_area_ratio, crack_sensitivity)

    def detect(self, frame: np.ndarray, frame_id: int = 0) -> list[dict]:
        """
        Run infrastructure detection on a frame.
        
        Returns list of detection dicts compatible with YOLO output format.
        """
        t0 = time.time()
        h, w = frame.shape[:2]
        frame_area = h * w
        min_area = int(frame_area * self._min_area_ratio)
        
        detections = []
        
        # Stage 1: Detect concrete structures (pillars, beams, walls)
        structures = self._detect_structures(frame, w, h, min_area, frame_id)
        detections.extend(structures)
        
        # Stage 2: Detect cracks on concrete surfaces
        cracks = self._detect_cracks(frame, w, h, frame_id)
        detections.extend(cracks)
        
        elapsed = time.time() - t0
        self._inference_count += 1
        self._total_time += elapsed
        
        return detections

    def _detect_structures(self, frame: np.ndarray, w: int, h: int,
                           min_area: int, frame_id: int) -> list[dict]:
        """Detect pillars, beams, and walls using concrete color segmentation."""
        detections = []
        now = time.time()
        
        mask = self._build_structure_candidate_mask(frame)
        contours = self._extract_structure_contours(mask)

        for contour in contours:
            det = self._classify_structure_contour(contour, frame, mask, w, h, min_area, frame_id, now)
            if det:
                detections.append(det)

        return self._suppress_overlaps(detections)

    def _build_structure_candidate_mask(self, frame: np.ndarray) -> np.ndarray:
        """Create a high-recall candidate mask for concrete/metal infrastructure."""
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Concrete/painted walls: low saturation, controlled brightness.
        concrete = cv2.inRange(hsv, np.array([0, 0, 45]), np.array([180, 85, 245]))
        warm_concrete = cv2.inRange(hsv, np.array([8, 18, 60]), np.array([42, 110, 245]))

        # Metal pipes/beams: low color cast in LAB and mid/high luminance.
        l_chan, a_chan, b_chan = cv2.split(lab)
        neutral_a = cv2.inRange(a_chan, 112, 145)
        neutral_b = cv2.inRange(b_chan, 112, 155)
        luminance = cv2.inRange(l_chan, 55, 245)
        neutral_material = cv2.bitwise_and(cv2.bitwise_and(neutral_a, neutral_b), luminance)

        # Strong linear edges help recover dark industrial pipes/beams.
        edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 50, 140)
        vertical = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 35)))
        horizontal = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (35, 5)))

        mask = cv2.bitwise_or(concrete, warm_concrete)
        mask = cv2.bitwise_or(mask, neutral_material)
        mask = cv2.bitwise_or(mask, vertical)
        mask = cv2.bitwise_or(mask, horizontal)

        h, w = gray.shape
        close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(11, w // 80), max(11, h // 80)))
        open_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_kernel, iterations=2)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, open_kernel, iterations=1)
        mask = cv2.medianBlur(mask, 5)
        return mask

    def _extract_structure_contours(self, mask: np.ndarray) -> list[np.ndarray]:
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        return sorted(contours, key=cv2.contourArea, reverse=True)

    def _classify_structure_contour(
        self,
        contour: np.ndarray,
        frame: np.ndarray,
        candidate_mask: np.ndarray,
        w: int,
        h: int,
        min_area: int,
        frame_id: int,
        now: float,
    ) -> dict | None:
        area = cv2.contourArea(contour)
        if area < min_area:
            return None

        bx, by, bw, bh = cv2.boundingRect(contour)
        if bw <= 8 or bh <= 8:
            return None

        rect_area = bw * bh
        aspect = bw / bh
        fill = area / rect_area if rect_area else 0.0
        area_ratio = area / (w * h)
        extent_h = bh / h
        extent_w = bw / w

        structure_mask = self._refine_instance_mask(frame, candidate_mask, contour, (bx, by, bw, bh))
        polygon = self._mask_to_polygon(structure_mask)
        if len(polygon) < 3:
            return None

        cls, confidence = self._classify_geometry(
            aspect=aspect,
            fill=fill,
            area_ratio=area_ratio,
            extent_h=extent_h,
            extent_w=extent_w,
            bbox=(bx, by, bw, bh),
            mask=structure_mask,
        )
        if not cls or confidence < self._min_confidence:
            return None

        mask_area = float(np.sum(structure_mask > 0))
        return {
            "detection_id": str(uuid.uuid4())[:8],
            "structure_id": None,
            "class_name": cls,
            "confidence": round(confidence, 3),
            "bbox": [round(bx, 1), round(by, 1), round(bx + bw, 1), round(by + bh, 1)],
            "timestamp": now,
            "frame_id": frame_id,
            "severity": None,
            "color": INFRA_COLORS.get(cls, (200, 200, 200)),
            "source": "opencv_infra_v2",
            "mask": structure_mask,
            "mask_area": mask_area,
            "polygon": polygon,
            "quality": {
                "fill_ratio": round(fill, 3),
                "area_ratio": round(area_ratio, 4),
                "aspect_ratio": round(aspect, 3),
            },
        }

    def _refine_instance_mask(
        self,
        frame: np.ndarray,
        candidate_mask: np.ndarray,
        contour: np.ndarray,
        bbox: tuple[int, int, int, int],
    ) -> np.ndarray:
        bx, by, bw, bh = bbox
        instance = np.zeros(candidate_mask.shape, dtype=np.uint8)
        cv2.drawContours(instance, [contour], -1, 255, -1)
        instance = cv2.bitwise_and(instance, candidate_mask)

        # GrabCut improves edges when the bounding box has enough context.
        if bw > 20 and bh > 20:
            margin_x = max(4, int(bw * 0.04))
            margin_y = max(4, int(bh * 0.04))
            x = max(0, bx - margin_x)
            y = max(0, by - margin_y)
            x2 = min(frame.shape[1] - 1, bx + bw + margin_x)
            y2 = min(frame.shape[0] - 1, by + bh + margin_y)
            rect = (x, y, max(1, x2 - x), max(1, y2 - y))
            try:
                gc_mask = np.where(instance > 0, cv2.GC_PR_FGD, cv2.GC_PR_BGD).astype("uint8")
                bgd = np.zeros((1, 65), np.float64)
                fgd = np.zeros((1, 65), np.float64)
                cv2.grabCut(frame, gc_mask, rect, bgd, fgd, 2, cv2.GC_INIT_WITH_MASK)
                instance = np.where((gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD), 255, 0).astype("uint8")
            except cv2.error:
                pass

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        instance = cv2.morphologyEx(instance, cv2.MORPH_CLOSE, kernel, iterations=2)
        instance = cv2.morphologyEx(instance, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
        return instance

    def _mask_to_polygon(self, mask: np.ndarray) -> list[list[int]]:
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return []
        contour = max(contours, key=cv2.contourArea)
        epsilon = max(2.0, 0.008 * cv2.arcLength(contour, True))
        approx = cv2.approxPolyDP(contour, epsilon, True)
        return [[int(pt[0][0]), int(pt[0][1])] for pt in approx]

    def _classify_geometry(
        self,
        aspect: float,
        fill: float,
        area_ratio: float,
        extent_h: float,
        extent_w: float,
        bbox: tuple[int, int, int, int],
        mask: np.ndarray,
    ) -> tuple[str | None, float]:
        bx, by, bw, bh = bbox
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contour = max(contours, key=cv2.contourArea) if contours else None
        rectangularity = fill
        angle_score = 0.5
        if contour is not None and len(contour) >= 5:
            (_, _), (_, _), angle = cv2.minAreaRect(contour)
            angle = abs(angle)
            angle_score = max(0.0, 1.0 - min(abs(angle), abs(90 - angle)) / 45.0)

        if aspect < 0.72 and extent_h > 0.22 and fill > 0.22:
            confidence = 0.48 + min(extent_h, 1.0) * 0.28 + min(1.0 - aspect, 1.0) * 0.2 + rectangularity * 0.12
            return "pillar", min(0.97, confidence)

        if aspect > 2.2 and extent_w > 0.18 and fill > 0.20:
            confidence = 0.48 + min(extent_w, 1.0) * 0.28 + min(aspect / 8.0, 0.25) + angle_score * 0.08
            return "beam", min(0.95, confidence)

        # Pipes tend to be long, thin, and less filled than beams due highlights/gaps.
        if (aspect > 3.0 or aspect < 0.34) and fill < 0.45 and area_ratio > 0.002:
            confidence = 0.56 + min(max(aspect, 1 / max(aspect, 0.01)) / 10.0, 0.22) + angle_score * 0.12
            return "pipe", min(0.93, confidence)

        if area_ratio > 0.035 and 0.25 < aspect < 4.2 and fill > 0.28:
            confidence = 0.50 + min(area_ratio * 2.5, 0.30) + min(fill, 0.6) * 0.20
            return "wall", min(0.92, confidence)

        return None, 0.0

    def _suppress_overlaps(self, detections: list[dict]) -> list[dict]:
        detections = sorted(detections, key=lambda d: d.get("confidence", 0), reverse=True)
        kept = []
        for det in detections:
            if all(self._bbox_iou(det["bbox"], other["bbox"]) < 0.55 for other in kept):
                kept.append(det)
        return kept

    @staticmethod
    def _bbox_iou(box_a: list[float], box_b: list[float]) -> float:
        ax1, ay1, ax2, ay2 = box_a
        bx1, by1, bx2, by2 = box_b
        ix1, iy1 = max(ax1, bx1), max(ay1, by1)
        ix2, iy2 = min(ax2, bx2), min(ay2, by2)
        inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
        if inter == 0:
            return 0.0
        area_a = max(1, (ax2 - ax1) * (ay2 - ay1))
        area_b = max(1, (bx2 - bx1) * (by2 - by1))
        return inter / (area_a + area_b - inter)

    def _detect_cracks(self, frame: np.ndarray, w: int, h: int,
                       frame_id: int) -> list[dict]:
        """Detect cracks using edge detection and morphological analysis."""
        detections = []
        now = time.time()
        
        # Convert to grayscale
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Apply CLAHE for better contrast on concrete
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        
        # Gaussian blur to reduce noise
        blurred = cv2.GaussianBlur(enhanced, (5, 5), 0)
        
        # Canny edge detection — tuned for crack-like features
        low_thresh = int(30 + (1.0 - self._crack_sensitivity) * 50)
        high_thresh = int(80 + (1.0 - self._crack_sensitivity) * 100)
        edges = cv2.Canny(blurred, low_thresh, high_thresh)
        
        # Morphological operations to connect crack fragments
        # Use a thin, elongated kernel that favors crack-like structures
        kernel_h = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 1))
        kernel_v = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 7))
        
        dilated_h = cv2.dilate(edges, kernel_h, iterations=1)
        dilated_v = cv2.dilate(edges, kernel_v, iterations=1)
        crack_mask = cv2.bitwise_or(dilated_h, dilated_v)
        
        # Remove thick edges (not cracks) by filtering thin structures
        kernel_thick = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        thick_removed = cv2.morphologyEx(crack_mask, cv2.MORPH_OPEN, kernel_thick)
        crack_candidates = cv2.subtract(crack_mask, thick_removed)
        
        # Clean up
        kernel_clean = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        crack_candidates = cv2.morphologyEx(crack_candidates, cv2.MORPH_CLOSE, kernel_clean)
        
        # Find connected components
        contours, _ = cv2.findContours(crack_candidates, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        min_crack_area = w * h * 0.001  # At least 0.1% of frame
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < min_crack_area:
                continue
            
            bx, by, bw, bh = cv2.boundingRect(contour)
            
            # Cracks are thin and elongated
            perimeter = cv2.arcLength(contour, True)
            if perimeter == 0:
                continue
            
            circularity = 4 * 3.14159 * area / (perimeter * perimeter)
            aspect = max(bw, bh) / (min(bw, bh) + 1)
            
            # Cracks have LOW circularity (they're elongated) and HIGH aspect ratio
            if circularity < 0.3 and aspect > 2.0:
                # Confidence based on how "crack-like" it is
                confidence = min(0.90, 0.4 + (1.0 - circularity) * 0.3 + min(aspect * 0.02, 0.2))
                
                severity = "severe" if area > w * h * 0.005 else "moderate" if area > w * h * 0.002 else "minor"
                
                detections.append({
                    "detection_id": str(uuid.uuid4())[:8],
                    "class_name": "crack",
                    "confidence": round(confidence, 3),
                    "bbox": [round(bx, 1), round(by, 1), round(bx + bw, 1), round(by + bh, 1)],
                    "timestamp": now,
                    "frame_id": frame_id,
                    "severity": severity,
                    "color": INFRA_COLORS["crack"],
                    "source": "opencv_infra",
                })
        
        return detections

    @property
    def avg_inference_ms(self) -> float:
        if self._inference_count == 0:
            return 0.0
        return (self._total_time / self._inference_count) * 1000
