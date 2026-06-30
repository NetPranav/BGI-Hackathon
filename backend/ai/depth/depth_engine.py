"""
Depth Engine — Phase 2
Stub for Depth Anything V2 integration. Estimates relative depth at detection centroids.
"""
import logging
logger = logging.getLogger(__name__)

class DepthEngine:
    def __init__(self, model_name: str = "depth_anything_v2_vits", device: str = "cuda:0"):
        self._model_name = model_name
        self._device = device
        self._model = None
        self._loaded = False
        logger.info("DepthEngine initialized (model=%s, device=%s)", model_name, device)

    def load(self):
        if self._loaded:
            return
        logger.info("DepthEngine: model loading deferred (enable when needed)")
        self._loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def estimate(self, frame, detections: list[dict]) -> list[dict]:
        """Estimate relative depth for each detection centroid."""
        results = []
        for det in detections:
            bbox = det["bbox"]
            cx = (bbox[0] + bbox[2]) / 2
            cy = (bbox[1] + bbox[3]) / 2
            bw = bbox[2] - bbox[0]
            bh = bbox[3] - bbox[1]
            # Heuristic depth: larger boxes = closer
            h = frame.shape[0] if hasattr(frame, 'shape') else 720
            relative_depth = round(1.0 - (bh / h), 3)
            estimated_size = round(bw * bh / 1000, 2)
            results.append({
                "issue_id": det.get("issue_id", det.get("detection_id", "")),
                "relative_depth": relative_depth,
                "estimated_size": estimated_size,
            })
        return results
