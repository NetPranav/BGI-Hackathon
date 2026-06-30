"use client";
import React, { useState, useEffect, useRef, useMemo, useCallback } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { OrbitControls, Html, Environment } from '@react-three/drei';
import * as THREE from 'three';

/**
 * DigitalTwinViewer — Phase 9: Real 3D Point Cloud Viewer
 * 
 * Loads actual PLY point clouds from COLMAP reconstruction
 * and renders them with infrastructure (green) / defect (red) coloring.
 */

// ─── PLY Loader ────────────────────────────────────────────────
function parsePLY(buffer) {
  const text = new TextDecoder().decode(buffer);
  const lines = text.split('\n');
  
  let vertexCount = 0;
  let headerEnd = 0;
  let hasColor = false;
  
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    if (line.startsWith('element vertex')) {
      vertexCount = parseInt(line.split(' ')[2]);
    }
    if (line.includes('property') && (line.includes('red') || line.includes('diffuse_red'))) {
      hasColor = true;
    }
    if (line === 'end_header') {
      headerEnd = i + 1;
      break;
    }
  }

  const positions = new Float32Array(vertexCount * 3);
  const colors = new Float32Array(vertexCount * 3);

  for (let i = 0; i < vertexCount; i++) {
    const parts = lines[headerEnd + i]?.trim().split(/\s+/);
    if (!parts || parts.length < 3) continue;

    positions[i * 3] = parseFloat(parts[0]);
    positions[i * 3 + 1] = parseFloat(parts[1]);
    positions[i * 3 + 2] = parseFloat(parts[2]);

    if (hasColor && parts.length >= 6) {
      colors[i * 3] = parseFloat(parts[3]) / 255;
      colors[i * 3 + 1] = parseFloat(parts[4]) / 255;
      colors[i * 3 + 2] = parseFloat(parts[5]) / 255;
    } else {
      // Default green color for infrastructure
      colors[i * 3] = 0.1;
      colors[i * 3 + 1] = 0.85;
      colors[i * 3 + 2] = 0.3;
    }
  }

  return { positions, colors, vertexCount };
}

// ─── Point Cloud Component ─────────────────────────────────────
function PointCloud({ url, pointSize = 2.0, issues = [] }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const pointsRef = useRef();
  
  useEffect(() => {
    if (!url) return;
    setLoading(true);
    setError(null);
    
    fetch(url)
      .then(res => {
        if (!res.ok) throw new Error(`Failed to load PLY: ${res.status}`);
        return res.arrayBuffer();
      })
      .then(buffer => {
        const parsed = parsePLY(buffer);
        setData(parsed);
        setLoading(false);
      })
      .catch(err => {
        setError(err.message);
        setLoading(false);
      });
  }, [url]);

  // Slowly rotate
  useFrame((state) => {
    if (pointsRef.current) {
      pointsRef.current.rotation.y += 0.001;
    }
  });

  const geometry = useMemo(() => {
    if (!data) return null;
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(data.positions, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(data.colors, 3));
    geo.computeBoundingSphere();
    return geo;
  }, [data]);

  if (loading) {
    return (
      <Html center>
        <div className="text-center">
          <div className="w-12 h-12 border-4 border-slate-700 border-t-emerald-500 rounded-full animate-spin mx-auto mb-3" />
          <p className="text-slate-400 text-sm font-medium">Loading 3D Model...</p>
        </div>
      </Html>
    );
  }
  
  if (error) {
    return (
      <Html center>
        <div className="text-center bg-red-950/80 px-4 py-3 rounded-lg border border-red-800">
          <p className="text-red-400 text-sm">⚠ {error}</p>
        </div>
      </Html>
    );
  }

  if (!geometry) return null;

  return (
    <group ref={pointsRef}>
      <points geometry={geometry}>
        <pointsMaterial
          size={pointSize}
          vertexColors
          sizeAttenuation
          transparent
          opacity={0.9}
          depthWrite={false}
        />
      </points>
      
      {/* Issue markers */}
      {issues.map((issue, idx) => {
        const color = issue.severity === 'severe' ? '#ff0000' : 
                      issue.severity === 'moderate' ? '#ff6600' : '#ffaa00';
        return (
          <mesh key={issue.id || idx} position={issue.position || [0, 0, 0]}>
            <sphereGeometry args={[0.05, 16, 16]} />
            <meshStandardMaterial
              color={color}
              emissive={color}
              emissiveIntensity={0.8}
            />
          </mesh>
        );
      })}
    </group>
  );
}

