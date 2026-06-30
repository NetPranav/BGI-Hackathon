"use client";
/**
 * REST API client for the inspection backend — Phase 10.
 */

const API_BASE = '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${res.statusText}`);
  return res.json();
}

export const api = {
  // ── Telemetry ──
  getLatestTelemetry: () => request('/telemetry/latest'),
  getTelemetryHistory: (limit = 100) => request(`/telemetry/history?limit=${limit}`),

  // ── Inspection ──
  getInspectionState: () => request('/inspection/state'),
  getInspectionEvents: (limit = 100) => request(`/inspection/events?limit=${limit}`),
  getStructures: () => request('/inspection/structures'),

  // ── Stream ──
  getStreamStatus: () => request('/stream/status'),

  // ── System ──
  getSystemHealth: () => request('/system/health'),
  getDashboardState: () => request('/system/dashboard'),
  getWorldSnapshot: () => request('/system/world'),

  // ── Mission ──
  startMission: () => request('/mission/start', { method: 'POST' }),
  stopMission: () => request('/mission/stop', { method: 'POST' }),
  getMissionStatus: () => request('/mission/status'),
  listMissions: () => request('/mission/list'),

  // ── Projects (Phase 10) ──
  listProjects: () => request('/projects/'),
  getProject: (id) => request(`/projects/${id}`),
  createProject: (data) => request('/projects/', {
    method: 'POST',
    body: JSON.stringify(data),
  }),
  getProjectDetections: (id, classFilter) => {
    const params = classFilter ? `?class_filter=${classFilter}` : '';
    return request(`/projects/${id}/detections${params}`);
  },
  getProjectTelemetry: (id) => request(`/projects/${id}/telemetry`),
  getProjectGallery: (id, classFilter) => {
    const params = classFilter ? `?class_filter=${classFilter}` : '';
    return request(`/projects/${id}/gallery${params}`);
  },
  deleteProject: (id) => request(`/projects/${id}`, { method: 'DELETE' }),
  listAvailableMissions: () => request('/projects/missions/available'),
};
