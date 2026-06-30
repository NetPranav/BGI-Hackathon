"""
Structure Scale Calibration Engine — Demo Ready Phase
======================================================
Solves the "tiny floating wall" scaling issue by calculating mask occupancy
relative to the total frame area. Promotes dominant structures.
"""

import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class ScaleCalibrationEngine:
    def __init__(self, frame_width: int = 1920, frame_height: int = 1080):
        self.frame_area = frame_width * frame_height
        
    def calibrate_structures(self, structures: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Analyzes detected structures, calculates occupancy, and updates priority scores.
        """
        calibrated = []
        for struct in structures:
            bbox = struct.get("bbox", [0, 0, 0, 0])
            mask_area = struct.get("mask_area", 0.0)
            
            # If no mask area provided, estimate from bounding box
            if mask_area == 0.0:
                width = max(0, bbox[2] - bbox[0])
                height = max(0, bbox[3] - bbox[1])
                mask_area = width * height * 0.8  # Assume bounding box is 80% filled

            occupancy_ratio = min(1.0, mask_area / self.frame_area)
            struct["occupancy_ratio"] = round(occupancy_ratio, 3)

            # Determine Priority Score based on occupancy and class
            base_confidence = struct.get("confidence", 0.5)
            class_name = struct.get("class_name", "")

            # Default priority is just confidence
            priority_score = base_confidence

            if class_name in ["wall", "industrial wall"]:
                # Walls should dominate the scene. If occupancy > 35%, it's the primary wall.
                if occupancy_ratio > 0.35:
                    priority_score += 0.3
                    struct["is_dominant"] = True
                elif occupancy_ratio < 0.05:
                    # Tiny floating wall boxes are penalized
                    priority_score -= 0.4
                    
            elif class_name in ["pillar", "concrete pillar"]:
                # Pillars that occupy a large central chunk are heavily prioritized
                if occupancy_ratio > 0.15:
                    priority_score += 0.25
                    struct["is_dominant"] = True
                    
            # Ensure score is within [0.0, 1.0]
            struct["priority_score"] = round(max(0.1, min(1.0, priority_score)), 3)
            calibrated.append(struct)

        # Sort so highest priority structure is first (used for dynamic focus)
        calibrated = sorted(calibrated, key=lambda x: x.get("priority_score", 0.0), reverse=True)
        return calibrated
