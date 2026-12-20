import React from 'react';
import {
  Activity,
  PieChart,
  TrendingUp,
  Bot,
  Brain,
  ShieldAlert,
  Layers,
  Wallet,
  Settings,
  Globe,
  X,
} from 'lucide-react';
import { NavTab, useTerminal } from '../../context/TerminalContext';

const NAV_ITEMS: { id: NavTab; label: string; icon: React.ComponentType<any>; badge?: string }[] = [
  { id: 'live', label: 'Live Market', icon: Activity },
  { id: 'portfolio', label: 'Portfolio Opt', icon: PieChart },
  { id: 'ardl', label: 'ARDL Engine', icon: TrendingUp },
  { id: 'backtest', label: 'Algo Backtest', icon: Bot },
  { id: 'ml', label: 'ML & Econ Lab', icon: Brain, badge: 'ML' },
  { id: 'regime', label: 'Regime & Stress', icon: ShieldAlert },
  { id: 'scenario', label: 'Multi-Scenario', icon: Layers, badge: 'PDF' },
  { id: 'paper', label: 'Paper & Alerts', icon: Wallet },
  { id: 'settings', label: 'Settings & Demo', icon: Settings },
];

interface SidebarProps {
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ mobileOpen = false, onCloseMobile }) => {
  const { activeTab, setActiveTab, presets, applyPreset, basket, removeFromBasket } = useTerminal();

  const content = (
    <>
      <div className="px-4 py-4 border-b border-terminal-border flex items-center justify-between gap-2.5">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center shadow shrink-0">
            <Globe className="w-4 h-4 text-white" />
          </div>
          <div className="min-w-0">
            <div className="font-semibold text-sm tracking-tight leading-none">BankQuant</div>
            <div className="text-[10px] text-terminal-muted uppercase tracking-widest mt-1">
              Global Terminal
            </div>
          </div>
        </div>
        {onCloseMobile && (
          <button
            type="button"
            onClick={onCloseMobile}
            className="md:hidden p-1 rounded text-terminal-muted hover:text-terminal-text"
            aria-label="Close navigation menu"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      <nav className="flex-1 overflow-y-auto px-2 py-3 space-y-0.5">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => {
                setActiveTab(item.id);
                onCloseMobile?.();
              }}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
                active
                  ? 'bg-blue-500/15 text-terminal-accent border border-blue-500/30'
                  : 'text-terminal-muted hover:bg-terminal-panel2 hover:text-terminal-text border border-transparent'
              }`}
            >
              <span className="flex items-center gap-2.5 truncate">
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </span>
              {item.badge && (
                <span className="text-[9px] px-1.5 py-0.5 rounded bg-purple-500/20 text-terminal-ml font-semibold">
                  {item.badge}
                </span>
              )}
            </button>
          );
        })}

        <div className="pt-4 mt-4 border-t border-terminal-border px-1">
          <div className="text-[10px] uppercase tracking-wider text-terminal-muted font-semibold px-2 mb-2">
            Quick Region Presets
          </div>
          <div className="grid grid-cols-2 gap-1.5">
            {['GLOBAL', 'IN', 'US', 'GB', 'EU', 'JP'].map((code) => {
              const p = presets.find((x) => x.code === code);
              return (
                <button
                  key={code}
                  onClick={() => {
                    applyPreset(code, 4);
                    onCloseMobile?.();
                  }}
                  className="px-2 py-1.5 rounded border border-terminal-border bg-terminal-bg hover:border-terminal-accent text-[11px] flex items-center gap-1.5 truncate transition-colors"
                  title={p?.description || code}
                >
                  <span>{p?.flag || '🌐'}</span>
                  <span className="truncate font-medium">{code}</span>
                </button>
              );
            })}
          </div>
        </div>

        <div className="pt-4 mt-4 border-t border-terminal-border px-1">
          <div className="text-[10px] uppercase tracking-wider text-terminal-muted font-semibold px-2 mb-2">
            Active Basket ({basket.length})
          </div>
          <div className="space-y-1 max-h-36 overflow-y-auto">
            {basket.map((sym) => (
              <div
                key={sym}
                className="flex items-center justify-between px-2 py-1 rounded bg-terminal-bg border border-terminal-border/70 text-[11px] font-num"
              >
                <span className="truncate">{sym}</span>
                <button
                  onClick={() => removeFromBasket(sym)}
                  className="text-terminal-muted hover:text-terminal-loss ml-1"
                  title="Remove from basket"
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        </div>
      </nav>

      <div className="p-3 border-t border-terminal-border text-[10px] text-terminal-muted leading-snug">
        For educational/research purposes only. Not investment advice. Data may be delayed or inaccurate.
      </div>
    </>
  );

  return (
    <>
      <aside className="w-56 shrink-0 bg-terminal-panel border-r border-terminal-border flex-col h-screen sticky top-0 hidden md:flex">
        {content}
      </aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex">
          <div className="fixed inset-0 bg-black/60 backdrop-blur-sm" onClick={onCloseMobile} />
          <aside className="relative w-64 max-w-[80vw] bg-terminal-panel border-r border-terminal-border flex flex-col h-full z-10 shadow-2xl">
            {content}
          </aside>
        </div>
      )}
    </>
  );
};
