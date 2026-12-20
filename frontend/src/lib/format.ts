/** Locale-aware currency, number, percent, and date formatters. */

export function formatCurrency(
  value: number | null | undefined,
  currency: string = 'USD',
  locale: string = 'en-US',
  decimals: number = 2
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'N/A';
  try {
    return new Intl.NumberFormat(locale, {
      style: 'currency',
      currency,
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    }).format(value);
  } catch {
    return `${currency} ${value.toFixed(decimals)}`;
  }
}

export function formatNumber(
  value: number | null | undefined,
  decimals: number = 2,
  locale: string = 'en-US',
  signed: boolean = false
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'N/A';
  const formatted = new Intl.NumberFormat(locale, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(Math.abs(value));
  if (value < 0) return `-${formatted}`;
  if (signed && value > 0) return `+${formatted}`;
  return formatted;
}

export function formatPct(
  value: number | null | undefined,
  decimals: number = 2,
  signed: boolean = true
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'N/A';
  const sign = signed ? (value > 0 ? '+' : value < 0 ? '-' : '') : value < 0 ? '-' : '';
  return `${sign}${Math.abs(value).toFixed(decimals)}%`;
}

export function formatCompact(
  value: number | null | undefined,
  locale: string = 'en-US'
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'N/A';
  try {
    return new Intl.NumberFormat(locale, {
      notation: 'compact',
      maximumFractionDigits: 2,
    }).format(value);
  } catch {
    if (Math.abs(value) >= 1e9) return `${(value / 1e9).toFixed(2)}B`;
    if (Math.abs(value) >= 1e6) return `${(value / 1e6).toFixed(2)}M`;
    if (Math.abs(value) >= 1e3) return `${(value / 1e3).toFixed(1)}K`;
    return String(value);
  }
}

export function formatTimestamp(iso: string | null | undefined): string {
  if (!iso) return 'N/A';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

export function directionClass(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value) || value === 0) {
    return 'text-terminal-muted';
  }
  return value > 0 ? 'text-terminal-gain' : 'text-terminal-loss';
}
