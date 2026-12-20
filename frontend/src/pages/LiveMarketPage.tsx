import React, { useEffect, useMemo, useRef, useState } from 'react';
import { RefreshCw, Plus, Radio, Clock } from 'lucide-react';
import { ColumnDef } from '@tanstack/react-table';
import { api, buildWsUrl } from '../lib/api';
import { useTerminal } from '../context/TerminalContext';
import {
  formatCompact,
  formatCurrency,
  formatPct,
  formatTimestamp,
  directionClass,
} from '../lib/format';
import { Badge, ExplainButton, MetricCard, SkeletonCard } from '../components/common/Common';
import { PlotlyChart } from '../components/charts/PlotlyChart';
import { DataTable } from '../components/common/DataTable';

export const LiveMarketPage: React.FC = () => {
  const {
    activeSymbol,
    setActiveSymbol,
    basket,
    addToBasket,
    setWsConnected,
    horizon,
    setHorizon,
    presets,
    applyPreset,
  } = useTerminal();

  const [quote, setQuote] = useState<any>(null);
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  const [flash, setFlash] = useState<'gain' | 'loss' | null>(null);
  const [candles, setCandles] = useState<any[]>([]);
  const [cacheMeta, setCacheMeta] = useState<any>(null);
  const [interval, setIntervalVal] = useState<string>('1d');
  const [loadingChart, setLoadingChart] = useState(false);
  const [chartError, setChartError] = useState<string | null>(null);
  const [watchlist, setWatchlist] = useState<any[]>([]);
  const [loadingWatchlist, setLoadingWatchlist] = useState(false);

  // Indicator toggles
  const [showSma, setShowSma] = useState(true);
  const [showEma, setShowEma] = useState(false);
  const [showBb, setShowBb] = useState(false);
  const [showRsi, setShowRsi] = useState(true);
  const [showMacd, setShowMacd] = useState(false);

  // 250ms UI throttle refs
  const lastPriceRef = useRef<number | null>(null);
  const pendingTickRef = useRef<any>(null);

  // Load initial quote + OHLCV
  const loadChart = (refresh = false) => {
    setLoadingChart(true);
    setChartError(null);
    api
      .ohlcv(activeSymbol, interval, horizon, refresh)
      .then((res) => {
        setCandles(res.candles || []);
        setCacheMeta(res.cache_meta || null);
      })
      .catch((err) => setChartError(err.message))
      .finally(() => setLoadingChart(false));
  };

  useEffect(() => {
    loadChart(false);
  }, [activeSymbol, interval, horizon]);

  // WebSocket live feed with ~250ms throttled rendering
  useEffect(() => {
    let ws: WebSocket | null = null;
    let alive = true;
    const throttleId = window.setInterval(() => {
      if (pendingTickRef.current && alive) {
        const msg = pendingTickRef.current;
        pendingTickRef.current = null;
        const q = msg.quote;
        if (q?.price !== null && q?.price !== undefined) {
          if (lastPriceRef.current !== null && q.price !== lastPriceRef.current) {
            setFlash(q.price > lastPriceRef.current ? 'gain' : 'loss');
            window.setTimeout(() => setFlash(null), 650);
          }
          lastPriceRef.current = q.price;
        }
        setQuote(q);
        setLatencyMs(msg.latency_ms ?? q?.latency_ms ?? null);
      }
    }, 250);

    try {
      ws = new WebSocket(buildWsUrl(activeSymbol));
      ws.onopen = () => {
        if (alive) setWsConnected(true);
      };
      ws.onmessage = (evt) => {
        try {
          const data = JSON.parse(evt.data);
          pendingTickRef.current = data;
        } catch {
          // ignore malformed frame
        }
      };
      ws.onclose = () => {
        if (alive) setWsConnected(false);
      };
      ws.onerror = () => {
        if (alive) setWsConnected(false);
      };
    } catch {
      setWsConnected(false);
    }

    // Immediate HTTP quote fetch so UI renders instantly while WS connects
    api
      .quote(activeSymbol)
      .then((q) => {
        if (alive) {
          setQuote(q);
          setLatencyMs(q.latency_ms ?? null);
          if (q?.price != null) lastPriceRef.current = q.price;
        }
      })
      .catch(() => {});

    return () => {
      alive = false;
      window.clearInterval(throttleId);
      setWsConnected(false);
      try {
        ws?.close();
      } catch {
        // ignore
      }
    };
  }, [activeSymbol, setWsConnected]);

  // Multi-region watchlist
  const loadWatchlist = (refresh = false) => {
    const defaultSyms = Array.from(
      new Set([...basket, 'HDFCBANK.NS', 'JPM', 'HSBA.L', '8306.T', '1398.HK', 'BNP.PA', 'D05.SI'])
    ).slice(0, 12);
    setLoadingWatchlist(true);
    api
      .watchlist(defaultSyms, refresh)
      .then((res) => setWatchlist(res.quotes || []))
      .catch(() => {})
      .finally(() => setLoadingWatchlist(false));
  };

  useEffect(() => {
    loadWatchlist(false);
  }, [basket.join(',')]);

  // Main candlestick chart traces
  const mainChartData = useMemo(() => {
    if (!candles.length) return [];
    const x = candles.map((c) => c.date);
    const traces: any[] = [
      {
        type: 'candlestick',
        x,
        open: candles.map((c) => c.open),
        high: candles.map((c) => c.high),
        low: candles.map((c) => c.low),
        close: candles.map((c) => c.close),
        name: activeSymbol,
        increasing: { line: { color: '#00C48C' } },
        decreasing: { line: { color: '#FF4D5E' } },
        yaxis: 'y',
      },
      {
        type: 'bar',
        x,
        y: candles.map((c) => c.volume),
        name: 'Volume',
        marker: { color: 'rgba(59,130,246,0.28)' },
        yaxis: 'y2',
      },
    ];
    if (showSma) {
      traces.push(
        {
          type: 'scatter',
          mode: 'lines',
          x,
          y: candles.map((c) => c.sma20),
          name: 'SMA 20',
          line: { color: '#FFB020', width: 1.4 },
          yaxis: 'y',
        },
        {
          type: 'scatter',
          mode: 'lines',
          x,
          y: candles.map((c) => c.sma50),
          name: 'SMA 50',
          line: { color: '#3B82F6', width: 1.4 },
          yaxis: 'y',
        }
      );
    }
    if (showEma) {
      traces.push(
        {
          type: 'scatter',
          mode: 'lines',
          x,
          y: candles.map((c) => c.ema12),
          name: 'EMA 12',
          line: { color: '#00C48C', width: 1.2, dash: 'dot' },
          yaxis: 'y',
        },
        {
          type: 'scatter',
          mode: 'lines',
          x,
          y: candles.map((c) => c.ema26),
          name: 'EMA 26',
          line: { color: '#8B5CF6', width: 1.2, dash: 'dot' },
          yaxis: 'y',
        }
      );
    }
    if (showBb) {
      traces.push(
        {
          type: 'scatter',
          mode: 'lines',
          x,
          y: candles.map((c) => c.bb_upper),
          name: 'BB Upper',
          line: { color: 'rgba(139,92,246,0.6)', width: 1, dash: 'dash' },
          yaxis: 'y',
        },
        {
          type: 'scatter',
          mode: 'lines',
          x,
          y: candles.map((c) => c.bb_lower),
          name: 'BB Lower',
          line: { color: 'rgba(139,92,246,0.6)', width: 1, dash: 'dash' },
          fill: 'tonexty',
          fillcolor: 'rgba(139,92,246,0.08)',
          yaxis: 'y',
        }
      );
    }
    return traces;
  }, [candles, activeSymbol, showSma, showEma, showBb]);

  const ccy = quote?.currency || 'USD';
  const loc = quote?.locale || 'en-US';

  const feedBadgeVariant =
    quote?.feed_status === 'LIVE'
      ? 'gain'
      : quote?.feed_status === 'MARKET CLOSED'
      ? 'muted'
      : 'warn';

  const watchlistColumns = useMemo<ColumnDef<any, any>[]>(
    () => [
      {
        header: 'Ticker',
        accessorKey: 'symbol',
        cell: ({ row }) => (
          <button
            onClick={() => setActiveSymbol(row.original.symbol)}
            className="flex items-center gap-1.5 font-num font-semibold text-terminal-accent hover:underline"
          >
            <span>{row.original.flag || '🌐'}</span>
            <span>{row.original.symbol}</span>
          </button>
        ),
      },
      {
        header: 'Bank',
        accessorKey: 'name',
        cell: ({ getValue }) => <span className="text-terminal-text/90 max-w-[160px] truncate block">{String(getValue() || '')}</span>,
      },
      {
        header: 'Exch',
        accessorKey: 'exchange',
        cell: ({ getValue }) => <Badge variant="muted">{String(getValue() || 'N/A')}</Badge>,
      },
      {
        header: 'Price',
        accessorKey: 'price',
        cell: ({ row }) => (
          <span className="font-num text-right block">
            {formatCurrency(row.original.price, row.original.currency || 'USD', row.original.locale || 'en-US')}
          </span>
        ),
      },
      {
        header: 'Change %',
        accessorKey: 'change_pct',
        cell: ({ getValue }) => {
          const v = getValue() as number | null;
          return <span className={`font-num text-right block ${directionClass(v)}`}>{formatPct(v)}</span>;
        },
      },
      {
        header: 'Volume',
        accessorKey: 'volume',
        cell: ({ row }) => (
          <span className="font-num text-right block text-terminal-muted">
            {formatCompact(row.original.volume, row.original.locale || 'en-US')}
          </span>
        ),
      },
      {
        header: 'Feed',
        accessorKey: 'feed_status',
        cell: ({ getValue }) => {
          const s = String(getValue() || 'DELAYED');
          return <Badge variant={s === 'LIVE' ? 'gain' : s === 'MARKET CLOSED' ? 'muted' : 'warn'}>{s}</Badge>;
        },
      },
    ],
    [setActiveSymbol]
  );

  return (
    <div className="space-y-4">
      {/* Header row */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-2xl">{quote?.flag || '🌐'}</span>
            <h1 className="text-xl font-bold tracking-tight font-num">{activeSymbol}</h1>
            <span className="text-sm text-terminal-muted">{quote?.name || ''}</span>
            <Badge variant="accent">{quote?.exchange || 'GLOBAL'}</Badge>
            <Badge variant="muted">{ccy}</Badge>
            <Badge variant={feedBadgeVariant}>
              <Radio className="w-3 h-3" />
              {quote?.feed_status || 'DELAYED'}
            </Badge>
            {latencyMs !== null && (
              <Badge variant="muted" className="font-num">
                {latencyMs.toFixed(0)} ms
              </Badge>
            )}
          </div>
          <div className="flex items-center gap-3 mt-1 text-[11px] text-terminal-muted flex-wrap">
            <span className="inline-flex items-center gap-1">
              <Clock className="w-3 h-3" />
              Cached at: <span className="font-num">{formatTimestamp(cacheMeta?.cached_at || quote?.cached_at)}</span>
            </span>
            <span>Source: {cacheMeta?.source || quote?.source || 'yfinance'}</span>
            <span>UI throttle: 250 ms (public feed max cadence)</span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => addToBasket(activeSymbol)}
            className="bq-btn-ghost inline-flex items-center gap-1.5 text-xs"
          >
            <Plus className="w-3.5 h-3.5" /> Add to Basket
          </button>
          <button
            onClick={() => {
              loadChart(true);
              loadWatchlist(true);
            }}
            className="bq-btn-primary inline-flex items-center gap-1.5 text-xs"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
          <ExplainButton moduleKey="live_market" />
        </div>
      </div>

      {/* KPI Row */}
      {!quote ? (
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
          {Array.from({ length: 6 }).map((_, i) => <SkeletonCard key={i} className="h-20" />)}
        </div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
          <MetricCard
            label="Last Price"
            value={formatCurrency(quote.price, ccy, loc)}
            sub={`Prev Close: ${formatCurrency(quote.previous_close, ccy, loc)}`}
            flash={flash}
          />
          <MetricCard
            label="Day Change"
            value={formatPct(quote.change_pct)}
            sub={`${quote.change != null ? (quote.change > 0 ? '+' : '') + quote.change.toFixed(2) : 'N/A'} ${ccy}`}
            valueClass={directionClass(quote.change_pct)}
            flash={flash}
          />
          <MetricCard
            label="Day High / Low"
            value={`${quote.day_high != null ? quote.day_high.toFixed(2) : 'N/A'}`}
            sub={`Low: ${quote.day_low != null ? quote.day_low.toFixed(2) : 'N/A'} ${ccy}`}
          />
          <MetricCard
            label="Bid / Ask"
            value={quote.bid != null ? `${quote.bid} / ${quote.ask}` : 'N/A'}
            sub="Public feeds omit L1 book"
            tooltip="Bid/Ask requires a broker/commercial feed configured in Settings."
          />
          <MetricCard
            label="Volume"
            value={formatCompact(quote.volume, loc)}
            sub={`Open: ${formatCurrency(quote.open, ccy, loc)}`}
          />
          <MetricCard
            label="Market Status"
            value={quote.market_status || 'CLOSED'}
            sub={`${quote.exchange || ''} · ${quote.region || ''}`}
            valueClass={quote.market_status === 'OPEN' ? 'text-terminal-gain' : 'text-terminal-muted'}
          />
        </div>
      )}

      {/* Chart Controls */}
      <div className="bq-card p-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] text-terminal-muted uppercase font-semibold mr-1">Interval:</span>
          {['5m', '15m', '1h', '1d', '1wk'].map((iv) => (
            <button
              key={iv}
              onClick={() => setIntervalVal(iv)}
              className={`px-2.5 py-1 rounded text-xs font-num border ${
                interval === iv
                  ? 'bg-blue-500/20 border-terminal-accent text-terminal-accent'
                  : 'border-terminal-border text-terminal-muted hover:text-terminal-text'
              }`}
            >
              {iv}
            </button>
          ))}
          {['1d', '1wk'].includes(interval) && (
            <>
              <span className="text-[11px] text-terminal-muted uppercase font-semibold ml-3 mr-1">Horizon:</span>
              {['1M', '1Q', '6M', '1Y', '2Y', '5Y', '10Y'].map((h) => (
                <button
                  key={h}
                  onClick={() => setHorizon(h)}
                  className={`px-2 py-1 rounded text-xs font-num border ${
                    horizon === h
                      ? 'bg-blue-500/20 border-terminal-accent text-terminal-accent'
                      : 'border-terminal-border text-terminal-muted hover:text-terminal-text'
                  }`}
                >
                  {h}
                </button>
              ))}
            </>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          {[
            { label: 'SMA', state: showSma, set: setShowSma },
            { label: 'EMA', state: showEma, set: setShowEma },
            { label: 'Bollinger', state: showBb, set: setShowBb },
            { label: 'RSI(14)', state: showRsi, set: setShowRsi },
            { label: 'MACD', state: showMacd, set: setShowMacd },
          ].map((t) => (
            <button
              key={t.label}
              onClick={() => t.set(!t.state)}
              className={`px-2.5 py-1 rounded border text-[11px] font-medium ${
                t.state
                  ? 'bg-purple-500/20 border-terminal-ml text-terminal-ml'
                  : 'border-terminal-border text-terminal-muted'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {/* Main Candlestick + Volume Chart */}
      {chartError ? (
        <div className="bq-card p-6 text-sm text-terminal-loss">{chartError}</div>
      ) : loadingChart && !candles.length ? (
        <SkeletonCard className="h-[420px]" />
      ) : (
        <PlotlyChart
          title={`${activeSymbol} Price & Volume (${interval}, ${candles.length} bars)`}
          subtitle={`Adjusted OHLCV in ${ccy}${showSma ? ' · SMA 20/50' : ''}${showEma ? ' · EMA 12/26' : ''}${showBb ? ' · Bollinger(20,2)' : ''}`}
          height={430}
          filename={`${activeSymbol}_ohlcv_${interval}`}
          data={mainChartData}
          layout={{
            yaxis: { title: `Price (${ccy})`, domain: [0.24, 1] },
            yaxis2: { title: 'Vol', domain: [0, 0.2], showgrid: false },
            xaxis: { rangeslider: { visible: false } },
          }}
        />
      )}

      {/* Optional RSI / MACD panels */}
      <div className={`grid gap-4 ${showRsi && showMacd ? 'lg:grid-cols-2' : 'grid-cols-1'}`}>
        {showRsi && candles.length > 0 && (
          <PlotlyChart
            title="RSI (14)"
            subtitle="Relative Strength Index — >70 overbought, <30 oversold"
            height={210}
            filename={`${activeSymbol}_rsi`}
            data={[
              {
                type: 'scatter',
                mode: 'lines',
                x: candles.map((c) => c.date),
                y: candles.map((c) => c.rsi14),
                name: 'RSI 14',
                line: { color: '#8B5CF6', width: 1.6 },
              },
            ]}
            layout={{
              yaxis: { range: [0, 100], title: 'RSI' },
              shapes: [
                { type: 'line', x0: candles[0].date, x1: candles[candles.length - 1].date, y0: 70, y1: 70, line: { color: '#FF4D5E', dash: 'dot', width: 1 } },
                { type: 'line', x0: candles[0].date, x1: candles[candles.length - 1].date, y0: 30, y1: 30, line: { color: '#00C48C', dash: 'dot', width: 1 } },
              ],
            }}
          />
        )}
        {showMacd && candles.length > 0 && (
          <PlotlyChart
            title="MACD (12, 26, 9)"
            subtitle="Moving Average Convergence Divergence"
            height={210}
            filename={`${activeSymbol}_macd`}
            data={[
              {
                type: 'bar',
                x: candles.map((c) => c.date),
                y: candles.map((c) => c.macd_hist),
                name: 'Histogram',
                marker: {
                  color: candles.map((c) => (c.macd_hist >= 0 ? 'rgba(0,196,140,0.6)' : 'rgba(255,77,94,0.6)')),
                },
              },
              {
                type: 'scatter',
                mode: 'lines',
                x: candles.map((c) => c.date),
                y: candles.map((c) => c.macd),
                name: 'MACD',
                line: { color: '#3B82F6', width: 1.5 },
              },
              {
                type: 'scatter',
                mode: 'lines',
                x: candles.map((c) => c.date),
                y: candles.map((c) => c.macd_signal),
                name: 'Signal',
                line: { color: '#FFB020', width: 1.3 },
              },
            ]}
            layout={{ yaxis: { title: 'MACD' } }}
          />
        )}
      </div>

      {/* Multi-region Watchlist */}
      <div className="space-y-2">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <h3 className="text-sm font-semibold">Global Multi-Region Watchlist</h3>
          <div className="flex items-center gap-1.5 flex-wrap">
            {presets.slice(0, 6).map((p) => (
              <button
                key={p.code}
                onClick={() => applyPreset(p.code, 5)}
                className="bq-btn-ghost text-[11px] py-1 px-2"
              >
                {p.flag} {p.code}
              </button>
            ))}
          </div>
        </div>
        {loadingWatchlist && !watchlist.length ? (
          <SkeletonCard className="h-56" />
        ) : (
          <DataTable
            data={watchlist}
            columns={watchlistColumns}
            title="Live Watchlist"
            csvFilename="bankquant_watchlist.csv"
          />
        )}
      </div>
    </div>
  );
};
