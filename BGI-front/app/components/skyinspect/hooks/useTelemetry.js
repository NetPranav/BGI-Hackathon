"use client";
import { useState, useCallback } from 'react';
import useWebSocket from './useWebSocket';

/**
 * Hook for real-time telemetry updates via WebSocket.
 */
export default function useTelemetry() {
  const [telemetry, setTelemetry] = useState(null);

  const onMessage = useCallback((data) => {
    setTelemetry(data);
  }, []);

  const { status } = useWebSocket('/ws/telemetry', { onMessage });

  return { telemetry, status };
}
