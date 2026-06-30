"use client";
import { useState, useCallback } from 'react';
import useWebSocket from './useWebSocket';

/**
 * Hook for real-time system health updates.
 */
export default function useSystemHealth() {
  const [health, setHealth] = useState({
    overall: 'critical',
    subsystems: {},
    jetson_connected: false,
    connection_state: 'disconnected',
  });

  const onMessage = useCallback((data) => {
    setHealth(data);
  }, []);

  const { status } = useWebSocket('/api/system/ws/system', { onMessage });

  return { health, wsStatus: status };
}
