"""
ROS Guidance Generator - Phase 4 Infrastructure Update
======================================================
Transforms semantic tracking data into actionable coordinate metadata
for the Jetson/ROS drone flight controller.
"""

import logging
from typing import List, Dict

logger = logging.getLogger(__name__)

class ROSGuidanceGenerator:
    def __init__(self, target_distance_meters: float = 2.0, close_inspection_meters: float = 0.5):
        self.target_distance = target_distance_meters
        self.close_inspection_meters = close_inspection_meters
        
    def generate_guidance(self, tracked_structures: List[Dict], tracked_defects: List[Dict] = None) -> List[Dict]:
        """
        Extracts stable center points, orientation, and dimensions from masks.
        """
        guidance_data = []
        
        for struct in tracked_structures:
            bbox = struct.get("bbox", [0,0,0,0])
            mask_area = struct.get("mask_area", 0.0)
            conf = struct.get("tracking_confidence", 0.0)
            
            # Calculate stable center
            cx = (bbox[0] + bbox[2]) / 2.0
            cy = (bbox[1] + bbox[3]) / 2.0
            
            # Mock orientation (in reality extracted via PCA on the mask contour)
            orientation = 0.0
            width = bbox[2] - bbox[0]
            height = bbox[3] - bbox[1]
            if height > width:
                orientation = 90.0 # Vertical pillar
                
            # Phase 6: Distance Optimization
            # If there are any unconfirmed or low-confidence defects on this structure, move closer
            closer_required = False
            if tracked_defects:
                for d in tracked_defects:
                    # Very simple proxy check: if defect is small or confidence is low
                    if d.get("confidence", 1.0) < 0.7:
                        closer_required = True
                        break
                        
            target_distance = self.close_inspection_meters if closer_required else self.target_distance

            guidance = {
                "target_id": struct.get("structure_id", "unknown"),
                "center": [float(cx), float(cy)],
                "mask_area": float(mask_area),
                "orientation": float(orientation),
                "tracking_confidence": float(conf),
                "recommended_distance": target_distance,
                "closer_inspection_required": closer_required
            }
            guidance_data.append(guidance)
            
        return guidance_data
