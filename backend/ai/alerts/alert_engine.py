"""
Alert Engine — Phase 2
Generates infrastructure alerts from detection events.
Deduplication via cooldown per issue_id.
"""
import logging
import time
import uuid
logger = logging.getLogger(__name__)

ALERT_RULES = {
    "no_helmet": {"severity": "critical", "msg": "Person without helmet detected near infrastructure"},
    "crack": {"severity": "warning", "msg": "Crack detected on infrastructure surface"},
    "rust": {"severity": "warning", "msg": "Rust detected on infrastructure surface"},
    "leakage": {"severity": "critical", "msg": "Leakage detected"},
}

class AlertEngine:
    def __init__(self, cooldown: int = 30, confidence_threshold: float = 0.5):
        self._cooldown = cooldown
        self._threshold = confidence_threshold
        self._last_alert: dict[str, float] = {}  # issue_id -> timestamp
        self._alert_history: list[dict] = []
        logger.info("AlertEngine initialized (cooldown=%ds)", cooldown)

    def process(self, detections: list[dict]) -> list[dict]:
        """Generate alerts from CONFIRMED detections only. Returns new alerts."""
        now = time.time()
        new_alerts = []
        for det in detections:
            # Only alert on confirmed tracked issues (not single-frame noise)
            if not det.get("confirmed", False):
                continue
            cls = det.get("class_name", "")
            rule = ALERT_RULES.get(cls)
            if not rule:
                continue
            if det.get("confidence", 0) < self._threshold:
                continue
            iid = det.get("issue_id", det.get("detection_id", ""))
            last = self._last_alert.get(iid, 0)
            if now - last < self._cooldown:
                continue
            # Upgrade severity for severe defects
            severity = rule["severity"]
            if det.get("severity") == "severe":
                severity = "critical"
            
            msg = rule["msg"]
            parent = det.get("parent_structure")
            if parent:
                msg = f"{msg} (on {parent})"
                
            alert = {
                "alert_id": str(uuid.uuid4())[:8],
                "severity": severity,
                "class_name": cls,
                "message": msg,
                "issue_id": iid,
                "confidence": det.get("confidence", 0),
                "timestamp": now,
            }
            new_alerts.append(alert)
            self._last_alert[iid] = now
            self._alert_history.append(alert)
        return new_alerts

    def get_recent(self, limit: int = 20) -> list[dict]:
        return self._alert_history[-limit:]
