"use client";
import { ISSUE_COLORS, ISSUE_LABELS } from '../lib/constants';
import { api } from '../lib/api';

/**
 * Individual issue/detection card.
 * Phase 2: Shows structure_id and tracking_id associations.
 */
export default function IssueCard({ issue }) {
  const color = ISSUE_COLORS[issue.issue_type] || '#a3a3a3';
  const label = ISSUE_LABELS[issue.issue_type] || issue.issue_type;
  const confidence = Math.round((issue.confidence || 0) * 100);
  const time = issue.timestamp
    ? new Date(issue.timestamp).toLocaleTimeString()
    : '';

  return (
    <div className="glass-card-xs p-2.5 flex gap-2.5 animate-fade-in hover:border-[var(--color-border-active)] transition-all duration-200 cursor-pointer">
      {/* Evidence thumbnail */}
      <div className="w-14 h-14 flex-shrink-0 rounded-lg overflow-hidden bg-[var(--color-bg-secondary)]">
        {issue.image_path ? (
          <img
            src={api.getEvidenceUrl(issue.image_path)}
            alt={label}
            className="w-full h-full object-cover"
            loading="lazy"
          />
        ) : (
          <div className="w-full h-full flex items-center justify-center text-xl opacity-40">
            🔍
          </div>
        )}
      </div>

      {/* Details */}
      <div className="flex-1 min-w-0 flex flex-col justify-between">
        <div className="flex items-start justify-between gap-1">
          {/* Badge */}
          <span
            className="issue-badge"
            style={{
              background: `${color}20`,
              color: color,
              border: `1px solid ${color}40`,
              fontSize: '0.6rem',
              padding: '1px 7px',
            }}
          >
            {label}
          </span>

          {/* Confidence */}
          <span className="text-[10px] font-mono font-semibold text-[var(--color-text-secondary)]">
            {confidence}%
          </span>
        </div>

        {/* Structure association */}
        {issue.structure_id && (
          <div className="flex items-center gap-1 mt-0.5">
            <span className="text-[9px] text-[var(--color-accent-cyan)] font-mono font-medium">
              📌 {issue.structure_id}
            </span>
          </div>
        )}

        <div className="flex items-center justify-between mt-0.5">
          <span className="text-[9px] text-[var(--color-text-muted)]">
            {time}
          </span>
          <div className="flex items-center gap-2">
            {issue.tracking_id != null && (
              <span className="text-[9px] text-[var(--color-text-muted)] font-mono">
                T:{issue.tracking_id}
              </span>
            )}
            {issue.gps && (
              <span className="text-[9px] text-[var(--color-text-muted)] font-mono">
                📍 {issue.gps[0]?.toFixed(2)}
              </span>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
