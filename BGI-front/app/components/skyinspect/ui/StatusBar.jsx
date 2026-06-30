"use client";
import useSystemHealth from '../hooks/useSystemHealth';
import { HEALTH_COLORS, CONNECTION_COLORS } from '../lib/constants';

/**
 * Top status bar — system name, drone state, system health badge.
 */
export default function StatusBar() {
  const { health } = useSystemHealth();

  const healthColor = HEALTH_COLORS[health.overall] || HEALTH_COLORS.critical;
  const jetsonColor = CONNECTION_COLORS[health.connection_state] || CONNECTION_COLORS.disconnected;

  return (
    <div className="top-bar">
      <div className="top-bar__title">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M12 2L2 7l10 5 10-5-10-5z" />
          <path d="M2 17l10 5 10-5" />
          <path d="M2 12l10 5 10-5" />
        </svg>
        SkyInspect AI
        <span style={{ fontSize: '8px', color: 'var(--color-text-muted)', fontWeight: 400 }}>
          Phase 1 — Communication Foundation
        </span>
      </div>

      <div className="top-bar__status">
        {/* Jetson connection */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
          <span className={`status-dot status-dot--${health.jetson_connected ? 'healthy' : 'critical'}`} />
          <span style={{ fontSize: '9px', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.06em', color: jetsonColor }}>
            Jetson {health.connection_state}
          </span>
        </div>

        {/* System health badge */}
        <div className={`top-bar__badge top-bar__badge--${health.overall}`}>
          <span className={`status-dot status-dot--${health.overall}`} />
          System {health.overall}
        </div>
      </div>
    </div>
  );
}
