import React, { useState, useEffect } from 'react';
import { useWebSocket } from '../../hooks/useWebSocket';

export default function ReconstructionProgress({ project, projectId, onOpenViewer }) {
  const [job, setJob] = useState(null);
  const [error, setError] = useState(null);

  useWebSocket('/api/reconstruction/ws/reconstruction', {
    onMessage: (msg) => {
      if (msg.type === 'reconstruction_progress' && msg.data?.jobs) {
        const activeJob = Object.values(msg.data.jobs).find(j => j.structure_id === projectId);
        if (activeJob) {
          setJob(activeJob);
        }
      }
    }
  });

  // If the backend confirms the model exists, override the waiting state.
  const isCompleted = project?.has_3d_model || (job && job.status === 'completed');

  if (isCompleted) {
    return (
      <div className="bg-slate-800 rounded-lg p-4 mb-6 border border-slate-700 shadow-sm flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <div className="w-8 h-8 rounded bg-emerald-500/20 flex items-center justify-center">
            <span className="text-emerald-400">✨</span>
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-200">3D Digital Twin Ready</h3>
            <p className="text-xs text-slate-400">High-density point cloud is available.</p>
          </div>
        </div>
        <button 
          onClick={onOpenViewer}
          className="bg-blue-600 hover:bg-blue-500 text-white px-4 py-2 rounded-md font-medium text-sm flex items-center gap-2"
        >
          <span>📦</span> View 3D Digital Twin
        </button>
      </div>
    );
  }

  const status = job ? job.status : 'waiting';

  if (status === 'waiting') {
    return (
      <div className="bg-slate-800 rounded-lg p-4 mb-6 border border-slate-700 shadow-sm flex items-center justify-between">
         <div className="flex items-center space-x-3">
          <div className="w-8 h-8 rounded bg-slate-700 flex items-center justify-center">
            <span className="text-slate-400">⏳</span>
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-200">3D Reconstruction</h3>
            <p className="text-xs text-slate-400">Waiting for pipeline to start...</p>
          </div>
         </div>
      </div>
    );
  }

  const stages = [
    { key: 'queued', label: 'Queued' },
    { key: 'preprocessing', label: 'Preprocessing' },
    { key: 'colmap_running', label: 'COLMAP Feature Extraction' },
    { key: 'dense_reconstruction', label: 'Dense Reconstruction' },
    { key: 'gaussian_training', label: 'Gaussian Splatting' },
    { key: 'projecting_issues', label: 'Issue Projection' },
    { key: 'completed', label: 'Completed' },
  ];

  const currentStageIndex = stages.findIndex(s => s.key === job.status);
  const isFailed = job.status === 'failed';

  return (
    <div className="bg-slate-800 rounded-lg p-5 mb-6 border border-slate-700 shadow-sm">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="text-sm font-semibold text-slate-200 flex items-center">
            <span className="mr-2">🏗️</span> 
            Live 3D Reconstruction
            {job.status === 'completed' && <span className="ml-2 text-xs bg-emerald-500/20 text-emerald-400 px-2 py-0.5 rounded-full">Ready</span>}
            {isFailed && <span className="ml-2 text-xs bg-rose-500/20 text-rose-400 px-2 py-0.5 rounded-full">Failed</span>}
            {job.status !== 'completed' && !isFailed && <span className="ml-2 text-xs bg-blue-500/20 text-blue-400 px-2 py-0.5 rounded-full animate-pulse">Running</span>}
          </h3>
          <p className="text-xs text-slate-400 mt-1">
            {job.status === 'completed' 
              ? 'The COLMAP and Gaussian models are successfully built.' 
              : 'Building 3D point cloud from the mission video...'}
          </p>
        </div>
        <div className="flex items-center space-x-4">
          {!isFailed && job.status !== 'completed' && (
            <div className="text-right">
              <div className="text-2xl font-mono text-cyan-400">{Math.round((job.progress || 0) * 100)}%</div>
            </div>
          )}
          {(job.status === 'completed' || (job.progress || 0) >= 0.55) && (
            <button 
              onClick={onOpenViewer}
              className={`px-4 py-2 text-white text-sm rounded-md font-medium shadow-lg transition-colors flex items-center ${
                job.status === 'completed' 
                  ? 'bg-emerald-600 hover:bg-emerald-500 shadow-emerald-900/20' 
                  : 'bg-cyan-600 hover:bg-cyan-500 shadow-cyan-900/20'
              }`}
            >
              <span className="mr-2">👁️</span> 
              {job.status === 'completed' ? 'Open Final 3D Model' : 'View Live Point Cloud'}
            </button>
          )}
        </div>
      </div>

      {isFailed ? (
        <div className="p-3 bg-rose-900/30 border border-rose-800 rounded text-rose-300 text-sm">
          <strong>Error:</strong> {job.error_message || 'Reconstruction failed unexpectedly.'}
        </div>
      ) : (
        <div className="relative pt-4 pb-2">
          {/* Progress Track */}
          <div className="absolute top-6 left-0 w-full h-1 bg-slate-700 rounded-full overflow-hidden">
            <div 
              className="h-full bg-cyan-500 transition-all duration-500 ease-out"
              style={{ width: `${Math.max(0, currentStageIndex / (stages.length - 1)) * 100}%` }}
            />
          </div>

          {/* Stepper Points */}
          <div className="relative flex justify-between">
            {stages.map((stage, idx) => {
              const isPast = idx < currentStageIndex;
              const isCurrent = idx === currentStageIndex;
              const isFuture = idx > currentStageIndex;
              
              let dotClass = "w-4 h-4 rounded-full border-2 bg-slate-800 z-10 transition-colors duration-300 ";
              if (isPast || (job.status === 'completed')) dotClass += "border-cyan-500 bg-cyan-500";
              else if (isCurrent) dotClass += "border-cyan-400 ring-4 ring-cyan-500/30";
              else dotClass += "border-slate-600";

              return (
                <div key={stage.key} className="flex flex-col items-center group relative w-8">
                  <div className={dotClass} />
                  
                  {/* Tooltip on hover for stage names */}
                  <div className="absolute top-6 w-max opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none">
                    <span className="bg-slate-900 text-slate-300 text-[10px] px-2 py-1 rounded shadow-lg border border-slate-700 whitespace-nowrap">
                      {stage.label}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Terminal View for COLMAP Logs */}
      {!isFailed && job.status !== 'completed' && (
        <div className="mt-6 bg-[#0a0f18] rounded-md border border-slate-700/50 p-3 h-36 overflow-y-auto font-mono text-[11px] leading-tight text-cyan-500/80 shadow-inner flex flex-col justify-end relative">
          <div className="absolute top-2 right-2 text-[9px] font-bold text-slate-500 uppercase tracking-widest bg-slate-900/50 px-1.5 py-0.5 rounded">Console Output</div>
          <div className="mt-4">
            {job.recent_logs && job.recent_logs.length > 0 ? (
              job.recent_logs.map((log, i) => (
                <div key={i} className="whitespace-pre-wrap truncate">{log}</div>
              ))
            ) : (
              <div className="text-slate-600 italic">Waiting for COLMAP engine to initialize...</div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
