"use client";
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { api } from '../lib/api';

const DEFECT_COLORS = {
  crack: '#ef4444',
  rust: '#f97316',
  leakage: '#3b82f6',
  no_helmet: '#f59e0b',
  corrosion: '#8b5cf6',
};

function formatDate(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  return d.toLocaleDateString('en-US', {
    month: 'short', day: 'numeric', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  });
}

function formatDuration(sec) {
  if (!sec) return '0:00';
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, '0')}`;
}

export default function ProjectsDashboard() {
  const router = useRouter();
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [missions, setMissions] = useState([]);
  const [formData, setFormData] = useState({ mission_id: '', name: '', description: '' });
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    loadProjects();
  }, []);

  const loadProjects = async () => {
    setLoading(true);
    try {
      const data = await api.listProjects();
      setProjects(data);
    } catch (e) {
      console.error('Failed to load projects:', e);
    }
    setLoading(false);
  };

  const openCreateModal = async () => {
    try {
      const m = await api.listAvailableMissions();
      setMissions(m);
    } catch (e) {
      console.error('Failed to load missions:', e);
    }
    setShowModal(true);
  };

  const handleDelete = async (e, id) => {
    e.stopPropagation();
    if (!window.confirm('Are you sure you want to delete this project and all its data?')) return;
    try {
      await api.deleteProject(id);
      loadProjects();
    } catch (err) {
      console.error('Failed to delete project:', err);
      alert('Failed to delete project.');
    }
  };

  const handleCreate = async () => {
    if (!formData.name) return;
    setCreating(true);
    try {
      // Start the live mission
      await api.startMission();
      // Store the requested project details to be built when mission stops
      localStorage.setItem('pendingProject', JSON.stringify({
        name: formData.name,
        description: formData.description
      }));
      setShowModal(false);
      // Navigate to live dashboard
      router.push('/live');
    } catch (e) {
      console.error('Failed to start mission:', e);
      alert('Failed to start live inspection. Check backend connection.');
    }
    setCreating(false);
  };

  return (
    <div className="dashboard-root">
      {/* Background effects */}
      <div className="bg-grid" />
      <div className="bg-glow bg-glow--1" />
      <div className="bg-glow bg-glow--2" />

      {/* Header */}
      <header className="dash-header">
        <div className="dash-header__left">
          <div className="dash-logo">
            <span className="dash-logo__icon">◈</span>
            <div>
              <h1 className="dash-logo__title">SkyInspect AI</h1>
              <p className="dash-logo__sub">Infrastructure Intelligence Platform</p>
            </div>
          </div>
        </div>
        <button className="btn-primary" onClick={openCreateModal} id="create-project-btn">
          <span>+</span> New Project
        </button>
      </header>

      {/* Content */}
      <main className="dash-main">
        <div className="dash-section-header">
          <h2>Recent Projects</h2>
          <span className="dash-count">{projects.length} project{projects.length !== 1 ? 's' : ''}</span>
        </div>

        {loading ? (
          <div className="dash-loading">
            <div className="dash-spinner" />
            <p>Loading projects…</p>
          </div>
        ) : projects.length === 0 ? (
          <div className="dash-empty">
            <div className="dash-empty__icon">📂</div>
            <h3>No Projects Yet</h3>
            <p>Create your first inspection project to get started.</p>
            <button className="btn-primary" onClick={openCreateModal}>
              <span>+</span> Create First Project
            </button>
          </div>
        ) : (
          <div className="projects-grid">
            {projects.map((project, i) => (
              <div
                key={project.id}
                className="project-card"
                onClick={() => router.push(`/project/${project.id}`)}
                style={{ animationDelay: `${i * 0.06}s` }}
                id={`project-${project.id}`}
              >
                {/* Thumbnail */}
                <div className="project-card__thumb">
                  {project.thumbnail_path ? (
                    <img src={project.thumbnail_path} alt={project.name} />
                  ) : (
                    <div className="project-card__thumb-placeholder">
                      <span>🎥</span>
                    </div>
                  )}
                  <div className="project-card__duration">
                    {formatDuration(project.duration_seconds)}
                  </div>
                  <div className={`project-card__status project-card__status--${project.status}`}>
                    {project.status}
                  </div>
                </div>

                {/* Info */}
                <div className="project-card__body">
                  <h3 className="project-card__name">{project.name}</h3>
                  <p className="project-card__date">{formatDate(project.created_at)}</p>
                  {project.description && (
                    <p className="project-card__desc">{project.description}</p>
                  )}

                  {/* Detection badges */}
                  <div className="project-card__badges">
                    {project.detection_summary && Object.entries(project.detection_summary).map(([type, count]) => (
                      <span
                        key={type}
                        className="detection-badge"
                        style={{ borderColor: DEFECT_COLORS[type] || '#64748b', color: DEFECT_COLORS[type] || '#64748b' }}
                      >
                        {count} {type}
                      </span>
                    ))}
                    {project.total_detections > 0 && (
                      <span className="detection-badge detection-badge--total">
                        {project.total_detections} total
                      </span>
                    )}
                  </div>
                </div>

                {/* Hover actions */}
                <div className="project-card__actions" style={{ position: 'absolute', bottom: '16px', right: '16px', display: 'flex', gap: '8px' }}>
                  <button 
                    onClick={(e) => handleDelete(e, project.id)}
                    style={{ background: 'rgba(239, 68, 68, 0.15)', color: '#ef4444', border: '1px solid rgba(239, 68, 68, 0.3)', borderRadius: '6px', padding: '4px 8px', fontSize: '12px', cursor: 'pointer', opacity: 0.8 }}
                    onMouseEnter={e => e.target.style.opacity = 1}
                    onMouseLeave={e => e.target.style.opacity = 0.8}
                  >
                    Delete
                  </button>
                  <div className="project-card__arrow">→</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>

      {/* Create Modal */}
      {showModal && (
        <div className="modal-backdrop" onClick={() => setShowModal(false)}>
          <div className="modal-content" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h2>Create New Project</h2>
              <button className="modal-close" onClick={() => setShowModal(false)}>✕</button>
            </div>

            <div className="modal-body">
              <label className="form-label">
                Project Name
                <input
                  type="text"
                  className="form-input"
                  placeholder="e.g. Bridge Inspection Q2"
                  value={formData.name}
                  onChange={e => setFormData({ ...formData, name: e.target.value })}
                  id="project-name-input"
                />
              </label>

              <label className="form-label" style={{ display: 'none' }}>
                {/* Hidden mission select to keep existing state structure */}
              </label>

              <label className="form-label">
                Description (optional)
                <textarea
                  className="form-input form-textarea"
                  placeholder="Add notes about this inspection…"
                  value={formData.description}
                  onChange={e => setFormData({ ...formData, description: e.target.value })}
                  id="project-description-input"
                />
              </label>
            </div>

            <div className="modal-footer">
              <button className="btn-secondary" onClick={() => setShowModal(false)}>Cancel</button>
              <button
                className="btn-primary"
                onClick={handleCreate}
                disabled={creating || !formData.name}
                id="create-project-submit"
              >
                {creating ? 'Starting…' : 'Start Live Inspection'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
