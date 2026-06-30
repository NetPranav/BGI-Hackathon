import os
import sys
import shutil
from pathlib import Path

# Add project root to path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from backend.reconstruction.colmap.runner import ColmapRunner

def test_colmap():
    # Setup test workspace (must use absolute path for COLMAP on Windows)
    workspace = Path(os.path.abspath("data/test_colmap_workspace"))
    if workspace.exists():
        shutil.rmtree(workspace)
    workspace.mkdir(parents=True, exist_ok=True)
    
    images_dir = workspace / "images"
    images_dir.mkdir(exist_ok=True)
    
    # Copy some images from the snapshots directory for a quick test
    source_dir = Path(os.path.abspath("data/missions/30fc36b5/snapshots"))
    # Take 15 consecutive images to ensure they have overlapping features
    images_to_copy = sorted(list(source_dir.glob("crack_*.jpg")))[:15]
    
    if not images_to_copy:
        print("No images found for testing in data/missions/30fc36b5/snapshots")
        return
        
    for img in images_to_copy:
        shutil.copy(img, images_dir / img.name)
        
    print(f"Copied {len(images_to_copy)} images for COLMAP testing to {images_dir}")
    
    # Initialize ColmapRunner
    # Use the colmap.exe in the reconstruction_tools/colmap/bin directory directly
    colmap_bin = os.path.abspath("reconstruction_tools/colmap/bin/colmap.exe")
    
    print(f"Using COLMAP binary at: {colmap_bin}")
    runner = ColmapRunner(colmap_bin=colmap_bin)
    
    print("--------------------------------------------------")
    print("Starting COLMAP sparse reconstruction test...")
    print("--------------------------------------------------")
    
    try:
        success = runner.run_sparse_reconstruction(str(workspace))
        if success:
            print("\n[OK] COLMAP sparse reconstruction completed successfully!")
            print("Generated files:")
            for root, dirs, files in os.walk(workspace):
                for file in files:
                    print(f"  - {os.path.relpath(os.path.join(root, file), workspace)}")
        else:
            print("\n[FAIL] COLMAP reconstruction failed or returned False.")
    except Exception as e:
        print(f"\n[ERROR] Error during COLMAP reconstruction: {e}")

if __name__ == "__main__":
    test_colmap()
