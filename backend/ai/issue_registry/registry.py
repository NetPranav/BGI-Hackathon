"""
Issue Registry — Phase 2
Persistent in-memory registry of all tracked issues.
Manages lifecycle: new → active → resolved.
"""
import logging
import time
logger = logging.getLogger(__name__)

class IssueRegistry:
    def __init__(self):
        self._issues: dict[str, dict] = {}  # issue_id -> data
        logger.info("IssueRegistry initialized")

    def reset(self):
        """Clear all active issues when a new project/video starts."""
        self._issues.clear()
        logger.info("IssueRegistry memory cleared.")

    def update(self, tracked_detections: list[dict]):
        """Update registry from tracked detections."""
        seen = set()
        for det in tracked_detections:
            iid = det.get("issue_id", "")
            if not iid:
                continue
            seen.add(iid)
            if iid in self._issues:
                entry = self._issues[iid]
                entry["confidence"] = max(entry["confidence"], det.get("confidence", 0))
                entry["frames_visible"] = det.get("frames_visible", entry["frames_visible"])
                entry["last_seen"] = time.time()
                entry["bbox"] = det.get("bbox", entry["bbox"])
                entry["confirmed"] = det.get("confirmed", entry["confirmed"])
                entry["status"] = "active"
            else:
                self._issues[iid] = {
                    "issue_id": iid, "class_name": det.get("class_name", ""),
                    "tracking_id": det.get("tracking_id", -1),
                    "confidence": det.get("confidence", 0),
                    "severity": det.get("severity"),
                    "bbox": det.get("bbox", []),
                    "frames_visible": det.get("frames_visible", 1),
                    "confirmed": det.get("confirmed", False),
                    "first_seen": time.time(), "last_seen": time.time(),
                    "status": "new",
                }
        # Mark unseen issues as potentially resolved
        for iid, entry in self._issues.items():
            if iid not in seen and entry["status"] == "active":
                if time.time() - entry["last_seen"] > 10:
                    entry["status"] = "resolved"

    def get_active(self) -> list[dict]:
        return [v for v in self._issues.values() if v["status"] in ("new", "active")]

    def get_all(self) -> list[dict]:
        return list(self._issues.values())

    @property
    def count(self) -> int:
        return len(self._issues)
