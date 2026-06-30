"""
Mask Boundary Refinement Engine
===============================
Applies morphological transformations to smooth AI-generated segmentation masks
and create sharp, cinematic edges for the UI.
"""

import cv2
import numpy as np
import logging

logger = logging.getLogger(__name__)

class BoundaryRefinementEngine:
    def __init__(self, kernel_size: int = 5):
        # A 5x5 elliptical kernel works beautifully for rounded mask smoothing
        self.kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))

    def refine_mask(self, mask: np.ndarray) -> np.ndarray:
        """
        Applies Morphological Closing (Dilate -> Erode) to fill small holes,
        followed by a Morphological Opening (Erode -> Dilate) to remove noise.
        """
        if mask is None or mask.size == 0:
            return mask
            
        # Ensure mask is uint8 (required by OpenCV morphology)
        if mask.dtype != np.uint8:
            mask = mask.astype(np.uint8)

        # 1. Close: Fills in tiny black holes inside the white mask
        closed_mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, self.kernel, iterations=2)
        
        # 2. Open: Removes tiny white noise flecks outside the main mask
        opened_mask = cv2.morphologyEx(closed_mask, cv2.MORPH_OPEN, self.kernel, iterations=1)
        
        # 3. Optional: Gaussian blur on the mask for anti-aliasing edges 
        # (Note: we leave it binary here and apply anti-aliasing during the overlay rendering)
        return opened_mask
