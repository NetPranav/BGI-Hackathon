"""
Temporal Smoothing Engine — Production-Grade Perception
======================================================
Eliminates mask and bounding box flickering by applying Exponential Moving Average (EMA)
and historical point interpolation between low-FPS Grounding DINO/SAM2 refreshes.
"""

import logging
import numpy as np
from typing import Dict, Any

logger = logging.getLogger(__name__)

class TemporalSmoothingEngine:
    def __init__(self, smoothing_factor: float = 0.7):
        """
        smoothing_factor (alpha): Weight given to the historical data.
        0.0 = no smoothing (instant updates)
        0.9 = high smoothing (laggy but extremely stable)
        """
        self.alpha = smoothing_factor
        self._history: Dict[str, Dict[str, Any]] = {}

    def smooth_structure(self, structure_id: str, new_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Smooths the bounding box, center points, and segmentation mask
        against historical tracking data.
        """
        if structure_id not in self._history:
            self._history[structure_id] = new_data
            return new_data

        hist = self._history[structure_id]
        smoothed = new_data.copy()

        # Smooth Bounding Box (x1, y1, x2, y2)
        if "bbox" in new_data and "bbox" in hist:
            old_box = np.array(hist["bbox"])
            new_box = np.array(new_data["bbox"])
            smoothed_box = (self.alpha * old_box) + ((1 - self.alpha) * new_box)
            smoothed["bbox"] = smoothed_box.tolist()

        # Smooth Polygon / Mask (Simple center-of-mass shift approach)
        if "polygon" in new_data and "polygon" in hist:
            old_poly = np.array(hist["polygon"])
            new_poly = np.array(new_data["polygon"])
            
            # Ensure they have the same shape for simple interpolation
            # If SAM2 returns a wildly different polygon size, we accept the new one.
            if old_poly.shape == new_poly.shape:
                smoothed_poly = (self.alpha * old_poly) + ((1 - self.alpha) * new_poly)
                smoothed["polygon"] = smoothed_poly.tolist()

        # Update History
        self._history[structure_id] = smoothed
        return smoothed

    def reset(self, structure_id: str = None):
        """Clear history if tracking is completely lost."""
        if structure_id and structure_id in self._history:
            del self._history[structure_id]
        elif not structure_id:
            self._history.clear()
