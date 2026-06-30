"use client";
import { useRef, useEffect } from 'react';

const DEFECT_COLORS = {
  crack: '#ef4444',
  rust: '#f97316',
  leakage: '#3b82f6',
  no_helmet: '#f59e0b',
  corrosion: '#8b5cf6',
};

const SEVERITY_ICONS = {
  critical: '🔴',
  high: '🟠',
  moderate: '🟡',
  low: '🟢',
};

function formatTime(s) {
  if (s == null) return '0:00';
  const m = Math.floor(s / 60);
  const sec = Math.floor(s % 60);
  return `${m}:${sec.toString().padStart(2, '0')}`;
}

export default function DetectionTimeline({
  detections,
  summary,
  currentTime,
  activeDetectionId,
  onSeek,
  classFilter,
  onFilterChange,
}) {
  const activeRef = useRef(null);

  // Auto-scroll to active detection
  useEffect(() => {
    if (activeRef.current) {
      activeRef.current.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }, [activeDetectionId]);

  const filterTypes = ['all', ...Object.keys(summary)];

  return (
    <div className="timeline-panel glass-card">
      {/* Header */}
      <div className="timeline-header">
        <h3 className="section-header" style={{ padding: '0' }}>
          🎯 Detections
          <span className="timeline-count">{detections.length}</span>
        </h3>
      </div>

      {/* Filter chips */}
      <div className="timeline-filters">
        {filterTypes.map((type) => {
          const isActive = type === 'all' ? !classFilter : classFilter === type;
          return (
            <button
              key={type}
              className={`filter-chip ${isActive ? 'filter-chip--active' : ''}`}
              onClick={() => onFilterChange(type === 'all' ? null : type)}
              style={isActive && type !== 'all' ? {
                borderColor: DEFECT_COLORS[type],
                background: `${DEFECT_COLORS[type]}22`,
                color: DEFECT_COLORS[type],
              } : {}}
            >
              {type === 'all' ? 'All' : type}
              {type !== 'all' && summary[type] ? ` (${summary[type]})` : ''}
            </button>
          );
        })}
      </div>

      {/* Detection list */}
      <div className="timeline-list">
        {detections.length === 0 ? (
          <div className="timeline-empty">
            <p>No detections found</p>
          </div>
        ) : (
          detections.map((det) => {
            const isActive = det.id === activeDetectionId;
            const color = DEFECT_COLORS[det.class_name] || '#64748b';
            const isPast = det.video_timestamp_sec <= currentTime;

            return (
              <div
                key={det.id}
                ref={isActive ? activeRef : null}
                className={`timeline-item ${isActive ? 'timeline-item--active' : ''} ${isPast ? 'timeline-item--past' : ''}`}
                onClick={() => onSeek(det.video_timestamp_sec, det.id)}
                id={`detection-${det.id}`}
              >
                {/* Thumbnail */}
                <div className="timeline-item__thumb">
                  {det.thumbnail_path ? (
                    <img src={det.thumbnail_path} alt={det.class_name} />
                  ) : (
                    <div className="timeline-item__thumb-placeholder" style={{ borderColor: color }}>
                      {SEVERITY_ICONS[det.severity] || '⚠'}
                    </div>
                  )}
                </div>

                {/* Info */}
                <div className="timeline-item__info">
                  <div className="timeline-item__top">
                    <span className="timeline-item__class" style={{ color }}>
                      {det.class_name}
                    </span>
                    <span className="timeline-item__confidence">
                      {Math.round(det.confidence * 100)}%
                    </span>
                  </div>
                  <div className="timeline-item__bottom">
                    <span className="timeline-item__time">
                      ⏱ {formatTime(det.video_timestamp_sec)}
                    </span>
                    {det.severity && (
                      <span className={`timeline-item__severity timeline-item__severity--${det.severity}`}>
                        {det.severity}
                      </span>
                    )}
                  </div>
                </div>

                {/* Active indicator */}
                {isActive && <div className="timeline-item__active-dot" style={{ background: color }} />}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
