/** Typed REST API helper for BankQuant Terminal. */

const API_BASE = '/api';

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {}),
  };
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      detail = err.detail || err.error || JSON.stringify(err);
    } catch {
      detail = await res.text().catch(() => detail);
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export function buildWsUrl(symbol: string): string {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${window.location.host}/ws/live/${encodeURIComponent(symbol)}`;
}

export const api = {
  // Health & Market (Phase 1)
  health: () => request<any>('/health'),
  regions: () => request<any>('/market/regions'),
  presets: () => request<any>('/market/presets'),
  crises: (regions?: string[]) =>
    request<any>(`/market/crises${regions?.length ? `?regions=${encodeURIComponent(regions.join(','))}` : ''}`),
  marketStatus: (regions?: string[]) =>
    request<any>(`/market/status${regions?.length ? `?regions=${encodeURIComponent(regions.join(','))}` : ''}`),
  search: (q: string, region?: string) =>
    request<any>(`/market/search?q=${encodeURIComponent(q)}${region && region !== 'ALL' ? `&region=${encodeURIComponent(region)}` : ''}`),
  resolveTicker: (symbol: string) => request<any>(`/market/resolve/${encodeURIComponent(symbol)}`),
  quote: (symbol: string, refresh = false) =>
    request<any>(`/market/quote/${encodeURIComponent(symbol)}${refresh ? '?refresh=true' : ''}`),
  watchlist: (symbols: string[], refresh = false) =>
    request<any>(`/market/watchlist?symbols=${encodeURIComponent(symbols.join(','))}${refresh ? '&refresh=true' : ''}`),
  ohlcv: (symbol: string, interval = '1d', horizon = '1Y', refresh = false) =>
    request<any>(
      `/market/ohlcv/${encodeURIComponent(symbol)}?interval=${encodeURIComponent(interval)}&horizon=${encodeURIComponent(horizon)}&indicators=true${refresh ? '&refresh=true' : ''}`
    ),
  providers: () => request<any>('/market/providers'),

  // Horizon Engine (Phase 2)
  runPortfolio: (body: any) => request<any>('/horizon/portfolio', { method: 'POST', body: JSON.stringify(body) }),
  runArdl: (body: any) => request<any>('/horizon/ardl', { method: 'POST', body: JSON.stringify(body) }),
  runBacktest: (body: any) => request<any>('/horizon/backtest', { method: 'POST', body: JSON.stringify(body) }),
  runBacktestOptimize: (body: any) => request<any>('/horizon/backtest/optimize', { method: 'POST', body: JSON.stringify(body) }),

  // ML Lab, Regime, SHAP, Stress, Fundamentals, Sentiment (Phase 3)
  runMl: (body: any) => request<any>('/ml/run', { method: 'POST', body: JSON.stringify(body) }),
  runVarVecm: (body: any) => request<any>('/ml/var-vecm', { method: 'POST', body: JSON.stringify(body) }),
  runGarch: (body: any) => request<any>('/ml/garch', { method: 'POST', body: JSON.stringify(body) }),
  runRegime: (body: any) => request<any>('/ml/regime', { method: 'POST', body: JSON.stringify(body) }),
  runShap: (body: any) => request<any>('/ml/shap', { method: 'POST', body: JSON.stringify(body) }),
  runStress: (body: any) => request<any>('/ml/stress', { method: 'POST', body: JSON.stringify(body) }),
  fundamentals: (symbols: string[], refresh = false) =>
    request<any>(`/fundamentals/batch?symbols=${encodeURIComponent(symbols.join(','))}${refresh ? '&refresh=true' : ''}`),
  saveManualFundamentals: (body: any) =>
    request<any>('/fundamentals/manual', { method: 'POST', body: JSON.stringify(body) }),
  uploadFundamentalsCsv: async (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    const res = await fetch(`${API_BASE}/fundamentals/upload-csv`, { method: 'POST', body: fd });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },
  sentiment: (symbol: string, refresh = false) =>
    request<any>(`/sentiment/${encodeURIComponent(symbol)}${refresh ? '?refresh=true' : ''}`),
  confidence: (symbol: string, horizon = '1Y', base_currency = 'USD') =>
    request<any>(`/sentiment/confidence/${encodeURIComponent(symbol)}?horizon=${encodeURIComponent(horizon)}&base_currency=${encodeURIComponent(base_currency)}`),

  // Multi-Scenario, Reports, Workspace, Demo (Phase 4)
  startScenarioJob: (body: any) => request<any>('/scenario/run', { method: 'POST', body: JSON.stringify(body) }),
  jobStatus: (jobId: string) => request<any>(`/scenario/jobs/${encodeURIComponent(jobId)}`),
  listJobs: () => request<any>('/scenario/jobs'),
  demoSnapshot: () => request<any>('/workspace/demo'),
  getSettings: () => request<any>('/workspace/settings'),
  saveSettings: (body: any) => request<any>('/workspace/settings', { method: 'POST', body: JSON.stringify(body) }),
  clearCache: (category?: string) =>
    request<any>(`/workspace/cache/clear${category ? `?category=${encodeURIComponent(category)}` : ''}`, { method: 'POST' }),
  listSessions: () => request<any>('/workspace/sessions'),
  saveSession: (body: any) => request<any>('/workspace/sessions', { method: 'POST', body: JSON.stringify(body) }),
  deleteSession: (name: string) => request<any>(`/workspace/sessions/${encodeURIComponent(name)}`, { method: 'DELETE' }),
  getPaper: () => request<any>('/workspace/paper'),
  paperTrade: (body: any) => request<any>('/workspace/paper/trade', { method: 'POST', body: JSON.stringify(body) }),
  paperReset: (capital = 100000) =>
    request<any>(`/workspace/paper/reset?capital=${capital}`, { method: 'POST' }),
  listAlerts: () => request<any>('/workspace/alerts'),
  addAlert: (body: any) => request<any>('/workspace/alerts', { method: 'POST', body: JSON.stringify(body) }),
  deleteAlert: (id: string) => request<any>(`/workspace/alerts/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  evaluateAlerts: () => request<any>('/workspace/alerts/evaluate', { method: 'POST' }),
};
