"use client";
import React from 'react';
import useInspection from '../hooks/useInspection';

/**
 * InspectionPanel — replaces the old CommandPad.
 * Displays the current active inspection state received from the Jetson.
 */
export default function InspectionPanel() {
  const { inspection } = useInspection();

  const isIdle = !inspection.active;
  
  return (
    <div className="glass-card-sm p-3">
      <div className="section-header">🔍 Active Inspection</div>

      <div style={{ padding: '8px 4px' }}>
        <div style={{
          background: 'rgba(0, 0, 0, 0.2)',
          border: '1px solid rgba(255, 255, 255, 0.05)',
          borderRadius: '8px',
          padding: '10px',
          textAlign: 'center',
          marginBottom: '10px'
        }}>
          <div style={{ fontSize: '10px', color: 'var(--color-text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: '4px' }}>
            Current Target
          </div>
          <div style={{ fontSize: '16px', fontWeight: 600, color: isIdle ? 'var(--color-text-muted)' : 'var(--color-accent-cyan)' }}>
            {inspection.target_display}
          </div>
        </div>

        <div className="telem-row">
          <span className="telem-label">Status</span>
          <span className="telem-value" style={{
            color: isIdle ? 'var(--color-text-muted)' : 'var(--color-accent-emerald)',
            fontWeight: 600
          }}>
            {inspection.state_display}
          </span>
        </div>

        <div className="telem-row">
          <span className="telem-label">Mode</span>
          <span className="telem-value" style={{ textTransform: 'capitalize' }}>
            {inspection.inspection_mode ? inspection.inspection_mode.replace('_', ' ') : 'N/A'}
          </span>
        </div>

        <div className="telem-row">
          <span className="telem-label">Tracking Confidence</span>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, flex: 1, marginLeft: 12 }}>
            <div className="battery-bar" style={{ background: 'rgba(255,255,255,0.05)' }}>
              <div
                className="battery-bar__fill"
                style={{
                  width: inspection.confidence_display,
                  background: 'var(--color-accent-cyan)',
                }}
              />
            </div>
            <span className="telem-value" style={{ minWidth: 36, textAlign: 'right' }}>
              {inspection.confidence_display}
            </span>
          </div>
        </div>

        {/* Sync Status */}
        <div style={{
          marginTop: 12,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 6,
          fontSize: '9px',
          color: inspection.fresh ? 'var(--color-accent-emerald)' : 'var(--color-text-muted)'
        }}>
          <span className={`status-dot status-dot--${inspection.fresh ? 'healthy' : 'critical'}`} style={{ width: 6, height: 6 }} />
          {inspection.fresh ? 'Receiving Live Data' : 'Waiting for Jetson...'}
        </div>
      </div>
    </div>
  );
}
