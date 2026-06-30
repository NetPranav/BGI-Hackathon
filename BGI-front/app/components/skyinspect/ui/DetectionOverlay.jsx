"use client";
import React, { useRef, useEffect, useCallback } from 'react';

/**
 * DetectionOverlay — Phase 2.2
 * 
 * Clean, honest overlay that only renders REAL YOLO detections.
 * - Smooth lerp interpolation for bounding box positions
 * - Fast fade-out when objects leave the frame (500ms)
 * - Premium corner-accent styling
 * - No persistent paint for fake detections
 */

const COLORS = {
  person:    { stroke: '#22c55e', text: '#86efac', bg: 'rgba(34, 197, 94, 0.15)', type: 'safety' },
  helmet:    { stroke: '#16a34a', text: '#86efac', bg: 'rgba(22, 163, 74, 0.15)', type: 'safety' },
  no_helmet: { stroke: '#ef4444', text: '#fca5a5', bg: 'rgba(239, 68, 68, 0.20)', type: 'safety' },
  car:       { stroke: '#6b7280', text: '#9ca3af', bg: 'rgba(107, 114, 128, 0.10)', type: 'vehicle' },
  bus:       { stroke: '#6b7280', text: '#9ca3af', bg: 'rgba(107, 114, 128, 0.10)', type: 'vehicle' },
  truck:     { stroke: '#6b7280', text: '#9ca3af', bg: 'rgba(107, 114, 128, 0.10)', type: 'vehicle' },
  crack:     { stroke: '#ff0000', text: '#ffb3b3', bg: 'rgba(255, 30, 30, 0.65)', type: 'defect' },
  rust:      { stroke: '#ff3300', text: '#ffb3b3', bg: 'rgba(255, 50, 0, 0.60)', type: 'defect' },
  damage:    { stroke: '#ff0000', text: '#ffb3b3', bg: 'rgba(255, 30, 30, 0.65)', type: 'defect' },
  leakage:   { stroke: '#ff5500', text: '#ffb3b3', bg: 'rgba(255, 80, 0, 0.60)', type: 'defect' },
  pillar:    { stroke: '#00ff55', text: '#ccffcc', bg: 'rgba(0, 255, 80, 0.35)', type: 'infrastructure' },
  wall:      { stroke: '#00ff55', text: '#ccffcc', bg: 'rgba(0, 255, 80, 0.35)', type: 'infrastructure' },
  beam:      { stroke: '#00ff55', text: '#ccffcc', bg: 'rgba(0, 255, 80, 0.35)', type: 'infrastructure' },
  pipe:      { stroke: '#00ff55', text: '#ccffcc', bg: 'rgba(0, 255, 80, 0.35)', type: 'infrastructure' },
};

const DEFAULT_COLOR = { stroke: '#c8c8c8', text: '#e5e5e5', bg: 'rgba(200, 200, 200, 0.15)' };

function lerp(a, b, t) { return a + (b - a) * t; }

