"""
Frame Selection Engine for Phase 4 Reconstruction
===================================================
Reduces redundant, blurry, or low-quality frames before passing them
to the heavy 3D reconstruction pipeline (COLMAP). This drastically
improves processing speed and Gaussian Splatting stability.
"""

import logging
import cv2
import numpy as np
from pathlib import Path

logger = logging.getLogger(__name__)

class FrameSelector:
    def __init__(self, blur_threshold: float = 100.0, ssim_threshold: float = 0.95):
        self.blur_threshold = blur_threshold
        self.ssim_threshold = ssim_threshold

    def _variance_of_laplacian(self, image: np.ndarray) -> float:
        """Compute the Laplacian variance to measure focus/blurriness."""
        return cv2.Laplacian(image, cv2.CV_64F).var()

    def select_frames(self, frames_dir: str, output_dir: str) -> dict:
        """
        Reads frames from `frames_dir`, filters them, and saves selected
        frames to `output_dir`.
        
        Returns:
            { "selected_frames": int, "discarded_frames": int, "quality_score": float }
        """
        in_path = Path(frames_dir)
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        
        if not in_path.exists():
            logger.error(f"Frames directory {frames_dir} does not exist.")
            return {"selected_frames": 0, "discarded_frames": 0, "quality_score": 0.0}

        frame_files = sorted(list(in_path.glob("*.jpg")) + list(in_path.glob("*.png")))
        
        selected = 0
        discarded = 0
        total_sharpness = 0.0
        
        # Simple SSIM alternative using histogram correlation for speed
        prev_hist = None

        for idx, file_path in enumerate(frame_files):
            img = cv2.imread(str(file_path))
            if img is None:
                discarded += 1
                continue
                
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            # 1. Blur Detection
            sharpness = self._variance_of_laplacian(gray)
            if sharpness < self.blur_threshold:
                discarded += 1
                continue
                
            # 2. Similarity Reduction (Histogram Correlation)
            hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
            cv2.normalize(hist, hist, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)
            
            if prev_hist is not None:
                correlation = cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CORREL)
                # If too similar to previous frame, discard
                if correlation > self.ssim_threshold:
                    discarded += 1
                    continue
            
            # Frame selected
            prev_hist = hist
            selected += 1
            total_sharpness += sharpness
            
            # Save to output dir
            out_file = out_path / f"frame_{selected:04d}.jpg"
            cv2.imwrite(str(out_file), img)
            
        avg_quality = (total_sharpness / selected) if selected > 0 else 0.0
        # Normalize quality score 0-1 based on a max expected sharpness of ~1000
        quality_score = min(1.0, avg_quality / 1000.0)
        
        logger.info(f"Frame selection complete. Selected: {selected}, Discarded: {discarded}, Quality: {quality_score:.2f}")
        
        return {
            "selected_frames": selected,
            "discarded_frames": discarded,
            "quality_score": round(quality_score, 2)
        }
