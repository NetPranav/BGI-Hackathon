"""
Infrastructure Scene Graph Manager — Phase 5
============================================
Maintains the hierarchical data structure of the entire inspection environment.
Used by the frontend to render the interactive 3D scene.
"""

import logging
from typing import Dict, List

logger = logging.getLogger(__name__)

class SceneGraphManager:
    def __init__(self):
        self.graph = {
            "id": "global_infrastructure_001",
            "type": "facility",
            "children": []
        }
        self._node_map = {} # Quick lookup cache
        
    def add_structure(self, structure_id: str, s_type: str, global_alignment: Dict):
        """Adds a structure node to the scene graph."""
        node = {
            "id": structure_id,
            "type": s_type,
            "position": global_alignment.get("global_position", [0,0,0]),
            "rotation": global_alignment.get("global_rotation", [0,0,0]),
            "children": [] # Issues belong to structures
        }
        
        # Prevent duplicates
        existing = next((n for n in self.graph["children"] if n["id"] == structure_id), None)
        if existing:
            existing.update(node)
        else:
            self.graph["children"].append(node)
            self._node_map[structure_id] = node
            
        logger.debug(f"Added {structure_id} to Scene Graph.")

    def add_issue_to_structure(self, structure_id: str, issue_id: str, issue_data: Dict, local_offset: List[float]):
        """Attaches an issue (crack/rust) as a child node of a structure."""
        parent = self._node_map.get(structure_id)
        if not parent:
            logger.warning(f"Cannot add issue {issue_id} to missing structure {structure_id}")
            return
            
        issue_node = {
            "id": issue_id,
            "type": "issue",
            "issue_class": issue_data.get("class_name", "unknown"),
            "severity": issue_data.get("severity", "unknown"),
            "local_offset": local_offset, # Offset from structure center
        }
        
        existing = next((n for n in parent["children"] if n["id"] == issue_id), None)
        if not existing:
            parent["children"].append(issue_node)
            
    def get_full_graph(self) -> Dict:
        return self.graph
