"""
Digital Twin Registry — Phase 4
===============================
Manages the lifecycle, persistence, and retrieval of generated
Digital Twins and their associated 3D issues.
"""

import logging
from typing import Dict, List, Optional
import json
from pathlib import Path

logger = logging.getLogger(__name__)

class DigitalTwinRegistry:
    def __init__(self, storage_dir: str = "data/twins_registry"):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.registry_file = self.storage_dir / "registry.json"
        
        self._twins: Dict[str, dict] = {}
        self._load_registry()

    def load_registry(self):
        """Public reload hook used by app startup."""
        self._load_registry()

    def _load_registry(self):
        if self.registry_file.exists():
            try:
                with open(self.registry_file, "r") as f:
                    self._twins = json.load(f)
                logger.info(f"Loaded {len(self._twins)} digital twins from registry.")
            except Exception as e:
                logger.error(f"Failed to load registry: {e}")

    def _save_registry(self):
        try:
            with open(self.registry_file, "w") as f:
                json.dump(self._twins, f, indent=4)
        except Exception as e:
            logger.error(f"Failed to save registry: {e}")

    def register_twin(self, twin_data: dict) -> bool:
        """
        Registers a new digital twin or updates an existing one.
        Expected data format:
        { "structure_id": "...", "reconstruction_status": "...", "gaussian_model_path": "...", "mesh_path": "...", "issues": [], "quality_score": 0.9 }
        """
        s_id = twin_data.get("structure_id")
        if not s_id:
            logger.error("Cannot register twin without structure_id")
            return False
            
        self._twins[s_id] = twin_data
        self._save_registry()
        logger.info(f"Registered digital twin for structure: {s_id}")
        return True

    def update_status(self, structure_id: str, status: str, **metadata) -> bool:
        """Create or update a twin status entry while reconstruction is running."""
        if not structure_id:
            return False
        current = self._twins.get(structure_id, {"structure_id": structure_id})
        current.update(metadata)
        current["reconstruction_status"] = status
        self._twins[structure_id] = current
        self._save_registry()
        return True

    def get_twin(self, structure_id: str) -> Optional[dict]:
        return self._twins.get(structure_id)

    def get_all_twins(self) -> List[dict]:
        return list(self._twins.values())

    def get_frontend_manifest(self) -> List[dict]:
        """Return compact frontend-ready availability metadata."""
        manifest = []
        for twin in self._twins.values():
            mesh_path = twin.get("mesh_path")
            gaussian_path = twin.get("gaussian_model_path")
            manifest.append({
                "structure_id": twin.get("structure_id"),
                "reconstruction_status": twin.get("reconstruction_status", "unknown"),
                "twin_ready": twin.get("reconstruction_status") == "completed",
                "mesh_available": bool(mesh_path),
                "gaussian_available": bool(gaussian_path),
                "mesh_path": mesh_path,
                "gaussian_model_path": gaussian_path,
                "issues": twin.get("issues", []),
                "quality_score": twin.get("quality_score", 0.0),
            })
        return manifest
        
    def add_projected_issues(self, structure_id: str, issues: List[dict]):
        if structure_id in self._twins:
            if "issues" not in self._twins[structure_id]:
                self._twins[structure_id]["issues"] = []
            
            # Update or append issues
            existing_issues = {i["issue_id"]: i for i in self._twins[structure_id]["issues"]}
            for issue in issues:
                existing_issues[issue["issue_id"]] = issue
                
            self._twins[structure_id]["issues"] = list(existing_issues.values())
            self._save_registry()
            logger.info(f"Added {len(issues)} projected issues to twin {structure_id}")
            return True
        return False
