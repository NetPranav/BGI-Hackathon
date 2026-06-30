"use client";
import { useEffect, useState } from 'react';
import { api } from '../lib/api';
import { ISSUE_COLORS, ISSUE_ICONS, ISSUE_LABELS } from '../lib/constants';

/**
 * Compact issue counter bar — shown at the bottom of the dashboard.
 */
export default function IssueCounters() {
  const [counts, setCounts] = useState({});
  const [prevCounts, setPrevCounts] = useState({});

  useEffect(() => {
    const fetchCounts = () => {
      api.getDetectionCounts()
        .then((data) => {
          setPrevCounts(counts);
          setCounts(data);
        })
        .catch(() => {});
    };

    fetchCounts();
    const interval = setInterval(fetchCounts, 3000);
    return () => clearInterval(interval);
  }, []);

  const types = ['crack', 'rust', 'leakage', 'no_helmet', 'person', 'helmet', 'pillar', 'beam', 'pipe', 'wall'];
  const total = Object.values(counts).reduce((a, b) => a + b, 0);

  return (
    <div className="flex items-center justify-between px-4 py-1.5 border-t border-[var(--color-border)]"
      style={{ background: 'rgba(10, 14, 26, 0.6)' }}
    >
      {/* Total */}
      <div className="flex items-center gap-2">
        <span className="text-[10px] font-semibold text-[var(--color-text-muted)] uppercase tracking-wider">
          Total
        </span>
        <span className="text-sm font-bold font-mono text-[var(--color-accent-cyan)]">
          {total}
        </span>
      </div>

      {/* Individual counters */}
      <div className="flex items-center gap-1">
        {types.map((type) => {
          const count = counts[type] || 0;
          const prev = prevCounts[type] || 0;
          const isNew = count > prev;
          const color = ISSUE_COLORS[type];
          const icon = ISSUE_ICONS[type];

          if (count === 0) return null;

          return (
            <div
              key={type}
              className="counter-item"
              style={{
                background: `${color}10`,
                border: `1px solid ${color}20`,
              }}
            >
              <span className="text-xs">{icon}</span>
              <span
                className={`text-xs font-bold font-mono ${isNew ? 'animate-count' : ''}`}
                style={{ color }}
              >
                {count}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
