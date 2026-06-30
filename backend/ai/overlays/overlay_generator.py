"""
Overlay Generator — Phase 2
Transforms fused intelligence into frontend-ready overlay objects.
"""
import logging
logger = logging.getLogger(__name__)

# Frontend-friendly color map (hex)
HEX_COLORS = {
    "crack": "#ef4444", "rust": "#f97316", "leakage": "#3b82f6",
    "person": "#22c55e", "helmet": "#16a34a", "no_helmet": "#ef4444",
    "pillar": "#eab308", "wall": "#a3a3a3", "beam": "#a3e635", "pipe": "#06b6d4",
    "car": "#6b7280", "bus": "#6b7280", "truck": "#6b7280",
}
STRUCTURE_CLASSES = {"pillar", "wall", "beam", "pipe", "industrial wall", "concrete pillar", "metal pipe"}

class OverlayGenerator:
    def __init__(self, enable_boxes=True, enable_labels=True,
                 enable_tracking_ids=True, enable_masks=True):
        self._boxes = enable_boxes
        self._labels = enable_labels
        self._tracking_ids = enable_tracking_ids
        self._masks = enable_masks

    def generate(self, fused: dict) -> dict:
        """Transform fused IntelligenceFrame into frontend overlay payload."""
        overlay_objects = []
        for detection in fused.get("detections", []):
            class_name = detection.get("class_name", "")
            if class_name not in STRUCTURE_CLASSES:
                continue
            obj = {
                "type": "structure",
                "class_name": class_name,
                "color": HEX_COLORS.get(class_name, "#a3a3a3"),
                "structure_id": detection.get("structure_id"),
                "tracking_id": detection.get("tracking_id"),
                "confidence": detection.get("confidence", detection.get("tracking_confidence", 0)),
                "label": class_name.replace("_", " ").title(),
                "mask_area": detection.get("mask_area", 0),
            }
            if self._boxes:
                obj["bbox"] = detection.get("bbox", [])
            if self._masks and detection.get("polygon"):
                obj["polygon"] = detection["polygon"]
            overlay_objects.append(obj)

        for issue in fused.get("issues", []):
            obj = {"type": "detection", "class_name": issue["class_name"],
                   "color": HEX_COLORS.get(issue["class_name"], "#a3a3a3")}
            if self._boxes:
                obj["bbox"] = issue.get("bbox", [])
            if self._labels:
                obj["label"] = issue["class_name"].replace("_", " ").title()
                obj["confidence"] = issue.get("confidence", 0)
                obj["severity"] = issue.get("severity")
            if self._tracking_ids:
                obj["tracking_id"] = issue.get("tracking_id")
                obj["issue_id"] = issue.get("issue_id")
            if self._masks and "polygon" in issue:
                obj["polygon"] = issue["polygon"]
            overlay_objects.append(obj)

        return {
            "frame_id": fused.get("frame_id", 0),
            "overlay_objects": overlay_objects,
            "scene_summary": fused.get("scene_summary", ""),
            "alerts": fused.get("alerts", []),
            "detection_count": fused.get("detection_count", 0),
            "issue_count": fused.get("issue_count", 0),
        }
