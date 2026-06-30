"use client";
import React from 'react';

export default function StructureDetailPanel({ structureId, details, onClose }) {
  if (!structureId) return null;

  return (
    <div className="absolute right-4 top-4 bottom-4 w-80 bg-slate-900 border border-slate-700 rounded-xl shadow-2xl overflow-hidden flex flex-col z-10 transition-transform duration-300">
      {/* Header */}
      <div className="bg-slate-800 p-4 border-b border-slate-700 flex justify-between items-center">
        <div>
          <p className="text-xs text-indigo-400 font-bold tracking-wider uppercase mb-1">Structure Selected</p>
          <h2 className="text-lg font-bold text-white capitalize">{structureId.replace(/_/g, ' ')}</h2>
        </div>
        <button 
          onClick={onClose}
          className="p-1 hover:bg-slate-700 rounded-full text-slate-400 hover:text-white transition-colors"
        >
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      {/* Content */}
      <div className="p-4 flex-1 overflow-y-auto">
        {!details ? (
          <div className="flex flex-col items-center justify-center h-full text-slate-500">
            <div className="w-8 h-8 border-2 border-slate-600 border-t-indigo-500 rounded-full animate-spin mb-4"></div>
            <p className="text-sm">Querying Global Twin Registry...</p>
          </div>
        ) : (
          <div className="space-y-6">
            
            {/* AI Intelligence Stats */}
            <div className="grid grid-cols-2 gap-3">
              <div className="bg-slate-800/50 p-3 rounded-lg border border-slate-700/50">
                <p className="text-xs text-slate-400 mb-1">Structure Type</p>
                <p className="text-sm font-semibold text-slate-200 capitalize">{details.type}</p>
              </div>
              <div className="bg-slate-800/50 p-3 rounded-lg border border-slate-700/50">
                <p className="text-xs text-slate-400 mb-1">Active Issues</p>
                <p className={`text-sm font-semibold ${details.issue_count > 0 ? 'text-red-400' : 'text-emerald-400'}`}>
                  {details.issue_count} Detected
                </p>
              </div>
            </div>

            {/* Issue List */}
            {details.issue_count > 0 && (
              <div>
                <h3 className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-3">Projected AI Defects</h3>
                <div className="space-y-2">
                  {details.issues?.map((issue, idx) => (
                    <div key={idx} className="bg-slate-800/80 p-3 rounded-lg border border-slate-700 flex items-start gap-3">
                      <div className={`w-2 h-2 mt-1.5 rounded-full ${issue.severity === 'severe' ? 'bg-red-500' : 'bg-orange-500'}`}></div>
                      <div>
                        <p className="text-sm font-medium text-slate-200 capitalize">{issue.issue_class}</p>
                        <p className="text-xs text-slate-400 mt-1">Severity: <span className="capitalize">{issue.severity}</span></p>
                        <p className="text-[10px] text-slate-500 font-mono mt-1">Loc: {issue.local_offset?.map(v => v.toFixed(2)).join(', ')}</p>
                      </div>
                    </div>
                  ))}
                  {/* Mock Data for visual demonstration if none exists */}
                  {!details.issues && (
                     <div className="bg-red-900/20 p-3 rounded-lg border border-red-900/50 flex items-start gap-3">
                        <div className="w-2 h-2 mt-1.5 rounded-full bg-red-500"></div>
                        <div>
                          <p className="text-sm font-medium text-red-200">Structural Crack</p>
                          <p className="text-xs text-red-400/80 mt-1">Severity: Severe</p>
                          <p className="text-[10px] text-red-500/60 font-mono mt-1">Found during Inspection 004</p>
                        </div>
                     </div>
                  )}
                </div>
              </div>
            )}

            {/* AI Narration History */}
            <div>
              <h3 className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-3">AI Context History</h3>
              <div className="bg-slate-800/50 rounded-lg p-3 border border-slate-700/50 italic text-sm text-slate-300">
                "Grounding DINO identified this structure as a load-bearing pillar. SAM2 segmentation confirms structural integrity is mostly intact, but YOLO detected a severe crack expanding on the lower quadrant during the last ROS trajectory pass."
              </div>
            </div>

            {/* Actions */}
            <div className="pt-4 border-t border-slate-800 space-y-2">
               <button className="w-full py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium rounded-lg transition-colors">
                 Dispatch Maintenance Drone
               </button>
               <button className="w-full py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 text-sm font-medium rounded-lg transition-colors border border-slate-700">
                 View Full Gaussian Splat
               </button>
            </div>

          </div>
        )}
      </div>
    </div>
  );
}
