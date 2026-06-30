"use client";
import { useEffect, useRef, useState } from 'react';
import useWebSocket from '../hooks/useWebSocket';
import DetectionOverlay from './DetectionOverlay';

/**
 * Live video feed from the drone via WebSocket.
 * Displays base64-encoded JPEG frames on a canvas.
 * Now overlays AI bounding boxes, masks, and tracking IDs.
 */
export default function LiveVideoFeed({ isRecording, overlayData }) {
  const canvasRef = useRef(null);
  const [frameId, setFrameId] = useState(0);
  const [connected, setConnected] = useState(false);
  const [videoSize, setVideoSize] = useState({ width: 1280, height: 720 });
  const [isRetrying, setIsRetrying] = useState(false);

  const handleRetry = async () => {
    setIsRetrying(true);
    try {
      await fetch('http://127.0.0.1:8000/api/playback/retry', { method: 'POST' });
    } catch (e) {
      console.error('Failed to retry playback:', e);
    }
    setTimeout(() => setIsRetrying(false), 2000);
  };

  const { status } = useWebSocket('/ws/video', {
    onMessage: (data) => {
      if (data.type === 'frame' && data.data) {
        setFrameId(data.frame_id || 0);
        const img = new Image();
        img.onload = () => {
          const canvas = canvasRef.current;
          if (!canvas) return;
          const ctx = canvas.getContext('2d');
          
          if (canvas.width !== img.width || canvas.height !== img.height) {
            canvas.width = img.width;
            canvas.height = img.height;
            setVideoSize({ width: img.width, height: img.height });
          }
          
          ctx.drawImage(img, 0, 0);
        };
        img.src = `data:image/jpeg;base64,${data.data}`;
      }
    },
    onStatus: (s) => setConnected(s === 'connected'),
  });

  return (
    <div className="relative w-full h-full glass-card-sm overflow-hidden" style={{ background: '#000' }}>
      <canvas ref={canvasRef} className="stream-canvas absolute top-0 left-0" style={{ width: '100%', height: '100%', objectFit: 'contain' }} />

      {/* AI Detections Overlay */}
      {overlayData && overlayData.overlay_objects && (
        <DetectionOverlay 
          overlayData={overlayData} 
          videoWidth={videoSize.width} 
          videoHeight={videoSize.height} 
        />
      )}

      {/* Recording indicator */}
      {isRecording && (
        <div className="absolute top-3 left-3 flex items-center gap-2 px-3 py-1 rounded-full recording-badge z-10"
             style={{ background: 'rgba(239, 68, 68, 0.2)', border: '1px solid rgba(239, 68, 68, 0.4)' }}>
          <div style={{ width: 8, height: 8, borderRadius: '50%', background: '#ef4444' }} />
          <span style={{ fontSize: '10px', fontWeight: 700, color: '#ef4444', letterSpacing: '0.1em' }}>
            REC
          </span>
        </div>
      )}

      {/* Frame ID overlay */}
      <div className="absolute bottom-2 right-3 z-10" style={{ fontSize: '9px', fontFamily: 'var(--font-mono)', color: 'rgba(255,255,255,0.35)' }}>
        F#{frameId}
      </div>

      {/* Disconnected / Completed overlay */}
      {!connected && (
        <div className="stream-overlay z-10 absolute inset-0 flex flex-col items-center justify-center bg-black/80 backdrop-blur-sm">
          <div style={{ textAlign: 'center', marginBottom: '20px' }}>
            <div style={{ fontSize: '28px', marginBottom: 8 }}>{status === 'connecting' ? '📡' : '✅'}</div>
            <p style={{ fontSize: '14px', fontWeight: 600, color: 'var(--color-text-secondary)', textTransform: 'uppercase', letterSpacing: '0.1em' }}>
              {status === 'connecting' ? 'Connecting to stream…' : 'Inspection Complete'}
            </p>
          </div>
          
          {status !== 'connecting' && (
            <button 
              onClick={handleRetry}
              disabled={isRetrying}
              className="px-6 py-2 rounded-md font-semibold transition-colors"
              style={{
                background: isRetrying ? '#374151' : 'var(--color-accent-cyan)',
                color: isRetrying ? '#9ca3af' : '#000',
                border: 'none',
                cursor: isRetrying ? 'wait' : 'pointer'
              }}
            >
              {isRetrying ? 'Resetting AI Engine...' : 'Retry Inspection'}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
