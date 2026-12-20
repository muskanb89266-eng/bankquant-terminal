import React, { useMemo, useState } from 'react';
import { Play, AlertTriangle } from 'lucide-react';
import { ColumnDef } from '@tanstack/react-table';
import { api } from '../lib/api';
import { useTerminal } from '../context/TerminalContext';
import { Badge, ExplainButton, MetricCard, SkeletonCard } from '../components/common/Common';
import { PlotlyChart } from '../components/charts/PlotlyChart';
import { DataTable } from '../components/common/DataTable';

const HORIZONS = ['6M', '1Y', '2Y', '3Y', '5Y', '7Y', '10Y'];

export const ArdlPage: React.FC = () => {
  const { basket, activeSymbol, horizon, setHorizon, baseCurrency, alignMethod, regions } = useTerminal();

  const [dependent, setDependent] = useState(activeSymbol || basket[0] || 'JPM');
  const [exogInput, setExogInput] = useState<string>('XLF,^TNX,^VIX,CL=F');
  const [maxP, setMaxP] = useState(4);
  const [maxQ, setMaxQ] = useState(3);
  const [ic, setIc] = useState('aic');
  const [forecastSteps, setForecastSteps] = useState(10);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<any>(null);

  const loadRegionalMacros = (regCode: string) => {
    const r = regions.find((x) => x.code === regCode);
    if (!r) return;
    const syms = r.macro_variables.slice(0, 4).map((m) => m.symbol).filter((s) => s !== dependent);
    setExogInput(syms.join(','));
  };

  const run = () => {
    const exogs = exogInput.split(',').map((s) => s.trim().toUpperCase()).filter(Boolean);
    if (!exogs.length) {
      setError('Specify at least one explanatory variable.');
      return;
    }
    setLoading(true);
    setError(null);
    api
      .runArdl({
        dependent,
        exogenous: exogs,
        horizon,
        base_currency: baseCurrency,
        align_method: alignMethod,
        max_p: maxP,
        max_q: maxQ,
        ic,
        forecast_steps: forecastSteps,
      })
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  const lrCols = useMemo<ColumnDef<any, any>[]>(
    () => [
      { header: 'Variable', accessorKey: 'variable', cell: ({ getValue }) => <span className="font-num font-semibold">{String(getValue())}</span> },
      { header: 'Long-Run Coeff', accessorKey: 'coefficient', cell: ({ getValue }) => <span className="font-num">{getValue() != null ? Number(getValue()).toFixed(4) : 'N/A'}</span> },
      { header: 'Std Error', accessorKey: 'std_error', cell: ({ getValue }) => <span className="font-num text-terminal-muted">{getValue() != null ? Number(getValue()).toFixed(4) : 'N/A'}</span> },
      { header: 't-Stat', accessorKey: 't_stat', cell: ({ getValue }) => <span className="font-num">{getValue() != null ? Number(getValue()).toFixed(3) : 'N/A'}</span> },
      { header: 'p-Value', accessorKey: 'p_value', cell: ({ getValue }) => <span className="font-num">{getValue() != null ? Number(getValue()).toFixed(4) : 'N/A'}</span> },
      { header: 'Sig 5%', accessorKey: 'significant_5pct', cell: ({ getValue }) => <Badge variant={getValue() ? 'gain' : 'muted'}>{getValue() ? 'YES' : 'NO'}</Badge> },
    ],
    []
  );

  const srCols = useMemo<ColumnDef<any, any>[]>(
    () => [
      { header: 'Term', accessorKey: 'term', cell: ({ getValue }) => <span className="font-num">{String(getValue())}</span> },
      { header: 'Coeff', accessorKey: 'coefficient', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(5)}</span> },
      { header: 'Std Err', accessorKey: 'std_error', cell: ({ getValue }) => <span className="font-num text-terminal-muted">{Number(getValue()).toFixed(5)}</span> },
      { header: 't-Stat', accessorKey: 't_stat', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(3)}</span> },
      { header: 'p-Value', accessorKey: 'p_value', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(4)}</span> },
      { header: 'Sig 5%', accessorKey: 'significant_5pct', cell: ({ getValue }) => <Badge variant={getValue() ? 'gain' : 'muted'}>{getValue() ? 'YES' : 'NO'}</Badge> },
    ],
    []
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">ARDL Econometric Engine</h1>
          <p className="text-xs text-terminal-muted mt-0.5">
            Auto-lag AIC/BIC · Pesaran Bounds Test · ECM · Diagnostics (BG, BP, JB, CUSUM) · Forecast
          </p>
        </div>
        <ExplainButton moduleKey="ardl" />
      </div>

      <div className="bq-card p-4 space-y-3">
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-7 gap-3 items-end">
          <div>
            <label className="text-[11px] text-terminal-muted block mb-1">Dependent Bank</label>
            <input value={dependent} onChange={(e) => setDependent(e.target.value.toUpperCase())} className="bq-input w-full font-num" list="basket-list" />
            <datalist id="basket-list">{basket.map((s) => <option key={s} value={s} />)}</datalist>
          </div>
          <div className="col-span-2">
            <label className="text-[11px] text-terminal-muted block mb-1">Exogenous Variables (comma-separated)</label>
            <input value={exogInput} onChange={(e) => setExogInput(e.target.value)} className="bq-input w-full font-num" placeholder="e.g. ^NSEBANK,USDINR=X,^INDIAVIX,CL=F" />
          </div>
          <div>
            <label className="text-[11px] text-terminal-muted block mb-1">Horizon</label>
            <select value={horizon} onChange={(e) => setHorizon(e.target.value)} className="bq-input w-full font-num">
              {HORIZONS.map((h) => <option key={h} value={h}>{h}</option>)}
            </select>
          </div>
          <div>
            <label className="text-[11px] text-terminal-muted block mb-1">IC / Lags (p,q)</label>
            <div className="flex gap-1">
              <select value={ic} onChange={(e) => setIc(e.target.value)} className="bq-input w-full">
                <option value="aic">AIC</option>
                <option value="bic">BIC</option>
              </select>
              <input type="number" min="1" max="5" value={maxP} onChange={(e) => setMaxP(Number(e.target.value))} className="bq-input w-12 font-num" title="Max p" />
              <input type="number" min="1" max="5" value={maxQ} onChange={(e) => setMaxQ(Number(e.target.value))} className="bq-input w-12 font-num" title="Max q" />
            </div>
          </div>
          <div>
            <label className="text-[11px] text-terminal-muted block mb-1">Forecast Days</label>
            <input type="number" min="3" max="30" value={forecastSteps} onChange={(e) => setForecastSteps(Number(e.target.value))} className="bq-input w-full font-num" />
          </div>
          <button onClick={run} disabled={loading} className="bq-btn-primary inline-flex items-center justify-center gap-1.5 h-[34px]">
            <Play className="w-3.5 h-3.5" /> {loading ? 'Fitting...' : 'Estimate ARDL'}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="text-terminal-muted">Load regional macro vars:</span>
          {['IN', 'US', 'GB', 'EU', 'JP', 'HK', 'SG'].map((c) => (
            <button key={c} onClick={() => loadRegionalMacros(c)} className="bq-btn-ghost py-0.5 px-2 text-[11px]">
              {c}
            </button>
          ))}
        </div>
      </div>

      {data?.warnings?.length > 0 && (
        <div className="bq-card p-3 border-amber-500/40 text-xs text-terminal-warn flex items-start gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <div>{data.warnings.join(' | ')}</div>
        </div>
      )}
      {error && <div className="bq-card p-4 text-sm text-terminal-loss">{error}</div>}
      {loading && <SkeletonCard className="h-44" />}

      {data && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
            <MetricCard label="Selected Order" value={`ARDL(${data.selected_order.p},${data.selected_order.q})`} sub={`By ${data.selected_order.criterion} (n=${data.n_obs})`} />
            <MetricCard label="Adjusted R²" value={data.fit_stats.adj_r2.toFixed(4)} sub={`DW: ${data.fit_stats.durbin_watson}`} />
            <MetricCard
              label="Bounds F-Stat"
              value={data.bounds_test?.available ? String(data.bounds_test.f_stat) : 'N/A'}
              sub={data.bounds_test?.available ? `5%: [${data.bounds_test.bounds_5pct.I0}, ${data.bounds_test.bounds_5pct.I1}]` : ''}
              valueClass={data.bounds_test?.cointegrated_5pct === true ? 'text-terminal-gain' : data.bounds_test?.cointegrated_5pct === false ? 'text-terminal-loss' : 'text-terminal-warn'}
            />
            <MetricCard
              label="Error Corr (ECT)"
              value={data.bounds_test?.ect_coeff != null ? data.bounds_test.ect_coeff.toFixed(4) : 'N/A'}
              sub={`p = ${data.bounds_test?.ect_p_value ?? 'N/A'}`}
              valueClass={data.bounds_test?.ect_coeff < 0 ? 'text-terminal-gain' : 'text-terminal-warn'}
            />
            <MetricCard label="AIC" value={data.fit_stats.aic.toFixed(1)} sub={`BIC: ${data.fit_stats.bic.toFixed(1)}`} />
            <MetricCard label="Window" value={data.start_date} sub={`→ ${data.end_date}`} />
          </div>

          {/* Plain-English interpretation */}
          <div className="bq-card p-4 border-l-4 border-l-terminal-accent">
            <div className="text-[11px] uppercase tracking-wider text-terminal-accent font-semibold mb-1">
              Plain-English Interpretation
            </div>
            <p className="text-sm leading-relaxed text-terminal-text/95">{data.interpretation}</p>
          </div>

          {/* Actual vs Fitted + Forecast */}
          <PlotlyChart
            title={`${data.dependent}: Actual vs Fitted & ${data.forecast.dates.length}-Day Forecast (95% CI)`}
            subtitle={`Bounds Verdict: ${data.bounds_test?.verdict || 'N/A'}`}
            height={360}
            filename={`${data.dependent}_ardl_forecast`}
            data={[
              { type: 'scatter', mode: 'lines', x: data.actual_vs_fitted.dates, y: data.actual_vs_fitted.actual, name: 'Actual', line: { color: '#E6EDF7', width: 1.6 } },
              { type: 'scatter', mode: 'lines', x: data.actual_vs_fitted.dates, y: data.actual_vs_fitted.fitted, name: 'ARDL Fitted', line: { color: '#3B82F6', dash: 'dot', width: 1.8 } },
              { type: 'scatter', mode: 'lines', x: data.forecast.dates, y: data.forecast.upper_95, name: '95% Upper', line: { width: 0 }, showlegend: false },
              { type: 'scatter', mode: 'lines', x: data.forecast.dates, y: data.forecast.lower_95, name: '95% CI', fill: 'tonexty', fillcolor: 'rgba(139,92,246,0.2)', line: { width: 0 } },
              { type: 'scatter', mode: 'lines+markers', x: data.forecast.dates, y: data.forecast.mean, name: 'Forecast', line: { color: '#8B5CF6', width: 2.2 }, marker: { size: 4 } },
            ]}
            layout={{ yaxis: { title: 'Price Level' } }}
          />

          <div className="grid lg:grid-cols-2 gap-4">
            {/* CUSUM Stability Plot */}
            <PlotlyChart
              title="CUSUM Parameter Stability Test"
              subtitle="Line staying inside ±5% critical bands indicates stable coefficients"
              height={260}
              filename={`${data.dependent}_cusum`}
              data={[
                { type: 'scatter', mode: 'lines', x: data.cusum_plot.dates, y: data.cusum_plot.cusum, name: 'CUSUM', line: { color: '#00C48C', width: 2 } },
                { type: 'scatter', mode: 'lines', x: data.cusum_plot.dates, y: data.cusum_plot.upper, name: '+5% Band', line: { color: '#FF4D5E', dash: 'dash', width: 1.2 } },
                { type: 'scatter', mode: 'lines', x: data.cusum_plot.dates, y: data.cusum_plot.lower, name: '-5% Band', line: { color: '#FF4D5E', dash: 'dash', width: 1.2 } },
              ]}
            />

            {/* Diagnostics Cards */}
            <div className="bq-card p-4 space-y-2.5">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-terminal-muted">
                Residual Diagnostics (5% Level)
              </h4>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {Object.values(data.diagnostics || {}).map((d: any) => (
                  <div key={d.test} className="p-3 rounded-lg bg-terminal-bg border border-terminal-border">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-semibold truncate">{d.test}</span>
                      <Badge variant={d.pass_5pct ? 'gain' : 'warn'}>{d.pass_5pct ? 'PASS' : 'FLAG'}</Badge>
                    </div>
                    <div className="font-num text-xs mt-1 text-terminal-muted">
                      stat = {d.stat} · p = {d.p_value}
                    </div>
                    <div className="text-[11px] text-terminal-muted mt-0.5">{d.note}</div>
                  </div>
                ))}
              </div>
              <div className="pt-2 border-t border-terminal-border">
                <div className="text-[11px] font-semibold text-terminal-muted mb-1">Stationarity Pre-Checks (ADF + KPSS)</div>
                <div className="flex flex-wrap gap-1.5">
                  {(data.stationarity || []).map((st: any) => (
                    <Badge key={st.variable} variant={st.level?.order_hint === 'I(0)' ? 'gain' : 'accent'}>
                      {st.variable}: {st.level?.order_hint} → Δ {st.first_diff?.order_hint}
                    </Badge>
                  ))}
                </div>
              </div>
            </div>
          </div>

          <div className="grid lg:grid-cols-2 gap-4">
            <DataTable data={data.long_run_coefficients} columns={lrCols} title="Long-Run Multipliers" csvFilename="ardl_long_run.csv" />
            <DataTable data={data.short_run_coefficients} columns={srCols} title="Short-Run ARDL Coefficients" csvFilename="ardl_short_run.csv" />
          </div>
        </>
      )}
    </div>
  );
};
