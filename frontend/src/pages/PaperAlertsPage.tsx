import React, { useEffect, useMemo, useState } from 'react';
import { Wallet, Bell, Trash2, RefreshCw, Plus } from 'lucide-react';
import { ColumnDef } from '@tanstack/react-table';
import { api } from '../lib/api';
import { useTerminal } from '../context/TerminalContext';
import { formatCurrency, formatPct, directionClass } from '../lib/format';
import { Badge, ExplainButton, MetricCard } from '../components/common/Common';
import { PlotlyChart } from '../components/charts/PlotlyChart';
import { DataTable } from '../components/common/DataTable';

export const PaperAlertsPage: React.FC = () => {
  const { activeSymbol } = useTerminal();

  const [paper, setPaper] = useState<any>(null);
  const [symbol, setSymbol] = useState(activeSymbol || 'JPM');
  const [side, setSide] = useState<'BUY' | 'SELL'>('BUY');
  const [qty, setQty] = useState('10');
  const [tradeMsg, setTradeMsg] = useState<string | null>(null);

  const [alerts, setAlerts] = useState<any[]>([]);
  const [alertSym, setAlertSym] = useState(activeSymbol || 'JPM');
  const [alertCond, setAlertCond] = useState('price_above');
  const [alertThr, setAlertThr] = useState('');
  const [alertNote, setAlertNote] = useState('');

  const loadPaper = () => api.getPaper().then(setPaper).catch(() => {});
  const loadAlerts = () => api.listAlerts().then((r) => setAlerts(r.alerts || [])).catch(() => {});

  useEffect(() => {
    loadPaper();
    loadAlerts();
  }, []);

  const submitTrade = async () => {
    setTradeMsg(null);
    try {
      const updated = await api.paperTrade({ symbol, side, quantity: Number(qty) });
      setPaper(updated);
      setTradeMsg(`${side} ${qty} ${symbol} executed against latest quote.`);
    } catch (e: any) {
      setTradeMsg(`Error: ${e.message}`);
    }
  };

  const resetPaper = async () => {
    const updated = await api.paperReset(100000);
    setPaper(updated);
    setTradeMsg('Paper portfolio reset to $100,000.');
  };

  const createAlert = async () => {
    if (!alertThr) return;
    const res = await api.addAlert({
      symbol: alertSym,
      condition: alertCond,
      threshold: Number(alertThr),
      note: alertNote,
    });
    setAlerts(res.alerts || []);
    setAlertThr('');
    setAlertNote('');
  };

  const removeAlert = async (id: string) => {
    const res = await api.deleteAlert(id);
    setAlerts(res.alerts || []);
  };

  const evalAlerts = async () => {
    const res = await api.evaluateAlerts();
    setAlerts(res.alerts || []);
  };

  const posCols = useMemo<ColumnDef<any, any>[]>(
    () => [
      { header: 'Bank', accessorKey: 'symbol', cell: ({ getValue }) => <span className="font-num font-semibold">{String(getValue())}</span> },
      { header: 'Qty', accessorKey: 'qty', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}</span> },
      { header: 'Avg Cost', accessorKey: 'avg_cost', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}</span> },
      { header: 'Last Price', accessorKey: 'current_price', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}</span> },
      { header: 'Mkt Value', accessorKey: 'market_value', cell: ({ getValue }) => <span className="font-num">{Number(getValue()).toFixed(2)}</span> },
      { header: 'Unreal P&L', accessorKey: 'unrealized_pnl', cell: ({ getValue }) => <span className={`font-num ${directionClass(Number(getValue()))}`}>{Number(getValue()) >= 0 ? '+' : ''}{Number(getValue()).toFixed(2)}</span> },
      { header: 'P&L %', accessorKey: 'unrealized_pnl_pct', cell: ({ getValue }) => <span className={`font-num ${directionClass(Number(getValue()))}`}>{formatPct(Number(getValue()))}</span> },
    ],
    []
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">Paper Trading & Alerts</h1>
          <p className="text-xs text-terminal-muted mt-0.5">
            Virtual capital execution against live/cached bank quotes · Automated price & % change alerts
          </p>
        </div>
        <ExplainButton moduleKey="paper_alerts" />
      </div>

      {/* Paper Portfolio KPIs */}
      {paper && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <MetricCard label="Total Equity" value={formatCurrency(paper.total_equity, paper.base_currency || 'USD')} sub={`Initial: ${formatCurrency(paper.initial_capital, paper.base_currency || 'USD')}`} />
            <MetricCard label="Available Cash" value={formatCurrency(paper.cash, paper.base_currency || 'USD')} />
            <MetricCard label="Market Value" value={formatCurrency(paper.market_value, paper.base_currency || 'USD')} />
            <MetricCard label="Total P&L" value={formatPct(paper.total_pnl_pct)} sub={`${paper.total_pnl >= 0 ? '+' : ''}${paper.total_pnl}`} valueClass={directionClass(paper.total_pnl)} />
          </div>

          <div className="bq-card p-4 flex flex-wrap items-end gap-3">
            <div>
              <label className="text-[11px] text-terminal-muted block mb-1">Bank Ticker</label>
              <input value={symbol} onChange={(e) => setSymbol(e.target.value.toUpperCase())} className="bq-input w-36 font-num" />
            </div>
            <div>
              <label className="text-[11px] text-terminal-muted block mb-1">Side</label>
              <select value={side} onChange={(e) => setSide(e.target.value as any)} className="bq-input">
                <option value="BUY">BUY</option>
                <option value="SELL">SELL</option>
              </select>
            </div>
            <div>
              <label className="text-[11px] text-terminal-muted block mb-1">Quantity</label>
              <input type="number" min="0.1" step="1" value={qty} onChange={(e) => setQty(e.target.value)} className="bq-input w-24 font-num" />
            </div>
            <button onClick={submitTrade} className="bq-btn-primary inline-flex items-center gap-1.5 h-[34px]">
              <Wallet className="w-3.5 h-3.5" /> Execute Paper Order
            </button>
            <button onClick={loadPaper} className="bq-btn-ghost inline-flex items-center gap-1 h-[34px]">
              <RefreshCw className="w-3.5 h-3.5" /> Refresh Quotes
            </button>
            <button onClick={resetPaper} className="bq-btn-ghost h-[34px] text-xs ml-auto text-terminal-muted">
              Reset ($100k)
            </button>
          </div>
          {tradeMsg && <div className="text-xs text-terminal-accent">{tradeMsg}</div>}

          <div className="grid lg:grid-cols-2 gap-4">
            <DataTable data={paper.positions_view || []} columns={posCols} title="Open Positions" csvFilename="paper_positions.csv" />
            <PlotlyChart
              title="Paper Equity Curve"
              subtitle="Virtual portfolio valuation history"
              height={260}
              filename="paper_equity"
              data={[
                {
                  type: 'scatter',
                  mode: 'lines+markers',
                  x: (paper.equity_history || []).map((e: any) => String(e.timestamp).slice(0, 19).replace('T', ' ')),
                  y: (paper.equity_history || []).map((e: any) => e.equity),
                  name: 'Equity',
                  line: { color: '#00C48C', width: 2 },
                },
              ]}
              layout={{ xaxis: { type: 'category', title: 'Time (UTC)' }, yaxis: { title: 'Equity' } }}
            />
          </div>
        </>
      )}

      {/* Alerts Section */}
      <div className="bq-card p-4 space-y-3">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <h3 className="text-sm font-semibold flex items-center gap-2">
            <Bell className="w-4 h-4 text-terminal-warn" /> Price & Signal Alerts
          </h3>
          <button onClick={evalAlerts} className="bq-btn-ghost text-xs inline-flex items-center gap-1">
            <RefreshCw className="w-3 h-3" /> Check Alerts Now
          </button>
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <input value={alertSym} onChange={(e) => setAlertSym(e.target.value.toUpperCase())} placeholder="Ticker" className="bq-input w-28 font-num" />
          <select value={alertCond} onChange={(e) => setAlertCond(e.target.value)} className="bq-input">
            <option value="price_above">Price Above</option>
            <option value="price_below">Price Below</option>
            <option value="change_pct_above">Day Change % Above</option>
            <option value="change_pct_below">Day Change % Below</option>
          </select>
          <input type="number" step="0.1" value={alertThr} onChange={(e) => setAlertThr(e.target.value)} placeholder="Threshold" className="bq-input w-28 font-num" />
          <input value={alertNote} onChange={(e) => setAlertNote(e.target.value)} placeholder="Note (optional)" className="bq-input flex-1 min-w-[140px]" />
          <button onClick={createAlert} className="bq-btn-primary inline-flex items-center gap-1 h-[34px]">
            <Plus className="w-3.5 h-3.5" /> Add Alert
          </button>
        </div>

        <div className="space-y-1.5">
          {alerts.length === 0 ? (
            <div className="text-xs text-terminal-muted py-2">No alerts configured yet.</div>
          ) : (
            alerts.map((a) => (
              <div key={a.id} className="flex items-center justify-between px-3 py-2 rounded bg-terminal-bg border border-terminal-border text-xs gap-2">
                <div className="flex items-center gap-2 flex-wrap">
                  <Badge variant={a.triggered ? 'warn' : 'muted'}>{a.triggered ? 'TRIGGERED' : 'WATCHING'}</Badge>
                  <span className="font-num font-semibold">{a.symbol}</span>
                  <span className="text-terminal-muted">{a.condition.replace(/_/g, ' ')}</span>
                  <span className="font-num">{a.threshold}</span>
                  {a.last_value != null && <span className="text-terminal-muted font-num">(last: {a.last_value})</span>}
                  {a.note && <span className="text-terminal-muted">— {a.note}</span>}
                </div>
                <button onClick={() => removeAlert(a.id)} className="text-terminal-muted hover:text-terminal-loss">
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
