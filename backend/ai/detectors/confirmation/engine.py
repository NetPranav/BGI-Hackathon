"""
Stable Detection Confirmation Engine — Production-Grade Perception
==================================================================
Prevents "flickering" defects on the frontend by buffering YOLO detections.
A defect (crack/rust) must be consistently detected in the same spatial region
for N continuous frames before it is officially confirmed and broadcast.
"""

import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class DetectionConfirmationEngine:
    def __init__(self, confirmation_threshold: int = 3, memory_frames: int = 30):
        self.confirmation_threshold = confirmation_threshold
        self.memory_frames = memory_frames
        
        # Maps an internal defect ID to its tracking state
        self._candidates: Dict[int, Dict[str, Any]] = {}
        self._next_id = 1

    def reset(self):
        """Clear all tracking memory when a new project/video starts."""
        self._candidates.clear()
        self._next_id = 1
        logger.info("DetectionConfirmationEngine memory cleared.")

    def process_detections(self, current_frame_id: int, incoming_defects: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Updates the confirmation buffer with new detections.
        Returns a list of ONLY the confirmed defects to be drawn on the UI.
        """
        confirmed_defects = []
        matched_candidate_ids = set()

        for det in incoming_defects:
            best_match_id = None
            best_iou = 0.0

            # Find matching candidate from history
            for c_id, candidate in self._candidates.items():
                if c_id in matched_candidate_ids:
                    continue
                    
                # Defect must be of the same class (crack == crack)
                if det.get("class_name") != candidate.get("class_name"):
                    continue
                    
                iou = self._calculate_iou(det["bbox"], candidate["bbox"])
                if iou > 0.15 and iou > best_iou:
                    best_iou = iou
                    best_match_id = c_id

            if best_match_id:
                # Update existing candidate
                cand = self._candidates[best_match_id]
                cand["bbox"] = det["bbox"] # Update to latest coordinates
                
                # Compute running average of confidence
                cand["confidence_sum"] = cand.get("confidence_sum", cand["confidence"]) + det.get("confidence", 0.5)
                cand["times_seen"] += 1
                cand["confidence"] = cand["confidence_sum"] / cand["times_seen"]
                
                cand["last_seen_frame"] = current_frame_id
                matched_candidate_ids.add(best_match_id)
            else:
                # Create new candidate
                c_id = self._next_id
                self._next_id += 1
                self._candidates[c_id] = {
                    "issue_id": f"{det.get('class_name', 'issue')}_{c_id:04d}",
                    "class_name": det.get("class_name", "unknown"),
                    "bbox": det["bbox"],
                    "confidence": det.get("confidence", 0.5),
                    "confidence_sum": det.get("confidence", 0.5),
                    "times_seen": 1,
                    "first_seen_frame": current_frame_id,
                    "last_seen_frame": current_frame_id
                }
                matched_candidate_ids.add(c_id)

        # Cleanup lost candidates and extract confirmed ones
        active_candidates = {}
        for c_id, cand in self._candidates.items():
            # If we haven't seen it in memory_frames, it's considered lost forever
            if current_frame_id - cand["last_seen_frame"] > self.memory_frames:
                continue
                
            active_candidates[c_id] = cand
            
            # Is it confirmed? (Seen more times than threshold AND average confidence >= 50%)
            if cand["times_seen"] >= self.confirmation_threshold and cand["confidence"] >= 0.50:
                # Add a "confirmed" flag so downstream knows it's real
                output_det = cand.copy()
                output_det["confirmed"] = True
                
                # If we missed it on THIS exact frame, dim the confidence slightly
                # so the UI can gently fade it out rather than harsh blinking
                if c_id not in matched_candidate_ids:
                    frames_missed = current_frame_id - cand["last_seen_frame"]
                    output_det["confidence"] = max(0.1, output_det["confidence"] - (0.05 * frames_missed))
                    
                confirmed_defects.append(output_det)

        self._candidates = active_candidates
        return confirmed_defects

    @staticmethod
    def _calculate_iou(boxA: List[float], boxB: List[float]) -> float:
        xA = max(boxA[0], boxB[0])
        yA = max(boxA[1], boxB[1])
        xB = min(boxA[2], boxB[2])
        yB = min(boxA[3], boxB[3])
        interArea = max(0, xB - xA + 1) * max(0, yB - yA + 1)
        boxAArea = (boxA[2] - boxA[0] + 1) * (boxA[3] - boxA[1] + 1)
        boxBArea = (boxB[2] - boxB[0] + 1) * (boxB[3] - boxB[1] + 1)
        if (boxAArea + boxBArea - interArea) == 0:
            return 0.0
        return interArea / float(boxAArea + boxBArea - interArea)
