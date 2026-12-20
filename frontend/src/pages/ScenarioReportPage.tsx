import React, { useEffect, useState } from 'react';
import { Play, FileText, FileSpreadsheet, BookOpen, CheckCircle2, Loader2 } from 'lucide-react';
import { api } from '../lib/api';
import { useTerminal } from '../context/TerminalContext';
import { formatPct, directionClass } from '../lib/format';
import { Badge, ExplainButton } from '../components/common/Common';
import { PlotlyChart } from '../components/charts/PlotlyChart';

const ALL_HORIZONS = ['6M', '1Y', '2Y', '3Y', '5Y', '7Y', '10Y'];

export const ScenarioReportPage: React.FC = () => {
  const { basket, baseCurrency, alignMethod, useFxAdjusted, demoMode } = useTerminal();

  const [selectedHorizons, setSelectedHorizons] = useState<string[]>(['1Y', '5Y']);
  const [strategy, setStrategy] = useState('sma_crossover');
  const [jobId, setJobId] = useState<string | null>(null);
  const [job, setJob] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [demoResult, setDemoResult] = useState<any>(null);

  const toggleH = (h: string) => {
    setSelectedHorizons((prev) =>
      prev.includes(h) ? (prev.length > 1 ? prev.filter((x) => x !== h) : prev) : [...prev, h]
    );
  };

  const launchJob = async () => {
    setError(null);
    setDemoResult(null);
    try {
      const res = await api.startScenarioJob({
        symbols: basket,
        horizons: selectedHorizons,
        base_currency: baseCurrency,
        use_fx_adjusted: useFxAdjusted,
        align_method: alignMethod,
        strategy,
      });
      setJobId(res.job_id);
      setJob({ status: 'queued', progress: 0, message: 'Queued...' });
    } catch (e: any) {
      setError(e.message);
    }
  };

  // Poll async job progress
  useEffect(() => {
    if (!jobId) return;
    const id = window.setInterval(async () => {
      try {
        const j = await api.jobStatus(jobId);
        setJob(j);
        if (j.status === 'completed' || j.status === 'failed') {
          window.clearInterval(id);
        }
      } catch {
        window.clearInterval(id);
      }
    }, 1000);
    return () => window.clearInterval(id);
  }, [jobId]);

  // Load demo snapshot when Demo Mode enabled
  useEffect(() => {
    if (demoMode && !job?.result) {
      api.demoSnapshot().then((d) => {
        if (d?.examples?.cross_region) {
          setDemoResult(d.examples.cross_region);
        }
      }).catch(() => {});
    }
  }, [demoMode, job]);

  const activeResult = job?.result || demoResult;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">Multi-Scenario Comparison & Report Center</h1>
          <p className="text-xs text-terminal-muted mt-0.5">
            Run Portfolio Opt, ARDL, Backtest & ML across N banks × multiple horizons (async) · Export PDF, Excel & Cheat Sheet
          </p>
        </div>
        <div className="flex items-center gap-2">
          <a
            href="/api/scenario/cheat-sheet.pdf"
            target="_blank"
            rel="noreferrer"
            className="bq-btn-ghost inline-flex items-center gap-1.5 text-xs"
          >
            <BookOpen className="w-3.5 h-3.5 text-terminal-ml" />
            Cheat Sheet PDF
          </a>
          <ExplainButton moduleKey="scenario_report" />
        </div>
      </div>

      {/* Config */}
      <div className="bq-card p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1">
            <div className="text-[11px] uppercase tracking-wider text-terminal-muted font-semibold">
              Select Horizons to Compare
            </div>
            <div className="flex flex-wrap gap-1.5">
              {ALL_HORIZONS.map((h) => (
                <button
                  key={h}
                  onClick={() => toggleH(h)}
                  className={`px-3 py-1 rounded border text-xs font-num ${
                    selectedHorizons.includes(h)
                      ? 'bg-blue-500/20 border-terminal-accent text-terminal-accent'
                      : 'border-terminal-border text-terminal-muted'
                  }`}
                >
                  {h}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-end gap-2">
            <div>
              <label className="text-[11px] text-terminal-muted block mb-1">Backtest Strategy</label>
              <select value={strategy} onChange={(e) => setStrategy(e.target.value)} className="bq-input">
                <option value="sma_crossover">SMA Crossover</option>
                <option value="ema_crossover">EMA Crossover</option>
                <option value="rsi_mean_reversion">RSI Mean-Reversion</option>
                <option value="macd">MACD</option>
                <option value="momentum">Momentum</option>
              </select>
            </div>
            <button onClick={launchJob} disabled={job?.status === 'running' || basket.length < 2} className="bq-btn-primary inline-flex items-center gap-1.5 h-[34px]">
              <Play className="w-3.5 h-3.5" /> Run Multi-Horizon
            </button>
          </div>
        </div>
        <div className="text-[11px] text-terminal-muted">
          Active basket: <span className="font-num text-terminal-text">{basket.join(', ')}</span> · Base Currency: <b className="font-num">{baseCurrency}</b>
        </div>
      </div>

      {/* Progress Bar */}
      {job && (
        <div className="bq-card p-4 space-y-2">
          <div className="flex items-center justify-between text-xs">
            <span className="inline-flex items-center gap-2 font-semibold">
              {job.status === 'completed' ? (
                <CheckCircle2 className="w-4 h-4 text-terminal-gain" />
              ) : (
                <Loader2 className="w-4 h-4 animate-spin text-terminal-accent" />
              )}
              Job {jobId} — {job.status.toUpperCase()}
            </span>
            <span className="font-num">{job.progress}%</span>
          </div>
          <div className="w-full h-2 rounded-full bg-terminal-bg overflow-hidden">
            <div className="h-full bg-terminal-accent transition-all duration-300" style={{ width: `${job.progress}%` }} />
          </div>
          <div className="text-[11px] text-terminal-muted">{job.message}</div>
          {job.status === 'completed' && (
            <div className="flex flex-wrap gap-2 pt-2">
              <a href={`/api/scenario/jobs/${jobId}/report.pdf`} className="bq-btn-primary inline-flex items-center gap-1.5 text-xs">
                <FileText className="w-3.5 h-3.5" /> Download Full PDF Report
              </a>
              <a href={`/api/scenario/jobs/${jobId}/report.xlsx`} className="bq-btn-ghost inline-flex items-center gap-1.5 text-xs">
                <FileSpreadsheet className="w-3.5 h-3.5 text-terminal-gain" /> Download Excel Tables (.xlsx)
              </a>
            </div>
          )}
        </div>
      )}

      {error && <div className="bq-card p-4 text-sm text-terminal-loss">{error}</div>}

      {/* Side-by-Side Results */}
      {activeResult && (
        <div className="space-y-4">
          <div className="bq-card p-4 border-l-4 border-l-terminal-gain space-y-1">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold uppercase text-terminal-gain">Executive Summary</span>
              {!job?.result && demoMode && <Badge variant="warn">DEMO SNAPSHOT</Badge>}
            </div>
            <p className="text-sm leading-relaxed">{activeResult.executive_summary}</p>
          </div>

          {/* Optimal Weights Comparison Bar Chart */}
          <PlotlyChart
            title="Optimal Portfolio Weight Shift Across Horizons (Max Sharpe %)"
            subtitle={`Base Currency: ${activeResult.base_currency}`}
            height={330}
            filename="scenario_weights_shift"
            data={(activeResult.horizons || []).map((h: string, i: number) => {
              const palette = ['#3B82F6', '#8B5CF6', '#00C48C', '#FFB020', '#FF4D5E'];
              const wm = activeResult.horizons_data?.[h]?.portfolio?.weights || {};
              return {
                type: 'bar',
                name: h,
                x: activeResult.symbols,
                y: activeResult.symbols.map((s: string) => +(Number(wm[s] || 0) * 100).toFixed(2)),
                marker: { color: palette[i % palette.length] },
              };
            })}
            layout={{ barmode: 'group', yaxis: { title: 'Weight (%)' } }}
          />

          {/* Side-by-side matrix */}
          <div className="bq-card overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-terminal-panel2 border-b border-terminal-border">
                <tr>
                  <th className="px-4 py-2.5 text-left text-terminal-muted">Horizon</th>
                  <th className="px-4 py-2.5 text-right text-terminal-muted">Obs</th>
                  <th className="px-4 py-2.5 text-right text-terminal-muted">Exp Ret %</th>
                  <th className="px-4 py-2.5 text-right text-terminal-muted">Vol %</th>
                  <th className="px-4 py-2.5 text-right text-terminal-muted">Sharpe</th>
                  <th className="px-4 py-2.5 text-right text-terminal-muted">Max DD %</th>
                  <th className="px-4 py-2.5 text-right text-terminal-muted">ARDL F-Stat</th>
                  <th className="px-4 py-2.5 text-right text-terminal-muted">ARDL ECT</th>
                  <th className="px-4 py-2.5 text-right text-terminal-muted">BT Return %</th>
                  <th className="px-4 py-2.5 text-right text-terminal-muted">ML Best AUC</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-terminal-border/60 font-num">
                {(activeResult.horizons || []).map((h: string) => {
                  const hd = activeResult.horizons_data?.[h] || {};
                  const pm = hd.portfolio?.metrics || {};
                  const ab = hd.ardl?.bounds_test || {};
                  const bm = hd.backtest?.metrics || {};
                  const bestMl = hd.ml?.leaderboard?.[0];
                  return (
                    <tr key={h} className="hover:bg-terminal-panel2/40">
                      <td className="px-4 py-2.5 font-semibold text-terminal-accent">{h}</td>
                      <td className="px-4 py-2.5 text-right">{hd.portfolio?.n_obs ?? 'N/A'}</td>
                      <td className={`px-4 py-2.5 text-right ${directionClass(pm.expected_return_pct)}`}>{formatPct(pm.expected_return_pct)}</td>
                      <td className="px-4 py-2.5 text-right">{pm.volatility_pct != null ? `${pm.volatility_pct}%` : 'N/A'}</td>
                      <td className="px-4 py-2.5 text-right">{pm.sharpe ?? 'N/A'}</td>
                      <td className="px-4 py-2.5 text-right text-terminal-loss">{pm.max_drawdown_pct != null ? `${pm.max_drawdown_pct}%` : 'N/A'}</td>
                      <td className="px-4 py-2.5 text-right">{ab.f_stat ?? 'N/A'}</td>
                      <td className="px-4 py-2.5 text-right">{ab.ect_coeff ?? 'N/A'}</td>
                      <td className={`px-4 py-2.5 text-right ${directionClass(bm.total_return_pct)}`}>{formatPct(bm.total_return_pct)}</td>
                      <td className="px-4 py-2.5 text-right text-terminal-ml">{bestMl?.roc_auc ?? 'N/A'}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
