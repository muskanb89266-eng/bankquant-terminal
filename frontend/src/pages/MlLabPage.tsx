import React, { useMemo, useState } from 'react';
import { Play } from 'lucide-react';
import { ColumnDef } from '@tanstack/react-table';
import { api } from '../lib/api';
import { useTerminal } from '../context/TerminalContext';
import { Badge, ExplainButton, MetricCard, SkeletonCard } from '../components/common/Common';
import { PlotlyChart } from '../components/charts/PlotlyChart';
import { DataTable } from '../components/common/DataTable';

export const MlLabPage: React.FC = () => {
  const { activeSymbol, basket, horizon, setHorizon } = useTerminal();

  const [symbol, setSymbol] = useState(activeSymbol || 'JPM');
  const [targetHorizon, setTargetHorizon] = useState(1);
  const [includeSent, setIncludeSent] = useState(false);
  const [includeFund, setIncludeFund] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [mlData, setMlData] = useState<any>(null);
  const [garchData, setGarchData] = useState<any>(null);
  const [varData, setVarData] = useState<any>(null);
  const [shapData, setShapData] = useState<any>(null);

  const runAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [ml, garch, sh] = await Promise.all([
        api.runMl({
          symbol,
          horizon,
          target_horizon: targetHorizon,
          n_splits: 5,
          include_sentiment: includeSent,
          include_fundamentals: includeFund,
        }),
        api.runGarch({ symbol, horizon, forecast_days: 10 }),
        api.runShap({
          symbol,
          horizon,
          target_horizon: targetHorizon,
          include_sentiment: includeSent,
          include_fundamentals: includeFund,
        }),
      ]);
      setMlData(ml);
      setGarchData(garch);
      setShapData(sh);

      if (basket.length >= 2) {
        const vv = await api.runVarVecm({ symbols: basket.slice(0, 5), horizon, max_lags: 5, irf_steps: 10 });
        setVarData(vv);
      }
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const lbCols = useMemo<ColumnDef<any, any>[]>(
    () => [
      { header: 'Model', accessorKey: 'model', cell: ({ getValue }) => <span className="font-semibold">{String(getValue())}</span> },
      { header: 'Accuracy %', accessorKey: 'accuracy_pct', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}%</span> },
      { header: 'Precision %', accessorKey: 'precision_pct', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}%</span> },
      { header: 'Recall %', accessorKey: 'recall_pct', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}%</span> },
      { header: 'F1 %', accessorKey: 'f1_pct', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}%</span> },
      { header: 'ROC-AUC', accessorKey: 'roc_auc', cell: ({ getValue }) => <Badge variant={Number(getValue()) >= 0.53 ? 'gain' : Number(getValue()) < 0.49 ? 'loss' : 'muted'}>{Number(getValue()).toFixed(3)}</Badge> },
      { header: 'OOS N', accessorKey: 'n_oos', cell: ({ getValue }) => <span className="font-num text-terminal-muted">{String(getValue())}</span> },
    ],
    []
  );

  const grangerCols = useMemo<ColumnDef<any, any>[]>(
    () => [
      { header: 'Cause', accessorKey: 'causing', cell: ({ getValue }) => <span className="font-num font-semibold">{String(getValue())}</span> },
      { header: '→ Effect', accessorKey: 'caused', cell: ({ getValue }) => <span className="font-num">{String(getValue())}</span> },
      { header: 'F-Stat', accessorKey: 'f_stat', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(3)}</span> },
      { header: 'p-Value', accessorKey: 'p_value', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(4)}</span> },
      { header: 'Granger 5%', accessorKey: 'significant_5pct', cell: ({ getValue }) => <Badge variant={getValue() ? 'ml' : 'muted'}>{getValue() ? 'YES' : 'NO'}</Badge> },
    ],
    []
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">ML, VAR, VECM & GARCH Lab</h1>
          <p className="text-xs text-terminal-muted mt-0.5">
            Chronological TimeSeriesSplit CV · SHAP Explainability · Granger Causality · Johansen VECM · GARCH(1,1)
          </p>
        </div>
        <ExplainButton moduleKey="ml_lab" />
      </div>

      <div className="bq-card p-4 flex flex-wrap items-end gap-3">
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Target Bank</label>
          <input value={symbol} onChange={(e) => setSymbol(e.target.value.toUpperCase())} className="bq-input w-36 font-num" />
        </div>
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">History</label>
          <select value={horizon} onChange={(e) => setHorizon(e.target.value)} className="bq-input font-num">
            {['1Y', '2Y', '3Y', '5Y', '7Y', '10Y'].map((h) => <option key={h} value={h}>{h}</option>)}
          </select>
        </div>
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Forecast Step</label>
          <select value={targetHorizon} onChange={(e) => setTargetHorizon(Number(e.target.value))} className="bq-input">
            <option value={1}>Next Day (1d)</option>
            <option value={5}>Next Week (5d)</option>
          </select>
        </div>
        <label className="inline-flex items-center gap-1.5 text-xs mb-2 cursor-pointer">
          <input type="checkbox" checked={includeSent} onChange={(e) => setIncludeSent(e.target.checked)} />
          <span>Sentiment feature</span>
        </label>
        <label className="inline-flex items-center gap-1.5 text-xs mb-2 cursor-pointer">
          <input type="checkbox" checked={includeFund} onChange={(e) => setIncludeFund(e.target.checked)} />
          <span>Health Score feature</span>
        </label>
        <button onClick={runAll} disabled={loading} className="bq-btn-primary inline-flex items-center gap-1.5 ml-auto">
          <Play className="w-3.5 h-3.5" /> {loading ? 'Training...' : 'Run ML & Econ Suite'}
        </button>
      </div>

      {error && <div className="bq-card p-4 text-sm text-terminal-loss">{error}</div>}
      {loading && <SkeletonCard className="h-48" />}

      {mlData && (
        <>
          <div className="flex flex-wrap gap-2">
            <Badge variant="ml">{mlData.cv_scheme}</Badge>
            <Badge variant="muted">n = {mlData.n_obs} obs</Badge>
            <Badge variant="accent">Buy & Hold Return: {mlData.buy_and_hold_return_pct}%</Badge>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <MetricCard label="Best Classifier" value={mlData.best_model || 'N/A'} sub={`ROC-AUC: ${mlData.leaderboard?.[0]?.roc_auc}`} valueClass="text-terminal-ml text-base" />
            <MetricCard label="Ensemble P(UP)" value={`${(mlData.ensemble_prob_up * 100).toFixed(1)}%`} sub={mlData.ensemble_prob_up >= 0.5 ? 'Bullish tilt' : 'Bearish tilt'} valueClass={mlData.ensemble_prob_up >= 0.5 ? 'text-terminal-gain' : 'text-terminal-loss'} />
            <MetricCard label="GARCH Vol (Ann)" value={garchData ? `${garchData.current_vol_ann_pct}%` : 'N/A'} sub={garchData ? `Long-run: ${garchData.long_run_vol_ann_pct}%` : ''} />
            <MetricCard label="Johansen Coint Rank" value={varData ? String(varData.cointegration_rank_5pct) : 'N/A'} sub={varData ? `VAR lag p=${varData.var_lag}` : 'Need ≥2 banks'} />
          </div>

          <DataTable data={mlData.leaderboard} columns={lbCols} title="Classification Leaderboard (vs Naive Baseline)" csvFilename={`${symbol}_ml_leaderboard.csv`} />

          <div className="grid lg:grid-cols-2 gap-4">
            {/* Feature Importance */}
            <PlotlyChart
              title={`Feature Importance — ${mlData.best_model}`}
              subtitle="Top predictive inputs across chronological folds"
              height={310}
              filename={`${symbol}_feature_importance`}
              data={[
                {
                  type: 'bar',
                  orientation: 'h',
                  y: mlData.feature_importance.slice(0, 12).map((f: any) => f.feature).reverse(),
                  x: mlData.feature_importance.slice(0, 12).map((f: any) => f.importance).reverse(),
                  marker: { color: '#8B5CF6' },
                },
              ]}
              layout={{ margin: { l: 115, r: 20, t: 24, b: 36 }, xaxis: { title: 'Importance' } }}
            />

            {/* Confusion Matrix */}
            {mlData.confusion_matrix && (
              <PlotlyChart
                title={`Confusion Matrix — ${mlData.best_model}`}
                subtitle="Out-of-sample chronological predictions (0=DOWN, 1=UP)"
                height={310}
                filename={`${symbol}_confusion_matrix`}
                data={[
                  {
                    type: 'heatmap',
                    z: mlData.confusion_matrix,
                    x: ['Pred DOWN', 'Pred UP'],
                    y: ['Actual DOWN', 'Actual UP'],
                    colorscale: 'Blues',
                    text: mlData.confusion_matrix.map((r: number[]) => r.map(String)),
                    texttemplate: '%{text}',
                  },
                ]}
              />
            )}
          </div>

          {/* SHAP Explainability */}
          {shapData && (
            <div className="space-y-2">
              <div className="bq-card p-4 border-l-4 border-l-terminal-ml">
                <div className="flex items-center gap-2 mb-1">
                  <Badge variant="ml">{shapData.method}</Badge>
                  <span className="text-xs text-terminal-muted">As of {shapData.as_of_date}</span>
                </div>
                <p className="text-sm">{shapData.summary}</p>
              </div>
              <PlotlyChart
                title={`SHAP Feature Drivers — Why ${symbol} is Predicted ${shapData.prediction} (${shapData.prob_up_pct}%)`}
                subtitle={`Base rate: ${shapData.base_value_pct}%`}
                height={300}
                filename={`${symbol}_shap`}
                data={[
                  {
                    type: 'bar',
                    orientation: 'h',
                    y: shapData.contributions.slice(0, 10).map((c: any) => c.feature).reverse(),
                    x: shapData.contributions.slice(0, 10).map((c: any) => c.shap_value).reverse(),
                    marker: {
                      color: shapData.contributions
                        .slice(0, 10)
                        .map((c: any) => (c.shap_value >= 0 ? '#00C48C' : '#FF4D5E'))
                        .reverse(),
                    },
                  },
                ]}
                layout={{ margin: { l: 115, r: 20, t: 24, b: 36 }, xaxis: { title: 'SHAP Impact on P(UP)' } }}
              />
            </div>
          )}

          {/* GARCH(1,1) Volatility Forecast */}
          {garchData && (
            <PlotlyChart
              title={`GARCH(1,1) Conditional Volatility Forecast — ${symbol}`}
              subtitle={`${garchData.method} · α=${garchData.params.alpha} β=${garchData.params.beta} (persistence=${garchData.params.persistence})`}
              height={280}
              filename={`${symbol}_garch`}
              data={[
                { type: 'scatter', mode: 'lines', x: garchData.history.dates, y: garchData.history.vol_ann_pct, name: 'Historical Ann Vol %', line: { color: '#3B82F6', width: 1.6 } },
                { type: 'scatter', mode: 'lines+markers', x: garchData.forecast.dates, y: garchData.forecast.vol_ann_pct, name: 'Forecast Vol %', line: { color: '#FFB020', width: 2.2, dash: 'dot' } },
              ]}
              layout={{ yaxis: { title: 'Annualized Volatility (%)' } }}
            />
          )}

          {/* VAR / IRF / Granger */}
          {varData && (
            <div className="grid lg:grid-cols-2 gap-4">
              <PlotlyChart
                title={`VAR Impulse Response (Shock in ${varData.irf_shock_source})`}
                subtitle={`Selected lag p=${varData.var_lag} · AIC=${varData.var_aic}`}
                height={300}
                filename="var_irf"
                data={Object.entries(varData.irf_responses).map(([tgt, vals]: [string, any]) => ({
                  type: 'scatter',
                  mode: 'lines+markers',
                  x: varData.irf_steps,
                  y: vals,
                  name: tgt,
                }))}
                layout={{ xaxis: { title: 'Days After Shock' }, yaxis: { title: 'Response (% ret)' } }}
              />
              <DataTable data={varData.granger_causality} columns={grangerCols} title="Granger Causality Matrix" csvFilename="var_granger.csv" maxHeight="300px" />
            </div>
          )}
        </>
      )}
    </div>
  );
};
