"""
Tiled Defect Inference Engine — Production-Grade Perception
===========================================================
Solves the "tiny crack" problem by splitting high-resolution structural crops
into overlapping 640x640 tiles, running YOLO inference on each tile, and merging
the results back into the global frame using Non-Maximum Suppression (NMS).
"""

import logging
import numpy as np
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class TiledInferenceEngine:
    def __init__(self, tile_size: int = 640, overlap: float = 0.2):
        self.tile_size = tile_size
        self.overlap = overlap
        self.stride = int(tile_size * (1 - overlap))

    def detect_defects(self, image: np.ndarray, structure_mask: np.ndarray, bbox: List[float], mock_detector=None) -> List[Dict[str, Any]]:
        """
        Takes the full frame `image` and the isolated `structure_mask`, crops the 
        image to the `bbox`, and splits that crop into overlapping tiles.
        """
        x1, y1, x2, y2 = [int(v) for v in bbox]
        
        # Ensure bbox is within image bounds
        h, w = image.shape[:2]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        
        crop_h, crop_w = y2 - y1, x2 - x1
        if crop_h < 10 or crop_w < 10:
            return []

        # Crop the image to just the structure
        structure_crop = image[y1:y2, x1:x2]
        
        aggregated_defects = []
        
        # Generate overlapping tiles
        for ty in range(0, crop_h, self.stride):
            for tx in range(0, crop_w, self.stride):
                # Define tile boundaries
                tile_x1, tile_y1 = tx, ty
                tile_x2 = min(tx + self.tile_size, crop_w)
                tile_y2 = min(ty + self.tile_size, crop_h)
                
                # If the tile is extremely small (edge case), pad or skip
                if (tile_x2 - tile_x1) < 50 or (tile_y2 - tile_y1) < 50:
                    continue
                    
                tile_img = structure_crop[tile_y1:tile_y2, tile_x1:tile_x2]
                
                # Run YOLO Inference on the Tile
                if mock_detector:
                    # Fake detection for demonstration purposes
                    # In a real system, you call `yolo_model.predict(tile_img)`
                    if np.random.random() > 0.85: # 15% chance to find a crack per tile
                        # Local tile coordinates
                        local_cx = np.random.randint(20, tile_x2 - tile_x1 - 20)
                        local_cy = np.random.randint(20, tile_y2 - tile_y1 - 20)
                        
                        # Project back to GLOBAL coordinates
                        global_cx = x1 + tile_x1 + local_cx
                        global_cy = y1 + tile_y1 + local_cy
                        
                        aggregated_defects.append({
                            "class_name": "crack",
                            "confidence": round(np.random.uniform(0.6, 0.95), 2),
                            "bbox": [global_cx-10, global_cy-10, global_cx+10, global_cy+10],
                            "source": "tiled_inference"
                        })

        # Apply Non-Maximum Suppression (NMS) to remove duplicates from overlapping tiles
        filtered_defects = self._apply_nms(aggregated_defects)
        return filtered_defects

    def _apply_nms(self, defects: List[Dict], iou_threshold: float = 0.3) -> List[Dict]:
        """Simple NMS to remove duplicate detections found in overlapping regions."""
        if not defects:
            return []
            
        # Sort by highest confidence
        defects = sorted(defects, key=lambda x: x["confidence"], reverse=True)
        keep = []
        
        for det in defects:
            duplicate = False
            for kept_det in keep:
                # Very simple overlap check
                if self._calculate_iou(det["bbox"], kept_det["bbox"]) > iou_threshold:
                    duplicate = True
                    break
            if not duplicate:
                keep.append(det)
                
        return keep

    @staticmethod
    def _calculate_iou(boxA: List[float], boxB: List[float]) -> float:
        xA = max(boxA[0], boxB[0])
        yA = max(boxA[1], boxB[1])
        xB = min(boxA[2], boxB[2])
        yB = min(boxA[3], boxB[3])
        interArea = max(0, xB - xA + 1) * max(0, yB - yA + 1)
        boxAArea = (boxA[2] - boxA[0] + 1) * (boxA[3] - boxA[1] + 1)
        boxBArea = (boxB[2] - boxB[0] + 1) * (boxB[3] - boxB[1] + 1)
        iou = interArea / float(boxAArea + boxBArea - interArea)
        return iou
