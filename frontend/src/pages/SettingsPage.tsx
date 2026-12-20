import React, { useEffect, useState } from 'react';
import { Save, Trash2, Database, KeyRound, Download, Upload } from 'lucide-react';
import { api } from '../lib/api';
import { useTerminal } from '../context/TerminalContext';
import { Badge } from '../components/common/Common';

export const SettingsPage: React.FC = () => {
  const {
    theme,
    toggleTheme,
    colorBlind,
    setColorBlind,
    asiaColorConvention,
    setAsiaColorConvention,
    demoMode,
    setDemoMode,
    demoDate,
    basket,
    setBasket,
    baseCurrency,
    setBaseCurrency,
    horizon,
    setHorizon,
    alignMethod,
    setAlignMethod,
    useFxAdjusted,
    setUseFxAdjusted,
  } = useTerminal();

  const [settingsData, setSettingsData] = useState<any>(null);
  const [keyEdits, setKeyEdits] = useState<Record<string, string>>({});
  const [sessions, setSessions] = useState<Record<string, any>>({});
  const [sessionName, setSessionName] = useState('');
  const [msg, setMsg] = useState<string | null>(null);

  const loadAll = () => {
    api.getSettings().then(setSettingsData).catch(() => {});
    api.listSessions().then((r) => setSessions(r.sessions || {})).catch(() => {});
  };

  useEffect(() => {
    loadAll();
  }, []);

  const saveKeys = async () => {
    await api.saveSettings({ keys: keyEdits });
    setKeyEdits({});
    setMsg('API keys saved locally and adapters refreshed.');
    loadAll();
  };

  const clearCache = async () => {
    const res = await api.clearCache();
    setMsg(`Cleared ${res.deleted_entries} cached entries.`);
    loadAll();
  };

  const saveSession = async () => {
    if (!sessionName.trim()) return;
    const cfg = { basket, baseCurrency, horizon, alignMethod, useFxAdjusted };
    const res = await api.saveSession({ name: sessionName.trim(), config: cfg });
    setSessions(res.sessions || {});
    setSessionName('');
    setMsg(`Session "${sessionName}" saved.`);
  };

  const applySession = (s: any) => {
    const c = s.config || {};
    if (Array.isArray(c.basket)) setBasket(c.basket);
    if (c.baseCurrency) setBaseCurrency(c.baseCurrency);
    if (c.horizon) setHorizon(c.horizon);
    if (c.alignMethod) setAlignMethod(c.alignMethod);
    if (typeof c.useFxAdjusted === 'boolean') setUseFxAdjusted(c.useFxAdjusted);
    setMsg(`Loaded session "${s.name}".`);
  };

  const exportConfigJson = () => {
    const cfg = { basket, baseCurrency, horizon, alignMethod, useFxAdjusted, exportedAt: new Date().toISOString() };
    const blob = new Blob([JSON.stringify(cfg, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'bankquant_session.json';
    a.click();
    URL.revokeObjectURL(url);
  };

  const importConfigJson = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    try {
      const c = JSON.parse(await f.text());
      if (Array.isArray(c.basket)) setBasket(c.basket);
      if (c.baseCurrency) setBaseCurrency(c.baseCurrency);
      if (c.horizon) setHorizon(c.horizon);
      setMsg('Imported session config JSON.');
    } catch {
      setMsg('Invalid JSON config file.');
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold">Settings, API Keys, Cache & Demo Mode</h1>
        <p className="text-xs text-terminal-muted mt-0.5">
          Configure optional commercial/broker data keys, display conventions, offline Demo Mode, and saved JSON sessions
        </p>
      </div>

      {msg && <div className="bq-card p-3 text-xs text-terminal-gain border-emerald-500/40">{msg}</div>}

      {/* Display & Demo Mode */}
      <div className="bq-card p-4 grid md:grid-cols-2 lg:grid-cols-4 gap-4">
        <label className="flex items-center justify-between gap-2 p-2.5 rounded bg-terminal-bg border border-terminal-border cursor-pointer text-xs">
          <div>
            <div className="font-semibold">Demo Mode (Offline)</div>
            <div className="text-[11px] text-terminal-muted">Snapshot: {demoDate || 'available after capture'}</div>
          </div>
          <input type="checkbox" checked={demoMode} onChange={(e) => setDemoMode(e.target.checked)} />
        </label>

        <label className="flex items-center justify-between gap-2 p-2.5 rounded bg-terminal-bg border border-terminal-border cursor-pointer text-xs">
          <div>
            <div className="font-semibold">Theme</div>
            <div className="text-[11px] text-terminal-muted">Currently {theme} mode</div>
          </div>
          <button onClick={toggleTheme} className="bq-btn-ghost py-1 text-[11px]">Toggle</button>
        </label>

        <label className="flex items-center justify-between gap-2 p-2.5 rounded bg-terminal-bg border border-terminal-border cursor-pointer text-xs">
          <div>
            <div className="font-semibold">Color-Blind-Safe Palette</div>
            <div className="text-[11px] text-terminal-muted">Okabe-Ito contrast colors</div>
          </div>
          <input type="checkbox" checked={colorBlind} onChange={(e) => setColorBlind(e.target.checked)} />
        </label>

        <label className="flex items-center justify-between gap-2 p-2.5 rounded bg-terminal-bg border border-terminal-border cursor-pointer text-xs">
          <div>
            <div className="font-semibold">Asian Color Convention</div>
            <div className="text-[11px] text-terminal-muted">Red = Up, Green = Down</div>
          </div>
          <input type="checkbox" checked={asiaColorConvention} onChange={(e) => setAsiaColorConvention(e.target.checked)} />
        </label>
      </div>

      {/* Providers & Cache */}
      <div className="grid lg:grid-cols-2 gap-4">
        <div className="bq-card p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-terminal-muted flex items-center gap-1.5">
              <Database className="w-4 h-4 text-terminal-accent" /> Local SQLite Cache
            </h3>
            <button onClick={clearCache} className="bq-btn-ghost py-1 text-xs inline-flex items-center gap-1 text-terminal-loss">
              <Trash2 className="w-3.5 h-3.5" /> Clear Cache
            </button>
          </div>
          {settingsData?.cache && (
            <div className="text-xs space-y-1 font-num">
              <div>Entries: <b>{settingsData.cache.total_entries}</b> · Size: <b>{settingsData.cache.size_kb} KB</b></div>
              <div>Hits: <span className="text-terminal-gain">{settingsData.cache.hits}</span> · Misses: <span className="text-terminal-muted">{settingsData.cache.misses}</span></div>
              <div className="text-[11px] text-terminal-muted pt-1 truncate">{settingsData.cache.db_path}</div>
            </div>
          )}
        </div>

        <div className="bq-card p-4 space-y-2">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-terminal-muted">
            Data Provider Adapters
          </h3>
          <div className="flex flex-wrap gap-2">
            {(settingsData?.providers || []).map((p: any) => (
              <Badge key={p.name} variant={p.configured ? 'gain' : 'muted'}>
                {p.name} {p.configured ? '✓' : '(no key)'}
              </Badge>
            ))}
          </div>
        </div>
      </div>

      {/* API Keys */}
      <div className="bq-card p-4 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold flex items-center gap-2">
            <KeyRound className="w-4 h-4 text-terminal-accent" /> Optional API Keys (saved locally in backend cache)
          </h3>
          <button onClick={saveKeys} className="bq-btn-primary text-xs inline-flex items-center gap-1">
            <Save className="w-3.5 h-3.5" /> Save Keys
          </button>
        </div>
        <div className="grid md:grid-cols-2 gap-2.5">
          {Object.entries(settingsData?.api_keys || {}).map(([k, meta]: [string, any]) => (
            <div key={k} className="flex flex-col gap-1">
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-num text-terminal-muted">{k}</span>
                <Badge variant={meta.configured ? 'gain' : 'muted'}>{meta.configured ? meta.masked : 'Not set'}</Badge>
              </div>
              <input
                type="password"
                placeholder={`Enter new ${k}...`}
                value={keyEdits[k] || ''}
                onChange={(e) => setKeyEdits((prev) => ({ ...prev, [k]: e.target.value }))}
                className="bq-input font-num text-xs"
              />
            </div>
          ))}
        </div>
      </div>

      {/* Saved Sessions */}
      <div className="bq-card p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold">Save / Load Sessions (JSON)</h3>
          <div className="flex items-center gap-2">
            <button onClick={exportConfigJson} className="bq-btn-ghost text-xs inline-flex items-center gap-1">
              <Download className="w-3.5 h-3.5" /> Export JSON
            </button>
            <label className="bq-btn-ghost text-xs inline-flex items-center gap-1 cursor-pointer">
              <Upload className="w-3.5 h-3.5" /> Import JSON
              <input type="file" accept=".json" onChange={importConfigJson} className="hidden" />
            </label>
          </div>
        </div>
        <div className="flex gap-2">
          <input value={sessionName} onChange={(e) => setSessionName(e.target.value)} placeholder="Session name (e.g. India 4 Banks 1Y+5Y)" className="bq-input flex-1" />
          <button onClick={saveSession} className="bq-btn-primary text-xs">Save Current</button>
        </div>
        <div className="space-y-1.5">
          {Object.values(sessions).length === 0 ? (
            <div className="text-xs text-terminal-muted">No saved sessions yet.</div>
          ) : (
            Object.values(sessions).map((s: any) => (
              <div key={s.name} className="flex items-center justify-between px-3 py-2 rounded bg-terminal-bg border border-terminal-border text-xs">
                <div>
                  <div className="font-semibold">{s.name}</div>
                  <div className="text-[11px] text-terminal-muted font-num">
                    {s.config?.basket?.join(', ')} · {s.config?.baseCurrency} · {s.config?.horizon}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button onClick={() => applySession(s)} className="bq-btn-ghost py-1 text-[11px]">Load</button>
                  <button onClick={() => api.deleteSession(s.name).then((r) => setSessions(r.sessions || {}))} className="text-terminal-muted hover:text-terminal-loss">
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
