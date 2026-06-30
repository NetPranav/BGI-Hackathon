"""
OpenMVS Reconstruction Runner — Phase 4
=======================================
Takes COLMAP sparse output and densifies it to create a high-quality
textured 3D mesh (OBJ, PLY, GLB).
"""

import logging
import subprocess
import os
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)

class OpenMVSRunner:
    def __init__(self, openmvs_bin_dir: str = "", timeout_seconds: int = 7200):
        self.bin_dir = openmvs_bin_dir
        self.timeout_seconds = timeout_seconds

    def get_bin(self, name: str) -> str:
        candidates = []
        if self.bin_dir:
            candidates.append(Path(self.bin_dir) / f"{name}.exe")
            candidates.append(Path(self.bin_dir) / name)
        candidates.append(Path(name))
        for candidate in candidates:
            if candidate.exists():
                return str(candidate)
        found = shutil.which(name)
        if found:
            return found
        raise FileNotFoundError(f"OpenMVS binary not found: {name} (dir={self.bin_dir})")

    def _run(self, args: list[str], cwd: Path, progress_callback=None) -> None:
        logger.info("Executing OpenMVS: %s", " ".join(args))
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
        for line in process.stdout:
            stdout_lines.append(line)
            if len(stdout_lines) > 2000:
                stdout_lines = stdout_lines[-2000:]
            if progress_callback:
                progress_callback(None, line.strip())

        process.wait(timeout=self.timeout_seconds)
        if process.returncode != 0:
            raise RuntimeError(f"OpenMVS failed ({process.returncode}): {''.join(stdout_lines[-50:])}")

    def run_dense_reconstruction(self, workspace_dir: str, colmap_sparse_dir: str, progress_callback=None) -> bool:
        """
        Runs OpenMVS pipeline: DensifyPointCloud -> ReconstructMesh -> TextureMesh
        """
        logger.info("Starting OpenMVS dense reconstruction in %s", workspace_dir)
        ws = Path(workspace_dir)
        mesh_dir = ws / "mesh"
        mesh_dir.mkdir(parents=True, exist_ok=True)
        mvs_file = ws / "scene.mvs"

        self._run([
            self.get_bin("InterfaceCOLMAP"),
            "-i", str(colmap_sparse_dir),
            "-o", str(mvs_file),
            "--image-folder", str(ws / "images"),
        ], ws, progress_callback)
        self._run([self.get_bin("DensifyPointCloud"), str(mvs_file)], ws, progress_callback)

        dense_mvs = ws / "scene_dense.mvs"
        self._run([self.get_bin("ReconstructMesh"), str(dense_mvs)], ws, progress_callback)

        mesh_mvs = ws / "scene_dense_mesh.mvs"
        self._run([self.get_bin("TextureMesh"), str(mesh_mvs), "--export-type", "obj"], ws, progress_callback)

        for candidate in [ws / "scene_dense_mesh_texture.obj", ws / "scene_dense_mesh.obj"]:
            if candidate.exists():
                target = mesh_dir / "mesh.obj"
                if target.exists():
                    target.unlink()
                candidate.replace(target)
                break

        logger.info("OpenMVS dense reconstruction completed successfully.")
        return True
