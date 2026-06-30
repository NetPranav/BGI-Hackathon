"use client";
import { useEffect, useState } from 'react';
import { api } from '../lib/api';
import { ISSUE_COLORS, ISSUE_ICONS } from '../lib/constants';

/**
 * Right panel widget — infrastructure overview showing tracked structures.
 */
export default function StructureSummary() {
  const [data, setData] = useState({ structures: [], total: 0 });

  useEffect(() => {
    const fetchStructures = () => {
      api.getStructures()
        .then(setData)
        .catch(() => {});
    };
    fetchStructures();
    const interval = setInterval(fetchStructures, 3000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="glass-card p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wider">
          Infrastructure
        </h3>
        <span className="text-sm font-bold font-mono text-[var(--color-accent-cyan)]">
          {data.total}
        </span>
      </div>

      {data.structures.length === 0 ? (
        <div className="text-center py-4 opacity-50">
          <div className="text-2xl mb-1">🏗️</div>
          <p className="text-[10px] text-[var(--color-text-muted)]">
            No structures tracked yet
          </p>
        </div>
      ) : (
        <div className="space-y-1.5 max-h-[180px] overflow-y-auto">
          {data.structures.map((struct) => {
            const color = ISSUE_COLORS[struct.structure_type] || '#a3a3a3';
            const icon = ISSUE_ICONS[struct.structure_type] || '🏗️';

            return (
              <div key={struct.id} className="structure-card">
                <div
                  className="structure-icon"
                  style={{
                    background: `${color}15`,
                    border: `1px solid ${color}30`,
                  }}
                >
                  {icon}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-semibold font-mono truncate" style={{ color }}>
                    {struct.id.toUpperCase()}
                  </p>
                  <div className="flex items-center gap-2 mt-0.5">
                    <span className="text-[9px] text-[var(--color-text-muted)]">
                      {struct.issue_count} issue{struct.issue_count !== 1 ? 's' : ''}
                    </span>
                    <span className="text-[9px] text-[var(--color-text-muted)]">
                      •
                    </span>
                    <span className="text-[9px] text-[var(--color-text-muted)]">
                      {Math.round(struct.confidence * 100)}%
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
