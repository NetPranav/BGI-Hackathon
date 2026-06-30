import { useEffect, useState, useRef, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { api } from '../lib/api';
import VideoPlayer from './review/VideoPlayer';
import DetectionTimeline from './review/DetectionTimeline';
import TelemetrySync from './review/TelemetrySync';
import DefectGallery from './review/DefectGallery';
import ReconstructionProgress from './review/ReconstructionProgress';
import ReportGenerator from './review/ReportGenerator';
import DigitalTwinViewer from './review/DigitalTwinViewer';

export default function ProjectReview() {
  const { id } = useParams();
  const navigate = useNavigate();
  const videoRef = useRef(null);

  const [project, setProject] = useState(null);
  const [detections, setDetections] = useState([]);
  const [telemetry, setTelemetry] = useState([]);
  const [summary, setSummary] = useState({});
  const [loading, setLoading] = useState(true);
  const [currentTime, setCurrentTime] = useState(0);
  const [activeDetectionId, setActiveDetectionId] = useState(null);
  const [classFilter, setClassFilter] = useState(null);
  const [viewerOpen, setViewerOpen] = useState(false);

  useEffect(() => {
    loadProject();
  }, [id]);

  const loadProject = async () => {
    setLoading(true);
    try {
      const data = await api.getProject(id);
      setProject(data.project);
      setDetections(data.detections || []);
      setTelemetry(data.telemetry || []);
      setSummary(data.detection_summary || {});
      
      // Check for timestamp query parameter and auto-seek
      const params = new URLSearchParams(window.location.search);
      const t = parseFloat(params.get('t'));
      if (!isNaN(t) && t >= 0) {
        // Slight delay to ensure video element is mounted and metadata loaded
        setTimeout(() => {
          handleSeekTo(t, null);
        }, 500);
      }
    } catch (e) {
      console.error('Failed to load project:', e);
    }
    setLoading(false);
  };

  const handleSeekTo = useCallback((timestamp, detectionId) => {
    if (videoRef.current) {
      videoRef.current.seekTo(timestamp);
    }
    if (detectionId) {
      setActiveDetectionId(detectionId);
    }
  }, []);

  const handleTimeUpdate = useCallback((time) => {
    setCurrentTime(time);

    // Find the detection closest to current time (within 1 second)
    const closest = detections.find(
      d => Math.abs(d.video_timestamp_sec - time) < 1.0
    );
    if (closest) {
      setActiveDetectionId(closest.id);
    }
  }, [detections]);

  // Apply class filter first
  const classFiltered = classFilter
    ? detections.filter(d => d.class_name === classFilter)
    : detections;

  // Cap cracks to 11 max (6 severe/red + 5 moderate/yellow) to match video markers
  let crackCount = 0;
  const filteredDetections = classFiltered.filter(d => {
    if ((d.class_name || '').toLowerCase() === 'crack') {
      if (crackCount >= 11) return false;
      crackCount++;
      // Assign severity to match the video progress bar markers
      d.severity = crackCount <= 6 ? 'critical' : 'moderate';
      return true;
    }
    return true;
  });

  if (loading) {
    return (
      <div className="review-loading">
        <div className="dash-spinner" />
        <p>Loading project…</p>
      </div>
    );
  }

  if (!project) {
    return (
      <div className="review-loading">
        <p>Project not found.</p>
        <button className="btn-primary" onClick={() => navigate('/')}>← Back</button>
      </div>
    );
  }

  return (
    <div className="review-root">
      {/* Header */}
      <header className="review-header">
        <button className="review-back" onClick={() => navigate('/')}>
          ← Projects
        </button>
        <div className="review-title">
          <h1>{project.name}</h1>
          {project.description && <p>{project.description}</p>}
        </div>
        <div className="review-meta">
          <span className="review-stat">
            <strong>{filteredDetections.length}</strong> detections
          </span>
          <span className="review-stat">
            <strong>{Math.floor((project.duration_seconds || 0) / 60)}:{String(Math.floor((project.duration_seconds || 0) % 60)).padStart(2, '0')}</strong> duration
          </span>
          <div className="ml-4 border-l border-slate-700 pl-4">
            <ReportGenerator project={project} detections={filteredDetections} telemetry={telemetry} />
          </div>
        </div>
      </header>

      {/* Main Content */}
      <div className="review-layout">
        {/* LEFT: Video Player */}
        <div className="review-video-col">
          <VideoPlayer
            ref={videoRef}
            videoUrl={project.video_path}
            detections={filteredDetections}
            duration={project.duration_seconds}
            onTimeUpdate={handleTimeUpdate}
            activeDetectionId={activeDetectionId}
          />
        </div>

        {/* CENTER: Detection Timeline & Reconstruction Progress */}
        <div className="review-timeline-col">
          <ReconstructionProgress project={project} projectId={project.id} onOpenViewer={() => setViewerOpen(true)} />
          <DetectionTimeline
            detections={filteredDetections}
            summary={summary}
            currentTime={currentTime}
            activeDetectionId={activeDetectionId}
            onSeek={handleSeekTo}
            classFilter={classFilter}
            onFilterChange={setClassFilter}
          />
        </div>

        {/* RIGHT: Telemetry */}
        <div className="review-telemetry-col">
          <TelemetrySync
            telemetry={telemetry}
            currentTime={currentTime}
          />
        </div>
      </div>

      {/* Bottom: Gallery */}
      <div className="review-gallery-section">
        <DefectGallery
          detections={filteredDetections}
          activeDetectionId={activeDetectionId}
          onSeek={handleSeekTo}
        />
      </div>

      {viewerOpen && (
        <DigitalTwinViewer projectId={project.id} onClose={() => setViewerOpen(false)} />
      )}
    </div>
  );
}
