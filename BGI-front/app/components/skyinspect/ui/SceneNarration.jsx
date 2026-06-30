"use client";
import React, { useState, useCallback } from 'react';
import { Bot, Zap } from 'lucide-react';
import useWebSocket from '../hooks/useWebSocket';

/**
 * SceneNarration — AI scene understanding panel.
 * Uses the shared useWebSocket hook (proxied through Vite).
 */
export default function SceneNarration() {
  const [summary, setSummary] = useState("Initializing VLM scene understanding...");
  const [isUpdating, setIsUpdating] = useState(false);

  const onMessage = useCallback((data) => {
    if (data.summary) {
      setIsUpdating(true);
      setSummary(data.summary);
      setTimeout(() => setIsUpdating(false), 500);
    }
  }, []);

  const { status } = useWebSocket('/api/ws/scene', { onMessage });

  return (
    <div className="bg-slate-800/80 backdrop-blur-md border border-slate-700/50 rounded-xl p-4 flex gap-4 items-start shadow-xl">
      <div className={`p-2 rounded-lg bg-indigo-500/20 text-indigo-400 transition-colors duration-300 ${isUpdating ? 'text-indigo-300 bg-indigo-500/40' : ''}`}>
        <Bot className="w-6 h-6" />
      </div>
      <div className="flex-1">
        <div className="flex items-center gap-2 mb-1">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider">AI Scene Analysis</h3>
          <span className="flex h-2 w-2 relative">
            <span className={`animate-ping absolute inline-flex h-full w-full rounded-full ${status === 'connected' ? 'bg-indigo-400' : 'bg-red-400'} opacity-75`}></span>
            <span className={`relative inline-flex rounded-full h-2 w-2 ${status === 'connected' ? 'bg-indigo-500' : 'bg-red-500'}`}></span>
          </span>
        </div>
        <p className={`text-sm text-slate-200 leading-relaxed transition-opacity duration-300 ${isUpdating ? 'opacity-50' : 'opacity-100'}`}>
          {summary}
        </p>
      </div>
      <div className="flex flex-col items-end justify-between h-full text-xs text-slate-500">
        <div className="flex items-center gap-1">
          <Zap className="w-3 h-3 text-amber-500" />
          <span>Live</span>
        </div>
      </div>
    </div>
  );
}
