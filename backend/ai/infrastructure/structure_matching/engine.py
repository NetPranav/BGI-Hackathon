"""
Structure Matching Engine - Persistent Identity Management
==========================================================
Matches newly embedded structures against the World Model's known structures
using CLIP embeddings, mask IoU, and spatial proximity.
"""

import logging
from typing import List, Dict
import numpy as np

logger = logging.getLogger(__name__)

class StructureMatchingEngine:
    def __init__(self, similarity_threshold: float = 0.85):
        self.similarity_threshold = similarity_threshold
        self.known_structures = {} # local cache, synced with world_model
        
    def _cosine_similarity(self, v1, v2):
        return np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))
        
    def match_identities(self, current_structures: List[Dict], world_model_structures: Dict) -> List[Dict]:
        """
        Assigns consistent structure_ids by matching CLIP embeddings and SAM-2 tracking IDs.
        """
        if not current_structures:
            return []
            
        matched_structures = []
        
        for struct in current_structures:
            emb = np.array(struct.get("embedding_vector", []))
            has_embedding = len(emb) > 0
                
            best_match_id = None
            best_score = -1.0
            
            # 1. First try to match by SAM-2 tracking ID (if propagated)
            sam_tracking_id = struct.get("tracking_id")
            if sam_tracking_id:
                for known_id, known_data in world_model_structures.items():
                    if known_data.get("tracking_id") == sam_tracking_id:
                        best_match_id = known_id
                        best_score = 1.0 # Perfect match
                        break
            
            # 2. Compare against known structures in world model via CLIP if no SAM-2 ID match
            if not best_match_id and has_embedding:
                for known_id, known_data in world_model_structures.items():
                    known_emb = np.array(known_data.get("embedding_vector", []))
                    if len(known_emb) > 0 and known_data.get("class_name") == struct.get("class_name"):
                        sim = self._cosine_similarity(emb, known_emb)
                        if sim > best_score:
                            best_score = sim
                            best_match_id = known_id
                        
            # If a match is found above threshold, assign that ID
            if best_match_id and best_score >= self.similarity_threshold:
                struct["structure_id"] = best_match_id
                struct["match_confidence"] = float(best_score)
                struct["tracking_persistence"] = world_model_structures[best_match_id].get("tracking_persistence", 0) + 1
                logger.debug(f"Matched {struct['class_name']} to {best_match_id} (score: {best_score:.2f})")
            else:
                # Generate new ID
                class_prefix = struct.get("class_name", "structure").replace(" ", "_").lower()
                # Find max index for this class
                idx = 1
                for known_id in world_model_structures.keys():
                    if known_id.startswith(f"{class_prefix}_"):
                        try:
                            curr_idx = int(known_id.split("_")[-1])
                            idx = max(idx, curr_idx + 1)
                        except ValueError:
                            pass
                            
                new_id = f"{class_prefix}_{idx:03d}"
                struct["structure_id"] = new_id
                struct["match_confidence"] = 1.0 # Brand new
                struct["tracking_persistence"] = 1
                logger.info(f"Registered new structure: {new_id}")
                
            matched_structures.append(struct)
            
        return matched_structures
