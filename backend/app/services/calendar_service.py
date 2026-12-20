"""Multi-exchange trading calendar alignment utilities."""
from __future__ import annotations

from typing import Dict, List, Literal, Tuple

import pandas as pd


AlignMethod = Literal["inner", "ffill"]


def align_price_frames(
    price_series: Dict[str, pd.Series],
    method: AlignMethod = "inner",
) -> Tuple[pd.DataFrame, List[str], Dict[str, int]]:
    """
    Align multiple price series from potentially different exchanges/holidays.

    Returns:
      - aligned DataFrame (normalized tz-naive daily DatetimeIndex)
      - list of user-facing alignment warnings
      - dict of original observation counts per symbol
    """
    warnings: List[str] = []
    raw_counts: Dict[str, int] = {}
    cleaned: Dict[str, pd.Series] = {}

    for sym, s in price_series.items():
        if s is None or len(s) == 0:
            warnings.append(f"{sym} returned no price data and was excluded.")
            continue
        ser = s.copy()
        idx = pd.to_datetime(ser.index)
        if idx.tz is not None:
            idx = idx.tz_convert("UTC").tz_localize(None)
        idx = idx.normalize()
        ser.index = idx
        ser = ser[~ser.index.duplicated(keep="last")].sort_index().dropna()
        raw_counts[sym] = int(len(ser))
        cleaned[sym] = ser

    if not cleaned:
        return pd.DataFrame(), warnings, raw_counts

    df = pd.DataFrame(cleaned).sort_index()
    total_union = len(df)

    # Identify mismatched calendars/histories
    min_dates = {sym: s.index.min() for sym, s in cleaned.items()}
    max_start = max(min_dates.values())
    short_syms = [
        f"{sym} (starts {dt.strftime('%Y-%m-%d')})"
        for sym, dt in min_dates.items()
        if (max_start - dt).days > 14
    ]
    if len(min_dates) > 1 and max(min_dates.values()) != min(min_dates.values()):
        spread_days = (max(min_dates.values()) - min(min_dates.values())).days
        if spread_days > 30:
            earliest_syms = [
                f"{sym} ({dt.strftime('%Y-%m-%d')})" for sym, dt in min_dates.items()
            ]
            warnings.append(
                f"History length mismatch across assets; using common window starting "
                f"{max_start.strftime('%Y-%m-%d')}. Available starts: {', '.join(earliest_syms)}."
            )

    if method == "ffill":
        missing_before = int(df.isna().sum().sum())
        df = df.loc[df.index >= max_start].ffill().dropna()
        if missing_before > 0:
            warnings.append(
                f"Forward-fill alignment filled {missing_before} holiday/timezone gap cell(s) "
                f"across {total_union} union calendar days ({len(df)} aligned rows)."
            )
    else:
        before = len(df.loc[df.index >= max_start])
        df = df.dropna()
        dropped = before - len(df)
        if dropped > 0:
            warnings.append(
                f"Inner-join alignment dropped {dropped} date(s) where at least one exchange "
                f"was closed ({len(df)} common trading days retained)."
            )

    return df, warnings, raw_counts
