"use client";
import { useState, useEffect, useCallback } from 'react';
import useWebSocket from './useWebSocket';

export function useAlerts() {
  const [alerts, setAlerts] = useState([]);

  // Fetch initial history
  useEffect(() => {
    fetch('/api/alerts')
      .then(res => res.json())
      .then(data => {
        if (Array.isArray(data)) {
          setAlerts(data.reverse()); // Newest first
        }
      })
      .catch(console.error);
  }, []);

  const onMessage = useCallback((data) => {
    // useWebSocket already parses JSON — data is the parsed object
    if (data.alerts && Array.isArray(data.alerts)) {
      setAlerts((prev) => {
        const newAlerts = [...data.alerts, ...prev];
        return newAlerts.slice(0, 50);
      });
    }
  }, []);

  const { status } = useWebSocket('/api/ws/alerts', { onMessage });

  const clearAlerts = () => setAlerts([]);

  return { alerts, isConnected: status === 'connected', clearAlerts };
}
