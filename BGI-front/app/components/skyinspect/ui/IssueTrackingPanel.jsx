"use client";
import { useCallback, useEffect, useRef, useState } from 'react';
import useWebSocket from '../hooks/useWebSocket';
import { api } from '../lib/api';
import IssueCard from './IssueCard';

const FILTER_TABS = [
  { key: 'all', label: 'All' },
  { key: 'defects', label: 'Defects' },
  { key: 'safety', label: 'PPE' },
  { key: 'structures', label: 'Structures' },
];

const DEFECT_TYPES = new Set(['crack', 'rust', 'leakage']);
const SAFETY_TYPES = new Set(['no_helmet', 'helmet']);
const STRUCTURE_TYPES = new Set(['pillar', 'beam', 'pipe', 'wall']);

/**
 * Left panel — filterable, scrollable issue tracking list.
 * Receives new detections via WebSocket and displays them as IssueCards.
 */
export default function IssueTrackingPanel() {
  const [issues, setIssues] = useState([]);
  const [filter, setFilter] = useState('all');
  const scrollRef = useRef(null);
  const isInitialLoad = useRef(true);

  // Load existing detections on mount
  useEffect(() => {
    api.getRecentDetections(50)
      .then((data) => {
        setIssues(data);
        isInitialLoad.current = false;
      })
      .catch(() => {});
  }, []);

  // Listen for new detections
  const onMessage = useCallback((data) => {
    // useWebSocket already parses JSON — data is the parsed object
    if (data.id) {
      setIssues((prev) => [data, ...prev].slice(0, 150));
    }
  }, []);

  const { status, send } = useWebSocket('/api/ws/detections', { onMessage });

  // Keepalive
  useEffect(() => {
    const interval = setInterval(() => send('ping'), 5000);
    return () => clearInterval(interval);
  }, [send]);

  // Auto-scroll to top on new detection
  useEffect(() => {
    if (!isInitialLoad.current && scrollRef.current) {
      scrollRef.current.scrollTop = 0;
    }
  }, [issues.length]);

  // Filter issues
  const filteredIssues = issues.filter((issue) => {
    if (filter === 'all') return true;
    if (filter === 'defects') return DEFECT_TYPES.has(issue.issue_type);
    if (filter === 'safety') return SAFETY_TYPES.has(issue.issue_type);
    if (filter === 'structures') return STRUCTURE_TYPES.has(issue.issue_type);
    return true;
  });

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="px-3 pt-3 pb-2 space-y-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className={`status-dot ${status === 'connected' ? 'status-dot--connected' : 'status-dot--disconnected'}`} />
            <h3 className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wider">
              Issue Tracking
            </h3>
          </div>
          <span className="text-xs text-[var(--color-text-muted)] font-mono">
            {filteredIssues.length}
          </span>
        </div>

        {/* Filter tabs */}
        <div className="tab-nav">
          {FILTER_TABS.map((tab) => (
            <button
              key={tab.key}
              className={`tab-btn ${filter === tab.key ? 'tab-btn--active' : ''}`}
              onClick={() => setFilter(tab.key)}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Issue list */}
      <div
        ref={scrollRef}
        className="flex-1 overflow-y-auto px-3 pb-3 space-y-2"
      >
        {filteredIssues.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center py-12 opacity-50">
            <div className="text-3xl mb-2">🔍</div>
            <p className="text-xs text-[var(--color-text-muted)]">
              No detections yet
            </p>
            <p className="text-[10px] text-[var(--color-text-muted)] mt-1">
              Issues will appear here in real-time
            </p>
          </div>
        ) : (
          filteredIssues.map((issue) => (
            <IssueCard key={issue.id} issue={issue} />
          ))
        )}
      </div>
    </div>
  );
}
