import { useState, useRef, useEffect } from 'react';

const DEFECT_COLORS = {
  crack: '#ef4444',
  rust: '#f97316',
  leakage: '#3b82f6',
  no_helmet: '#f59e0b',
  corrosion: '#8b5cf6',
};

function formatTime(s) {
  if (s == null) return '0:00';
  const m = Math.floor(s / 60);
  const sec = Math.floor(s % 60);
  return `${m}:${sec.toString().padStart(2, '0')}`;
}

export default function DefectGallery({ detections, activeDetectionId, onSeek }) {
  const [lightbox, setLightbox] = useState(null);
  const scrollRef = useRef(null);
  const activeCardRef = useRef(null);

  // Only show detections that have thumbnails
  const gallery = detections.filter(d => d.thumbnail_path);

  // Auto-scroll to active card
  useEffect(() => {
    if (activeCardRef.current) {
      activeCardRef.current.scrollIntoView({
        behavior: 'smooth',
        block: 'nearest',
        inline: 'center',
      });
    }
  }, [activeDetectionId]);

  return (
    <>
      <div className="gallery-panel glass-card">
        <div className="gallery-header">
          <h3 className="section-header" style={{ padding: 0 }}>
            🖼 Defect Gallery
            <span className="timeline-count">{gallery.length}</span>
          </h3>
        </div>

        <div className="gallery-scroll" ref={scrollRef}>
          {gallery.length === 0 ? (
            <div className="gallery-empty">
              <p>No snapshot images available</p>
            </div>
          ) : (
            gallery.map((det) => {
              const isActive = det.id === activeDetectionId;
              const color = DEFECT_COLORS[det.class_name] || '#64748b';

              return (
                <div
                  key={det.id}
                  ref={isActive ? activeCardRef : null}
                  className={`gallery-card ${isActive ? 'gallery-card--active' : ''}`}
                  style={{ borderColor: isActive ? color : undefined }}
                >
                  {/* Image */}
                  <div
                    className="gallery-card__img"
                    onClick={() => setLightbox(det)}
                  >
                    <img src={det.thumbnail_path} alt={det.class_name} loading="lazy" />
                    <div className="gallery-card__zoom">🔍</div>
                  </div>

                  {/* Info */}
                  <div className="gallery-card__info">
                    <span className="gallery-card__class" style={{ color }}>
                      {det.class_name}
                    </span>
                    <span className="gallery-card__conf">
                      {Math.round(det.confidence * 100)}%
                    </span>
                  </div>

                  {/* Seek button */}
                  <button
                    className="gallery-card__seek"
                    onClick={() => onSeek(det.video_timestamp_sec, det.id)}
                    title="Jump to this point in the video"
                  >
                    ▶ {formatTime(det.video_timestamp_sec)}
                  </button>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Lightbox */}
      {lightbox && (
        <div className="lightbox-backdrop" onClick={() => setLightbox(null)}>
          <div className="lightbox-content" onClick={e => e.stopPropagation()}>
            <button className="lightbox-close" onClick={() => setLightbox(null)}>✕</button>
            <img src={lightbox.thumbnail_path} alt={lightbox.class_name} />
            <div className="lightbox-info">
              <span style={{ color: DEFECT_COLORS[lightbox.class_name] || '#64748b', fontWeight: 700 }}>
                {lightbox.class_name}
              </span>
              <span>Confidence: {Math.round(lightbox.confidence * 100)}%</span>
              <span>Severity: {lightbox.severity || '—'}</span>
              <span>Time: {formatTime(lightbox.video_timestamp_sec)}</span>
              
              {lightbox.nim_analysis && (
                <div style={{ marginTop: '12px', padding: '12px', backgroundColor: 'rgba(15, 23, 42, 0.8)', borderRadius: '6px', border: '1px solid rgba(51, 65, 85, 0.5)', fontSize: '12px', lineHeight: '1.5', color: '#cbd5e1', maxHeight: '200px', overflowY: 'auto' }}>
                  <strong style={{ display: 'block', color: '#10b981', marginBottom: '4px', fontFamily: 'monospace', fontSize: '10px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>NVIDIA NIM AI Analysis</strong>
                  <div style={{ whiteSpace: 'pre-wrap' }}>{lightbox.nim_analysis}</div>
                </div>
              )}

              <button
                className="btn-primary"
                onClick={() => {
                  onSeek(lightbox.video_timestamp_sec, lightbox.id);
                  setLightbox(null);
                }}
                style={{ marginTop: '12px' }}
              >
                ▶ Go to Video
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
