"""
Video Mask Propagation Engine
=============================
Stores and propagates infrastructure masks temporally across frames.
When Grounding DINO + SAM2 produce fresh detections (Path A), they are stored here.
On every frame (Path B), the engine returns the currently active masks with
confidence decay, providing persistent tracking between heavy inference cycles.
"""

import logging
import copy
import numpy as np
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class VideoMaskPropagationEngine:
    def __init__(self, adapter=None, refresh_interval: int = 30):
        self.adapter = adapter
        self.refresh_interval = refresh_interval
        self.active_tracks: Dict[str, Dict[str, Any]] = {}
        self._next_id = 0
        
    def process_new_detections(self, frame_idx: int, frame: np.ndarray, detections: List[Dict[str, Any]]):
        """
        When Grounding DINO + SAM2 produce fresh segmented structures, store them
        as active tracks for temporal propagation.
        """
        if not detections:
            return
            
        logger.debug(f"Storing {len(detections)} segmented structures for propagation at frame {frame_idx}")
        
        # Match incoming detections to existing tracks by IoU or proximity
        used_tracks = set()
        
        for det in detections:
            bbox = det.get("bbox", [0, 0, 0, 0])
            class_name = det.get("class_name", "unknown")
            
            # Try to find an existing track that overlaps with this detection
            best_match_id = None
            best_iou = 0.3  # Minimum IoU threshold to consider a match
            
            for track_id, track in self.active_tracks.items():
                if track_id in used_tracks:
                    continue
                if track.get("class_name") != class_name:
                    continue
                    
                iou = self._compute_iou(bbox, track.get("bbox", [0, 0, 0, 0]))
                if iou > best_iou:
                    best_iou = iou
                    best_match_id = track_id
            
            if best_match_id:
                # Update existing track with fresh detection data
                used_tracks.add(best_match_id)
                self.active_tracks[best_match_id].update({
                    "bbox": bbox,
                    "mask": det.get("mask"),
                    "polygon": det.get("polygon", []),
                    "confidence": det.get("confidence", 0.9),
                    "tracking_confidence": 1.0,  # Reset confidence on fresh detection
                    "mask_area": det.get("mask_area", 0),
                    "frames_tracked": self.active_tracks[best_match_id].get("frames_tracked", 0) + 1,
                    "last_refresh_frame": frame_idx,
                })
            else:
                # Create a new track
                track_id = f"track_{self._next_id}"
                self._next_id += 1
                
                self.active_tracks[track_id] = {
                    "structure_id": det.get("structure_id", track_id),
                    "tracking_id": track_id,
                    "class_name": class_name,
                    "bbox": bbox,
                    "mask": det.get("mask"),
                    "polygon": det.get("polygon", []),
                    "confidence": det.get("confidence", 0.9),
                    "tracking_confidence": 1.0,
                    "mask_area": det.get("mask_area", 0),
                    "frames_tracked": 1,
                    "last_refresh_frame": frame_idx,
                    "prompt_used": det.get("prompt_used", ""),
                    "source": "grounded_sam2",
                }
                logger.info(f"New propagation track: {track_id} ({class_name})")

    def propagate(self, frame_idx: int, frame: np.ndarray) -> List[Dict[str, Any]]:
        """
        Returns all currently active tracks. On intermediate frames (between 
        DINO refreshes), the tracks persist with slow confidence decay.
        """
        if not self.active_tracks:
            return []
            
        propagated_list = []
        stale_ids = []
        
        for track_id, track in self.active_tracks.items():
            # Slow confidence decay between refreshes
            frames_since_refresh = frame_idx - track.get("last_refresh_frame", 0)
            decay = min(frames_since_refresh * 0.005, 0.5)  # Max 50% decay
            track["tracking_confidence"] = max(0.3, 1.0 - decay)
            track["frames_tracked"] = track.get("frames_tracked", 0) + 1
            
            # Remove very stale tracks (not refreshed for 200+ frames)
            if frames_since_refresh > 200 and track["tracking_confidence"] <= 0.3:
                stale_ids.append(track_id)
                continue
            
            # Return a copy so downstream processing doesn't mutate our state
            propagated_list.append(copy.copy(track))
        
        for stale_id in stale_ids:
            logger.info(f"Removing stale track: {stale_id}")
            del self.active_tracks[stale_id]
            
        return propagated_list
    
    def _compute_iou(self, box_a, box_b) -> float:
        """Compute IoU between two [x1,y1,x2,y2] bounding boxes."""
        x1 = max(box_a[0], box_b[0])
        y1 = max(box_a[1], box_b[1])
        x2 = min(box_a[2], box_b[2])
        y2 = min(box_a[3], box_b[3])
        
        inter = max(0, x2 - x1) * max(0, y2 - y1)
        area_a = max(0, box_a[2] - box_a[0]) * max(0, box_a[3] - box_a[1])
        area_b = max(0, box_b[2] - box_b[0]) * max(0, box_b[3] - box_b[1])
        union = area_a + area_b - inter
        
        if union == 0:
            return 0.0
        return inter / union

    def reset(self):
        """Clear all active tracks."""
        self.active_tracks.clear()
        self._next_id = 0
