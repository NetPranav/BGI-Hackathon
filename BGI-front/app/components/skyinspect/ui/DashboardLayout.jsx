"use client";
import { useEffect, useState } from 'react';
import { api } from '../lib/api';
import useTelemetry from '../hooks/useTelemetry';
import { useDetections } from '../hooks/useDetections';
import StatusBar from './StatusBar';
import LiveVideoFeed from './LiveVideoFeed';
import DigitalTwinViewer from './DigitalTwinViewer';
import StructureOverview from './StructureOverview';
import TelemetryPanel from './TelemetryPanel';
import InspectionPanel from './InspectionPanel';
import MissionPanel from './MissionPanel';
import ConnectionHealth from './ConnectionHealth';
import SceneNarration from './SceneNarration';
import AlertPanel from './AlertPanel';

/**
 * Phase 9 Dashboard Layout — AI Inspection Console with 3D Reconstruction.
 */
export default function DashboardLayout() {
  const { telemetry } = useTelemetry();
  const { overlayData } = useDetections();
  const [missionStatus, setMissionStatus] = useState({ recording: false });
  const [activeView, setActiveView] = useState('live'); // 'live' or '3d'

  useEffect(() => {
    const fetch = () => {
      api.getMissionStatus().then(setMissionStatus).catch(() => {});
    };
    fetch();
    const interval = setInterval(fetch, 4000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="flex flex-col h-screen" style={{ background: 'var(--color-bg-primary)' }}>
      <StatusBar />

      <main className="flex-1 flex overflow-hidden" style={{ padding: '6px', gap: '6px' }}>
        {/* ── LEFT: Live Video / 3D Twin ──────────── */}
        <section style={{ flex: '1 1 55%', minWidth: 0, display: 'flex', flexDirection: 'column', gap: '6px' }}>
          {/* View Switcher Tabs */}
          <div style={{ flex: 'none', display: 'flex', gap: '4px' }}>
            <button
              onClick={() => setActiveView('live')}
              style={{
                flex: 1,
                padding: '6px 12px',
                fontSize: '10px',
                fontWeight: 700,
                textTransform: 'uppercase',
                letterSpacing: '0.08em',
                border: 'none',
                borderRadius: '6px 6px 0 0',
                cursor: 'pointer',
                background: activeView === 'live'
                  ? 'linear-gradient(135deg, rgba(59, 130, 246, 0.2), rgba(99, 102, 241, 0.15))'
                  : 'rgba(30, 41, 59, 0.6)',
                color: activeView === 'live' ? '#60a5fa' : '#64748b',
                borderBottom: activeView === 'live' ? '2px solid #3b82f6' : '2px solid transparent',
              }}
            >
              📹 Live Feed
            </button>
            <button
              onClick={() => setActiveView('3d')}
              style={{
                flex: 1,
                padding: '6px 12px',
                fontSize: '10px',
                fontWeight: 700,
                textTransform: 'uppercase',
                letterSpacing: '0.08em',
                border: 'none',
                borderRadius: '6px 6px 0 0',
                cursor: 'pointer',
                background: activeView === '3d'
                  ? 'linear-gradient(135deg, rgba(16, 185, 129, 0.2), rgba(5, 150, 105, 0.15))'
                  : 'rgba(30, 41, 59, 0.6)',
                color: activeView === '3d' ? '#34d399' : '#64748b',
                borderBottom: activeView === '3d' ? '2px solid #10b981' : '2px solid transparent',
              }}
            >
              📐 3D Reconstruction
            </button>
          </div>

          <div style={{ flex: 1, position: 'relative', overflow: 'hidden' }}>
            {activeView === 'live' ? (
              <LiveVideoFeed isRecording={missionStatus.recording} overlayData={overlayData} />
            ) : (
              <DigitalTwinViewer />
            )}
          </div>
          <div style={{ flex: 'none' }}>
            <SceneNarration />
          </div>
        </section>

        {/* ── CENTER: Alerts & Structure Overview ──────────────────────── */}
        <section style={{ flex: '0 0 280px', display: 'flex', flexDirection: 'column', gap: '6px', overflow: 'hidden' }}>
          <div style={{ flex: '1 1 45%', minHeight: 0 }}>
            <AlertPanel />
          </div>
          <div style={{ flex: '1 1 55%', minHeight: 0 }}>
            <StructureOverview />
          </div>
        </section>

        {/* ── RIGHT: Telemetry + Inspection + Mission ─────── */}
        <section style={{
          flex: '0 0 240px',
          display: 'flex',
          flexDirection: 'column',
          gap: '6px',
          overflow: 'auto',
        }}>
          <TelemetryPanel telemetry={telemetry} />
          <InspectionPanel />
          <MissionPanel />

          {/* Phase badge */}
          <div className="glass-card-xs p-2 text-center mt-auto">
            <p style={{ fontSize: '8px', color: 'var(--color-text-muted)', textTransform: 'uppercase', letterSpacing: '0.12em' }}>
              Phase 9
            </p>
            <p style={{ fontSize: '9px', fontWeight: 600, color: 'var(--color-accent-cyan)' }}>
              Masked 3D Reconstruction
            </p>
          </div>
        </section>
      </main>

      <ConnectionHealth />
    </div>
  );
}

