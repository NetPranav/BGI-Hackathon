"use client";
import { useSceneSummary } from '../hooks/useSceneSummary';
import { SEVERITY_COLORS } from '../lib/constants';

/**
 * AI Scene Understanding Panel — displays live natural-language
 * inspection summaries below the video stream.
 */
export default function SceneSummaryPanel() {
  const { summary, status } = useSceneSummary();
  const severityColor = SEVERITY_COLORS[summary.severity] || SEVERITY_COLORS.info;

  return (
    <div className="scene-summary-panel glass-card p-4 space-y-3">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div
            className="w-2 h-2 rounded-full"
            style={{
              background: severityColor,
              boxShadow: `0 0 8px ${severityColor}`,
              animation: 'pulse-glow 2s ease-in-out infinite',
            }}
          />
          <span className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wider">
            AI Scene Analysis
          </span>
        </div>
        <div className="flex items-center gap-3">
          {summary.active_structures > 0 && (
            <span className="text-[10px] font-mono text-[var(--color-text-muted)]">
              🏗️ {summary.active_structures} structures
            </span>
          )}
          {summary.active_issues > 0 && (
            <span
              className="text-[10px] font-mono font-semibold"
              style={{ color: severityColor }}
            >
              ⚠️ {summary.active_issues} issues
            </span>
          )}
        </div>
      </div>

      {/* Summary sentences */}
      <div className="space-y-0.5 min-h-[60px]">
        {summary.sentences.map((sentence, i) => {
          // Determine sentence style based on content
          let sentenceClass = 'scene-sentence text-xs';
          if (sentence.toLowerCase().includes('violation') || sentence.toLowerCase().includes('without helmet')) {
            sentenceClass += ' scene-sentence--critical';
          } else if (sentence.toLowerCase().includes('crack') || sentence.toLowerCase().includes('rust') || sentence.toLowerCase().includes('leakage') || sentence.toLowerCase().includes('recommended')) {
            sentenceClass += ' scene-sentence--warning';
          } else {
            sentenceClass += ' scene-sentence--info';
          }

          return (
            <p key={i} className={sentenceClass} style={{ animationDelay: `${i * 0.1}s` }}>
              <span className="text-[var(--color-text-muted)] mr-1.5">▸</span>
              {sentence}
            </p>
          );
        })}
        {status === 'connected' && (
          <span className="typing-cursor" />
        )}
      </div>

      {/* Severity indicator bar */}
      <div className="flex items-center gap-2">
        <div className="flex-1 h-[2px] rounded-full overflow-hidden bg-[rgba(99,115,171,0.1)]">
          <div
            className="h-full rounded-full transition-all duration-700"
            style={{
              width: summary.severity === 'critical' ? '100%' : summary.severity === 'warning' ? '60%' : '25%',
              background: `linear-gradient(90deg, ${severityColor}80, ${severityColor})`,
            }}
          />
        </div>
        <span
          className="text-[9px] font-semibold uppercase tracking-widest"
          style={{ color: severityColor }}
        >
          {summary.severity}
        </span>
      </div>
    </div>
  );
}
