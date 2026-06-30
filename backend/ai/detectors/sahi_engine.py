"""
SAHI Slicing Aided Hyper Inference Engine
=========================================
Replaces the manual tiled inference engine with the industry-standard SAHI library.
Splits high-resolution infrastructure crops into overlapping tiles, runs YOLO on 
each tile, and dynamically merges the bounding boxes to detect microscopic cracks
that would be invisible to full-frame inference.
"""

import logging
import numpy as np
from typing import List, Dict, Any

try:
    from sahi.predict import get_sliced_prediction
    from sahi.prediction import PredictionResult
    SAHI_AVAILABLE = True
except ImportError:
    SAHI_AVAILABLE = False

logger = logging.getLogger(__name__)

class SAHIEngine:
    def __init__(self, tile_size: int = 640, overlap_ratio: float = 0.2):
        self.tile_size = tile_size
        self.overlap_ratio = overlap_ratio
        
        if not SAHI_AVAILABLE:
            logger.warning("SAHI library is not installed. Tiled inference will fallback to manual scaling.")
            
    def detect_defects_in_crop(self, image: np.ndarray, bbox: List[float], yolo_model: Any) -> List[Dict[str, Any]]:
        """
        Takes the full frame `image` and crops it to the structure's `bbox`.
        Runs SAHI sliced prediction over the crop.
        """
        if not SAHI_AVAILABLE or not yolo_model:
            return []
            
        # Ensure bbox is within image bounds
        x1, y1, x2, y2 = [int(v) for v in bbox]
        h, w = image.shape[:2]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        
        crop_h, crop_w = y2 - y1, x2 - x1
        if crop_h < 100 or crop_w < 100:
            return []

        structure_crop = image[y1:y2, x1:x2]
        
        # SAHI requires a DetectionModel abstraction, which we must wrap our YOLO model in.
        # For this implementation, we assume yolo_model provides a compatible SAHI DetectionModel interface
        # or we use the underlying ultralytics model.
        
        sahi_model = None
        if hasattr(yolo_model, "sahi_model"):
            sahi_model = yolo_model.sahi_model
            
        if not sahi_model:
            logger.error("YOLO Model does not have a SAHI wrapper initialized.")
            return []

        try:
            result: PredictionResult = get_sliced_prediction(
                image=structure_crop,
                detection_model=sahi_model,
                slice_height=self.tile_size,
                slice_width=self.tile_size,
                overlap_height_ratio=self.overlap_ratio,
                overlap_width_ratio=self.overlap_ratio,
                perform_standard_pred=False
            )
            
            # Map predictions back to global coordinates
            aggregated_defects = []
            for obj in result.object_prediction_list:
                # SAHI returns coordinates relative to the crop
                crop_bbox = obj.bbox.to_xyxy()
                
                # Convert back to full-frame global coordinates
                global_x1 = x1 + crop_bbox[0]
                global_y1 = y1 + crop_bbox[1]
                global_x2 = x1 + crop_bbox[2]
                global_y2 = y1 + crop_bbox[3]
                
                aggregated_defects.append({
                    "class_name": obj.category.name,
                    "confidence": round(float(obj.score.value), 3),
                    "bbox": [global_x1, global_y1, global_x2, global_y2],
                    "source": "sahi_tiled"
                })
                
            return aggregated_defects
            
        except Exception as e:
            logger.error(f"SAHI prediction failed: {e}")
            return []
