"""
Clip Recorder — Phase 9: Masked 3D Reconstruction
===================================================
Captures a timed clip from the live frame buffer, applies SAM2 masks
to isolate infrastructure (removing background), and saves the masked
frames ready for COLMAP 3D reconstruction.

Usage:
    POST /api/reconstruction/clip
    { "structure_id": "pillar_001", "duration_seconds": 10, "prompt": "pillar." }
"""

import asyncio
import logging
import os
import time
import uuid
from pathlib import Path

import cv2
import numpy as np

from backend.config.settings import settings

logger = logging.getLogger(__name__)


class ClipRecorder:
    """
    Records a clip from the live frame buffer and applies SAM2 masks
    to isolate the target infrastructure, removing all background.
    """

    def __init__(self, frame_buffer, gsam_adapter, world_model):
        self._buffer = frame_buffer
        self._gsam = gsam_adapter
        self._world = world_model
        self._recording = False

    @property
    def is_recording(self) -> bool:
        return self._recording

    async def record_masked_clip(
        self,
        structure_id: str,
        duration_seconds: float = 10.0,
        prompt: str = "pillar. wall. beam. pipe.",
        target_fps: float = 5.0,
        background_color: tuple | None = None,
    ) -> dict:
        """
        Records frames for `duration_seconds`, masks each with SAM2,
        and saves the masked frames for COLMAP reconstruction.

        Args:
            structure_id: ID of the structure being captured
            duration_seconds: How long to record
            prompt: Grounding DINO text prompt for this structure
            target_fps: How many frames per second to capture (lower = less processing)
            background_color: BGR color to fill the masked-out background (default black)

        Returns:
            dict with workspace_dir, frame_count, and status
        """
        if self._recording:
            return {"status": "error", "message": "Already recording a clip"}

        self._recording = True
        clip_id = f"clip_{uuid.uuid4().hex[:8]}"
        workspace = Path(settings.data_dir) / "clips" / structure_id / clip_id
        images_dir = workspace / "images"
        raw_dir = workspace / "raw"
        masks_dir = workspace / "masks"

        images_dir.mkdir(parents=True, exist_ok=True)
        raw_dir.mkdir(parents=True, exist_ok=True)
        masks_dir.mkdir(parents=True, exist_ok=True)

        logger.info(
            "Starting masked clip recording: %s (structure=%s, duration=%.1fs, prompt='%s')",
            clip_id, structure_id, duration_seconds, prompt,
        )

        frame_interval = 1.0 / target_fps
        start_time = time.time()
        frame_count = 0
        last_frame_id = -1

        try:
            loop = asyncio.get_event_loop()

            while time.time() - start_time < duration_seconds and self._recording:
                packet = self._buffer.get_latest()
                if packet is None or packet.frame_id == last_frame_id:
                    await asyncio.sleep(0.02)
                    continue

                last_frame_id = packet.frame_id
                frame = packet.frame.copy()
                frame_count += 1

                # Save the raw frame
                raw_path = raw_dir / f"frame_{frame_count:06d}.jpg"
                cv2.imwrite(str(raw_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])

                # Run SAM2 masking in executor to avoid blocking
                masked_frame, mask = await loop.run_in_executor(
                    None, self._apply_mask, frame, prompt, background_color
                )

                # --- DEFECT METADATA LOGGING (do NOT paint onto COLMAP frames) ---
                # Defect overlays destroy photometric consistency between frames,
                # causing SIFT matching failures. Log metadata to a side-channel instead.
                ai_state = self._world.get_ai_state()
                defects = ai_state.get("detections", [])
                if defects:
                    import json as _json
                    defect_log = workspace / "defect_overlay_log.jsonl"
                    with open(defect_log, "a") as _df:
                        for det in defects:
                            if det.get("class_name") in ["crack", "rust", "leakage"]:
                                _df.write(_json.dumps({
                                    "frame": frame_count,
                                    "class": det["class_name"],
                                    "bbox": det.get("bbox"),
                                    "confidence": det.get("confidence"),
                                }) + "\n")

                # Save masked frame for COLMAP
                masked_path = images_dir / f"frame_{frame_count:06d}.jpg"
                cv2.imwrite(str(masked_path), masked_frame, [cv2.IMWRITE_JPEG_QUALITY, 95])

                # Save mask as PNG for reference
                if mask is not None:
                    mask_path = masks_dir / f"mask_{frame_count:06d}.png"
                    cv2.imwrite(str(mask_path), (mask * 255).astype(np.uint8))

                logger.debug("Clip frame %d captured and masked", frame_count)

                # Throttle to target FPS
                await asyncio.sleep(frame_interval)

        except Exception as e:
            logger.error("Clip recording error: %s", e, exc_info=True)
            self._recording = False
            return {"status": "error", "message": str(e)}

        self._recording = False
        elapsed = time.time() - start_time

        result = {
            "status": "completed",
            "clip_id": clip_id,
            "structure_id": structure_id,
            "workspace_dir": str(workspace),
            "images_dir": str(images_dir),
            "frame_count": frame_count,
            "duration_actual": round(elapsed, 1),
            "prompt": prompt,
        }

        logger.info(
            "Clip recording completed: %s — %d frames in %.1fs",
            clip_id, frame_count, elapsed,
        )

        # Save metadata
        import json
        with open(workspace / "clip_metadata.json", "w") as f:
            json.dump(result, f, indent=2)

        return result

    def _apply_mask(
        self,
        frame: np.ndarray,
        prompt: str,
        background_color: tuple,
    ) -> tuple:
        """
        Runs GroundedSAM2 on a single frame and returns the masked frame
        with background replaced by solid color.
        """
        if not self._gsam.is_loaded:
            return frame, None

        detections = self._gsam.detect_and_segment(frame, prompt)

        if not detections:
            # No structure found — return original frame with no mask
            return frame, None

        # Combine all detection masks into one
        h, w = frame.shape[:2]
        combined_mask = np.zeros((h, w), dtype=bool)

        for det in detections:
            mask = det.get("mask")
            if mask is not None:
                # Ensure mask matches frame dimensions
                if mask.shape[:2] == (h, w):
                    combined_mask = combined_mask | mask
                else:
                    resized = cv2.resize(
                        mask.astype(np.uint8), (w, h),
                        interpolation=cv2.INTER_NEAREST,
                    ).astype(bool)
                    combined_mask = combined_mask | resized

        # Create masked frame: keep infrastructure, replace background
        # Use blurred random noise instead of solid black so COLMAP's SIFT
        # can still extract features on the structure without false matches
        # on a uniform background.
        noise = np.random.randint(60, 200, frame.shape, dtype=np.uint8)
        noise = cv2.GaussianBlur(noise, (31, 31), 10)
        masked_frame = np.where(combined_mask[:, :, np.newaxis], frame, noise)

        return masked_frame, combined_mask

    def stop(self):
        """Cancel an in-progress recording."""
        self._recording = False
