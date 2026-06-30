"use client";
import useSystemHealth from '../hooks/useSystemHealth';
import { HEALTH_COLORS } from '../lib/constants';

/**
 * ConnectionHealth — bottom bar showing per-subsystem freshness.
 */
export default function ConnectionHealth() {
  const { health } = useSystemHealth();
  const subs = health.subsystems || {};

  return (
    <div className="health-bar">
      <span style={{ fontSize: '9px', color: 'var(--color-text-muted)', fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase' }}>
        Systems
      </span>

      <HealthItem label="Stream" status={subs.stream || 'critical'} />
      <HealthItem label="Telemetry" status={subs.telemetry || 'critical'} />
      <HealthItem label="Sensors" status={subs.sensors || 'critical'} />

      <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 4 }}>
        <span style={{ fontSize: '9px', fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase', color: HEALTH_COLORS[health.overall] }}>
          {health.overall}
        </span>
        <span className={`status-dot status-dot--${health.overall}`} />
      </div>
    </div>
  );
}

function HealthItem({ label, status }) {
  const color = HEALTH_COLORS[status] || HEALTH_COLORS.critical;
  return (
    <div className="health-item">
      <span className={`status-dot status-dot--${status}`} style={{ width: 6, height: 6 }} />
      <span>{label}</span>
      <span style={{ color, fontFamily: 'var(--font-mono)', fontSize: '9px' }}>
        {status}
      </span>
    </div>
  );
}
