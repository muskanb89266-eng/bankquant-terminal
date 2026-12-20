import React from 'react';
import { HelpCircle, X, Info } from 'lucide-react';
import { EXPLANATIONS } from '../../lib/explanations';
import { useTerminal } from '../../context/TerminalContext';

export const Badge: React.FC<{
  children: React.ReactNode;
  variant?: 'gain' | 'loss' | 'warn' | 'accent' | 'ml' | 'muted';
  className?: string;
}> = ({ children, variant = 'muted', className = '' }) => {
  const styles: Record<string, string> = {
    gain: 'bg-emerald-500/15 text-terminal-gain border-emerald-500/30',
    loss: 'bg-rose-500/15 text-terminal-loss border-rose-500/30',
    warn: 'bg-amber-500/15 text-terminal-warn border-amber-500/30',
    accent: 'bg-blue-500/15 text-terminal-accent border-blue-500/30',
    ml: 'bg-purple-500/15 text-terminal-ml border-purple-500/30',
    muted: 'bg-slate-500/15 text-terminal-muted border-terminal-border',
  };
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 text-[11px] font-medium rounded border whitespace-nowrap ${styles[variant]} ${className}`}
    >
      {children}
    </span>
  );
};

export const MetricCard: React.FC<{
  label: string;
  value: string;
  sub?: string;
  tooltip?: string;
  valueClass?: string;
  flash?: 'gain' | 'loss' | null;
}> = ({ label, value, sub, tooltip, valueClass = '', flash = null }) => (
  <div
    className={`bq-card p-3.5 flex flex-col justify-between min-w-0 ${
      flash === 'gain' ? 'animate-flash-gain' : flash === 'loss' ? 'animate-flash-loss' : ''
    }`}
    title={tooltip}
  >
    <div className="flex items-center justify-between gap-1">
      <span className="text-[11px] uppercase tracking-wider text-terminal-muted font-medium truncate">
        {label}
      </span>
      {tooltip && <Info className="w-3 h-3 text-terminal-muted/70 shrink-0" />}
    </div>
    <div className={`font-num text-lg font-semibold mt-1 truncate ${valueClass}`}>
      {value}
    </div>
    {sub && <div className="text-[11px] text-terminal-muted mt-0.5 truncate">{sub}</div>}
  </div>
);

export const SkeletonCard: React.FC<{ className?: string }> = ({ className = 'h-24' }) => (
  <div className={`bq-card animate-pulse bg-terminal-panel2/60 ${className}`} />
);

export const ExplainButton: React.FC<{ moduleKey: string; label?: string }> = ({
  moduleKey,
  label = 'Explain this',
}) => {
  const { openExplain } = useTerminal();
  return (
    <button
      onClick={() => openExplain(moduleKey)}
      className="bq-btn-ghost inline-flex items-center gap-1.5 text-xs"
      title="Beginner-friendly explanation"
    >
      <HelpCircle className="w-3.5 h-3.5 text-terminal-accent" />
      <span>{label}</span>
    </button>
  );
};

export const ExplainModal: React.FC = () => {
  const { explainKey, closeExplain } = useTerminal();
  if (!explainKey) return null;
  const entry = EXPLANATIONS[explainKey];
  if (!entry) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
      onClick={closeExplain}
    >
      <div
        className="bq-card max-w-xl w-full p-6 space-y-4 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 border-b border-terminal-border pb-3">
          <div>
            <div className="text-[11px] uppercase tracking-wider text-terminal-accent font-semibold">
              Beginner Guide
            </div>
            <h3 className="text-lg font-semibold mt-0.5">{entry.title}</h3>
          </div>
          <button
            onClick={closeExplain}
            className="p-1.5 rounded hover:bg-terminal-panel2 text-terminal-muted"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="space-y-3 text-sm leading-relaxed">
          <div>
            <div className="text-xs font-semibold text-terminal-accent mb-1">What it does</div>
            <p className="text-terminal-text/90">{entry.whatItDoes}</p>
          </div>
          <div>
            <div className="text-xs font-semibold text-terminal-gain mb-1">Why use it</div>
            <p className="text-terminal-text/90">{entry.whyUseIt}</p>
          </div>
          <div>
            <div className="text-xs font-semibold text-terminal-ml mb-1">How to read the output</div>
            <p className="text-terminal-text/90">{entry.howToRead}</p>
          </div>
          <div>
            <div className="text-xs font-semibold text-terminal-warn mb-1">Key limitations</div>
            <p className="text-terminal-muted">{entry.limitations}</p>
          </div>
        </div>
      </div>
    </div>
  );
};
