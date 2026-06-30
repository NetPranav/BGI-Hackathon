"use client";
import { useMemo } from 'react';

function findNearest(telemetry, currentTime) {
  if (!telemetry || telemetry.length === 0) return null;

  // Binary search for nearest telemetry entry
  let lo = 0;
  let hi = telemetry.length - 1;

  while (lo < hi) {
    const mid = Math.floor((lo + hi) / 2);
    if (telemetry[mid].video_timestamp_sec < currentTime) {
      lo = mid + 1;
    } else {
      hi = mid;
    }
  }

  // Check neighbors for closest
  if (lo > 0) {
    const prev = telemetry[lo - 1];
    const curr = telemetry[lo];
    if (Math.abs(prev.video_timestamp_sec - currentTime) < Math.abs(curr.video_timestamp_sec - currentTime)) {
      return prev;
    }
  }

  return telemetry[lo];
}

function batteryColor(battery) {
  if (battery == null) return 'var(--color-text-muted)';
  if (battery > 60) return 'var(--color-accent-emerald)';
  if (battery > 30) return 'var(--color-accent-amber)';
  return 'var(--color-accent-red)';
}

export default function TelemetrySync({ telemetry, currentTime }) {
  const current = useMemo(
    () => findNearest(telemetry, currentTime),
    [telemetry, currentTime]
  );

  // Mini altitude sparkline data (last 30 entries up to currentTime)
  const sparkData = useMemo(() => {
    if (!telemetry || telemetry.length === 0) return [];
    const relevant = telemetry.filter(t => t.video_timestamp_sec <= currentTime);
    return relevant.slice(-30).map(t => t.altitude || 0);
  }, [telemetry, currentTime]);

  const maxAlt = Math.max(...sparkData, 1);
  const minAlt = Math.min(...sparkData, 0);
  const altRange = maxAlt - minAlt || 1;

  const battery = current?.battery;
  const altitude = current?.altitude;
  const velocity = current?.velocity || [0, 0, 0];
  const speed = Math.sqrt(velocity[0] ** 2 + velocity[1] ** 2).toFixed(1);
  const yaw = current?.yaw;
  const gps = current?.gps;
  const flightMode = current?.flight_mode || '—';

  return (
    <div className="telemetry-sync glass-card">
      <h3 className="section-header" style={{ padding: '0 0 8px 0' }}>
        📡 Telemetry
      </h3>

      {!current ? (
        <div className="telemetry-empty">
          <p>No telemetry data at current time</p>
        </div>
      ) : (
        <div className="telemetry-grid">
          {/* Battery */}
          <div className="telem-card">
            <span className="telem-card__label">Battery</span>
            <span className="telem-card__value" style={{ color: batteryColor(battery) }}>
              {battery != null ? `${battery.toFixed(1)}%` : '—'}
            </span>
            {battery != null && (
              <div className="telem-card__bar">
                <div
                  className="telem-card__bar-fill"
                  style={{
                    width: `${Math.min(100, battery)}%`,
                    background: batteryColor(battery),
                  }}
                />
              </div>
            )}
          </div>

          {/* Altitude */}
          <div className="telem-card">
            <span className="telem-card__label">Altitude</span>
            <span className="telem-card__value">
              {altitude != null ? `${altitude.toFixed(1)}m` : '—'}
            </span>
            {/* Mini sparkline */}
            {sparkData.length > 1 && (
              <svg className="telem-sparkline" viewBox={`0 0 ${sparkData.length} 20`} preserveAspectRatio="none">
                <polyline
                  fill="none"
                  stroke="var(--color-accent-cyan)"
                  strokeWidth="1.5"
                  points={sparkData.map((v, i) =>
                    `${i},${20 - ((v - minAlt) / altRange) * 18}`
                  ).join(' ')}
                />
              </svg>
            )}
          </div>

          {/* Speed */}
          <div className="telem-card">
            <span className="telem-card__label">Speed</span>
            <span className="telem-card__value">{speed} m/s</span>
          </div>

          {/* Yaw */}
          <div className="telem-card">
            <span className="telem-card__label">Yaw</span>
            <span className="telem-card__value">
              {yaw != null ? `${yaw.toFixed(1)}°` : '—'}
            </span>
            {yaw != null && (
              <div className="telem-compass">
                <div
                  className="telem-compass__needle"
                  style={{ transform: `rotate(${yaw}deg)` }}
                />
              </div>
            )}
          </div>

          {/* GPS */}
          <div className="telem-card telem-card--wide">
            <span className="telem-card__label">GPS</span>
            <span className="telem-card__value telem-card__value--small">
              {gps ? `${gps.lat?.toFixed(6)}, ${gps.lon?.toFixed(6)}` : '—'}
            </span>
          </div>

          {/* Flight Mode */}
          <div className="telem-card">
            <span className="telem-card__label">Mode</span>
            <span className="telem-card__value telem-card__value--mode">
              {flightMode}
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
