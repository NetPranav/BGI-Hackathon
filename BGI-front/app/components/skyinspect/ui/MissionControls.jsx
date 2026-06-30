"use client";
import { useState, useEffect } from 'react';
import { api } from '../lib/api';

/**
 * Mission recording + Inspection session controls.
 */
export default function MissionControls() {
  const [missionStatus, setMissionStatus] = useState({ recording: false });
  const [inspection, setInspection] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const fetchAll = () => {
      api.getMissionStatus().then(setMissionStatus).catch(() => {});
      api.getCurrentInspection().then(setInspection).catch(() => {});
    };
    fetchAll();
    const interval = setInterval(fetchAll, 3000);
    return () => clearInterval(interval);
  }, []);

  const handleMissionToggle = async () => {
    setLoading(true);
    try {
      if (missionStatus.recording) {
        const data = await api.stopMission();
        setMissionStatus({ recording: false, ...data });
      } else {
        const data = await api.startMission();
        setMissionStatus({ recording: data.status === 'recording', ...data });
      }
    } catch { /* ignore */ }
    setLoading(false);
  };

  const handleInspectionToggle = async () => {
    setLoading(true);
    try {
      if (inspection?.status === 'active') {
        await api.stopInspection();
        setInspection(null);
      } else {
        const data = await api.startInspection();
        setInspection(data);
      }
    } catch { /* ignore */ }
    setLoading(false);
  };

  const isInspecting = inspection?.status === 'active';

  return (
    <div className="glass-card p-4 space-y-3">
      <h3 className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wider">
        Session Control
      </h3>

      {/* Inspection Session */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span
              className={`status-dot ${isInspecting ? 'status-dot--connected' : 'status-dot--disconnected'}`}
            />
            <span className="text-[10px] text-[var(--color-text-muted)]">
              {isInspecting ? 'Inspecting' : 'No Active Inspection'}
            </span>
          </div>
          {inspection?.id && (
            <span className="text-[10px] font-mono text-[var(--color-accent-purple)]">
              {inspection.id}
            </span>
          )}
        </div>

        <button
          onClick={handleInspectionToggle}
          disabled={loading}
          className="w-full py-1.5 rounded-lg text-[10px] font-semibold cursor-pointer border-none transition-all duration-200"
          style={{
            background: isInspecting
              ? 'rgba(239, 68, 68, 0.15)'
              : 'linear-gradient(135deg, var(--color-accent-blue), var(--color-accent-cyan))',
            color: isInspecting ? 'var(--color-accent-red)' : 'white',
            border: isInspecting ? '1px solid rgba(239, 68, 68, 0.3)' : 'none',
            opacity: loading ? 0.6 : 1,
          }}
        >
          {loading ? '…' : isInspecting ? '⏹ End Inspection' : '🔍 Start Inspection'}
        </button>
      </div>

      {/* Divider */}
      <div className="h-px bg-[var(--color-border)]" />

      {/* Mission Recording */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span
              className={`status-dot ${missionStatus.recording ? 'status-dot--connected' : 'status-dot--disconnected'}`}
              style={missionStatus.recording ? { background: '#ef4444', boxShadow: '0 0 8px #ef4444' } : {}}
            />
            <span className="text-[10px] text-[var(--color-text-muted)]">
              {missionStatus.recording ? 'Recording' : 'Idle'}
            </span>
          </div>
          {missionStatus.recording && (
            <span className="text-[10px] font-mono text-[var(--color-accent-cyan)]">
              {missionStatus.frame_count || 0} frames
            </span>
          )}
        </div>

        {missionStatus.mission_id && (
          <p className="text-[9px] font-mono text-[var(--color-text-muted)]">
            Mission: {missionStatus.mission_id}
          </p>
        )}

        <button
          onClick={handleMissionToggle}
          disabled={loading}
          className="w-full py-1.5 rounded-lg text-[10px] font-semibold cursor-pointer border-none transition-all duration-200"
          style={{
            background: missionStatus.recording
              ? 'rgba(239, 68, 68, 0.15)'
              : 'linear-gradient(135deg, var(--color-accent-emerald), #059669)',
            color: missionStatus.recording ? 'var(--color-accent-red)' : 'white',
            border: missionStatus.recording ? '1px solid rgba(239, 68, 68, 0.3)' : 'none',
            opacity: loading ? 0.6 : 1,
          }}
        >
          {loading ? '…' : missionStatus.recording ? '⏹ Stop Recording' : '⏺ Record Mission'}
        </button>
      </div>
    </div>
  );
}
