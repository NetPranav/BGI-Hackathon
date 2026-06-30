"use client";
import React from 'react';
import { AlertTriangle, ShieldAlert, Trash2 } from 'lucide-react';
import { useAlerts } from '../hooks/useAlerts';

export default function AlertPanel() {
  const { alerts, clearAlerts } = useAlerts();

  if (alerts.length === 0) {
    return (
      <div className="bg-slate-800/50 border border-slate-700/50 rounded-xl p-6 flex flex-col items-center justify-center text-slate-500 h-full">
        <ShieldAlert className="w-8 h-8 mb-2 opacity-50" />
        <p className="text-sm">No active alerts</p>
      </div>
    );
  }

  return (
    <div className="bg-slate-800/80 backdrop-blur-md border border-slate-700/50 rounded-xl flex flex-col h-full max-h-[400px]">
      <div className="p-3 border-b border-slate-700/50 flex justify-between items-center bg-slate-800/50 rounded-t-xl">
        <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 text-rose-500" />
          Critical Alerts
          <span className="bg-rose-500/20 text-rose-400 py-0.5 px-2 rounded-full text-[10px]">
            {alerts.length}
          </span>
        </h3>
        <button 
          onClick={clearAlerts}
          className="text-slate-500 hover:text-slate-300 transition-colors"
          title="Clear alerts"
        >
          <Trash2 className="w-4 h-4" />
        </button>
      </div>
      
      <div className="flex-1 overflow-y-auto p-2 space-y-2 custom-scrollbar">
        {alerts.map((alert) => (
          <div 
            key={alert.alert_id} 
            className={`p-3 rounded-lg border flex gap-3 items-start animate-fade-in ${
              alert.severity === 'critical' 
                ? 'bg-rose-500/10 border-rose-500/30' 
                : 'bg-amber-500/10 border-amber-500/30'
            }`}
          >
            <div className={`mt-0.5 ${alert.severity === 'critical' ? 'text-rose-500' : 'text-amber-500'}`}>
              <AlertTriangle className="w-4 h-4" />
            </div>
            <div className="flex-1">
              <div className="flex justify-between items-start mb-1">
                <span className={`text-xs font-semibold uppercase tracking-wide ${
                  alert.severity === 'critical' ? 'text-rose-400' : 'text-amber-400'
                }`}>
                  {alert.class_name.replace('_', ' ')}
                </span>
                <span className="text-[10px] text-slate-500">
                  {new Date(alert.timestamp * 1000).toLocaleTimeString([], { hour12: false })}
                </span>
              </div>
              <p className="text-sm text-slate-300 leading-tight">
                {alert.message}
              </p>
              <div className="mt-2 flex gap-2 text-[10px] text-slate-400">
                <span>Conf: {(alert.confidence * 100).toFixed(0)}%</span>
                <span>ID: {alert.issue_id}</span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
