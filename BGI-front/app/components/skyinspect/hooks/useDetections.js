"use client";
import { useState, useCallback } from 'react';
import useWebSocket from './useWebSocket';

/**
 * Hook for real-time AI detection overlay data.
 * Uses the shared useWebSocket hook (proxied through Vite).
 */
export function useDetections() {
  const [overlayData, setOverlayData] = useState({
    frame_id: 0,
    overlay_objects: [],
    scene_summary: '',
    alerts: [],
    detection_count: 0,
    issue_count: 0,
  });

  const onMessage = useCallback((data) => {
    setOverlayData(data);
  }, []);

  const { status } = useWebSocket('/api/ws/detections', { onMessage });

  return { overlayData, isConnected: status === 'connected' };
}