export default function DetectionOverlay({ overlayData, videoWidth, videoHeight }) {
  const canvasRef = useRef(null);
  const smoothedRef = useRef(new Map()); // tracking_id → smoothed state
  const animFrameRef = useRef(null);
  const lastDataRef = useRef(null);

  useEffect(() => {
    lastDataRef.current = overlayData;
  }, [overlayData]);

  const renderFrame = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const data = lastDataRef.current;

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (!data || !data.overlay_objects) {
      // No data — fade out any remaining tracks quickly
      for (const [tid, s] of smoothedRef.current.entries()) {
        s.opacity -= 0.08;
        if (s.opacity <= 0) smoothedRef.current.delete(tid);
      }
      // Still render fading tracks
      renderTracks(ctx, canvas.width, canvas.height);
      animFrameRef.current = requestAnimationFrame(renderFrame);
      return;
    }

    const srcW = 1280;
    const srcH = 720;
    const scaleX = canvas.width / srcW;
    const scaleY = canvas.height / srcH;
    const now = Date.now();
    const LERP_SPEED = 0.3;

    // ── Update smoothed positions from latest data ────────────
    const activeIds = new Set();

    data.overlay_objects.forEach(obj => {
      const tid = obj.tracking_id ?? obj.issue_id ?? null;
      if (tid == null) return;
      activeIds.add(tid);

      const bbox = obj.bbox || [];
      if (bbox.length !== 4) return;

      const target = { x1: bbox[0], y1: bbox[1], x2: bbox[2], y2: bbox[3] };

      if (smoothedRef.current.has(tid)) {
        const s = smoothedRef.current.get(tid);
        s.x1 = lerp(s.x1, target.x1, LERP_SPEED);
        s.y1 = lerp(s.y1, target.y1, LERP_SPEED);
        s.x2 = lerp(s.x2, target.x2, LERP_SPEED);
        s.y2 = lerp(s.y2, target.y2, LERP_SPEED);
        s.opacity = Math.min(1, s.opacity + 0.15);
        s.lastSeen = now;
        // Update metadata
        s.class_name = obj.class_name;
        s.label = obj.label;
        s.confidence = obj.confidence;
        s.tracking_id = obj.tracking_id;
        s.polygon = obj.polygon || null;
      } else {
        smoothedRef.current.set(tid, {
          ...target,
          opacity: 0.5,
          lastSeen: now,
          class_name: obj.class_name,
          label: obj.label || obj.class_name,
          confidence: obj.confidence || 0,
          tracking_id: obj.tracking_id,
          polygon: obj.polygon || null,
        });
      }
    });

    // ── Fade out tracks that are no longer in current detections ──
    for (const [tid, s] of smoothedRef.current.entries()) {
      if (!activeIds.has(tid)) {
        s.opacity -= 0.06; // Fade out in ~0.5 seconds
        if (s.opacity <= 0) {
          smoothedRef.current.delete(tid);
        }
      }
    }

    // ── Render all tracks ─────────────────────────────────────
    renderTracks(ctx, canvas.width, canvas.height);

    animFrameRef.current = requestAnimationFrame(renderFrame);
  }, []);

  function renderTracks(ctx, canvasW, canvasH) {
    const srcW = 1280, srcH = 720;
    const scaleX = canvasW / srcW;
    const scaleY = canvasH / srcH;

    for (const [tid, s] of smoothedRef.current.entries()) {
      if (s.opacity <= 0) continue;

      const colors = COLORS[s.class_name] || DEFAULT_COLOR;
      const sx = s.x1 * scaleX;
      const sy = s.y1 * scaleY;
      const sw = (s.x2 - s.x1) * scaleX;
      const sh = (s.y2 - s.y1) * scaleY;

      if (sw < 3 || sh < 3) continue;

      ctx.save();
      ctx.globalAlpha = s.opacity;

      // Phase 8: Spray Paint Mask Rendering
      if (s.polygon && s.polygon.length > 2) {
        ctx.beginPath();
        ctx.moveTo(s.polygon[0][0] * scaleX, s.polygon[0][1] * scaleY);
        for (let i = 1; i < s.polygon.length; i++) {
          ctx.lineTo(s.polygon[i][0] * scaleX, s.polygon[i][1] * scaleY);
        }
        ctx.closePath();
        
        ctx.fillStyle = colors.bg;
        
        // Spray paint glow effect
        ctx.shadowColor = colors.stroke;
        ctx.shadowBlur = colors.type === 'defect' ? 25 : 15;
        ctx.fill();
        
        // Extra glow layer for defects
        if (colors.type === 'defect') {
            ctx.shadowBlur = 10;
            ctx.fill();
        }
        
        // No bounding box drawn if we have a mask! Just the mask fill.
        ctx.shadowBlur = 0;
      } else {
        // Fallback for objects without mask (like people/cars)
        ctx.fillStyle = colors.bg;
        ctx.fillRect(sx, sy, sw, sh);
        
        // Bounding box frame
        ctx.strokeStyle = colors.stroke;
        ctx.lineWidth = 2;
        ctx.strokeRect(sx, sy, sw, sh);

        // Corner accents
        const cornerLen = Math.min(sw, sh) * 0.2;
        ctx.lineWidth = 3;
        ctx.strokeStyle = colors.stroke;
        ctx.beginPath(); ctx.moveTo(sx, sy + cornerLen); ctx.lineTo(sx, sy); ctx.lineTo(sx + cornerLen, sy); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(sx + sw - cornerLen, sy); ctx.lineTo(sx + sw, sy); ctx.lineTo(sx + sw, sy + cornerLen); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(sx, sy + sh - cornerLen); ctx.lineTo(sx, sy + sh); ctx.lineTo(sx + cornerLen, sy + sh); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(sx + sw - cornerLen, sy + sh); ctx.lineTo(sx + sw, sy + sh); ctx.lineTo(sx + sw, sy + sh - cornerLen); ctx.stroke();
      }

      // Label pill
      if (s.label && s.opacity > 0.3) {
        ctx.font = 'bold 11px Inter, system-ui, sans-serif';
        let labelText = (s.label || '').replace('_', ' ');
        if (s.confidence) labelText += ` ${(s.confidence * 100).toFixed(0)}%`;
        if (s.tracking_id != null && s.tracking_id !== -1) labelText += ` #${s.tracking_id}`;

        const tw = ctx.measureText(labelText).width;
        const pillH = 18;
        const pillW = tw + 12;
        const px = sx;
        const py = Math.max(pillH + 3, sy) - pillH - 3;

        ctx.fillStyle = colors.stroke;
        ctx.beginPath();
        ctx.roundRect(px, py, pillW, pillH, 4);
        ctx.fill();

        ctx.fillStyle = '#000000';
        ctx.fillText(labelText, px + 6, py + 13);
      }

      ctx.restore();
    }
  }

  useEffect(() => {
    animFrameRef.current = requestAnimationFrame(renderFrame);
    return () => {
      if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
    };
  }, [renderFrame]);

  return (
    <canvas
      ref={canvasRef}
      className="absolute top-0 left-0 w-full h-full pointer-events-none"
      width={videoWidth || 1280}
      height={videoHeight || 720}
      style={{ width: '100%', height: '100%' }}
    />
  );
}
