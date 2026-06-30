"use client";
import { useState, useCallback } from 'react';
import useWebSocket from './useWebSocket';
import { api } from '../lib/api';

/**
 * Hook to manage inspection state via WebSocket.
 */
export default function useInspection() {
  const [inspection, setInspection] = useState({
    active: false,
    target_display: 'No target',
    state_display: 'Idle',
    confidence_display: '0%',
    fresh: false,
  });

  const [structures, setStructures] = useState({});

  const handleMessage = useCallback((data) => {
    // Reformat data for UI if it's raw backend data
    setInspection({
      ...data,
      active: data.inspection_state && data.inspection_state !== 'idle' && data.inspection_state !== 'completed',
      target_display: data.target_id || 'No target',
      state_display: (data.inspection_state || 'idle').replace('_', ' ').replace(/\b\w/g, c => c.toUpperCase()),
      confidence_display: `${Math.round((data.tracking_confidence || 0) * 100)}%`,
      fresh: true,
    });
  }, []);

  const { status: wsStatus } = useWebSocket('/api/inspection/ws/inspection', {
    onMessage: handleMessage,
  });

  const fetchStructures = useCallback(async () => {
    try {
      const data = await api.getStructures();
      setStructures(data);
    } catch (err) {
      console.error('Failed to fetch structures', err);
    }
  }, []);

  return { inspection, structures, fetchStructures, wsStatus };
}
