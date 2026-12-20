import React, { useEffect, useRef, useState } from 'react';
import {
  Search,
  Sun,
  Moon,
  Eye,
  Wifi,
  WifiOff,
  Clock,
  Plus,
  Database,
  Menu,
} from 'lucide-react';
import { api } from '../../lib/api';
import { useTerminal } from '../../context/TerminalContext';
import { Badge } from '../common/Common';

export const TopBar: React.FC<{ onOpenMobileNav?: () => void }> = ({ onOpenMobileNav }) => {
  const {
    theme,
    toggleTheme,
    colorBlind,
    setColorBlind,
    regionFilter,
    setRegionFilter,
    baseCurrency,
    setBaseCurrency,
    regions,
    baseCurrencies,
    marketStatuses,
    wsConnected,
    demoMode,
    demoDate,
    setActiveSymbol,
    addToBasket,
  } = useTerminal();

  const [query, setQuery] = useState('');
  const [results, setResults] = useState<any[]>([]);
  const [showDropdown, setShowDropdown] = useState(false);
  const [clock, setClock] = useState('');
  const boxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const tick = () => {
      const now = new Date();
      setClock(`${now.toLocaleTimeString([], { hour12: false })} · UTC ${now.toISOString().slice(11, 19)}`);
    };
    tick();
    const id = window.setInterval(tick, 1000);
    return () => window.clearInterval(id);
  }, []);

  useEffect(() => {
    if (!showDropdown) return;
    const t = window.setTimeout(() => {
      api.search(query, regionFilter)
        .then((res) => setResults(res.results || []))
        .catch(() => setResults([]));
    }, 200);
    return () => window.clearTimeout(t);
  }, [query, regionFilter, showDropdown]);

  useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) {
        setShowDropdown(false);
      }
    };
    document.addEventListener('mousedown', onDoc);
    return () => document.removeEventListener('mousedown', onDoc);
  }, []);

  return (
    <header className="sticky top-0 z-30 bg-terminal-panel border-b border-terminal-border px-4 py-2 space-y-1.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <button
          type="button"
          onClick={onOpenMobileNav}
          className="md:hidden p-1.5 rounded border border-terminal-border text-terminal-muted hover:text-terminal-text shrink-0"
          aria-label="Open navigation menu"
        >
          <Menu className="w-4 h-4" />
        </button>

        {/* Universal ticker search */}
        <div className="relative flex-1 min-w-[200px] max-w-md" ref={boxRef}>
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-terminal-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={query}
              onFocus={() => setShowDropdown(true)}
              onChange={(e) => {
                setQuery(e.target.value);
                setShowDropdown(true);
              }}
              placeholder="Search global bank or ticker (e.g. HDFCBANK, JPM, HSBA.L, 8306.T)..."
              className="bq-input w-full !pl-9 pr-3 py-1.5 text-xs"
            />
          </div>
          {showDropdown && (
            <div className="absolute left-0 right-0 mt-1 bq-card shadow-2xl max-h-80 overflow-y-auto z-50 divide-y divide-terminal-border/60">
              {results.length === 0 ? (
                <div className="px-3 py-3 text-xs text-terminal-muted">
                  Type a bank name or exchange ticker…
                </div>
              ) : (
                results.map((item) => (
                  <div
                    key={item.symbol}
                    className="flex items-center justify-between px-3 py-2 hover:bg-terminal-panel2 cursor-pointer gap-2"
                    onClick={() => {
                      setActiveSymbol(item.symbol);
                      setShowDropdown(false);
                      setQuery('');
                    }}
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 text-xs">
                        <span>{item.flag || '🌐'}</span>
                        <span className="font-num font-semibold text-terminal-text">
                          {item.symbol}
                        </span>
                        <Badge variant="accent">{item.exchange || item.region}</Badge>
                        <Badge variant="muted">{item.currency}</Badge>
                      </div>
                      <div className="text-[11px] text-terminal-muted truncate mt-0.5">
                        {item.name} · {item.sector || 'Banks'}
                      </div>
                    </div>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        addToBasket(item.symbol);
                      }}
                      className="p-1 rounded bg-terminal-bg border border-terminal-border hover:border-terminal-accent text-terminal-accent shrink-0"
                      title="Add to analysis basket"
                    >
                      <Plus className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))
              )}
            </div>
          )}
        </div>

        {/* Controls */}
        <div className="flex flex-wrap items-center gap-2">
          {demoMode && (
            <Badge variant="warn">
              <Database className="w-3 h-3" />
              DEMO DATA ({demoDate || 'snapshot'})
            </Badge>
          )}

          <select
            value={regionFilter}
            onChange={(e) => setRegionFilter(e.target.value)}
            className="bq-input text-xs py-1"
            title="Filter search by region"
          >
            <option value="ALL">🌍 All Regions</option>
            {regions.map((r) => (
              <option key={r.code} value={r.code}>
                {r.flag} {r.name}
              </option>
            ))}
          </select>

          <select
            value={baseCurrency}
            onChange={(e) => setBaseCurrency(e.target.value)}
            className="bq-input text-xs py-1 font-num"
            title="Portfolio base currency"
          >
            {baseCurrencies.map((c) => (
              <option key={c} value={c}>
                Base: {c}
              </option>
            ))}
          </select>

          <div className="hidden lg:flex items-center gap-1.5 text-[11px] font-num text-terminal-muted px-2 py-1 rounded bg-terminal-bg border border-terminal-border">
            <Clock className="w-3 h-3" />
            <span>{clock}</span>
          </div>

          <Badge variant={wsConnected ? 'gain' : 'warn'}>
            {wsConnected ? <Wifi className="w-3 h-3" /> : <WifiOff className="w-3 h-3" />}
            {wsConnected ? 'WS LIVE' : 'POLLING'}
          </Badge>

          <button
            onClick={() => setColorBlind(!colorBlind)}
            className={`p-1.5 rounded border text-xs ${
              colorBlind
                ? 'border-terminal-accent bg-blue-500/15 text-terminal-accent'
                : 'border-terminal-border text-terminal-muted hover:text-terminal-text'
            }`}
            title="Toggle color-blind-safe palette"
          >
            <Eye className="w-3.5 h-3.5" />
          </button>

          <button
            onClick={toggleTheme}
            className="p-1.5 rounded border border-terminal-border text-terminal-muted hover:text-terminal-text"
            title="Toggle dark/light theme"
          >
            {theme === 'dark' ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
          </button>
        </div>
      </div>

      {/* Market status strip */}
      <div className="flex items-center gap-2 overflow-x-auto pb-0.5 text-[10px]">
        <span className="text-terminal-muted uppercase tracking-wider shrink-0 font-semibold">
          Markets:
        </span>
        {marketStatuses.map((m) => (
          <div
            key={m.exchange || m.region}
            className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-terminal-bg border border-terminal-border/70 shrink-0"
            title={`${m.exchange_name}: ${m.reason}`}
          >
            <span>{m.flag}</span>
            <span className="font-semibold">{m.exchange}</span>
            <span className="font-num text-terminal-muted">{m.local_time?.slice(0, 5)}</span>
            <span
              className={`w-1.5 h-1.5 rounded-full ${
                m.is_open ? 'bg-terminal-gain' : 'bg-terminal-muted/60'
              }`}
            />
          </div>
        ))}
      </div>
    </header>
  );
};
