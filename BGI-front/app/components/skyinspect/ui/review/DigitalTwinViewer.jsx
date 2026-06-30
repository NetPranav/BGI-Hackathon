"use client";
import React, { Suspense, useMemo } from 'react';
import { Canvas, useLoader } from '@react-three/fiber';
import { OrbitControls, Stage, Stats } from '@react-three/drei';
import { PLYLoader } from 'three-stdlib';
import * as THREE from 'three';

function PointCloud({ url }) {
  // Load the PLY file
  const geometry = useLoader(PLYLoader, url);

  // Memoize the material so it doesn't recreate on every render
  const material = useMemo(() => {
    // If the geometry has vertex colors, use them
    const hasColors = geometry.hasAttribute('color');
    
    return new THREE.PointsMaterial({
      size: 0.05,
      vertexColors: hasColors,
      color: hasColors ? 0xffffff : 0x00ffcc, // Fallback color if no vertex colors
      sizeAttenuation: true,
      transparent: true,
      opacity: 0.9,
    });
  }, [geometry]);

  // Center the geometry
  useMemo(() => {
    geometry.computeBoundingBox();
    const box = geometry.boundingBox;
    const center = new THREE.Vector3();
    box.getCenter(center);
    geometry.translate(-center.x, -center.y, -center.z);
    
    // Scale down if it's too huge
    const size = new THREE.Vector3();
    box.getSize(size);
    const maxDim = Math.max(size.x, size.y, size.z);
    if (maxDim > 10) {
      const scale = 10 / maxDim;
      geometry.scale(scale, scale, scale);
    }
  }, [geometry]);

  return <points geometry={geometry} material={material} />;
}

function LoaderFallback() {
  return (
    <div className="absolute inset-0 pointer-events-none flex items-center justify-center z-10" id="loader-overlay">
      <div className="bg-slate-900/80 px-6 py-4 rounded-lg border border-slate-700 backdrop-blur-md flex flex-col items-center">
        <div className="dash-spinner mb-3" />
        <p className="text-cyan-400 font-medium">Loading massive 3D point cloud...</p>
        <p className="text-xs text-slate-400 mt-1">This may take a moment to parse.</p>
      </div>
    </div>
  );
}

export default function DigitalTwinViewer({ projectId, onClose }) {
  const modelUrl = `/api/reconstruction/models/${projectId}/pointcloud`;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/90 backdrop-blur-sm p-4">
      <div className="w-full h-full max-w-6xl max-h-[90vh] bg-slate-900 border border-slate-700 rounded-xl shadow-2xl flex flex-col overflow-hidden">
        
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-slate-800 bg-slate-900/50">
          <div>
            <h2 className="text-lg font-semibold text-slate-200 flex items-center">
              <span className="mr-2">🌐</span> Interactive 3D Digital Twin
            </h2>
            <p className="text-xs text-slate-400 mt-1">
              Drag to rotate. Scroll to zoom. Right-click to pan.
            </p>
          </div>
          <button 
            onClick={onClose}
            className="px-4 py-2 bg-slate-800 hover:bg-rose-900/50 hover:text-rose-400 text-slate-300 rounded border border-slate-700 transition-colors"
          >
            Close Viewer
          </button>
        </div>

        {/* 3D Canvas */}
        <div className="flex-1 relative bg-gradient-to-b from-slate-900 to-slate-950">
          <Canvas camera={{ position: [0, 2, 5], fov: 50 }}>
            <color attach="background" args={['#0f172a']} />
            <fog attach="fog" args={['#0f172a', 5, 15]} />
            
            <Suspense fallback={<LoaderFallback />}>
              <Stage environment="city" intensity={0.5}>
                <PointCloud url={modelUrl} />
              </Stage>
            </Suspense>

            <OrbitControls 
              makeDefault 
              autoRotate 
              autoRotateSpeed={0.5}
              enableDamping 
              dampingFactor={0.05} 
            />
            <Stats className="!absolute !top-4 !left-4" />
          </Canvas>
        </div>
      </div>
    </div>
  );
}
