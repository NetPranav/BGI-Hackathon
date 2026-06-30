"""
Reconstruction preprocessing pipeline.

Extracts frames from an inspection clip, normalizes image size, writes
per-frame metadata, and runs intelligent frame selection before COLMAP.
"""

import json
import logging
from pathlib import Path

import cv2

from backend.reconstruction.preprocessing.frame_selector import FrameSelector

logger = logging.getLogger(__name__)


class ReconstructionPreprocessor:
    def __init__(self, target_width: int = 1280, min_frames: int = 20):
        self.target_width = target_width
        self.min_frames = min_frames
        self.selector = FrameSelector()

    def prepare(self, clip_path: str, workspace_dir: str, structure_id: str) -> dict:
        workspace = Path(workspace_dir)
        raw_dir = workspace / "frames_raw"
        images_dir = workspace / "images"
        metadata_path = workspace / "frame_metadata.jsonl"
        raw_dir.mkdir(parents=True, exist_ok=True)
        images_dir.mkdir(parents=True, exist_ok=True)

        clip = Path(clip_path)
        if not clip.exists():
            raise FileNotFoundError(f"Inspection clip not found: {clip_path}")

        extracted = self._extract_frames(clip, raw_dir, metadata_path, structure_id)
        selection = self.selector.select_frames(str(raw_dir), str(images_dir))

        if selection["selected_frames"] < self.min_frames:
            raise ValueError(
                f"Not enough reconstruction frames selected for {structure_id}: "
                f"{selection['selected_frames']} < {self.min_frames}"
            )

        result = {
            "clip_path": str(clip),
            "workspace_dir": str(workspace),
            "raw_frames_dir": str(raw_dir),
            "images_dir": str(images_dir),
            "metadata_path": str(metadata_path),
            "extracted_frames": extracted,
            **selection,
        }
        with open(workspace / "preprocessing_result.json", "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)
        return result

    def _extract_frames(self, clip: Path, raw_dir: Path, metadata_path: Path, structure_id: str) -> int:
        cap = cv2.VideoCapture(str(clip))
        if not cap.isOpened():
            raise ValueError(f"Cannot open reconstruction clip: {clip}")

        fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
        frame_index = 0
        saved = 0
        last_saved_time = -1.0
        
        with open(metadata_path, "w", encoding="utf-8") as meta:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                frame_index += 1

                # Extract at 15 FPS — balances density vs generation time
                if fps > 0:
                    current_time = frame_index / fps
                    if current_time - last_saved_time < 0.067:
                        continue
                    last_saved_time = current_time

                if self.target_width > 0 and frame.shape[1] > self.target_width:
                    scale = self.target_width / frame.shape[1]
                    frame = cv2.resize(frame, (self.target_width, int(frame.shape[0] * scale)))

                saved += 1
                filename = f"frame_{saved:06d}.jpg"
                cv2.imwrite(str(raw_dir / filename), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
                timestamp = frame_index / fps if fps else 0.0
                meta.write(json.dumps({
                    "frame_index": frame_index,
                    "selected_index": saved,
                    "file": filename,
                    "timestamp": timestamp,
                    "structure_id": structure_id,
                }) + "\n")

        cap.release()
        logger.info("Extracted %d frames for %s from %s", saved, structure_id, clip)
        return saved
