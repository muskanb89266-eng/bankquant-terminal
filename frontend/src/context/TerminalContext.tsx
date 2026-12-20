import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { api } from '../lib/api';

export type NavTab =
  | 'live'
  | 'portfolio'
  | 'ardl'
  | 'backtest'
  | 'ml'
  | 'regime'
  | 'scenario'
  | 'paper'
  | 'settings';

export interface RegionInfo {
  code: string;
  name: string;
  flag: string;
  currency: string;
  currency_symbol: string;
  locale: string;
  benchmark_index: { symbol: string; name: string };
  risk_free_rate: { default_pct: number; label: string };
  policy_rate: { default_pct: number; label: string };
  default_tx_cost_bps: number;
  default_slippage_bps: number;
  macro_variables: { symbol: string; label: string; category: string }[];
  exchanges: { code: string; suffix: string; name: string; timezone: string; open_time: string; close_time: string }[];
  fundamentals_profile: string;
}

export interface PresetInfo {
  code: string;
  name: string;
  description: string;
  region: string;
  flag: string;
  benchmark?: string;
  tickers: { symbol: string; name: string; region: string; exchange: string; currency: string }[];
}

interface TerminalContextValue {
  activeTab: NavTab;
  setActiveTab: (tab: NavTab) => void;
  theme: 'dark' | 'light';
  toggleTheme: () => void;
  colorBlind: boolean;
  setColorBlind: (v: boolean) => void;
  asiaColorConvention: boolean;
  setAsiaColorConvention: (v: boolean) => void;
  regionFilter: string;
  setRegionFilter: (r: string) => void;
  baseCurrency: string;
  setBaseCurrency: (c: string) => void;
  horizon: string;
  setHorizon: (h: string) => void;
  alignMethod: 'inner' | 'ffill';
  setAlignMethod: (m: 'inner' | 'ffill') => void;
  useFxAdjusted: boolean;
  setUseFxAdjusted: (v: boolean) => void;
  activeSymbol: string;
  setActiveSymbol: (s: string) => void;
  basket: string[];
  setBasket: (syms: string[]) => void;
  addToBasket: (sym: string) => void;
  removeFromBasket: (sym: string) => void;
  demoMode: boolean;
  setDemoMode: (v: boolean) => void;
  demoDate: string | null;
  regions: RegionInfo[];
  presets: PresetInfo[];
  baseCurrencies: string[];
  marketStatuses: any[];
  wsConnected: boolean;
  setWsConnected: (v: boolean) => void;
  refreshMarketStatuses: () => void;
  applyPreset: (code: string, takeCount?: number) => void;
  explainKey: string | null;
  openExplain: (key: string) => void;
  closeExplain: () => void;
}

const TerminalContext = createContext<TerminalContextValue | undefined>(undefined);

export const TerminalProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [activeTab, setActiveTab] = useState<NavTab>('live');
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');
  const [colorBlind, setColorBlind] = useState(false);
  const [asiaColorConvention, setAsiaColorConvention] = useState(false);
  const [regionFilter, setRegionFilter] = useState('ALL');
  const [baseCurrency, setBaseCurrency] = useState('USD');
  const [horizon, setHorizon] = useState('1Y');
  const [alignMethod, setAlignMethod] = useState<'inner' | 'ffill'>('inner');
  const [useFxAdjusted, setUseFxAdjusted] = useState(true);
  const [activeSymbol, setActiveSymbol] = useState('JPM');
  const [basket, setBasket] = useState<string[]>(['HDFCBANK.NS', 'JPM', 'HSBA.L', '8306.T']);
  const [demoMode, setDemoMode] = useState(false);
  const [demoDate, setDemoDate] = useState<string | null>(null);
  const [regions, setRegions] = useState<RegionInfo[]>([]);
  const [presets, setPresets] = useState<PresetInfo[]>([]);
  const [baseCurrencies, setBaseCurrencies] = useState<string[]>(['USD', 'INR', 'EUR', 'GBP', 'JPY']);
  const [marketStatuses, setMarketStatuses] = useState<any[]>([]);
  const [wsConnected, setWsConnected] = useState(false);
  const [explainKey, setExplainKey] = useState<string | null>(null);

  // Apply CSS classes for theme, color-blind mode, and Asian color convention
  useEffect(() => {
    const root = document.documentElement;
    root.classList.toggle('dark', theme === 'dark');
    root.classList.toggle('light', theme === 'light');
    root.classList.toggle('cb-safe', colorBlind);
    root.classList.toggle('asia-colors', asiaColorConvention);
  }, [theme, colorBlind, asiaColorConvention]);

  // Initial metadata load
  useEffect(() => {
    api.regions()
      .then((res) => {
        setRegions(res.regions || []);
        if (res.base_currencies) setBaseCurrencies(res.base_currencies);
      })
      .catch(() => {});
    api.presets()
      .then((res) => setPresets(res.presets || []))
      .catch(() => {});
    api.demoSnapshot()
      .then((res) => {
        if (res?.snapshot_date) setDemoDate(res.snapshot_date);
      })
      .catch(() => {});
  }, []);

  const refreshMarketStatuses = useCallback(() => {
    api.marketStatus(['US', 'IN', 'GB', 'EU', 'JP', 'HK', 'SG'])
      .then((res) => setMarketStatuses(res.markets || []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    refreshMarketStatuses();
    const id = window.setInterval(refreshMarketStatuses, 60000);
    return () => window.clearInterval(id);
  }, [refreshMarketStatuses]);

  const toggleTheme = () => setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));

  const addToBasket = (sym: string) => {
    const up = sym.trim().toUpperCase();
    if (!up) return;
    setBasket((prev) => (prev.includes(up) ? prev : [...prev, up]));
  };

  const removeFromBasket = (sym: string) => {
    setBasket((prev) => prev.filter((s) => s !== sym));
  };

  const applyPreset = (code: string, takeCount: number = 4) => {
    const p = presets.find((x) => x.code === code);
    if (!p) return;
    const syms = p.tickers.slice(0, takeCount).map((t) => t.symbol);
    setBasket(syms);
    if (syms.length > 0) setActiveSymbol(syms[0]);
    if (code === 'IN') setBaseCurrency('INR');
    else if (code === 'GB') setBaseCurrency('GBP');
    else if (code === 'EU') setBaseCurrency('EUR');
    else if (code === 'JP') setBaseCurrency('JPY');
    else if (code === 'US' || code === 'GLOBAL') setBaseCurrency('USD');
  };

  return (
    <TerminalContext.Provider
      value={{
        activeTab,
        setActiveTab,
        theme,
        toggleTheme,
        colorBlind,
        setColorBlind,
        asiaColorConvention,
        setAsiaColorConvention,
        regionFilter,
        setRegionFilter,
        baseCurrency,
        setBaseCurrency,
        horizon,
        setHorizon,
        alignMethod,
        setAlignMethod,
        useFxAdjusted,
        setUseFxAdjusted,
        activeSymbol,
        setActiveSymbol,
        basket,
        setBasket,
        addToBasket,
        removeFromBasket,
        demoMode,
        setDemoMode,
        demoDate,
        regions,
        presets,
        baseCurrencies,
        marketStatuses,
        wsConnected,
        setWsConnected,
        refreshMarketStatuses,
        applyPreset,
        explainKey,
        openExplain: setExplainKey,
        closeExplain: () => setExplainKey(null),
      }}
    >
      {children}
    </TerminalContext.Provider>
  );
};

export function useTerminal() {
  const ctx = useContext(TerminalContext);
  if (!ctx) throw new Error('useTerminal must be used inside TerminalProvider');
  return ctx;
}
