"""Walk-forward, strictly no-lookahead long/short backtest.

Protocol (all choices documented, none tuned on the trade window):
  - Formation window: 252 trading days. Pairs are screened (Engle-Granger
    p < 0.10, hedge ratio beta > 0, OU half-life 2..60 days) and alpha/beta/
    spread mean/std are estimated ONLY on formation data.
  - Trade window: next 63 trading days, then roll forward by 63.
    At most 5 pairs, lowest formation EG p-value first; equal capital each
    (capital of unselected/inactive pairs sits in cash).
  - Signal z_t uses formation parameters; the position it implies earns
    returns from t+1 (execution lag). Enter |z| >= 2, exit |z| <= 0.5,
    stop |z| >= 4, forced flat at trade-window end (time exit).
  - Pair weights gross-normalised: w_y = -s/(1+beta), w_x = s*beta/(1+beta),
    s = sign(z at entry). Portfolio gross exposure <= 1.
  - Costs: bps * turnover, turnover = sum |weight change| across assets.
    Reported at 0/5/10/25 bps per unit turnover. Futures margin, roll costs
    and FX tradability differences are NOT modelled (see README limitations);
    the cost grid is the sensitivity device, not a claim about real fills.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import coint

from .cointegration import half_life, hedge_ratio


@dataclass
class BacktestConfig:
    formation: int = 252
    trade: int = 63
    max_pairs: int = 5
    p_threshold: float = 0.10
    entry_z: float = 2.0
    exit_z: float = 0.5
    stop_z: float = 4.0
    min_half_life: float = 2.0
    max_half_life: float = 60.0
    # Degenerate-hedge guard: beta near 0 is an outright directional bet,
    # not a hedged pair; very large beta is the same problem flipped.
    min_beta: float = 0.2
    max_beta: float = 3.0


def _select_pairs(form: pd.DataFrame, candidates: list[tuple[str, str]],
                  cfg: BacktestConfig) -> list[dict]:
    scored = []
    for y, x in candidates:
        pair = form[[y, x]].dropna()
        if len(pair) < cfg.formation * 0.9:
            continue
        try:
            _t, p, _c = coint(pair[y], pair[x], trend="c", autolag="aic")
        except Exception:  # noqa: BLE001
            continue
        alpha, beta = hedge_ratio(pair[y], pair[x])
        spread = pair[y] - alpha - beta * pair[x]
        hl = half_life(spread)
        if p < cfg.p_threshold and cfg.min_beta <= beta <= cfg.max_beta and cfg.min_half_life <= hl <= cfg.max_half_life:
            scored.append({"y": y, "x": x, "p": float(p), "alpha": alpha, "beta": beta,
                           "mean": float(spread.mean()), "std": float(spread.std()),
                           "half_life": hl})
    scored.sort(key=lambda d: d["p"])
    return scored[: cfg.max_pairs]


def run_walk_forward(logp: pd.DataFrame, candidates: list[tuple[str, str]],
                     cfg: BacktestConfig | None = None) -> dict:
    """Returns dict with daily gross returns, turnover, weights, trades,
    per-pair contribution and window selection log."""
    cfg = cfg or BacktestConfig()
    assets = sorted({a for pair in candidates for a in pair})
    prices = logp[assets].copy()
    log_returns = prices.diff()
    dates = prices.index
    weights = pd.DataFrame(0.0, index=dates, columns=assets)
    pair_contrib: dict[str, pd.Series] = {}
    trades: list[dict] = []
    selections: list[dict] = []

    start = cfg.formation
    last_trade_end = None
    while start + cfg.trade <= len(dates):
        form = prices.iloc[start - cfg.formation:start]
        selected = _select_pairs(form, candidates, cfg)
        trade_idx = dates[start:start + cfg.trade]
        last_trade_end = trade_idx[-1]
        selections.append({"trade_start": str(trade_idx[0].date()),
                           "trade_end": str(trade_idx[-1].date()),
                           "n_selected": len(selected),
                           "pairs": ";".join(f"{s['y']}/{s['x']}(p={s['p']:.3f})" for s in selected)})
        if selected:
            capital = 1.0 / len(selected)
            for sel in selected:
                y, x, beta = sel["y"], sel["x"], sel["beta"]
                spread = prices[y] - sel["alpha"] - beta * prices[x]
                z = (spread - sel["mean"]) / sel["std"] if sel["std"] > 0 else spread * 0
                position = 0  # -1/0/+1 in units of s (see module docstring)
                blocked = False  # after a stop, wait for |z| < entry before re-entry
                entry_date, entry_z = None, None
                # Signal on day t (incl. last formation day) sets weight for t+1.
                signal_days = dates[start - 1:start + cfg.trade - 1]
                for t in signal_days:
                    zt = z.loc[t]
                    if pd.isna(zt):
                        new_position = position
                    elif position == 0 and blocked:
                        if abs(zt) < cfg.entry_z:
                            blocked = False
                        new_position = 0
                    elif position == 0 and abs(zt) >= cfg.entry_z:
                        new_position = int(np.sign(zt))
                    elif position != 0 and abs(zt) >= cfg.stop_z:
                        new_position = 0
                        blocked = True
                    elif position != 0 and abs(zt) <= cfg.exit_z:
                        new_position = 0
                    else:
                        new_position = position
                    if new_position != position:
                        if new_position != 0:
                            entry_date, entry_z = t, float(zt)
                        elif entry_date is not None:
                            trades.append({"y": y, "x": x, "entry_signal_date": str(entry_date.date()),
                                           "exit_signal_date": str(t.date()), "entry_z": entry_z,
                                           "direction_s": position, "capital_weight": capital,
                                           "beta": beta})
                            entry_date = None
                        position = new_position
                    # Weight applies to the NEXT trading day.
                    nxt = dates[dates.get_loc(t) + 1]
                    if nxt in trade_idx:
                        weights.loc[nxt, y] += capital * (-position / (1 + beta))
                        weights.loc[nxt, x] += capital * (position * beta / (1 + beta))
                if entry_date is not None:  # forced flat at window end
                    trades.append({"y": y, "x": x, "entry_signal_date": str(entry_date.date()),
                                   "exit_signal_date": str(trade_idx[-1].date()),
                                   "entry_z": entry_z, "direction_s": position,
                                   "capital_weight": capital, "beta": beta,
                                   "forced_exit": True})
        start += cfg.trade

    first_trade = dates[cfg.formation]
    weights = weights.loc[first_trade:last_trade_end]
    log_returns = log_returns.loc[first_trade:last_trade_end]
    # Simple-return approximation from log returns (documented): r = exp(lr)-1
    asset_returns = np.expm1(log_returns).fillna(0.0)
    gross = (weights * asset_returns).sum(axis=1)
    turnover = weights.diff().abs().sum(axis=1)
    turnover.iloc[0] = weights.iloc[0].abs().sum()
    # Per-pair contribution: recompute from trade records is fragile; instead
    # attribute each asset's P&L half to each pair containing it is wrong too.
    # Honest approach: report per-asset contribution and per-pair trade counts.
    asset_contrib = (weights * asset_returns).sum(axis=0).sort_values(ascending=False)
    return {"gross_returns": gross, "turnover": turnover, "weights": weights,
            "trades": pd.DataFrame(trades), "selections": pd.DataFrame(selections),
            "asset_contribution": asset_contrib,
            "trade_pnls_gross": _trade_pnls(trades, weights, asset_returns, dates)}


def _trade_pnls(trades: list[dict], weights: pd.DataFrame,
                asset_returns: pd.DataFrame, dates: pd.Index) -> list[float]:
    """Approximate gross P&L per trade from the pair's own weight path.

    Weights in `weights` aggregate overlapping pairs sharing an asset, so a
    trade's P&L is reconstructed directly: capital * [w_y*r_y + w_x*r_x]
    over days where the position was on (entry_signal+1 .. exit_signal,
    since exit signal at t flattens t+1). Overlapping same-pair windows
    cannot occur (windows are disjoint)."""
    pnls = []
    for tr in trades:
        beta, s, cap = tr["beta"], tr["direction_s"], tr["capital_weight"]
        entry = pd.Timestamp(tr["entry_signal_date"])
        exit_ = pd.Timestamp(tr["exit_signal_date"])
        days = asset_returns.loc[(asset_returns.index > entry) &
                                 (asset_returns.index <= exit_)]
        if tr.get("forced_exit"):
            days = asset_returns.loc[(asset_returns.index > entry) &
                                     (asset_returns.index <= exit_)]
        r = cap * ((-s / (1 + beta)) * days[tr["y"]] +
                   (s * beta / (1 + beta)) * days[tr["x"]])
        pnls.append(float(r.sum()))
    return pnls


def net_returns(gross: pd.Series, turnover: pd.Series, bps: float) -> pd.Series:
    return gross - turnover * (bps / 10_000.0)
