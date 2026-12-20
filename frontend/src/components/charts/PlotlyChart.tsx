import React, { useEffect, useRef } from 'react';
import Plotly from 'plotly.js-dist-min';
import { Download } from 'lucide-react';
import { useTerminal } from '../../context/TerminalContext';

interface PlotlyChartProps {
  data: any[];
  layout?: any;
  title?: string;
  subtitle?: string;
  height?: number;
  filename?: string;
  className?: string;
}

export const PlotlyChart: React.FC<PlotlyChartProps> = ({
  data,
  layout = {},
  title,
  subtitle,
  height = 340,
  filename = 'bankquant_chart',
  className = '',
}) => {
  const ref = useRef<HTMLDivElement>(null);
  const { theme } = useTerminal();

  const isDark = theme === 'dark';
  const textColor = isDark ? '#E6EDF7' : '#0F172A';
  const mutedColor = isDark ? '#8FA3BF' : '#475569';
  const gridColor = isDark ? 'rgba(31,42,68,0.8)' : 'rgba(203,213,225,0.8)';
  const bgColor = isDark ? '#111A2E' : '#FFFFFF';

  useEffect(() => {
    const el = ref.current;
    if (!el) return;

    const mergedLayout = {
      autosize: true,
      height,
      paper_bgcolor: bgColor,
      plot_bgcolor: bgColor,
      font: {
        family: 'Inter, system-ui, sans-serif',
        color: textColor,
        size: 11,
      },
      margin: { t: 28, r: 22, b: 44, l: 56 },
      xaxis: {
        automargin: true,
        gridcolor: gridColor,
        linecolor: gridColor,
        zerolinecolor: gridColor,
        tickfont: { family: 'JetBrains Mono, monospace', color: mutedColor, size: 10 },
      },
      yaxis: {
        automargin: true,
        gridcolor: gridColor,
        linecolor: gridColor,
        zerolinecolor: gridColor,
        tickfont: { family: 'JetBrains Mono, monospace', color: mutedColor, size: 10 },
      },
      legend: {
        orientation: 'h',
        y: 1.12,
        x: 0,
        font: { size: 10, color: mutedColor },
      },
      hoverlabel: {
        bgcolor: isDark ? '#0B1220' : '#FFFFFF',
        bordercolor: isDark ? '#3B82F6' : '#2563EB',
        font: { family: 'JetBrains Mono, monospace', color: textColor, size: 11 },
      },
      ...layout,
    };

    if (layout.xaxis) mergedLayout.xaxis = { ...mergedLayout.xaxis, ...layout.xaxis };
    if (layout.yaxis) mergedLayout.yaxis = { ...mergedLayout.yaxis, ...layout.yaxis };
    if (layout.legend) mergedLayout.legend = { ...mergedLayout.legend, ...layout.legend };
    if (layout.margin) mergedLayout.margin = { ...mergedLayout.margin, ...layout.margin };

    try {
      Plotly.react(el, data, mergedLayout, {
        responsive: true,
        displaylogo: false,
        modeBarButtonsToRemove: ['lasso2d', 'select2d'],
      }).catch(() => {});
    } catch {
      // Prevent transient Plotly axis scaling errors on rapid viewport changes from crashing React tree
    }

    let raf = 0;
    const safeResize = () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        if (!el || el.clientWidth < 40) return;
        try {
          Plotly.Plots.resize(el);
        } catch {
          // ignore transient scaling error during resize
        }
      });
    };

    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(safeResize) : null;
    if (ro) ro.observe(el);
    window.addEventListener('resize', safeResize);

    return () => {
      cancelAnimationFrame(raf);
      ro?.disconnect();
      window.removeEventListener('resize', safeResize);
    };
  }, [data, layout, height, isDark, textColor, mutedColor, gridColor, bgColor]);

  const exportPng = () => {
    if (!ref.current) return;
    try {
      Plotly.downloadImage(ref.current, {
        format: 'png',
        width: 1280,
        height: Math.max(height * 2, 600),
        filename,
      }).catch(() => {});
    } catch {
      // ignore
    }
  };

  return (
    <div className={`bq-card overflow-hidden flex flex-col min-w-0 ${className}`}>
      {(title || subtitle) && (
        <div className="flex items-center justify-between px-4 py-2.5 border-b border-terminal-border bg-terminal-panel2/30 gap-2">
          <div className="min-w-0">
            {title && <h4 className="text-xs font-semibold text-terminal-text truncate">{title}</h4>}
            {subtitle && <p className="text-[11px] text-terminal-muted truncate">{subtitle}</p>}
          </div>
          <button
            onClick={exportPng}
            className="inline-flex items-center gap-1 text-[11px] text-terminal-muted hover:text-terminal-accent shrink-0"
            title="Export chart to PNG"
          >
            <Download className="w-3.5 h-3.5" />
            PNG
          </button>
        </div>
      )}
      <div ref={ref} className="w-full px-1 py-1" style={{ minHeight: `${height}px` }} />
    </div>
  );
};
