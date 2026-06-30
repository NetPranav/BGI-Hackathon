"use client";
/**
 * Shared constants — Phase 1 Communication Console.
 */

export const SENSOR_COLORS = {
  clear: '#10b981',
  warning: '#f59e0b',
  danger: '#ef4444',
  unknown: '#4e5e80',
};

export const CONNECTION_COLORS = {
  connected: '#10b981',
  connecting: '#f59e0b',
  disconnected: '#ef4444',
  lost: '#ef4444',
};

export const HEALTH_COLORS = {
  healthy: '#10b981',
  degraded: '#f59e0b',
  critical: '#ef4444',
};

export const BATTERY_COLORS = {
  good: '#10b981',
  warning: '#f59e0b',
  critical: '#ef4444',
  unknown: '#4e5e80',
};

export const COMMAND_ACTIONS = {
  move_forward: { label: 'Forward', icon: '↑' },
  move_backward: { label: 'Back', icon: '↓' },
  move_left: { label: 'Left', icon: '←' },
  move_right: { label: 'Right', icon: '→' },
  move_up: { label: 'Up', icon: '⬆' },
  move_down: { label: 'Down', icon: '⬇' },
  rotate_cw: { label: 'CW', icon: '↻' },
  rotate_ccw: { label: 'CCW', icon: '↺' },
  hover: { label: 'Hover', icon: '◉' },
  stop: { label: 'Stop', icon: '⬛' },
  emergency_stop: { label: 'E-STOP', icon: '⚠' },
};

export const WS_BASE = `ws://${window.location.host}`;
