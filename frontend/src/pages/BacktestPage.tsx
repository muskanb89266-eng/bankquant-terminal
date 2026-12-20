import React, { useMemo, useState } from 'react';
import { Play, Sparkles, AlertTriangle } from 'lucide-react';
import { ColumnDef } from '@tanstack/react-table';
import { api } from '../lib/api';
import { useTerminal } from '../context/TerminalContext';
import { formatPct, directionClass } from '../lib/format';
import { Badge, ExplainButton, MetricCard, SkeletonCard } from '../components/common/Common';
import { PlotlyChart } from '../components/charts/PlotlyChart';
import { DataTable } from '../components/common/DataTable';

const STRATEGIES = [
  { key: 'sma_crossover', label: 'SMA Crossover' },
  { key: 'ema_crossover', label: 'EMA Crossover' },
  { key: 'rsi_mean_reversion', label: 'RSI Mean-Reversion' },
  { key: 'macd', label: 'MACD Crossover' },
  { key: 'bollinger_breakout', label: 'Bollinger Breakout' },
  { key: 'momentum', label: 'Momentum' },
  { key: 'pairs_trading', label: 'Pairs Trading (z-score)' },
  { key: 'ml_signal', label: 'ML Signal (Walk-Forward)' },
];

export const BacktestPage: React.FC = () => {
  const { activeSymbol, basket, horizon, setHorizon } = useTerminal();

  const [symbol, setSymbol] = useState(activeSymbol || 'JPM');
  const [strategy, setStrategy] = useState('sma_crossover');
  const [pairSymbol, setPairSymbol] = useState(basket[1] || 'BAC');
  const [txCost, setTxCost] = useState('5');
  const [slippage, setSlippage] = useState('3');
  const [posSize, setPosSize] = useState('100');
  const [stopLoss, setStopLoss] = useState('');
  const [takeProfit, setTakeProfit] = useState('');
  const [loading, setLoading] = useState(false);
  const [optLoading, setOptLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<any>(null);
  const [optData, setOptData] = useState<any>(null);

  const run = () => {
    setLoading(true);
    setError(null);
    api
      .runBacktest({
        symbol,
        strategy,
        horizon,
        pair_symbol: strategy === 'pairs_trading' ? pairSymbol : null,
        tx_cost_bps: Number(txCost),
        slippage_bps: Number(slippage),
        position_size: Number(posSize) / 100,
        stop_loss_pct: stopLoss ? Number(stopLoss) : null,
        take_profit_pct: takeProfit ? Number(takeProfit) : null,
      })
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  const runOpt = () => {
    setOptLoading(true);
    setOptData(null);
    api
      .runBacktestOptimize({
        symbol,
        strategy,
        horizon,
        tx_cost_bps: Number(txCost),
        slippage_bps: Number(slippage),
      })
      .then(setOptData)
      .catch((e) => setError(e.message))
      .finally(() => setOptLoading(false));
  };

  const tradeCols = useMemo<ColumnDef<any, any>[]>(
    () => [
      { header: 'Entry', accessorKey: 'entry_date', cell: ({ getValue }) => <span className="font-num">{String(getValue())}</span> },
      { header: 'Exit', accessorKey: 'exit_date', cell: ({ getValue }) => <span className="font-num">{String(getValue())}</span> },
      { header: 'Dir', accessorKey: 'direction', cell: ({ getValue }) => <Badge variant={getValue() === 'LONG' ? 'gain' : 'loss'}>{String(getValue())}</Badge> },
      { header: 'Entry Px', accessorKey: 'entry_price', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}</span> },
      { header: 'Exit Px', accessorKey: 'exit_price', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}</span> },
      { header: 'Net Ret %', accessorKey: 'return_pct', cell: ({ getValue }) => <span className={`font-num ${directionClass(Number(getValue()))}`}>{formatPct(Number(getValue()))}</span> },
    ],
    []
  );

  const m = data?.metrics;
  const bh = data?.buy_and_hold;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">Algorithmic Trading & Backtesting</h1>
          <p className="text-xs text-terminal-muted mt-0.5">
            Strict NO look-ahead bias (signal at t → execution at t+1) · Costs, slippage, SL/TP & walk-forward OOS check
          </p>
        </div>
        <ExplainButton moduleKey="backtest" />
      </div>

      <div className="bq-card p-4 grid grid-cols-2 md:grid-cols-4 lg:grid-cols-9 gap-2.5 items-end">
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Bank</label>
          <input value={symbol} onChange={(e) => setSymbol(e.target.value.toUpperCase())} className="bq-input w-full font-num" />
        </div>
        <div className="col-span-2">
          <label className="text-[11px] text-terminal-muted block mb-1">Strategy</label>
          <select value={strategy} onChange={(e) => setStrategy(e.target.value)} className="bq-input w-full">
            {STRATEGIES.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}
          </select>
        </div>
        {strategy === 'pairs_trading' && (
          <div>
            <label className="text-[11px] text-terminal-muted block mb-1">Pair</label>
            <input value={pairSymbol} onChange={(e) => setPairSymbol(e.target.value.toUpperCase())} className="bq-input w-full font-num" />
          </div>
        )}
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Horizon</label>
          <select value={horizon} onChange={(e) => setHorizon(e.target.value)} className="bq-input w-full font-num">
            {['6M', '1Y', '2Y', '3Y', '5Y', '7Y', '10Y'].map((h) => <option key={h} value={h}>{h}</option>)}
          </select>
        </div>
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Fee / Slip (bps)</label>
          <div className="flex gap-1">
            <input value={txCost} onChange={(e) => setTxCost(e.target.value)} className="bq-input w-full font-num" title="Transaction cost bps" />
            <input value={slippage} onChange={(e) => setSlippage(e.target.value)} className="bq-input w-full font-num" title="Slippage bps" />
          </div>
        </div>
        <div>
          <label className="text-[11px] text-terminal-muted block mb-1">Size % / SL / TP</label>
          <div className="flex gap-1">
            <input value={posSize} onChange={(e) => setPosSize(e.target.value)} className="bq-input w-full font-num" title="Position size %" />
            <input value={stopLoss} onChange={(e) => setStopLoss(e.target.value)} placeholder="SL" className="bq-input w-full font-num" title="Stop loss %" />
            <input value={takeProfit} onChange={(e) => setTakeProfit(e.target.value)} placeholder="TP" className="bq-input w-full font-num" title="Take profit %" />
          </div>
        </div>
        <button onClick={run} disabled={loading} className="bq-btn-primary inline-flex items-center justify-center gap-1 h-[34px]">
          <Play className="w-3.5 h-3.5" /> {loading ? '...' : 'Run'}
        </button>
        <button onClick={runOpt} disabled={optLoading || strategy === 'pairs_trading' || strategy === 'ml_signal'} className="bq-btn-ghost inline-flex items-center justify-center gap-1 h-[34px] text-xs">
          <Sparkles className="w-3.5 h-3.5 text-terminal-ml" /> {optLoading ? '...' : 'Optimize'}
        </button>
      </div>

      {error && <div className="bq-card p-4 text-sm text-terminal-loss">{error}</div>}
      {loading && <SkeletonCard className="h-44" />}

      {data && m && (
        <>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <Badge variant="gain">NO LOOK-AHEAD VERIFIED (t → t+1)</Badge>
            <Badge variant="muted">n = {data.n_obs} bars ({data.start_date} → {data.end_date})</Badge>
            <Badge variant="accent">Costs: {data.costs.tx_cost_bps} bps fee + {data.costs.slippage_bps} bps slip</Badge>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
            <MetricCard label="Strategy Return" value={formatPct(m.total_return_pct)} valueClass={directionClass(m.total_return_pct)} sub={`B&H: ${formatPct(bh.total_return_pct)}`} />
            <MetricCard label="CAGR" value={formatPct(m.cagr_pct)} valueClass={directionClass(m.cagr_pct)} sub={`B&H: ${formatPct(bh.cagr_pct)}`} />
            <MetricCard label="Sharpe / Sortino" value={m.sharpe.toFixed(2)} sub={`Sortino: ${m.sortino.toFixed(2)} | B&H: ${bh.sharpe.toFixed(2)}`} valueClass={directionClass(m.sharpe)} />
            <MetricCard label="Max Drawdown" value={`${m.max_drawdown_pct.toFixed(2)}%`} valueClass="text-terminal-loss" sub={`Calmar: ${m.calmar.toFixed(2)}`} />
            <MetricCard label="Win Rate" value={`${m.win_rate_pct.toFixed(1)}%`} sub={`Profit Factor: ${m.profit_factor}`} />
            <MetricCard label="Trades / OOS Sharpe" value={String(m.trade_count)} sub={`OOS Sharpe: ${data.walk_forward.out_of_sample.sharpe.toFixed(2)}`} />
          </div>

          <div className="grid lg:grid-cols-2 gap-4">
            <PlotlyChart
              title={`Equity Curve: ${data.symbol} — ${STRATEGIES.find((s) => s.key === data.strategy)?.label}`}
              subtitle="Initial Capital = 100,000 (net of fees & slippage)"
              height={320}
              filename={`${data.symbol}_bt_equity`}
              data={[
                { type: 'scatter', mode: 'lines', x: data.equity_curve.dates, y: data.equity_curve.strategy, name: 'Strategy', line: { color: '#00C48C', width: 2.1 } },
                { type: 'scatter', mode: 'lines', x: data.equity_curve.dates, y: data.equity_curve.buy_and_hold, name: 'Buy & Hold', line: { color: '#8FA3BF', dash: 'dot', width: 1.6 } },
              ]}
              layout={{ yaxis: { title: 'Equity' } }}
            />
            <PlotlyChart
              title="Underwater Drawdown Curve (%)"
              subtitle={`Walk-forward split at ${data.walk_forward.split_date}`}
              height={320}
              filename={`${data.symbol}_bt_drawdown`}
              data={[
                { type: 'scatter', mode: 'lines', x: data.equity_curve.dates, y: data.equity_curve.drawdown_pct, name: 'Strategy DD %', fill: 'tozeroy', fillcolor: 'rgba(255,77,94,0.22)', line: { color: '#FF4D5E', width: 1.5 } },
                { type: 'scatter', mode: 'lines', x: data.equity_curve.dates, y: data.equity_curve.bh_drawdown_pct, name: 'B&H DD %', line: { color: '#8FA3BF', dash: 'dot', width: 1.2 } },
              ]}
              layout={{ yaxis: { title: 'Drawdown (%)' } }}
            />
          </div>

          {data.monthly_returns?.years?.length > 0 && (
            <PlotlyChart
              title="Monthly Returns Heatmap (%)"
              subtitle="Compounded strategy returns by calendar month"
              height={240}
              filename={`${data.symbol}_bt_monthly`}
              data={[
                {
                  type: 'heatmap',
                  z: data.monthly_returns.matrix,
                  x: data.monthly_returns.months,
                  y: data.monthly_returns.years.map(String),
                  colorscale: 'RdYlGn',
                  zmid: 0,
                  text: data.monthly_returns.matrix.map((row: (number | null)[]) => row.map((v) => (v != null ? `${v.toFixed(1)}%` : ''))),
                  texttemplate: '%{text}',
                },
              ]}
            />
          )}

          {optData && (
            <div className="bq-card p-4 space-y-2 border-purple-500/40">
              <div className="flex items-center gap-2">
                {optData.overfit_warning && <AlertTriangle className="w-4 h-4 text-terminal-warn" />}
                <span className="text-xs font-semibold text-terminal-ml uppercase">Parameter Optimization (IS 70% vs OOS 30%)</span>
                <Badge variant={optData.overfit_warning ? 'warn' : 'gain'}>
                  {optData.overfit_warning ? 'OVERFIT RISK' : 'STABLE'}
                </Badge>
              </div>
              <p className="text-xs text-terminal-muted">{optData.message}</p>
              <div className="overflow-x-auto">
                <table className="w-full text-xs font-num">
                  <thead>
                    <tr className="text-terminal-muted border-b border-terminal-border">
                      <th className="py-1.5 text-left">Params</th>
                      <th className="py-1.5 text-right">IS Sharpe</th>
                      <th className="py-1.5 text-right">IS Ret %</th>
                      <th className="py-1.5 text-right">OOS Sharpe</th>
                      <th className="py-1.5 text-right">OOS Ret %</th>
                      <th className="py-1.5 text-right">Overfit Gap</th>
                    </tr>
                  </thead>
                  <tbody>
                    {optData.results.slice(0, 8).map((r: any, idx: number) => (
                      <tr key={idx} className="border-b border-terminal-border/40">
                        <td className="py-1">{JSON.stringify(r.params)}</td>
                        <td className="py-1 text-right">{r.is_sharpe}</td>
                        <td className="py-1 text-right">{formatPct(r.is_return_pct)}</td>
                        <td className="py-1 text-right">{r.oos_sharpe}</td>
                        <td className="py-1 text-right">{formatPct(r.oos_return_pct)}</td>
                        <td className={`py-1 text-right ${r.overfit_gap > 0.7 ? 'text-terminal-warn' : ''}`}>{r.overfit_gap}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <DataTable data={data.trades} columns={tradeCols} title="Trade Log" csvFilename={`${data.symbol}_trades.csv`} />
        </>
      )}
    </div>
  );
};
