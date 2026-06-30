"""
Gaussian Twin Merge Renderer — Phase 5
======================================
Manages chunking, streaming, and visibility states of heavy
Gaussian Splat scenes to prevent frontend memory crashes.
"""

import logging
from typing import Dict, List

logger = logging.getLogger(__name__)

class GaussianMergeManager:
    def __init__(self):
        self.active_chunks = {}
        
    def register_twin(self, structure_id: str, ply_path: str):
        """Registers a completed Gaussian Splat .ply file."""
        self.active_chunks[structure_id] = {
            "path": ply_path,
            "status": "ready",
            "size_mb": 250.0 # Mock size
        }
        logger.info(f"Registered Gaussian Twin for {structure_id} at {ply_path}")
        
    def generate_streaming_manifest(self) -> Dict:
        """
        Returns a manifest of all available Gaussian models for the frontend
        to load asynchronously.
        """
        return {
            "global_scene_id": "infra_scene_001",
            "total_twins": len(self.active_chunks),
            "chunks": self.active_chunks
        }
