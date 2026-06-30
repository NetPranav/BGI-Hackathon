import { useRef, useState, useEffect, forwardRef, useImperativeHandle, useCallback } from 'react';

const DEFECT_COLORS = {
  crack: '#ef4444',
  rust: '#f97316',
  leakage: '#3b82f6',
  no_helmet: '#f59e0b',
  corrosion: '#8b5cf6',
};

const VideoPlayer = forwardRef(function VideoPlayer(
  { videoUrl, detections, duration, onTimeUpdate, activeDetectionId },
  ref
) {
  const videoEl = useRef(null);
  const canvasEl = useRef(null);
  const containerRef = useRef(null);
  const animFrameRef = useRef(null);

  const [playing, setPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [videoDuration, setVideoDuration] = useState(duration || 0);
  const [speed, setSpeed] = useState(1);
  const [videoSize, setVideoSize] = useState({ w: 1280, h: 720 });
  const [hoveredMarker, setHoveredMarker] = useState(null);

  // Expose seekTo to parent
  useImperativeHandle(ref, () => ({
    seekTo: (timestamp) => {
      if (videoEl.current) {
        videoEl.current.currentTime = timestamp;
        setCurrentTime(timestamp);
      }
    },
  }));

  // Canvas overlay for detection bboxes
  const drawOverlay = useCallback(() => {
    const canvas = canvasEl.current;
    const video = videoEl.current;
    if (!canvas || !video) return;

    const container = containerRef.current;
    if (!container) return;

    // Match canvas to the video's rendered dimensions
    const rect = video.getBoundingClientRect();
    canvas.width = rect.width;
    canvas.height = rect.height;

    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // Get video's natural size
    const vw = video.videoWidth || 1280;
    const vh = video.videoHeight || 720;

    // Calculate aspect ratios for letterboxing offset
    const videoRatio = vw / vh;
    const containerRatio = rect.width / rect.height;

    let renderWidth = rect.width;
    let renderHeight = rect.height;
    let offsetX = 0;
    let offsetY = 0;

    if (videoRatio > containerRatio) {
      // Video is wider than container: letterbox top/bottom
      renderHeight = rect.width / videoRatio;
      offsetY = (rect.height - renderHeight) / 2;
    } else {
      // Video is taller than container: pillarbox left/right
      renderWidth = rect.height * videoRatio;
      offsetX = (rect.width - renderWidth) / 2;
    }

    const sx = renderWidth / vw;
    const sy = renderHeight / vh;

    const time = video.currentTime;

    // Find detections within 0.8s of current time
    const visible = detections.filter(
      d => Math.abs(d.video_timestamp_sec - time) < 0.8
    );

    for (const det of visible) {
      const [x1, y1, x2, y2] = det.bbox;
      const color = DEFECT_COLORS[det.class_name] || '#06b6d4';
      const isActive = det.id === activeDetectionId;

      ctx.strokeStyle = color;
      ctx.lineWidth = isActive ? 3 : 2;
      ctx.globalAlpha = isActive ? 1.0 : 0.7;

      const dx = offsetX + x1 * sx;
      const dy = offsetY + y1 * sy;
      const dw = (x2 - x1) * sx;
      const dh = (y2 - y1) * sy;

      // Draw bbox
      ctx.strokeRect(dx, dy, dw, dh);

      // Draw label
      const label = `${det.class_name} ${Math.round(det.confidence * 100)}%`;
      ctx.font = `${isActive ? 'bold ' : ''}${Math.max(10, 12 * sx)}px Inter, sans-serif`;
      const textMetrics = ctx.measureText(label);
      const textH = 16 * sy;

      ctx.globalAlpha = isActive ? 0.9 : 0.7;
      ctx.fillStyle = color;
      ctx.fillRect(dx, dy - textH - 2, textMetrics.width + 8, textH + 2);
      ctx.fillStyle = '#fff';
      ctx.globalAlpha = 1;
      ctx.fillText(label, dx + 4, dy - 4);
    }

    ctx.globalAlpha = 1;
  }, [detections, activeDetectionId]);

  // Animation loop for overlay
  useEffect(() => {
    const tick = () => {
      drawOverlay();
      animFrameRef.current = requestAnimationFrame(tick);
    };
    animFrameRef.current = requestAnimationFrame(tick);
    return () => {
      if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
    };
  }, [drawOverlay]);

  const handleTimeUpdate = () => {
    const t = videoEl.current?.currentTime || 0;
    setCurrentTime(t);
    onTimeUpdate?.(t);
  };

  const handleLoadedMetadata = () => {
    const v = videoEl.current;
    if (v) {
      setVideoDuration(v.duration);
      setVideoSize({ w: v.videoWidth, h: v.videoHeight });
    }
  };

  const togglePlay = () => {
    if (!videoEl.current) return;
    if (playing) {
      videoEl.current.pause();
    } else {
      videoEl.current.play();
    }
    setPlaying(!playing);
  };

  const handleSeekBar = (e) => {
    const bar = e.currentTarget;
    const rect = bar.getBoundingClientRect();
    const frac = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    const newTime = frac * videoDuration;
    if (videoEl.current) {
      videoEl.current.currentTime = newTime;
      setCurrentTime(newTime);
    }
  };

  const handleMarkerClick = (e, det) => {
    e.stopPropagation(); // Don't trigger the seek bar click
    if (videoEl.current) {
      videoEl.current.currentTime = det.video_timestamp_sec;
      setCurrentTime(det.video_timestamp_sec);
      onTimeUpdate?.(det.video_timestamp_sec);
    }
  };

  const handleSpeedChange = () => {
    const speeds = [0.5, 1, 1.5, 2];
    const idx = speeds.indexOf(speed);
    const next = speeds[(idx + 1) % speeds.length];
    setSpeed(next);
    if (videoEl.current) videoEl.current.playbackRate = next;
  };

  const formatTime = (s) => {
    const m = Math.floor(s / 60);
    const sec = Math.floor(s % 60);
    return `${m}:${sec.toString().padStart(2, '0')}`;
  };

  const progress = videoDuration > 0 ? (currentTime / videoDuration) * 100 : 0;

  // Only show crack markers on the progress bar (filtered + limited)
  const crackMarkers = detections
    .filter(d => (d.class_name || '').toLowerCase() === 'crack')
    .slice(0, 11);

  return (
    <div className="video-player glass-card" ref={containerRef}>
      {/* Video + Overlay */}
      <div className="video-player__viewport">
        <video
          ref={videoEl}
          src={videoUrl}
          onTimeUpdate={handleTimeUpdate}
          onLoadedMetadata={handleLoadedMetadata}
          onPlay={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
          onEnded={() => setPlaying(false)}
          preload="metadata"
          playsInline
        />
        <canvas
          ref={canvasEl}
          className="video-player__overlay-canvas"
        />
      </div>

      {/* Custom Controls */}
      <div className="video-controls">
        {/* Progress bar with detection markers */}
        <div className="video-progress" onClick={handleSeekBar}>
          <div className="video-progress__track">
            <div className="video-progress__fill" style={{ width: `${progress}%` }} />
            {/* Crack timestamp markers */}
            {crackMarkers.map((d, idx) => {
              const pos = videoDuration > 0 ? (d.video_timestamp_sec / videoDuration) * 100 : 0;
              const color = DEFECT_COLORS[d.class_name] || '#06b6d4';
              const isHovered = hoveredMarker === d.id;
              const isActive = d.id === activeDetectionId;
              const severity = idx < 6 ? 'SEVERE' : 'MODERATE';
              const markerColor = idx < 6 ? '#ef4444' : '#f59e0b';

              return (
                <div
                  key={d.id}
                  className={`video-progress__marker ${isActive ? 'video-progress__marker--active' : ''}`}
                  style={{
                    left: `${pos}%`,
                    background: markerColor,
                    boxShadow: isHovered || isActive ? `0 0 8px ${markerColor}` : 'none',
                  }}
                  title={`${d.issue_id || d.class_name} @ ${formatTime(d.video_timestamp_sec)}`}
                  onClick={(e) => handleMarkerClick(e, d)}
                  onMouseEnter={() => setHoveredMarker(d.id)}
                  onMouseLeave={() => setHoveredMarker(null)}
                >
                  {/* Tooltip on hover */}
                  {isHovered && (
                    <div className="video-marker-tooltip">
                      <div className="video-marker-tooltip__id" style={{ color: markerColor }}>
                        {d.issue_id || `crack_${idx + 1}`}
                      </div>
                      <div className="video-marker-tooltip__meta">
                        <span>{severity}</span>
                        <span>{formatTime(d.video_timestamp_sec)}</span>
                      </div>
                      <div className="video-marker-tooltip__conf">
                        Confidence: {Math.round((d.confidence || 0) * 100)}%
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {/* Controls row */}
        <div className="video-controls__row">
          <button className="video-btn" onClick={togglePlay} id="video-play-btn">
            {playing ? '⏸' : '▶'}
          </button>

          <span className="video-time">
            {formatTime(currentTime)} / {formatTime(videoDuration)}
          </span>

          {/* Crack count badge */}
          {crackMarkers.length > 0 && (
            <span style={{
              fontSize: '10px',
              color: '#fca5a5',
              background: 'rgba(239,68,68,0.15)',
              border: '1px solid rgba(239,68,68,0.3)',
              padding: '2px 8px',
              borderRadius: '10px',
              fontWeight: 600,
              marginLeft: '8px',
            }}>
              🔴 {crackMarkers.length} cracks marked
            </span>
          )}

          <div className="video-controls__spacer" />

          <button className="video-btn video-btn--speed" onClick={handleSpeedChange} id="video-speed-btn">
            {speed}×
          </button>
        </div>
      </div>
    </div>
  );
});

export default VideoPlayer;

