"use client";
import { useEffect, useRef, useState, useCallback } from 'react';
import { WS_BASE } from '../lib/constants';

/**
 * Generic WebSocket hook with auto-reconnect.
 * Uses refs for callbacks to avoid stale closure issues.
 */
export default function useWebSocket(path, { onMessage, onStatus } = {}) {
  const wsRef = useRef(null);
  const reconnectTimer = useRef(null);
  const [status, setStatus] = useState('disconnected');

  // Use refs to avoid stale closures in the WS event handlers
  const onMessageRef = useRef(onMessage);
  const onStatusRef = useRef(onStatus);
  onMessageRef.current = onMessage;
  onStatusRef.current = onStatus;

  const send = useCallback((data) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(typeof data === 'string' ? data : JSON.stringify(data));
    }
  }, []);

  useEffect(() => {
    let mounted = true;
    let retryCount = 0;

    function updateStatus(s) {
      if (!mounted) return;
      setStatus(s);
      onStatusRef.current?.(s);
    }

    function connect() {
      if (!mounted) return;
      updateStatus('connecting');

      try {
        const ws = new WebSocket(`${WS_BASE}${path}`);
        wsRef.current = ws;

        ws.onopen = () => {
          if (!mounted) { ws.close(); return; }
          retryCount = 0;
          updateStatus('connected');
        };

        ws.onmessage = (event) => {
          if (!mounted) return;
          try {
            const data = JSON.parse(event.data);
            onMessageRef.current?.(data);
          } catch {
            // binary or non-JSON
          }
        };

        ws.onclose = () => {
          if (!mounted) return;
          updateStatus('disconnected');
          const delay = Math.min(1000 * Math.pow(1.5, retryCount), 10000);
          retryCount++;
          reconnectTimer.current = setTimeout(connect, delay);
        };

        ws.onerror = () => {
          // onclose will fire after this
        };
      } catch (err) {
        if (!mounted) return;
        updateStatus('disconnected');
        reconnectTimer.current = setTimeout(connect, 2000);
      }
    }

    connect();

    return () => {
      mounted = false;
      clearTimeout(reconnectTimer.current);
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [path]);

  return { status, send };
}

// Named export for components that import it that way
export { useWebSocket };
