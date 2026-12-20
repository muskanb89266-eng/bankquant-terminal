import React, { useMemo, useState } from 'react';
import { Play, Upload, ShieldAlert, Newspaper, Gauge } from 'lucide-react';
import { ColumnDef } from '@tanstack/react-table';
import { api } from '../lib/api';
import { useTerminal } from '../context/TerminalContext';
import { formatPct, directionClass } from '../lib/format';
import { Badge, ExplainButton, MetricCard, SkeletonCard } from '../components/common/Common';
import { PlotlyChart } from '../components/charts/PlotlyChart';
import { DataTable } from '../components/common/DataTable';

export const RegimeStressPage: React.FC = () => {
  const { activeSymbol, basket, baseCurrency, horizon } = useTerminal();

  const [symbol, setSymbol] = useState(activeSymbol || basket[0] || 'JPM');
  const [rateBps, setRateBps] = useState(100);
  const [npaBps, setNpaBps] = useState(150);
  const [fxShock, setFxShock] = useState(-5);
  const [mktShock, setMktShock] = useState(-15);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [regimeData, setRegimeData] = useState<any>(null);
  const [stressData, setStressData] = useState<any>(null);
  const [fundData, setFundData] = useState<any[]>([]);
  const [sentData, setSentData] = useState<any>(null);
  const [confData, setConfData] = useState<any>(null);

  // Manual fundamental override modal state
  const [manualField, setManualField] = useState('cet1');
  const [manualVal, setManualVal] = useState('');
  const [uploadMsg, setUploadMsg] = useState<string | null>(null);

  const runSuite = async () => {
    setLoading(true);
    setError(null);
    const syms = basket.length ? basket : [symbol];
    try {
      const [reg, st, fd, se, cf] = await Promise.all([
        api.runRegime({ symbol, horizon: horizon === '1M' ? '2Y' : horizon, n_states: 3 }),
        api.runStress({
          symbols: syms,
          base_currency: baseCurrency,
          rate_bps: rateBps,
          npa_bps: npaBps,
          fx_shock_pct: fxShock,
          market_shock_pct: mktShock,
        }),
        api.fundamentals(syms),
        api.sentiment(symbol),
        api.confidence(symbol, horizon, baseCurrency),
      ]);
      setRegimeData(reg);
      setStressData(st);
      setFundData(fd.banks || []);
      setSentData(se);
      setConfData(cf);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleManualSave = async () => {
    if (!manualVal) return;
    await api.saveManualFundamentals({ symbol, values: { [manualField]: Number(manualVal) } });
    const fd = await api.fundamentals(basket.length ? basket : [symbol]);
    setFundData(fd.banks || []);
    setManualVal('');
    setUploadMsg(`Saved ${manualField.toUpperCase()} for ${symbol}`);
  };

  const handleCsvUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const res = await api.uploadFundamentalsCsv(f);
    setUploadMsg(`Updated ${res.updated_count} bank(s) from CSV.`);
    const fd = await api.fundamentals(basket.length ? basket : [symbol]);
    setFundData(fd.banks || []);
  };

  const fmtNA = (v: any, suf = '') => (v === null || v === undefined ? <span className="text-terminal-muted">N/A</span> : <span className="font-num">{Number(v).toFixed(2)}{suf}</span>);

  const fundCols = useMemo<ColumnDef<any, any>[]>(
    () => [
      { header: 'Bank', accessorKey: 'symbol', cell: ({ row }) => <span className="font-num font-semibold">{row.original.flag} {row.original.symbol}</span> },
      { header: 'Health', accessorFn: (r) => r.health?.score ?? -1, cell: ({ row }) => {
        const hs = row.original.health;
        return hs?.score != null ? <Badge variant={hs.score >= 70 ? 'gain' : hs.score >= 55 ? 'warn' : 'loss'}>{hs.score} · {hs.grade}</Badge> : <Badge variant="muted">N/A</Badge>;
      }},
      { header: 'P/B', accessorKey: 'pb', cell: ({ getValue }) => fmtNA(getValue(), 'x') },
      { header: 'P/E', accessorKey: 'pe', cell: ({ getValue }) => fmtNA(getValue(), 'x') },
      { header: 'ROE', accessorKey: 'roe', cell: ({ getValue }) => fmtNA(getValue(), '%') },
      { header: 'ROA', accessorKey: 'roa', cell: ({ getValue }) => fmtNA(getValue(), '%') },
      { header: 'Div Yld', accessorKey: 'dividend_yield', cell: ({ getValue }) => fmtNA(getValue(), '%') },
      { header: 'NIM', accessorKey: 'nim', cell: ({ getValue }) => fmtNA(getValue(), '%') },
      { header: 'CET1 / CAR', accessorFn: (r) => r.cet1 ?? r.car, cell: ({ getValue }) => fmtNA(getValue(), '%') },
      { header: 'GNPA / NPL', accessorFn: (r) => r.gnpa ?? r.npl, cell: ({ getValue }) => fmtNA(getValue(), '%') },
      { header: 'CASA', accessorKey: 'casa', cell: ({ getValue }) => fmtNA(getValue(), '%') },
    ],
    []
  );

  const regimeColor = (r: string) => (r === 'Bull' ? '#00C48C' : r === 'Bear' ? '#FF4D5E' : '#FFB020');

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">Regime Detection, Stress Tests, Fundamentals & Sentiment</h1>
          <p className="text-xs text-terminal-muted mt-0.5">
            HMM Bull/Bear/Sideways · Historical Crises + Custom Shocks · Region-aware Bank Health Score · RSS/VADER · Confidence Gauge
          </p>
        </div>
        <ExplainButton moduleKey="regime_stress" />
      </div>

      {/* Controls */}
      <div className="bq-card p-4 grid grid-cols-2 md:grid-cols-6 gap-3 items-end">
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Focus Bank</label>
          <input value={symbol} onChange={(e) => setSymbol(e.target.value.toUpperCase())} className="bq-input w-full font-num" />
        </div>
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Rate Shock (bps)</label>
          <input type="number" value={rateBps} onChange={(e) => setRateBps(Number(e.target.value))} className="bq-input w-full font-num" />
        </div>
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">NPA Shock (bps)</label>
          <input type="number" value={npaBps} onChange={(e) => setNpaBps(Number(e.target.value))} className="bq-input w-full font-num" />
        </div>
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">FX Shock (%)</label>
          <input type="number" value={fxShock} onChange={(e) => setFxShock(Number(e.target.value))} className="bq-input w-full font-num" />
        </div>
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Market Shock (%)</label>
          <input type="number" value={mktShock} onChange={(e) => setMktShock(Number(e.target.value))} className="bq-input w-full font-num" />
        </div>
        <button onClick={runSuite} disabled={loading} className="bq-btn-primary inline-flex items-center justify-center gap-1.5 h-[34px]">
          <Play className="w-3.5 h-3.5" /> {loading ? 'Analyzing...' : 'Run Risk Suite'}
        </button>
      </div>

      {error && <div className="bq-card p-4 text-sm text-terminal-loss">{error}</div>}
      {loading && <SkeletonCard className="h-44" />}

      {/* Confidence Gauge + Current Regime + Sentiment Summary */}
      {(confData || regimeData || sentData) && (
        <div className="grid lg:grid-cols-3 gap-4">
          {confData && (
            <div className="bq-card p-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase text-terminal-muted flex items-center gap-1.5">
                  <Gauge className="w-4 h-4 text-terminal-accent" /> Model Confidence Meter
                </span>
                <Badge variant={confData.high_disagreement ? 'warn' : 'gain'}>
                  {confData.high_disagreement ? 'CONFLICT' : 'ALIGNED'}
                </Badge>
              </div>
              <div className="flex items-baseline gap-2">
                <span className={`text-2xl font-bold ${confData.score >= 15 ? 'text-terminal-gain' : confData.score <= -15 ? 'text-terminal-loss' : 'text-terminal-warn'}`}>
                  {confData.verdict}
                </span>
                <span className="font-num text-sm text-terminal-muted">({confData.score > 0 ? '+' : ''}{confData.score}/100)</span>
              </div>
              <div className="w-full h-2.5 rounded-full bg-terminal-bg overflow-hidden border border-terminal-border">
                <div
                  className="h-full transition-all"
                  style={{
                    width: `${Math.max(4, Math.min(100, (confData.score + 100) / 2))}%`,
                    background: confData.score >= 15 ? '#00C48C' : confData.score <= -15 ? '#FF4D5E' : '#FFB020',
                  }}
                />
              </div>
              <div className="space-y-1 pt-1">
                {confData.components.map((c: any) => (
                  <div key={c.name} className="flex justify-between text-[11px]">
                    <span className="text-terminal-muted">{c.name}</span>
                    <span className={`font-num ${directionClass(c.score)}`}>{c.score > 0 ? '+' : ''}{c.score}</span>
                  </div>
                ))}
              </div>
              <div className="text-[11px] text-terminal-muted pt-1 border-t border-terminal-border">
                Disagreement Index: <b className="font-num">{confData.disagreement_index}</b> — {confData.disagreement_note}
              </div>
            </div>
          )}

          {regimeData && (
            <div className="bq-card p-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase text-terminal-muted">HMM Market Regime</span>
                <Badge variant="ml">{regimeData.method}</Badge>
              </div>
              <div className="text-2xl font-bold" style={{ color: regimeColor(regimeData.current_regime) }}>
                {regimeData.current_regime} Regime
              </div>
              <div className="space-y-1.5 pt-1">
                {regimeData.regime_stats.map((rs: any) => (
                  <div key={rs.regime} className="flex items-center justify-between text-xs p-2 rounded bg-terminal-bg border border-terminal-border">
                    <span className="font-semibold" style={{ color: regimeColor(rs.regime) }}>{rs.regime}</span>
                    <span className="font-num text-terminal-muted">{rs.pct_time}% time</span>
                    <span className={`font-num ${directionClass(rs.ann_return_pct)}`}>{formatPct(rs.ann_return_pct)}</span>
                    <span className="font-num text-terminal-muted">σ {rs.ann_vol_pct}%</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {sentData && (
            <div className="bq-card p-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase text-terminal-muted flex items-center gap-1.5">
                  <Newspaper className="w-4 h-4 text-terminal-accent" /> News Sentiment
                </span>
                <Badge variant={sentData.label === 'Bullish' ? 'gain' : sentData.label === 'Bearish' ? 'loss' : 'muted'}>
                  {sentData.label} ({sentData.score >= 0 ? '+' : ''}{sentData.score})
                </Badge>
              </div>
              <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                {sentData.articles?.length ? (
                  sentData.articles.slice(0, 6).map((a: any, i: number) => (
                    <a
                      key={i}
                      href={a.url || '#'}
                      target="_blank"
                      rel="noreferrer"
                      className="block p-2 rounded bg-terminal-bg border border-terminal-border/70 hover:border-terminal-accent transition-colors"
                    >
                      <div className="text-[11px] leading-snug line-clamp-2">{a.title}</div>
                      <div className="flex justify-between text-[10px] text-terminal-muted mt-1">
                        <span>{a.publisher}</span>
                        <span className={`font-num ${directionClass(a.score)}`}>{a.sentiment} ({a.score})</span>
                      </div>
                    </a>
                  ))
                ) : (
                  <div className="text-xs text-terminal-muted">No recent headlines available.</div>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* HMM Timeline */}
      {regimeData && (
        <PlotlyChart
          title={`HMM Regime Classification — ${symbol}`}
          subtitle="Colored markers show Bull (green), Sideways (amber), and Bear (red) states"
          height={310}
          filename={`${symbol}_hmm_regime`}
          data={[
            {
              type: 'scatter',
              mode: 'markers+lines',
              x: regimeData.timeline.dates,
              y: regimeData.timeline.close,
              line: { color: 'rgba(143,163,191,0.35)', width: 1 },
              marker: {
                size: 4,
                color: regimeData.timeline.regime.map((r: string) => regimeColor(r)),
              },
              name: symbol,
            },
          ]}
          layout={{ yaxis: { title: 'Price' } }}
        />
      )}

      {/* Stress Tests */}
      {stressData && (
        <div className="grid lg:grid-cols-2 gap-4">
          <PlotlyChart
            title="Historical Crisis Replays (Portfolio Drawdown %)"
            subtitle="Actual bank return during each region-relevant crisis window"
            height={300}
            filename="historical_stress_replays"
            data={[
              {
                type: 'bar',
                x: stressData.historical_crises.map((c: any) => c.name.split(' ').slice(0, 3).join(' ')),
                y: stressData.historical_crises.map((c: any) => c.portfolio_impact_pct ?? 0),
                marker: {
                  color: stressData.historical_crises.map((c: any) =>
                    c.portfolio_impact_pct == null ? '#64748B' : c.portfolio_impact_pct < 0 ? '#FF4D5E' : '#00C48C'
                  ),
                },
                text: stressData.historical_crises.map((c: any) =>
                  c.portfolio_impact_pct != null ? `${c.portfolio_impact_pct}%` : 'No data'
                ),
                textposition: 'auto',
              },
            ]}
            layout={{ yaxis: { title: 'Crisis Return (%)' } }}
          />
          <PlotlyChart
            title={`Custom Factor Shock Impact: ${formatPct(stressData.custom_shock.portfolio_impact_pct)}`}
            subtitle={`Rate ${rateBps}bps · NPA ${npaBps}bps · FX ${fxShock}% · Market ${mktShock}%`}
            height={300}
            filename="custom_shock"
            data={[
              {
                type: 'bar',
                x: stressData.custom_shock.per_bank.map((b: any) => b.symbol),
                y: stressData.custom_shock.per_bank.map((b: any) => b.total_impact_pct),
                name: 'Total Shock %',
                marker: { color: '#FF4D5E' },
                text: stressData.custom_shock.per_bank.map((b: any) => `${b.total_impact_pct}%`),
                textposition: 'auto',
              },
            ]}
            layout={{ yaxis: { title: 'Estimated Impact (%)' } }}
          />
        </div>
      )}

      {/* Region-Aware Banking Fundamentals */}
      {fundData.length > 0 && (
        <div className="space-y-2">
          <div className="bq-card p-3 flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-terminal-accent" />
              <span className="font-semibold">Manual Bank Ratio Entry ({symbol}):</span>
              <select value={manualField} onChange={(e) => setManualField(e.target.value)} className="bq-input py-1">
                {['cet1', 'nim', 'npl', 'nco', 'efficiency_ratio', 'gnpa', 'nnpa', 'casa', 'car', 'pb', 'roe', 'roa'].map((f) => (
                  <option key={f} value={f}>{f.toUpperCase()}</option>
                ))}
              </select>
              <input value={manualVal} onChange={(e) => setManualVal(e.target.value)} placeholder="value %" className="bq-input py-1 w-24 font-num" />
              <button onClick={handleManualSave} className="bq-btn-ghost py-1">Save</button>
            </div>
            <label className="bq-btn-ghost py-1 inline-flex items-center gap-1.5 cursor-pointer">
              <Upload className="w-3.5 h-3.5" />
              <span>Upload CSV</span>
              <input type="file" accept=".csv" onChange={handleCsvUpload} className="hidden" />
            </label>
          </div>
          {uploadMsg && <div className="text-xs text-terminal-gain">{uploadMsg}</div>}
          <DataTable
            data={fundData}
            columns={fundCols}
            title="Region-Aware Banking Fundamentals & Bank Health Score (Missing = N/A)"
            csvFilename="bank_fundamentals.csv"
          />
        </div>
      )}
    </div>
  );
};
