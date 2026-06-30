"""
Multimodal Fusion Engine — Phase 2
THE MOST CRITICAL MODULE.
Merges ALL AI outputs into one synchronized IntelligenceFrame.
Frontend ONLY consumes fused output — never separate AI streams.
"""
import time
import logging
logger = logging.getLogger(__name__)

class FusionEngine:
    def __init__(self):
        self._frame_count = 0
        logger.info("FusionEngine initialized — unified intelligence pipeline")

    def fuse(self, frame_id: int, detections: list[dict], tracked: list[dict],
             masks: list[dict], depth: list[dict], scene_summary: str,
             telemetry: dict, alerts: list[dict]) -> dict:
        """
        Merge ALL AI outputs into one synchronized IntelligenceFrame.
        This is the ONLY object the frontend consumes.
        """
        self._frame_count += 1
        # Build issue list from tracked detections
        issues = []
        for t in tracked:
            issue = {
                "issue_id": t.get("issue_id", ""),
                "tracking_id": t.get("tracking_id", -1),
                "class_name": t.get("class_name", ""),
                "confidence": t.get("confidence", 0),
                "bbox": t.get("bbox", []),
                "frames_visible": t.get("frames_visible", 0),
                "confirmed": t.get("confirmed", False),
                "severity": t.get("severity"),
                "parent_structure": t.get("parent_structure"),
            }
            # Attach mask if available
            for m in masks:
                if m.get("issue_id") == issue["issue_id"]:
                    issue["polygon"] = m.get("polygon", [])
                    issue["mask_area"] = m.get("area", 0)
                    break
            # Attach depth if available
            for d in depth:
                if d.get("issue_id") == issue["issue_id"]:
                    issue["relative_depth"] = d.get("relative_depth")
                    issue["estimated_size"] = d.get("estimated_size")
                    break
            issues.append(issue)

        return {
            "frame_id": frame_id,
            "timestamp": time.time(),
            "telemetry": telemetry,
            "detections": detections,
            "issues": issues,
            "segmentation": masks,
            "depth": depth,
            "scene_summary": scene_summary,
            "alerts": alerts,
            "detection_count": len(detections),
            "issue_count": len(issues),
            "confirmed_count": sum(1 for i in issues if i.get("confirmed")),
        }
