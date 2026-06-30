"use client";
import { useCallback, useEffect, useRef, useState } from 'react';
import useWebSocket from '../hooks/useWebSocket';

/**
 * Live video stream component — Phase 2: enlarged center panel.
 * Connects to /ws/video and renders JPEG frames onto a canvas.
 * Shows recording indicator and inspection ID overlay.
 */
export default function LiveStream({ isRecording, inspectionId }) {
  const canvasRef = useRef(null);
  const [fps, setFps] = useState(0);
  const frameCount = useRef(0);
  const lastFpsTime = useRef(Date.now());

  const onMessage = useCallback((event) => {
    try {
      const data = JSON.parse(event.data);
      if (data.type === 'frame' && data.data) {
        const img = new Image();
        img.onload = () => {
          const canvas = canvasRef.current;
          if (!canvas) return;
          const ctx = canvas.getContext('2d');

          if (canvas.width !== img.width || canvas.height !== img.height) {
            canvas.width = img.width;
            canvas.height = img.height;
          }

          ctx.drawImage(img, 0, 0);

          frameCount.current++;
          const now = Date.now();
          if (now - lastFpsTime.current >= 1000) {
            setFps(frameCount.current);
            frameCount.current = 0;
            lastFpsTime.current = now;
          }
        };
        img.src = `data:image/jpeg;base64,${data.data}`;
      }
    } catch {
      // non-JSON message
    }
  }, []);

  const { status } = useWebSocket('/ws/video', { onMessage });

  return (
    <div className="relative w-full h-full flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-2">
        <div className="flex items-center gap-2">
          <span className={`status-dot ${status === 'connected' ? 'status-dot--connected' : status === 'reconnecting' ? 'status-dot--reconnecting' : 'status-dot--disconnected'}`} />
          <span className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wider">
            Live Inspection Feed
          </span>
        </div>
        <div className="flex items-center gap-3">
          {/* Recording indicator */}
          {isRecording && (
            <div className="flex items-center gap-1.5 recording-badge">
              <span className="w-2 h-2 rounded-full bg-[var(--color-accent-red)]" />
              <span className="text-[10px] font-semibold text-[var(--color-accent-red)] uppercase">
                REC
              </span>
            </div>
          )}
          {/* Inspection ID */}
          {inspectionId && (
            <span className="text-[10px] font-mono text-[var(--color-accent-purple)]">
              {inspectionId}
            </span>
          )}
          {status === 'connected' && (
            <span className="text-xs font-mono text-[var(--color-accent-cyan)]">
              {fps} FPS
            </span>
          )}
        </div>
      </div>

      {/* Canvas */}
      <div className="flex-1 relative overflow-hidden rounded-xl mx-3 mb-2">
        <canvas
          ref={canvasRef}
          className="stream-canvas"
        />

        {/* Disconnected overlay */}
        {status !== 'connected' && (
          <div className="stream-overlay">
            <div className="text-center">
              <div className="text-4xl mb-3">📡</div>
              <p className="text-sm font-medium text-[var(--color-text-secondary)]">
                {status === 'reconnecting' ? 'Connecting to stream…' : 'Stream disconnected'}
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
