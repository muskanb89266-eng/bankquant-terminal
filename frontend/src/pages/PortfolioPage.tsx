import React, { useMemo, useState } from 'react';
import { Play, AlertTriangle } from 'lucide-react';
import { ColumnDef } from '@tanstack/react-table';
import { api } from '../lib/api';
import { useTerminal } from '../context/TerminalContext';
import { formatPct, directionClass } from '../lib/format';
import { Badge, ExplainButton, MetricCard, SkeletonCard } from '../components/common/Common';
import { PlotlyChart } from '../components/charts/PlotlyChart';
import { DataTable } from '../components/common/DataTable';

const HORIZONS = ['1M', '1Q', '6M', '1Y', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y'];
const METHODS = [
  { key: 'max_sharpe', label: 'Max Sharpe' },
  { key: 'min_variance', label: 'Min Variance' },
  { key: 'hrp', label: 'HRP' },
  { key: 'risk_parity', label: 'Risk Parity' },
  { key: 'black_litterman', label: 'Black-Litterman' },
  { key: 'cvar', label: 'CVaR (95%)' },
  { key: 'mvo', label: 'Mean-Variance' },
  { key: 'equal_weight', label: 'Equal Weight' },
];

export const PortfolioPage: React.FC = () => {
  const {
    basket,
    horizon,
    setHorizon,
    baseCurrency,
    alignMethod,
    setAlignMethod,
    useFxAdjusted,
    setUseFxAdjusted,
  } = useTerminal();

  const [method, setMethod] = useState('max_sharpe');
  const [rfPct, setRfPct] = useState<string>('4.3');
  const [minW, setMinW] = useState<string>('0');
  const [maxW, setMaxW] = useState<string>('100');
  const [maxCountryW, setMaxCountryW] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<any>(null);

  const run = () => {
    if (basket.length < 2) {
      setError('Add at least 2 banks to your basket using the top search bar or region presets.');
      return;
    }
    setLoading(true);
    setError(null);
    api
      .runPortfolio({
        symbols: basket,
        horizon,
        base_currency: baseCurrency,
        use_fx_adjusted: useFxAdjusted,
        align_method: alignMethod,
        method,
        rf_pct: rfPct !== '' ? Number(rfPct) : null,
        min_weight: Number(minW) / 100,
        max_weight: Number(maxW) / 100,
        max_country_weight: maxCountryW !== '' ? Number(maxCountryW) / 100 : null,
      })
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  const assetCols = useMemo<ColumnDef<any, any>[]>(
    () => [
      { header: 'Bank', accessorKey: 'symbol', cell: ({ getValue }) => <span className="font-num font-semibold">{String(getValue())}</span> },
      { header: 'Region', accessorKey: 'region', cell: ({ getValue }) => <Badge variant="muted">{String(getValue())}</Badge> },
      { header: 'CCY', accessorKey: 'currency' },
      { header: 'Weight %', accessorKey: 'weight_pct', cell: ({ getValue }) => <span className="font-num font-semibold text-terminal-accent">{Number(getValue()).toFixed(2)}%</span> },
      { header: 'Exp Ret %', accessorKey: 'expected_return_pct', cell: ({ getValue }) => <span className={`font-num ${directionClass(Number(getValue()))}`}>{formatPct(Number(getValue()))}</span> },
      { header: 'Vol %', accessorKey: 'volatility_pct', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}%</span> },
      { header: 'Sharpe', accessorKey: 'sharpe', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(3)}</span> },
      { header: 'Sortino', accessorKey: 'sortino', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(3)}</span> },
      { header: 'Max DD %', accessorKey: 'max_drawdown_pct', cell: ({ getValue }) => <span className="font-num text-terminal-loss">{Number(getValue()).toFixed(2)}%</span> },
      { header: 'VaR 95%', accessorKey: 'var_95_daily_pct', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}%</span> },
      { header: 'Beta', accessorKey: 'beta', cell: ({ getValue }) => <span className="font-num">{getValue() != null ? Number(getValue()).toFixed(2) : 'N/A'}</span> },
    ],
    []
  );

  const compRows = useMemo(() => {
    if (!data?.comparison) return [];
    return Object.entries(data.comparison).map(([k, v]: [string, any]) => ({
      method: METHODS.find((m) => m.key === k)?.label || k,
      ...v.metrics,
    }));
  }, [data]);

  const compCols = useMemo<ColumnDef<any, any>[]>(
    () => [
      { header: 'Method', accessorKey: 'method', cell: ({ getValue }) => <span className="font-semibold">{String(getValue())}</span> },
      { header: 'Exp Ret %', accessorKey: 'expected_return_pct', cell: ({ getValue }) => <span className={`font-num ${directionClass(Number(getValue()))}`}>{formatPct(Number(getValue()))}</span> },
      { header: 'Vol %', accessorKey: 'volatility_pct', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}%</span> },
      { header: 'Sharpe', accessorKey: 'sharpe', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(3)}</span> },
      { header: 'Sortino', accessorKey: 'sortino', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(3)}</span> },
      { header: 'Max DD %', accessorKey: 'max_drawdown_pct', cell: ({ getValue }) => <span className="font-num text-terminal-loss">{Number(getValue()).toFixed(2)}%</span> },
      { header: 'CVaR 95%', accessorKey: 'cvar_95_daily_pct', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}%</span> },
      { header: 'CVaR 99%', accessorKey: 'cvar_99_daily_pct', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}%</span> },
    ],
    []
  );

  const m = data?.metrics;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">Portfolio Optimization Engine</h1>
          <p className="text-xs text-terminal-muted mt-0.5">
            8 methods · Efficient Frontier & CML · Monte Carlo · Cross-region FX-risk decomposition
          </p>
        </div>
        <ExplainButton moduleKey="portfolio" />
      </div>

      {/* Controls */}
      <div className="bq-card p-4 grid grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-3 items-end">
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Horizon</label>
          <select value={horizon} onChange={(e) => setHorizon(e.target.value)} className="bq-input w-full font-num">
            {HORIZONS.map((h) => <option key={h} value={h}>{h}</option>)}
          </select>
        </div>
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Method</label>
          <select value={method} onChange={(e) => setMethod(e.target.value)} className="bq-input w-full">
            {METHODS.map((mm) => <option key={mm.key} value={mm.key}>{mm.label}</option>)}
          </select>
        </div>
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Risk-Free %</label>
          <input type="number" step="0.1" value={rfPct} onChange={(e) => setRfPct(e.target.value)} className="bq-input w-full font-num" />
        </div>
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Min Wt %</label>
          <input type="number" min="0" max="50" value={minW} onChange={(e) => setMinW(e.target.value)} className="bq-input w-full font-num" />
        </div>
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Max Wt %</label>
          <input type="number" min="10" max="100" value={maxW} onChange={(e) => setMaxW(e.target.value)} className="bq-input w-full font-num" />
        </div>
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Max Ctry %</label>
          <input type="number" placeholder="opt" value={maxCountryW} onChange={(e) => setMaxCountryW(e.target.value)} className="bq-input w-full font-num" />
        </div>
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Alignment</label>
          <select value={alignMethod} onChange={(e) => setAlignMethod(e.target.value as any)} className="bq-input w-full">
            <option value="inner">Inner Join</option>
            <option value="ffill">Forward Fill</option>
          </select>
        </div>
        <button onClick={run} disabled={loading} className="bq-btn-primary inline-flex items-center justify-center gap-1.5 h-[34px]">
          <Play className="w-3.5 h-3.5" />
          {loading ? 'Running...' : 'Optimize'}
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-3 text-xs">
        <label className="inline-flex items-center gap-2 cursor-pointer">
          <input type="checkbox" checked={useFxAdjusted} onChange={(e) => setUseFxAdjusted(e.target.checked)} />
          <span>FX-adjusted returns in <b className="font-num">{baseCurrency}</b> (uncheck for local currency)</span>
        </label>
        <Badge variant="muted">Basket: {basket.join(', ')}</Badge>
        {data && <Badge variant="accent">n = {data.n_obs} obs ({data.start_date} → {data.end_date})</Badge>}
      </div>

      {data?.warnings?.length > 0 && (
        <div className="bq-card p-3 border-amber-500/40 bg-amber-500/5 text-xs text-terminal-warn flex items-start gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <div className="space-y-0.5">{data.warnings.map((w: string, i: number) => <div key={i}>{w}</div>)}</div>
        </div>
      )}
      {error && <div className="bq-card p-4 text-sm text-terminal-loss">{error}</div>}
      {loading && <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">{Array.from({ length: 6 }).map((_, i) => <SkeletonCard key={i} className="h-20" />)}</div>}

      {data && m && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
            <MetricCard label="Expected Return" value={formatPct(m.expected_return_pct)} valueClass={directionClass(m.expected_return_pct)} sub="Annualized log" />
            <MetricCard label="Volatility" value={`${m.volatility_pct.toFixed(2)}%`} sub="Annualized σ" />
            <MetricCard label="Sharpe Ratio" value={m.sharpe.toFixed(3)} valueClass={directionClass(m.sharpe)} sub={`Rf = ${data.rf_pct}%`} />
            <MetricCard label="Sortino Ratio" value={m.sortino.toFixed(3)} valueClass={directionClass(m.sortino)} sub="Downside adjusted" />
            <MetricCard label="Max Drawdown" value={`${m.max_drawdown_pct.toFixed(2)}%`} valueClass="text-terminal-loss" sub={`Calmar: ${m.calmar ?? 'N/A'}`} />
            <MetricCard label="VaR / CVaR (95%)" value={`${m.var_95_daily_pct}%`} sub={`CVaR: ${m.cvar_95_daily_pct}% | β: ${m.beta ?? 'N/A'}`} />
          </div>

          <div className="grid lg:grid-cols-2 gap-4">
            {/* Efficient Frontier */}
            <PlotlyChart
              title="Efficient Frontier & Capital Market Line"
              subtitle={`Random feasible cloud + Markowitz curve + CML (Rf = ${data.rf_pct}%)`}
              height={340}
              filename="efficient_frontier"
              data={[
                {
                  type: 'scatter',
                  mode: 'markers',
                  x: data.efficient_frontier.cloud.vol_pct,
                  y: data.efficient_frontier.cloud.ret_pct,
                  name: 'Portfolios',
                  marker: {
                    size: 4,
                    color: data.efficient_frontier.cloud.sharpe,
                    colorscale: 'Viridis',
                    showscale: true,
                    colorbar: { title: 'Sharpe', thickness: 10 },
                    opacity: 0.7,
                  },
                },
                {
                  type: 'scatter',
                  mode: 'lines',
                  x: data.efficient_frontier.curve.vol_pct,
                  y: data.efficient_frontier.curve.ret_pct,
                  name: 'Efficient Frontier',
                  line: { color: '#3B82F6', width: 2.5 },
                },
                {
                  type: 'scatter',
                  mode: 'lines',
                  x: data.efficient_frontier.cml.vol_pct,
                  y: data.efficient_frontier.cml.ret_pct,
                  name: 'CML',
                  line: { color: '#FFB020', dash: 'dash', width: 1.8 },
                },
                {
                  type: 'scatter',
                  mode: 'markers',
                  x: [m.volatility_pct],
                  y: [m.expected_return_pct],
                  name: `Selected (${data.selected_method})`,
                  marker: { size: 13, color: '#00C48C', symbol: 'star', line: { color: '#fff', width: 1 } },
                },
              ]}
              layout={{ xaxis: { title: 'Volatility (% ann.)' }, yaxis: { title: 'Expected Return (% ann.)' } }}
            />

            {/* Optimal Weights Donut */}
            <PlotlyChart
              title={`Optimal Weights — ${METHODS.find((x) => x.key === data.selected_method)?.label}`}
              subtitle={`Base Currency: ${baseCurrency} (${useFxAdjusted ? 'FX-adjusted' : 'Local'})`}
              height={340}
              filename="optimal_weights"
              data={[
                {
                  type: 'pie',
                  hole: 0.54,
                  labels: Object.keys(data.weights).filter((k) => Number(data.weights[k]) > 0.001),
                  values: Object.values(data.weights)
                    .map((w: any) => +(Number(w) * 100).toFixed(2))
                    .filter((v) => v > 0.1),
                  textinfo: 'percent',
                  textposition: 'inside',
                  hovertemplate: '%{label}: %{value:.2f}%<extra></extra>',
                  marker: { colors: ['#3B82F6', '#00C48C', '#8B5CF6', '#FFB020', '#FF4D5E', '#06B6D4', '#EC4899', '#84CC16'] },
                },
              ]}
              layout={{
                margin: { t: 24, r: 20, b: 48, l: 20 },
                legend: { orientation: 'h', y: -0.08, x: 0.5, xanchor: 'center' },
              }}
            />
          </div>

          <div className="grid lg:grid-cols-2 gap-4">
            {/* Cumulative Performance */}
            <PlotlyChart
              title="Cumulative Wealth (Base = 100)"
              subtitle={`Selected (${data.selected_method}) vs Equal-Weight Benchmark`}
              height={300}
              filename="portfolio_cumulative"
              data={[
                { type: 'scatter', mode: 'lines', x: data.cumulative_curve.dates, y: data.cumulative_curve.selected, name: 'Selected Portfolio', line: { color: '#00C48C', width: 2 } },
                { type: 'scatter', mode: 'lines', x: data.cumulative_curve.dates, y: data.cumulative_curve.equal_weight, name: 'Equal Weight', line: { color: '#8FA3BF', dash: 'dot', width: 1.6 } },
              ]}
              layout={{ yaxis: { title: 'Portfolio Value (Start=100)' } }}
            />

            {/* Monte Carlo Fan Chart */}
            <PlotlyChart
              title={`Monte Carlo Fan Chart (${data.monte_carlo.n_sims} sims, seed=${data.monte_carlo.seed})`}
              subtitle={`Prob of Loss after ${data.monte_carlo.days.length}d: ${data.monte_carlo.prob_loss_pct}%`}
              height={300}
              filename="monte_carlo_fan"
              data={[
                { type: 'scatter', mode: 'lines', x: data.monte_carlo.days, y: data.monte_carlo.p95, name: '95th pct', line: { width: 0 }, showlegend: false },
                { type: 'scatter', mode: 'lines', x: data.monte_carlo.days, y: data.monte_carlo.p5, name: '5–95% band', fill: 'tonexty', fillcolor: 'rgba(59,130,246,0.14)', line: { width: 0 } },
                { type: 'scatter', mode: 'lines', x: data.monte_carlo.days, y: data.monte_carlo.p75, name: '75th pct', line: { width: 0 }, showlegend: false },
                { type: 'scatter', mode: 'lines', x: data.monte_carlo.days, y: data.monte_carlo.p25, name: '25–75% band', fill: 'tonexty', fillcolor: 'rgba(59,130,246,0.28)', line: { width: 0 } },
                { type: 'scatter', mode: 'lines', x: data.monte_carlo.days, y: data.monte_carlo.p50, name: 'Median (P50)', line: { color: '#3B82F6', width: 2.2 } },
              ]}
              layout={{ xaxis: { title: 'Trading Days Ahead' }, yaxis: { title: 'Simulated Index (Start=100)' } }}
            />
          </div>

          <div className="grid lg:grid-cols-2 gap-4">
            {/* Correlation Heatmap */}
            <PlotlyChart
              title="Pairwise Correlation Heatmap"
              subtitle="Log returns over aligned window"
              height={300}
              filename="correlation_heatmap"
              data={[
                {
                  type: 'heatmap',
                  z: data.correlation.matrix,
                  x: data.correlation.symbols,
                  y: data.correlation.symbols,
                  zmin: -1,
                  zmax: 1,
                  colorscale: 'RdBu',
                  reversescale: true,
                  text: data.correlation.matrix.map((row: number[]) => row.map((v) => v.toFixed(2))),
                  texttemplate: '%{text}',
                },
              ]}
              layout={{
                margin: { l: 108, r: 24, t: 24, b: 56 },
                xaxis: { automargin: true },
                yaxis: { automargin: true },
              }}
            />

            {/* FX Risk & Variance Share */}
            <PlotlyChart
              title={`FX Risk Breakdown (Base: ${baseCurrency})`}
              subtitle={`Equity Ann: ${formatPct(data.fx_risk_breakdown.local_return_ann_pct)} · FX Ann: ${formatPct(data.fx_risk_breakdown.fx_return_ann_pct)}`}
              height={300}
              filename="fx_risk_breakdown"
              data={[
                {
                  type: 'bar',
                  x: ['Local Equity Var %', 'FX Translation Var %', 'Equity–FX Cov %'],
                  y: [
                    data.fx_risk_breakdown.variance_share_pct.equity_local,
                    data.fx_risk_breakdown.variance_share_pct.fx_translation,
                    data.fx_risk_breakdown.variance_share_pct.equity_fx_covariance,
                  ],
                  marker: { color: ['#3B82F6', '#8B5CF6', '#FFB020'] },
                  text: [
                    `${data.fx_risk_breakdown.variance_share_pct.equity_local}%`,
                    `${data.fx_risk_breakdown.variance_share_pct.fx_translation}%`,
                    `${data.fx_risk_breakdown.variance_share_pct.equity_fx_covariance}%`,
                  ],
                  textposition: 'auto',
                },
              ]}
              layout={{ yaxis: { title: '% of Total Variance' } }}
            />
          </div>

          {data.rolling_correlation?.dates?.length > 5 && (
            <PlotlyChart
              title={`Rolling Average Pairwise Correlation (${data.rolling_correlation.window}d window)`}
              subtitle="Spikes indicate diversification breakdown during banking stress"
              height={240}
              filename="rolling_correlation"
              data={[
                {
                  type: 'scatter',
                  mode: 'lines',
                  x: data.rolling_correlation.dates,
                  y: data.rolling_correlation.avg_corr,
                  name: 'Avg Correlation',
                  line: { color: '#8B5CF6', width: 2 },
                  fill: 'tozeroy',
                  fillcolor: 'rgba(139,92,246,0.12)',
                },
              ]}
              layout={{ yaxis: { range: [-1, 1], title: 'Correlation' } }}
            />
          )}

          <DataTable data={data.asset_stats} columns={assetCols} title="Optimal Allocation & Asset Metrics" csvFilename="portfolio_assets.csv" />
          <DataTable data={compRows} columns={compCols} title="All 8 Optimization Methods Comparison" csvFilename="portfolio_methods_comparison.csv" />
        </>
      )}
    </div>
  );
};
