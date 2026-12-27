"""Data layer: yfinance daily closes, cached under gitignored data/.

Raw Yahoo data is never committed. Alignment is explicit: series are joined
on the union calendar, then each analysis uses pairwise-complete rows;
forward-fill is limited to 5 trading days (holiday mismatch) and the number
of filled/missing cells is reported by the pipeline.
"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

from .universe import CORE_COMMODITIES, FX


def download_closes(tickers: list[str], start: str, end: str,
                    cache: Path, retries: int = 3) -> pd.DataFrame:
    """Download (or load cached) daily closes. Cache key includes range."""
    cache.parent.mkdir(parents=True, exist_ok=True)
    if cache.exists():
        df = pd.read_csv(cache, index_col=0, parse_dates=True)
        if set(tickers) <= set(df.columns):
            return df[tickers]
    import yfinance as yf

    frames = {}
    for t in tickers:
        last_err = None
        for attempt in range(retries):
            try:
                h = yf.download(t, start=start, end=end, progress=False,
                                auto_adjust=False, threads=False)
                if len(h):
                    close = h["Close"]
                    if isinstance(close, pd.DataFrame):
                        close = close.iloc[:, 0]
                    frames[t] = close.rename(t)
                    break
                last_err = "empty response"
            except Exception as e:  # noqa: BLE001 - report, retry, then drop
                last_err = repr(e)
            time.sleep(2 * (attempt + 1))
        else:
            print(f"WARNING: no data for {t}: {last_err}")
    if not frames:
        raise RuntimeError("yfinance returned no data for any ticker")
    df = pd.concat(frames.values(), axis=1).sort_index()
    df.index.name = "date"
    df.to_csv(cache)
    return df


def build_log_prices(start: str = "2015-01-01", end: str = "2026-12-28",
                     data_dir: Path = Path("data")) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (log_prices, verification_table).

    Columns: commodity tickers as-is; FX labels (BRL, MXN, ...) normalised to
    log(foreign per USD) — see universe.py for the sign convention.
    Non-positive closes (e.g. the April-2020 negative WTI print in some
    continuous series) cannot be logged: they are set to NaN explicitly and
    counted in the verification table.
    """
    fx_tickers = [v[0] for v in FX.values()]
    raw = download_closes(CORE_COMMODITIES + fx_tickers, start, end,
                          data_dir / f"closes_{start}_{end}.csv")
    rows, series, nonpos_cells = [], {}, []
    for t in CORE_COMMODITIES:
        s = raw[t] if t in raw else pd.Series(dtype=float)
        nonpos = int((s <= 0).sum())
        nonpos_cells += [(d, t) for d in s.index[s <= 0]]
        s = s.where(s > 0)
        series[t] = np.log(s)
        rows.append(_verify_row(t, t, "commodity", s, nonpos))
    for label, (ticker, invert, _geo) in FX.items():
        s = raw[ticker] if ticker in raw else pd.Series(dtype=float)
        nonpos = int((s <= 0).sum())
        s = s.where(s > 0)
        if invert:
            s = 1.0 / s
        series[label] = np.log(s)
        rows.append(_verify_row(label, ticker, "fx_normalised_foreign_per_usd", s, nonpos))
    logp = pd.concat(series.values(), axis=1)
    logp.columns = list(series)
    logp = logp.sort_index()
    # Holiday-mismatch fill only, max 5 rows; longer gaps stay NaN.
    filled = logp.ffill(limit=5)
    # Never bridge a non-positive print (WTI 2020-04-20, -37.63) by filling:
    # the next close is a different front contract, and filling would fabricate
    # a ~-60% log return. Masking makes that day's return NaN (-> 0 in the
    # backtest, documented) instead of inventing a tradable move.
    for d, col in nonpos_cells:
        if d in filled.index and col in filled.columns:
            filled.loc[d, col] = np.nan
    for r in rows:
        col = r["series"]
        r["missing_after_ffill5"] = int(filled[col].isna().sum()) if col in filled else None
    return filled, pd.DataFrame(rows)


def _verify_row(series: str, ticker: str, kind: str, s: pd.Series, nonpos: int) -> dict:
    clean = s.dropna()
    return {
        "series": series, "yfinance_ticker": ticker, "kind": kind,
        "n_obs": int(len(clean)),
        "first": str(clean.index.min().date()) if len(clean) else "",
        "last": str(clean.index.max().date()) if len(clean) else "",
        "nonpositive_dropped": nonpos,
    }
