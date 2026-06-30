"""
COLMAP Reconstruction Runner — Phase 4
======================================
Wraps COLMAP CLI for sparse reconstruction, generating point clouds
and camera poses required for Gaussian Splatting and OpenMVS.
"""

import logging
import subprocess
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)

class ColmapRunner:
    def __init__(self, colmap_bin: str = "colmap", timeout_seconds: int = 7200):
        self.colmap_bin = colmap_bin
        self.timeout_seconds = timeout_seconds

    def _resolve_bin(self) -> str:
        path = Path(self.colmap_bin)
        if path.exists():
            resolved = str(path)
        else:
            found = shutil.which(self.colmap_bin)
            if found:
                resolved = found
            else:
                raise FileNotFoundError(f"COLMAP binary not found: {self.colmap_bin}")
                
        # CRITICAL FIX FOR WINDOWS: COLMAP.bat fails if the path has spaces.
        # Bypass the batch file and directly call bin/colmap.exe if it exists.
        if resolved.lower().endswith(".bat"):
            exe_path = Path(resolved).parent / "bin" / "colmap.exe"
            if exe_path.exists():
                logger.info("Bypassing COLMAP.bat to avoid path space issues. Using: %s", exe_path)
                return str(exe_path)
        
        return resolved

    def _run(self, args: list[str], cwd: Path, progress_callback=None) -> None:
        logger.info("Executing COLMAP: %s", " ".join(args))
        import re
        debug_log_path = cwd / "colmap_debug.log"
        with open(debug_log_path, "a", encoding="utf-8") as f:
            f.write(f"\n--- EXECUTING: {' '.join(args)} ---\n")
            
        process = subprocess.Popen(
            args,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8',
            errors='replace'
        )
        
        stdout_lines = []
        with open(debug_log_path, "a", encoding="utf-8") as f:
            for line in process.stdout:
                f.write(line)
                stdout_lines.append(line)
                if len(stdout_lines) > 2000:
                    stdout_lines = stdout_lines[-2000:]
                    
                if progress_callback:
                    line_lower = line.lower()
                    p_val = None
                    if "feature_extractor" in args:
                        match = re.search(r'processed image (\d+) / (\d+)', line_lower)
                        if match:
                            p_val = int(match.group(1)) / max(1, int(match.group(2)))
                    elif "exhaustive_matcher" in args:
                        if "matching block" in line_lower:
                            p_val = 0.5
                    elif "mapper" in args:
                        if "registering image" in line_lower:
                            match = re.search(r'#(\d+)', line_lower)
                            if match:
                                p_val = min(0.99, int(match.group(1)) / 200.0)
                                
                    progress_callback(p_val, line.strip())

        process.wait(timeout=self.timeout_seconds)
        
        # Summary logging for debugging silent failures
        registered_count = sum(1 for l in stdout_lines if 'registering image' in l.lower())
        feature_lines = sum(1 for l in stdout_lines if 'features' in l.lower())
        logger.info(
            "COLMAP step complete: returncode=%d, registered_images=%d, feature_lines=%d",
            process.returncode, registered_count, feature_lines
        )
        
        if process.returncode != 0:
            raise RuntimeError(f"COLMAP failed ({process.returncode}): {''.join(stdout_lines[-50:])}")

    def run_sparse_reconstruction(self, workspace_dir: str, progress_callback=None) -> bool:
        """
        Runs the full COLMAP sparse reconstruction pipeline:
        feature extraction, exhaustive matching, and mapping.
        """
        logger.info("Starting COLMAP sparse reconstruction in %s", workspace_dir)
        ws = Path(workspace_dir).absolute()
        images_dir = ws / "images"
        database_path = ws / "database.db"
        sparse_dir = ws / "sparse"
        dense_dir = ws / "dense"
        
        if not images_dir.exists() or not any(images_dir.glob("*")):
            raise FileNotFoundError(f"COLMAP images directory is empty: {images_dir}")

        sparse_dir.mkdir(parents=True, exist_ok=True)
        dense_dir.mkdir(parents=True, exist_ok=True)

        colmap = self._resolve_bin()
        
        # Estimate camera intrinsics from the first image
        # For a typical drone camera with ~70° horizontal FOV:
        #   f ≈ width / (2 * tan(FOV/2)) ≈ width * 0.714
        import cv2 as _cv2
        camera_params = None
        sample_images = sorted(images_dir.glob("*"))
        for sample_path in sample_images:
            sample = _cv2.imread(str(sample_path))
            if sample is not None:
                img_h, img_w = sample.shape[:2]
                estimated_focal = img_w * 0.714
                # OPENCV model: fx, fy, cx, cy, k1, k2, p1, p2
                camera_params = f"{estimated_focal},{estimated_focal},{img_w/2},{img_h/2},0.0,0.0,0.0,0.0"
                logger.info(
                    "Estimated OPENCV camera params from %dx%d frame: %s",
                    img_w, img_h, camera_params,
                )
                break

        def _cb(stage_base: float, stage_weight: float):
            return lambda p, line: progress_callback(stage_base + p * stage_weight if p is not None else None, line) if progress_callback else None

        feature_extractor_args = [
            colmap, "feature_extractor",
            "--database_path", str(database_path),
            "--image_path", str(images_dir),
            "--ImageReader.single_camera", "1",
            "--ImageReader.camera_model", "OPENCV",
            "--SiftExtraction.use_gpu", "1",
            "--SiftExtraction.max_num_features", "16384",
        ]
        if camera_params:
            feature_extractor_args += ["--ImageReader.camera_params", camera_params]

        self._run(feature_extractor_args, ws, progress_callback=_cb(0.0, 0.4))
        
        self._run([
            colmap, "exhaustive_matcher",
            "--database_path", str(database_path),
            "--SiftMatching.use_gpu", "1",
            "--SiftMatching.max_num_matches", "32768",
        ], ws, progress_callback=_cb(0.4, 0.2))
        
        self._run([
            colmap, "mapper",
            "--database_path", str(database_path),
            "--image_path", str(images_dir),
            "--output_path", str(sparse_dir),
            "--Mapper.ba_global_max_refinements", "5",
            "--Mapper.tri_complete_max_transitivity", "5",
        ], ws, progress_callback=_cb(0.6, 0.3))

        sparse_model = sparse_dir / "0"
        if not (sparse_model / "cameras.bin").exists():
            raise RuntimeError("COLMAP mapper completed without sparse/0/cameras.bin")

        # Validate that the reconstruction actually produced 3D points
        points_file = sparse_model / "points3D.bin"
        if points_file.exists():
            point_size = points_file.stat().st_size
            # points3D.bin: 8-byte header + ~43 bytes per point minimum
            estimated_points = max(0, (point_size - 8)) // 43
            logger.info(
                "COLMAP produced ~%d 3D points (file size: %d bytes)",
                estimated_points, point_size,
            )
            if estimated_points < 100:
                raise RuntimeError(
                    f"COLMAP reconstruction too sparse: ~{estimated_points} points. "
                    "Need at least 100. Check image quality, overlap, and masking."
                )
        else:
            raise RuntimeError("COLMAP mapper produced no points3D.bin")

        # Convert sparse model to PLY so it can be viewed immediately in the UI!
        sparse_ply = sparse_model / "sparse.ply"
        self._run([
            colmap, "model_converter",
            "--input_path", str(sparse_model),
            "--output_path", str(sparse_ply),
            "--output_type", "PLY"
        ], ws)

        # Undistort into dense workspace for OpenMVS and Gaussian training.
        self._run([
            colmap, "image_undistorter",
            "--image_path", str(images_dir),
            "--input_path", str(sparse_model),
            "--output_path", str(dense_dir),
            "--output_type", "COLMAP",
        ], ws, progress_callback=_cb(0.9, 0.1))

        logger.info("COLMAP sparse reconstruction completed successfully.")
        return True

    def run_dense_reconstruction(self, workspace_dir: str) -> bool:
        """Run COLMAP dense stereo and meshing as an OpenMVS fallback."""
        ws = Path(workspace_dir).absolute()
        dense_dir = ws / "dense"
        mesh_dir = ws / "mesh"
        mesh_dir.mkdir(parents=True, exist_ok=True)
        colmap = self._resolve_bin()

        if not (dense_dir / "sparse").exists():
            raise FileNotFoundError(f"COLMAP dense workspace missing: {dense_dir / 'sparse'}")

        self._run([
            colmap, "patch_match_stereo",
            "--workspace_path", str(dense_dir),
            "--workspace_format", "COLMAP",
            "--PatchMatchStereo.geom_consistency", "true",
        ], ws)

        dense_ply = dense_dir / "dense.ply"
        self._run([
            colmap, "stereo_fusion",
            "--workspace_path", str(dense_dir),
            "--workspace_format", "COLMAP",
            "--input_type", "geometric",
            "--output_path", str(dense_ply),
        ], ws)

        mesh_ply = mesh_dir / "mesh.ply"
        self._run([
            colmap, "poisson_mesher",
            "--input_path", str(dense_ply),
            "--output_path", str(mesh_ply),
        ], ws)

        if not mesh_ply.exists():
            raise RuntimeError("COLMAP dense reconstruction completed without mesh.ply")
        logger.info("COLMAP dense reconstruction fallback completed successfully.")
        return True
