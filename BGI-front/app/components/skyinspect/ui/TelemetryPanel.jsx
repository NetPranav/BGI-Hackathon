"use client";
import { BATTERY_COLORS } from '../lib/constants';

/**
 * TelemetryPanel — displays drone telemetry data with visual gauges.
 */
export default function TelemetryPanel({ telemetry }) {
  const t = telemetry || {};
  const battery = t.battery;
  const batteryLevel = battery > 60 ? 'good' : battery > 30 ? 'warning' : battery != null ? 'critical' : 'unknown';
  const batteryColor = BATTERY_COLORS[batteryLevel];

  return (
    <div className="glass-card-sm p-3">
      <div className="section-header">📊 Telemetry</div>

      <div style={{ padding: '4px 4px 0' }}>
        {/* Battery with bar */}
        <div className="telem-row">
          <span className="telem-label">🔋 Battery</span>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, flex: 1, marginLeft: 12 }}>
            <div className="battery-bar">
              <div
                className="battery-bar__fill"
                style={{
                  width: `${battery ?? 0}%`,
                  background: batteryColor,
                }}
              />
            </div>
            <span className="telem-value" style={{ color: batteryColor, minWidth: 36, textAlign: 'right' }}>
              {battery != null ? `${battery.toFixed(0)}%` : 'N/A'}
            </span>
          </div>
        </div>

        {/* GPS */}
        <div className="telem-row">
          <span className="telem-label">📍 GPS</span>
          <span className="telem-value" style={{ fontSize: '11px' }}>
            {t.gps && t.gps.lat != null ? `${t.gps.lat.toFixed(6)}, ${t.gps.lon.toFixed(6)}` : 'N/A'}
          </span>
        </div>

        {/* Altitude */}
        <div className="telem-row">
          <span className="telem-label">📐 Altitude</span>
          <span className="telem-value">
            {t.altitude != null ? `${t.altitude.toFixed(1)}m` : 'N/A'}
          </span>
        </div>

        {/* Velocity */}
        <div className="telem-row">
          <span className="telem-label">⚡ Velocity</span>
          <span className="telem-value" style={{ fontSize: '10px' }}>
            {t.velocity ? `[${t.velocity[0]?.toFixed(1)}, ${t.velocity[1]?.toFixed(1)}, ${t.velocity[2]?.toFixed(1)}]` : 'N/A'}
          </span>
        </div>

        {/* Yaw */}
        <div className="telem-row">
          <span className="telem-label">🧭 Yaw</span>
          <span className="telem-value" style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            {t.yaw != null ? (
              <>
                <span style={{
                  display: 'inline-block',
                  transform: `rotate(${t.yaw}deg)`,
                  transition: 'transform 0.5s ease',
                  fontSize: '14px',
                }}>
                  ↑
                </span>
                {t.yaw.toFixed(0)}°
              </>
            ) : 'N/A'}
          </span>
        </div>

        {/* Optical Flow */}
        <div className="telem-row">
          <span className="telem-label">👁️ Optical Flow</span>
          <span className="telem-value">
            {t.optical_flow_active ? (
              <span style={{ color: 'var(--color-accent-emerald)', fontWeight: 600 }}>Active</span>
            ) : (
              <span style={{ color: 'var(--color-text-muted)' }}>Inactive</span>
            )}
          </span>
        </div>

        {/* Flight Mode */}
        <div className="telem-row">
          <span className="telem-label">🎛️ Mode</span>
          <span className="telem-value" style={{
            fontSize: '10px',
            padding: '1px 8px',
            borderRadius: 4,
            background: 'rgba(6,182,212,0.1)',
            color: 'var(--color-accent-cyan)',
            fontWeight: 600,
          }}>
            {t.flight_mode || 'N/A'}
          </span>
        </div>
      </div>
    </div>
  );
}
