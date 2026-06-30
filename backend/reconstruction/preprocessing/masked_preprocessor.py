"""
Masked Preprocessing Engine — Phase 9
======================================
Extends the preprocessing pipeline to support SAM2-masked frames.
Takes the masked clip frames and prepares them for COLMAP by:
1. Frame quality filtering (blur, similarity)
2. Ensuring consistent image dimensions
3. Validating minimum frame count
"""

import json
import logging
from pathlib import Path

import cv2
import numpy as np

from backend.reconstruction.preprocessing.frame_selector import FrameSelector

logger = logging.getLogger(__name__)


class MaskedPreprocessor:
    """
    Preprocesses masked frames from ClipRecorder for COLMAP consumption.
    Unlike ReconstructionPreprocessor (which extracts from a video file),
    this works directly on already-extracted masked JPEGs.
    """

    def __init__(self, target_width: int = 1280, min_frames: int = 15):
        self.target_width = target_width
        self.min_frames = min_frames
        self.selector = FrameSelector(
            blur_threshold=50.0,   # Lower threshold since masked frames may have less detail
            ssim_threshold=0.92,
        )

    def prepare_masked_frames(
        self,
        images_dir: str,
        workspace_dir: str,
        structure_id: str,
    ) -> dict:
        """
        Takes the masked frames from ClipRecorder and prepares them for COLMAP.

        Args:
            images_dir: Directory containing masked JPEGs from ClipRecorder
            workspace_dir: Root workspace directory for this reconstruction job
            structure_id: ID of the structure being reconstructed

        Returns:
            dict with frame counts, quality scores, and directory paths
        """
        workspace = Path(workspace_dir)
        in_dir = Path(images_dir)
        colmap_images_dir = workspace / "colmap_images"
        colmap_images_dir.mkdir(parents=True, exist_ok=True)

        if not in_dir.exists():
            raise FileNotFoundError(f"Masked frames directory not found: {images_dir}")

        # Get all frame files
        frame_files = sorted(list(in_dir.glob("*.jpg")) + list(in_dir.glob("*.png")))
        if len(frame_files) == 0:
            raise ValueError(f"No frames found in {images_dir}")

        logger.info(
            "Preprocessing %d masked frames for structure %s",
            len(frame_files), structure_id,
        )

        # Resize frames if needed and copy to colmap_images
        processed = 0
        for idx, fpath in enumerate(frame_files):
            img = cv2.imread(str(fpath))
            if img is None:
                continue

            # Resize if needed
            if self.target_width > 0 and img.shape[1] > self.target_width:
                scale = self.target_width / img.shape[1]
                img = cv2.resize(img, (self.target_width, int(img.shape[0] * scale)))

            out_path = colmap_images_dir / f"frame_{processed:06d}.jpg"
            cv2.imwrite(str(out_path), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
            processed += 1

        # Run frame selection (remove blurry / too-similar frames)
        final_images_dir = workspace / "images"
        final_images_dir.mkdir(parents=True, exist_ok=True)
        selection = self.selector.select_frames(str(colmap_images_dir), str(final_images_dir))

        if selection["selected_frames"] < self.min_frames:
            logger.warning(
                "Only %d frames selected (min=%d) for %s. Using all frames as fallback.",
                selection["selected_frames"], self.min_frames, structure_id,
            )
            # Fallback: copy all frames directly
            import shutil
            for f in colmap_images_dir.glob("*.jpg"):
                shutil.copy2(f, final_images_dir / f.name)
            selection["selected_frames"] = processed
            selection["quality_score"] = 0.5

        result = {
            "structure_id": structure_id,
            "workspace_dir": str(workspace),
            "images_dir": str(final_images_dir),
            "total_frames": len(frame_files),
            "processed_frames": processed,
            **selection,
        }

        # Save preprocessing result
        with open(workspace / "preprocessing_result.json", "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)

        logger.info(
            "Masked preprocessing complete: %d/%d frames selected (quality=%.2f)",
            selection["selected_frames"], processed, selection["quality_score"],
        )

        return result
