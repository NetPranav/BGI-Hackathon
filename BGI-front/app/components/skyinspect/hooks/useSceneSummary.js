"use client";
import { useCallback, useEffect, useState } from 'react';
import useWebSocket from './useWebSocket';

/**
 * Hook for receiving live AI scene understanding summaries via WebSocket.
 */
export function useSceneSummary() {
  const [summary, setSummary] = useState({
    sentences: ['Initializing scene analysis…'],
    severity: 'info',
    active_structures: 0,
    active_issues: 0,
    timestamp: 0,
    inspection_id: null,
  });

  const onMessage = useCallback((data) => {
    // useWebSocket already parses JSON — data is the parsed object
    if (data.sentences) {
      setSummary(data);
    }
  }, []);

  const { status, send } = useWebSocket('/api/ws/scene', { onMessage });

  // Keepalive
  useEffect(() => {
    const interval = setInterval(() => send('ping'), 5000);
    return () => clearInterval(interval);
  }, [send]);

  return { summary, status };
}
