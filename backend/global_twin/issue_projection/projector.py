"""
Spatial Issue Projector — Phase 5
=================================
Maps 2D pixel coordinates of defects (cracks, rust) detected by YOLO/SAM2
onto the 3D geometry of the reconstructed infrastructure.
"""

import logging
from typing import Dict, List

logger = logging.getLogger(__name__)

class IssueProjector:
    def __init__(self):
        self.projected_issues = {}
        
    def project_issue(self, issue_id: str, bbox: List[float], structure_alignment: Dict) -> Dict:
        """
        Converts a 2D bounding box into a 3D spatial coordinate relative
        to the global structure's origin.
        """
        # MOCK PROJECTION
        # In reality, this involves raycasting from the camera pose through the 2D
        # pixel coordinate onto the 3D point cloud or mesh surface.
        
        # Calculate roughly where it is on the structure
        # Assume bbox is [x1, y1, x2, y2]
        cx = (bbox[0] + bbox[2]) / 2.0
        cy = (bbox[1] + bbox[3]) / 2.0
        
        # Arbitrary local offsets based on screen position
        offset_x = (cx - 320) / 320.0 * 1.5 # Map to [-1.5m, 1.5m]
        offset_y = (240 - cy) / 240.0 * 2.0 # Map to [-2.0m, 2.0m]
        offset_z = 0.5 # Extrude slightly from surface
        
        base_pos = structure_alignment.get("global_position", [0,0,0])
        
        global_issue_pos = [
            base_pos[0] + offset_x,
            base_pos[1] + offset_y,
            base_pos[2] + offset_z
        ]
        
        projection = {
            "issue_id": issue_id,
            "global_position": global_issue_pos,
            "local_offset": [offset_x, offset_y, offset_z]
        }
        
        self.projected_issues[issue_id] = projection
        logger.debug(f"Projected issue {issue_id} to 3D space: {global_issue_pos}")
        return projection
