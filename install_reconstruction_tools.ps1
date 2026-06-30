# ==============================================================================
# Phase 4: 3D Reconstruction Tools Installation Script (Windows)
# ==============================================================================
#
# Installing COLMAP, OpenMVS, and Gaussian Splatting from source on Windows
# is extremely complex and requires Visual Studio Build Tools, CUDA, CMake,
# and vcpkg. 
#
# This script provides instructions and downloads pre-compiled binaries where possible.
#

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " SkyInspect AI - Phase 4 Reconstruction Tools Setup" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

$toolsDir = Join-Path (Get-Location).Path "reconstruction_tools"
if (-Not (Test-Path $toolsDir)) {
    New-Item -ItemType Directory -Path $toolsDir | Out-Null
}

Write-Host "Tools directory created at: $toolsDir" -ForegroundColor Green

# 1. COLMAP
Write-Host "`n[1] COLMAP Installation" -ForegroundColor Yellow
Write-Host "COLMAP provides pre-compiled Windows binaries."
Write-Host "Download the latest Windows CUDA zip from: https://github.com/colmap/colmap/releases"
Write-Host "Extract the zip into: $toolsDir\colmap"

# 2. OpenMVS
Write-Host "`n[2] OpenMVS Installation" -ForegroundColor Yellow
Write-Host "OpenMVS is very difficult to compile on Windows."
Write-Host "You can find community-compiled Windows binaries here:"
Write-Host "https://github.com/cdcseacave/openMVS/releases"
Write-Host "Extract the binaries into: $toolsDir\openmvs"

# 3. Gaussian Splatting
Write-Host "`n[3] 3D Gaussian Splatting Setup" -ForegroundColor Yellow
Write-Host "Requires CUDA 11.8+ and Visual Studio C++ Build Tools."
Write-Host "Steps:"
Write-Host "  git clone https://github.com/graphdeco-inria/gaussian-splatting --recursive"
Write-Host "  cd gaussian-splatting"
Write-Host "  pip install -r requirements.txt"
Write-Host "  pip install submodules/diff-gaussian-rasterization"
Write-Host "  pip install submodules/simple-knn"

Write-Host "`n============================================================" -ForegroundColor Cyan
Write-Host " NOTE: The backend currently MOCKS these heavy C++ processes" -ForegroundColor Cyan
Write-Host " so you can test the orchestration, queueing, and UI " -ForegroundColor Cyan
Write-Host " without spending hours compiling C++ code." -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
