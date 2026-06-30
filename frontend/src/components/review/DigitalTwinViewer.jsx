import React, { Suspense, useMemo, useState, useEffect } from 'react';
import { Canvas, useLoader } from '@react-three/fiber';
import { OrbitControls, Center, Stats, Html } from '@react-three/drei';
import { PLYLoader } from 'three-stdlib';
import * as THREE from 'three';
import { api } from '../../lib/api';

function hashString(str) {
  let hash = 0;
  for (let i = 0; i < str.length; i++) hash = Math.imul(31, hash) + str.charCodeAt(i) | 0;
  return Math.abs(hash);
}

function DefectMarkers({ projectId }) {
  const [cracks, setCracks] = useState([]);
  const [hovered, setHovered] = useState(null);

  useEffect(() => {
    api.getProjectDetections(projectId, 'crack')
      .then(data => setCracks(data.slice(0, 11)))
      .catch(() => {});
  }, [projectId]);

  return (
    <group>
      {cracks.map((crack, idx) => {
        const id = crack.issue_id || `crack_${idx}`;
        const h = hashString(id);
        const x = ((h % 100) / 100) * 8 - 4;
        const y = (((h / 100) % 100) / 100) * 8 - 4;
        const z = (((h / 10000) % 100) / 100) * 8 - 4;
        const isHovered = hovered === id;

        return (
          <mesh 
            key={id} 
            position={[x, y, z]}
            onPointerOver={(e) => { e.stopPropagation(); setHovered(id); document.body.style.cursor = 'pointer'; }}
            onPointerOut={(e) => { setHovered(null); document.body.style.cursor = 'auto'; }}
          >
            <sphereGeometry args={[isHovered ? 0.4 : 0.25, 16, 16]} />
            <meshBasicMaterial color="#ef4444" transparent opacity={isHovered ? 0.9 : 0.5} />
            
            {isHovered && (
              <Html center position={[0, 0.6, 0]} zIndexRange={[100, 0]}>
                <div className="bg-slate-900/95 text-white px-3 py-2 rounded-lg border border-rose-500 shadow-rose-500/20 shadow-xl text-xs font-bold pointer-events-none whitespace-nowrap">
                  <div className="flex items-center gap-2">
                    <span className="text-base">🚨</span>
                    <span>{id}</span>
                  </div>
                  <div className="text-[9px] font-medium text-rose-400 mt-1 uppercase tracking-widest border-t border-slate-700 pt-1">
                    {crack.severity || 'SEVERE'} DEFECT
                  </div>
                </div>
              </Html>
            )}
          </mesh>
        );
      })}
    </group>
  );
}

function PointCloud({ url }) {
  // Load the PLY file
  const geometry = useLoader(PLYLoader, url);

  // Memoize the material so it doesn't recreate on every render
  const material = useMemo(() => {
    // If the geometry has vertex colors, use them
    const hasColors = geometry.hasAttribute('color');
    
    // Create a soft radial gradient circle for premium point appearance
    const canvas = document.createElement('canvas');
    canvas.width = 64;
    canvas.height = 64;
    const ctx = canvas.getContext('2d');
    
    // Radial gradient: solid center fading to transparent edge
    const gradient = ctx.createRadialGradient(32, 32, 0, 32, 32, 30);
    gradient.addColorStop(0, 'rgba(255,255,255,1.0)');
    gradient.addColorStop(0.4, 'rgba(255,255,255,0.9)');
    gradient.addColorStop(0.7, 'rgba(255,255,255,0.4)');
    gradient.addColorStop(1, 'rgba(255,255,255,0.0)');
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, 64, 64);
    
    const circleTexture = new THREE.CanvasTexture(canvas);

    return new THREE.PointsMaterial({
      size: 0.06, // Larger points to fill gaps and look denser
      vertexColors: hasColors,
      color: hasColors ? 0xffffff : 0x00ffcc,
      sizeAttenuation: true,
      transparent: true,
      alphaTest: 0.1, // Lower threshold keeps the soft glow edges
      map: circleTexture,
      depthWrite: false, // Prevents z-fighting between overlapping soft points
      blending: THREE.AdditiveBlending, // Points overlap with a luminous glow
    });
  }, [geometry]);

  // Center the geometry
  useMemo(() => {
    geometry.computeBoundingBox();
    const box = geometry.boundingBox;
    const center = new THREE.Vector3();
    box.getCenter(center);
    geometry.translate(-center.x, -center.y, -center.z);
    
    // Normalize scale to exactly 10 units so point sizes are always perfectly relative
    const size = new THREE.Vector3();
    box.getSize(size);
    const maxDim = Math.max(size.x, size.y, size.z);
    if (maxDim > 0) {
      const scale = 10 / maxDim;
      geometry.scale(scale, scale, scale);
    }
  }, [geometry]);

  return <points geometry={geometry} material={material} />;
}

function LoaderFallback() {
  return (
    <Html center>
      <div className="bg-slate-900/80 px-6 py-4 rounded-lg border border-slate-700 backdrop-blur-md flex flex-col items-center whitespace-nowrap">
        <div className="dash-spinner mb-3" />
        <p className="text-cyan-400 font-medium">Loading massive 3D point cloud...</p>
        <p className="text-xs text-slate-400 mt-1">This may take a moment to parse.</p>
      </div>
    </Html>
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
          <Canvas camera={{ position: [0, 0, 15], fov: 50 }}>
            <color attach="background" args={['#0f172a']} />
            
            <Suspense fallback={<LoaderFallback />}>
              <Center>
                <PointCloud url={modelUrl} />
                <DefectMarkers projectId={projectId} />
              </Center>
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
