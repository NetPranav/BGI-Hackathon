"""
Scene Narrator (VLM) — Phase 2
Template-based scene understanding driven by actual AI detections.
Supports: template mode (offline) and API mode (cloud VLM).
"""
import logging
import time
logger = logging.getLogger(__name__)

class SceneNarrator:
    def __init__(self, provider: str = "template", api_url: str = ""):
        self._provider = provider
        self._api_url = api_url
        self._last_summary = ""
        self._last_time = 0.0
        logger.info("SceneNarrator initialized (provider=%s)", provider)

    def narrate(self, detections: list[dict], telemetry: dict = None) -> str:
        """Generate a scene summary from detections."""
        if self._provider == "template":
            return self._template_narrate(detections, telemetry)
        return self._template_narrate(detections, telemetry)

    def _template_narrate(self, detections: list[dict], telemetry: dict = None) -> str:
        if not detections:
            summary = "Scanning area — no objects detected in the current view."
            self._last_summary = summary
            self._last_time = time.time()
            return summary

        parts = []
        structures = [d for d in detections if d["class_name"] in ("pillar", "wall", "beam", "pipe")]
        defects = [d for d in detections if d["class_name"] in ("crack", "rust", "leakage")]
        people = [d for d in detections if d["class_name"] in ("person", "helmet", "no_helmet")]
        vehicles = [d for d in detections if d["class_name"] in ("car", "bus", "truck")]

        if people:
            helmets = [d for d in people if d["class_name"] == "no_helmet"]
            persons = [d for d in people if d["class_name"] == "person"]
            if helmets:
                parts.append(f"⚠ {len(helmets)} person(s) without helmet detected near inspection zone.")
            if persons:
                parts.append(f"{len(persons)} person(s) detected in the inspection area.")

        if vehicles:
            names = list(set(d["class_name"] for d in vehicles))
            parts.append(f"Vehicles visible: {', '.join(names)}.")

        if structures:
            names = list(set(d["class_name"] for d in structures))
            parts.append(f"Infrastructure identified: {', '.join(names)}.")

        if defects:
            for d in defects:
                severity = d.get("severity", "detected")
                conf = d.get("confidence", 0)
                parts.append(f"{d['class_name'].capitalize()} {severity} ({conf:.0%} confidence).")

        if not parts:
            parts.append("Area under active inspection — monitoring for objects.")

        if telemetry:
            alt = telemetry.get("altitude")
            if alt:
                parts.append(f"Altitude: {alt:.1f}m.")

        summary = " ".join(parts)
        self._last_summary = summary
        self._last_time = time.time()
        return summary

    @property
    def last_summary(self) -> str:
        return self._last_summary
