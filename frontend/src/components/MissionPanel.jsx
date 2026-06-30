import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../lib/api';

/**
 * MissionPanel — mission recording controls with live timer.
 */
export default function MissionPanel() {
  const navigate = useNavigate();
  const [status, setStatus] = useState({ recording: false });
  const [elapsed, setElapsed] = useState(0);
  const [creatingProject, setCreatingProject] = useState(false);
  const timerRef = useRef(null);

  // Poll mission status
  useEffect(() => {
    const fetch = () => api.getMissionStatus().then(setStatus).catch(() => {});
    fetch();
    const interval = setInterval(fetch, 3000);
    return () => clearInterval(interval);
  }, []);

  // Timer
  useEffect(() => {
    if (status.recording) {
      const start = Date.now();
      timerRef.current = setInterval(() => {
        setElapsed(Math.floor((Date.now() - start) / 1000));
      }, 1000);
    } else {
      clearInterval(timerRef.current);
      setElapsed(0);
    }
    return () => clearInterval(timerRef.current);
  }, [status.recording]);

  const formatTime = (s) => {
    const m = Math.floor(s / 60);
    const sec = s % 60;
    return `${m.toString().padStart(2, '0')}:${sec.toString().padStart(2, '0')}`;
  };

  const handleStart = async () => {
    try {
      await api.startMission();
      setStatus({ ...status, recording: true });
    } catch {}
  };

  const handleStop = async () => {
    try {
      const result = await api.stopMission();
      setStatus({ ...status, recording: false });

      setCreatingProject(true);
      const pendingStr = localStorage.getItem('pendingProject');
      const pending = pendingStr ? JSON.parse(pendingStr) : {
        name: `Inspection ${result.mission_id ? result.mission_id.substring(0, 8) : Date.now()}`,
        description: 'Auto-generated inspection project.'
      };

      if (result.mission_id) {
        try {
          const projResult = await api.createProject({
            mission_id: result.mission_id,
            name: pending.name,
            description: pending.description
          });
          localStorage.removeItem('pendingProject');
          if (projResult.project?.id) {
            navigate(`/project/${projResult.project.id}`);
          }
        } catch (e) {
          console.error("Failed to build project from mission:", e);
          alert("Mission stopped, but failed to build the project. Check the backend logs.");
        }
      }
      setCreatingProject(false);
    } catch (e) {
      console.error(e);
    }
  };

  return (
    <div className="glass-card-sm p-3">
      <div className="section-header">🎬 Mission</div>

      <div style={{ padding: '4px 4px 0' }}>
        {status.recording ? (
          <>
            {/* Recording state */}
            <div style={{
              display: 'flex', alignItems: 'center', justifyContent: 'space-between',
              marginBottom: 8,
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <div className="recording-badge" style={{
                  width: 10, height: 10, borderRadius: '50%',
                  background: '#ef4444',
                }} />
                <span style={{
                  fontSize: '10px', fontWeight: 700, color: '#ef4444',
                  textTransform: 'uppercase', letterSpacing: '0.08em',
                }}>Recording</span>
              </div>
              <span style={{
                fontFamily: 'var(--font-mono)', fontSize: '14px',
                fontWeight: 600, color: 'var(--color-text-primary)',
              }}>
                {formatTime(elapsed)}
              </span>
            </div>

            {/* Mission ID */}
            <div style={{
              fontSize: '10px', color: 'var(--color-text-muted)',
              fontFamily: 'var(--font-mono)', marginBottom: 6,
            }}>
              ID: {status.mission_id || '—'}
            </div>

            {/* Frame count */}
            <div style={{
              fontSize: '10px', color: 'var(--color-text-muted)',
              marginBottom: 8,
            }}>
              Frames: <span style={{ color: 'var(--color-text-secondary)', fontFamily: 'var(--font-mono)' }}>
                {status.frame_count || 0}
              </span>
            </div>

            <button className="mission-btn mission-btn--stop" onClick={handleStop} disabled={creatingProject}>
              {creatingProject ? '🏗 Building Project...' : '⏹ Stop & Build Project'}
            </button>
          </>
        ) : (
          <>
            <div style={{
              fontSize: '10px', color: 'var(--color-text-muted)',
              marginBottom: 8, textAlign: 'center',
            }}>
              No active mission
            </div>
            <button className="mission-btn mission-btn--start" onClick={handleStart}>
              ⏺ Start Mission
            </button>
          </>
        )}
      </div>
    </div>
  );
}
