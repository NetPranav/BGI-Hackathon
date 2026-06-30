"use client";
import React, { useEffect } from 'react';
import useInspection from '../hooks/useInspection';

const STRUCTURE_ICONS = {
  pillar: '🏛️',
  beam: '🔩',
  wall: '🧱',
  pipe: '🔧',
  crack: '⚡',
  rust: '🟤',
  leakage: '💧',
};

const STRUCTURE_COLORS = {
  pillar: '#00d4ff',
  beam: '#b4b400',
  wall: '#a0a0a0',
  pipe: '#00ccaa',
  crack: '#ff4444',
  rust: '#ff8c00',
  leakage: '#4488ff',
};

const SEVERITY_COLORS = {
  severe: '#ef4444',
  moderate: '#f59e0b',
  minor: '#10b981',
};

/**
 * StructureOverview — displays ONLY infrastructure structures.
 * People, cars, trucks are NOT structures.
 */
export default function StructureOverview() {
  const { structures, fetchStructures } = useInspection();

  useEffect(() => {
    fetchStructures();
    const interval = setInterval(fetchStructures, 2000);
    return () => clearInterval(interval);
  }, [fetchStructures]);

  // Filter: Only show REAL infrastructure, not people/vehicles
  const INFRA_TYPES = new Set(['pillar', 'wall', 'beam', 'pipe', 'crack', 'rust', 'leakage']);
  const structureList = Object.entries(structures || {})
    .filter(([, data]) => INFRA_TYPES.has(data.type))
    .sort((a, b) => {
      // Sort by type priority then by confidence
      const priority = { crack: 0, rust: 1, leakage: 2, pillar: 3, beam: 4, wall: 5, pipe: 6 };
      const pa = priority[a[1].type] ?? 99;
      const pb = priority[b[1].type] ?? 99;
      if (pa !== pb) return pa - pb;
      return (b[1].confidence || 0) - (a[1].confidence || 0);
    });

  const defectCount = structureList.filter(([, d]) => ['crack', 'rust', 'leakage'].includes(d.type)).length;
  const infraCount = structureList.filter(([, d]) => ['pillar', 'beam', 'wall', 'pipe'].includes(d.type)).length;

  return (
    <div className="glass-card-sm p-3 h-full flex flex-col">
      <div className="section-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span>🏗️ Infrastructure Registry</span>
        <div style={{ display: 'flex', gap: '8px', fontSize: '9px' }}>
          {infraCount > 0 && (
            <span style={{ color: '#00d4ff', fontWeight: 600 }}>{infraCount} struct</span>
          )}
          {defectCount > 0 && (
            <span style={{ color: '#ef4444', fontWeight: 600 }}>{defectCount} defect{defectCount > 1 ? 's' : ''}</span>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-auto mt-2 pr-1" style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
        {structureList.length === 0 ? (
          <div style={{ 
            textAlign: 'center', 
            padding: '20px 0', 
            color: 'var(--color-text-muted)', 
            fontSize: '11px',
            border: '1px dashed rgba(255,255,255,0.1)',
            borderRadius: '6px'
          }}>
            <div style={{ fontSize: '24px', marginBottom: '6px', opacity: 0.4 }}>🔍</div>
            Scanning for infrastructure...
            <div style={{ fontSize: '9px', marginTop: '4px', opacity: 0.6 }}>
              Pillars, beams, walls, cracks
            </div>
          </div>
        ) : (
          structureList.map(([id, data]) => {
            const isDefect = ['crack', 'rust', 'leakage'].includes(data.type);
            const color = STRUCTURE_COLORS[data.type] || '#888';
            const icon = STRUCTURE_ICONS[data.type] || '🔲';
            
            return (
              <div key={id} style={{
                background: isDefect ? 'rgba(239, 68, 68, 0.08)' : 'rgba(0, 0, 0, 0.2)',
                border: `1px solid ${isDefect ? 'rgba(239, 68, 68, 0.2)' : 'rgba(255, 255, 255, 0.05)'}`,
                borderRadius: '6px',
                padding: '8px 10px',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center'
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span style={{ fontSize: '14px' }}>{icon}</span>
                  <div>
                    <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--color-text-primary)' }}>
                      {id}
                    </div>
                    <div style={{ 
                      fontSize: '9px', 
                      color, 
                      textTransform: 'uppercase', 
                      marginTop: '2px',
                      fontWeight: 600,
                      letterSpacing: '0.05em'
                    }}>
                      {data.type || 'Unknown'}
                    </div>
                  </div>
                </div>
                
                <div style={{ textAlign: 'right' }}>
                  <div style={{ 
                    fontSize: '9px', 
                    color: isDefect ? '#fff' : 'var(--color-bg-primary)', 
                    background: isDefect ? '#ef4444' : 'var(--color-accent-emerald)',
                    padding: '2px 6px',
                    borderRadius: '10px',
                    fontWeight: 600,
                    display: 'inline-block'
                  }}>
                    {isDefect ? 'Defect' : 'Tracked'}
                  </div>
                  <div style={{ fontSize: '8px', color: 'var(--color-text-muted)', marginTop: '4px' }}>
                    Conf: {Math.round((data.confidence || 0) * 100)}%
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