// ─── Auto-Center Camera ────────────────────────────────────────
function CameraController({ target }) {
  const { camera } = useThree();
  useEffect(() => {
    if (target) {
      camera.position.set(target[0] + 3, target[1] + 3, target[2] + 3);
      camera.lookAt(target[0], target[1], target[2]);
    }
  }, [target, camera]);
  return null;
}

// ─── Status Panel ──────────────────────────────────────────────
function StatusPanel({ reconstructionJobs, onRecordClip }) {
  return (
    <div className="absolute bottom-4 left-4 right-4 flex gap-2">
      {/* Record Button */}
      <button
        onClick={onRecordClip}
        className="flex-1 py-2 px-4 rounded-lg text-xs font-bold cursor-pointer border-none transition-all duration-200"
        style={{
          background: 'linear-gradient(135deg, #10b981, #059669)',
          color: 'white',
          boxShadow: '0 4px 15px rgba(16, 185, 129, 0.3)',
        }}
      >
        📐 Record 3D Clip
      </button>
      
      {/* Active Jobs */}
      {reconstructionJobs && Object.values(reconstructionJobs).length > 0 && (
        <div className="flex-1 bg-slate-900/80 backdrop-blur px-3 py-2 rounded-lg border border-slate-700 text-[10px]">
          {Object.values(reconstructionJobs).map(job => (
            <div key={job.job_id} className="flex items-center justify-between">
              <span className="text-slate-400">{job.structure_id}</span>
              <span className="text-emerald-400 font-mono">{job.status} {Math.round(job.progress * 100)}%</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ─── Main Viewer ───────────────────────────────────────────────
export default function DigitalTwinViewer({ sceneGraph, onSelectStructure, reconstructionJobs }) {
  const [selectedModel, setSelectedModel] = useState(null);
  const [availableModels, setAvailableModels] = useState([]);
  const [recording, setRecording] = useState(false);

  // Fetch available 3D models
  useEffect(() => {
    const fetchModels = async () => {
      try {
        const res = await fetch('http://localhost:8000/api/reconstruction/digital-twins');
        if (res.ok) {
          const data = await res.json();
          setAvailableModels(data.twins || []);
          if (data.twins?.length > 0 && !selectedModel) {
            // Auto-select the latest model
            const latest = data.twins[data.twins.length - 1];
            if (latest.gaussian_model_path || latest.mesh_path) {
              const plyPath = latest.gaussian_model_path || latest.mesh_path;
              setSelectedModel({
                url: `http://localhost:8000/data/${plyPath.replace(/\\/g, '/')}`,
                structure_id: latest.structure_id,
                issues: latest.issues || [],
              });
            }
          }
        }
      } catch { /* ignore */ }
    };
    fetchModels();
    const interval = setInterval(fetchModels, 10000);
    return () => clearInterval(interval);
  }, []);

  const handleRecordClip = async () => {
    if (recording) return;
    setRecording(true);
    try {
      const structureId = prompt('Enter structure ID (e.g., pillar_001):');
      if (!structureId) { setRecording(false); return; }
      
      const duration = prompt('Recording duration (seconds):', '10');
      const textPrompt = prompt('Detection prompt:', 'pillar. wall. beam. pipe.');
      
      const res = await fetch('http://localhost:8000/api/reconstruction/clip', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          structure_id: structureId,
          duration_seconds: parseFloat(duration) || 10,
          prompt: textPrompt || 'pillar. wall. beam. pipe.',
        }),
      });
      const data = await res.json();
      if (data.status === 'completed') {
        alert(`Clip recorded! ${data.frame_count} frames. COLMAP job queued: ${data.reconstruction_job_id}`);
      } else {
        alert(`Recording failed: ${data.message || 'Unknown error'}`);
      }
    } catch (err) {
      alert(`Error: ${err.message}`);
    }
    setRecording(false);
  };

  // No models available — show waiting state
  if (!selectedModel && availableModels.length === 0) {
    return (
      <div className="w-full h-full flex flex-col bg-slate-900 rounded-xl border border-slate-800 relative">
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center">
            <div className="w-20 h-20 mx-auto mb-4 rounded-xl border-2 border-dashed border-slate-700 flex items-center justify-center">
              <span className="text-3xl">📐</span>
            </div>
            <h3 className="text-white font-bold text-lg mb-2">3D Reconstruction</h3>
            <p className="text-slate-400 text-sm mb-1">No 3D models yet.</p>
            <p className="text-slate-500 text-xs mb-4">
              Point the camera at infrastructure and record a 3D clip.
            </p>
            <button
              onClick={handleRecordClip}
              disabled={recording}
              className="py-2 px-6 rounded-lg text-sm font-bold cursor-pointer border-none transition-all duration-200"
              style={{
                background: recording
                  ? 'rgba(100,100,100,0.3)'
                  : 'linear-gradient(135deg, #10b981, #059669)',
                color: 'white',
                opacity: recording ? 0.6 : 1,
              }}
            >
              {recording ? '⏺ Recording...' : '📐 Record 3D Clip'}
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="w-full h-full rounded-xl overflow-hidden bg-slate-950 border border-slate-800 relative">
      <Canvas camera={{ position: [5, 5, 5], fov: 50 }}>
        <ambientLight intensity={0.4} />
        <directionalLight position={[10, 10, 5]} intensity={1.2} castShadow />
        <pointLight position={[-10, -10, -10]} intensity={0.3} color="#4f46e5" />
        
        {selectedModel && (
          <PointCloud
            url={selectedModel.url}
            pointSize={2.5}
            issues={selectedModel.issues}
          />
        )}

        {/* Fallback: render scene graph mock objects if no model */}
        {!selectedModel && sceneGraph?.children?.map((struct) => (
          <mesh
            key={struct.id}
            position={struct.position}
            rotation={struct.rotation}
            onClick={(e) => { e.stopPropagation(); onSelectStructure?.(struct.id); }}
          >
            {struct.type?.includes('pillar') 
              ? <cylinderGeometry args={[0.5, 0.5, 3, 32]} />
              : <boxGeometry args={[3, 3, 0.2]} />
            }
            <meshStandardMaterial color="#a0a0a0" roughness={0.7} />
          </mesh>
        ))}

        <gridHelper args={[20, 20, '#10b981', '#1e293b']} position={[0, -1.5, 0]} />
        <OrbitControls makeDefault autoRotate={!selectedModel} autoRotateSpeed={0.5} />
      </Canvas>
      
      {/* Header */}
      <div className="absolute top-4 left-4 bg-slate-900/80 backdrop-blur px-4 py-2 rounded-lg border border-slate-700">
        <h3 className="text-white font-bold tracking-wide text-sm">
          {selectedModel ? `3D Model: ${selectedModel.structure_id}` : 'Interactive Global Twin'}
        </h3>
        <p className="text-slate-400 text-[10px]">
          {selectedModel
            ? 'Orbit to inspect. Point cloud from COLMAP reconstruction.'
            : 'Orbit to navigate. Click structures for details.'}
        </p>
      </div>

      {/* Model selector pills */}
      {availableModels.length > 1 && (
        <div className="absolute top-4 right-4 flex gap-1 flex-wrap max-w-[200px]">
          {availableModels.map(model => (
            <button
              key={model.structure_id}
              onClick={() => {
                const plyPath = model.gaussian_model_path || model.mesh_path;
                if (plyPath) {
                  setSelectedModel({
                    url: `http://localhost:8000/data/${plyPath.replace(/\\/g, '/')}`,
                    structure_id: model.structure_id,
                    issues: model.issues || [],
                  });
                }
              }}
              className="px-2 py-1 rounded text-[10px] font-mono cursor-pointer border-none"
              style={{
                background: selectedModel?.structure_id === model.structure_id
                  ? 'rgba(16, 185, 129, 0.3)'
                  : 'rgba(30, 41, 59, 0.8)',
                color: selectedModel?.structure_id === model.structure_id
                  ? '#34d399' : '#94a3b8',
                border: selectedModel?.structure_id === model.structure_id
                  ? '1px solid #10b981' : '1px solid #334155',
              }}
            >
              {model.structure_id}
            </button>
          ))}
        </div>
      )}

      <StatusPanel
        reconstructionJobs={reconstructionJobs}
        onRecordClip={handleRecordClip}
      />
    </div>
  );
}
