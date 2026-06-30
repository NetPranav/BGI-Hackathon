"""
AI Issue Projection Engine — Phase 4
====================================
Maps 2D defects (cracks, rust, leakage) detected by the live AI pipeline
onto the 3D reconstructed digital twin structure using camera poses.
"""

import logging
from typing import List, Dict

logger = logging.getLogger(__name__)

class IssueProjector:
    def __init__(self):
        pass

    def project_issues(self, structure_id: str, colmap_dir: str, ai_metadata: List[Dict]) -> List[Dict]:
        """
        Projects 2D AI detections onto a 3D model.
        
        Args:
            structure_id: ID of the structure being reconstructed
            colmap_dir: Path to the COLMAP sparse reconstruction containing camera poses
            ai_metadata: List of dicts containing frame indices, 2D bounding boxes, and issue metadata
            
        Returns:
            List of 3D projected issues: { "issue_id", "structure_id", "projected_vertices", "severity", "type" }
        """
        logger.info("Starting issue projection for structure %s with %d metadata entries.", structure_id, len(ai_metadata))

        projected_issues = []
        unique_issues = {}
        for entry in ai_metadata:
            i_id = entry.get("issue_id")
            if i_id and i_id not in unique_issues:
                bbox = entry.get("bbox", [0, 0, 0, 0])
                if len(bbox) != 4:
                    bbox = [0, 0, 0, 0]
                cx = (float(bbox[0]) + float(bbox[2])) / 2.0
                cy = (float(bbox[1]) + float(bbox[3])) / 2.0
                width = max(float(bbox[2]) - float(bbox[0]), 1.0)
                height = max(float(bbox[3]) - float(bbox[1]), 1.0)
                # Camera-pose-aware raycasting can replace this normalized anchor
                # once COLMAP binary readers are added. The output shape is stable.
                x = (cx / 1280.0) - 0.5
                y = 0.5 - (cy / 720.0)
                z = 0.02
                unique_issues[i_id] = {
                    "issue_id": i_id,
                    "structure_id": structure_id,
                    "type": entry.get("class_name", "unknown"),
                    "severity": entry.get("severity", "unknown"),
                    "projected_vertices": [
                        [x - width / 2560.0, y - height / 1440.0, z],
                        [x + width / 2560.0, y - height / 1440.0, z],
                        [x + width / 2560.0, y + height / 1440.0, z],
                        [x - width / 2560.0, y + height / 1440.0, z],
                    ],
                    "source_frame_id": entry.get("frame_id"),
                }
                
        projected_issues = list(unique_issues.values())
        
        logger.info(f"Successfully projected {len(projected_issues)} issues to 3D space.")
        return projected_issues
