"""
Reconstruction Validation Engine — Phase 4
==========================================
Validates the quality and completeness of 3D reconstructions before
they are published to the Digital Twin Registry.
"""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

class ReconstructionValidator:
    def __init__(self):
        pass

    def validate(self, structure_id: str, colmap_dir: str, gaussian_dir: str, mesh_dir: str | None = None) -> dict:
        """
        Validates the reconstruction outputs.
        
        Returns:
            { "structure_id", "reconstruction_quality", "gaussian_quality", "overall_score", "valid" }
        """
        logger.info(f"Validating reconstruction for {structure_id}...")
        
        colmap_path = Path(colmap_dir)
        sparse_model = colmap_path / "sparse" / "0"
        cameras = sparse_model / "cameras.bin"
        images = sparse_model / "images.bin"
        points = sparse_model / "points3D.bin"
        colmap_outputs = [cameras, images, points]
        reconstruction_quality = sum(1 for p in colmap_outputs if p.exists() and p.stat().st_size >= 0) / len(colmap_outputs)

        # Validate actual point count — penalize sparse reconstructions
        if points.exists():
            point_size = points.stat().st_size
            estimated_points = max(0, (point_size - 8)) // 43
            logger.info("Validator: ~%d 3D points in reconstruction", estimated_points)
            if estimated_points < 50:
                logger.warning("Very sparse reconstruction: only ~%d points", estimated_points)
                reconstruction_quality *= 0.3
            elif estimated_points < 500:
                reconstruction_quality *= 0.7

        mesh_quality = 0.0
        if mesh_dir:
            mesh_path = Path(mesh_dir)
            mesh_candidates = list(mesh_path.glob("*.obj")) + list(mesh_path.glob("*.ply")) + list(mesh_path.glob("*.glb"))
            mesh_quality = 1.0 if any(p.exists() for p in mesh_candidates) else 0.0

        gaussian_path = Path(gaussian_dir)
        gaussian_outputs = list(gaussian_path.glob("point_cloud/iteration_*/point_cloud.ply"))
        gaussian_quality = 1.0 if gaussian_outputs else 0.0

        overall_score = (reconstruction_quality * 0.45) + (mesh_quality * 0.2) + (gaussian_quality * 0.35)
        is_valid = overall_score >= 0.7
        
        result = {
            "structure_id": structure_id,
            "reconstruction_quality": round(reconstruction_quality, 2),
            "mesh_quality": round(mesh_quality, 2),
            "gaussian_quality": round(gaussian_quality, 2),
            "projection_quality": 0.0,
            "overall_score": round(overall_score, 2),
            "valid": is_valid
        }
        
        logger.info(f"Validation complete for {structure_id}. Score: {result['overall_score']}, Valid: {is_valid}")
        return result
