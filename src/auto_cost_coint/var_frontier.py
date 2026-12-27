"""VaR-frontier module: payoff-shape strategies vs the CFO protocol.

Augusto chose (2026-12-27) to test three VaR-reduction strategies that
change the *shape* of the hedge payoff rather than trying to predict:

1. Options collars (synthetic Black-Scholes premia — scenarios, never
   market prices) on the tradable basis-hedge portfolio.
2. Layered rolling hedge (ladder): coverage for a delivery quarter is
   locked in four 25% layers at the four decision dates ending at the
   quarter start.
3. CVaR95-optimized hedge weights (Rockafellar-Uryasev LP, shrinkage
   toward OLS min-variance weights) and volatility-scaled coverage.

Everything runs on the existing CFO protocol (see cfo.py): quarterly
decision points, 252d formation, 63d horizon, walk-forward, no lookahead,
net cost change = basket log change - hedge payoff + cost paid. Positive
= cost overrun vs quarter-start level. VaR95 = 95th percentile.

Expected cost (frontier x-axis) is defined EX ANTE, per quarter, as the
scenario cost paid for protection: mean net option premium for collars,
avg coverage x carry scenario for linear hedges. It deliberately excludes
the realised hedge gain/loss (drift luck over 45 quarters); realised mean
net cost change and upside participation (mean net cost change in
quarters the basket fell) are reported alongside so the drift component
is visible, not hidden.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy.stats import norm

from .cfo import CfoConfig, _min_variance_weights, var_cvar

TRADING_DAYS = 252
CARRY_SCENARIO = 0.0025          # 25 bps/quarter, frontier x-axis scenario
COLLAR_VARIANTS: dict[str, tuple[float, float | None]] = {
    # name: (call strike +x, put strike -y or None = protective call only)
    "collar_+5/-10": (0.05, 0.10),
    "collar_+10/-10": (0.10, 0.10),
    "collar_+5/-5": (0.05, 0.05),
    "protective_call_+5": (0.05, None),
    "protective_call_+10": (0.10, None),
}
VOL_MARKUPS = [1.0, 1.2, 1.5]   # implied/realized vol scenarios
CVAR_SHRINKAGE = [0.0, 0.5]      # lambda toward OLS; lambda=1 is OLS itself
VOL_TARGET_ANN = 0.085           # predeclared; ~half basket vol -> avg cov ~50%


@dataclass
class FrontierConfig:
    cfo: CfoConfig = field(default_factory=CfoConfig)
    carry: float = CARRY_SCENARIO
    vol_target_ann: float = VOL_TARGET_ANN


# ---------------------------------------------------------------- options
def bs_price(S: float, K: float, T: float, vol: float,
             kind: str = "call", r: float = 0.0) -> float:
    """European Black-Scholes price. T in years, vol annualised."""
    if T <= 0 or vol <= 0:
        return max(S - K, 0.0) if kind == "call" else max(K - S, 0.0)
    d1 = (math.log(S / K) + (r + 0.5 * vol ** 2) * T) / (vol * math.sqrt(T))
    d2 = d1 - vol * math.sqrt(T)
    if kind == "call":
        return float(S * norm.cdf(d1) - K * math.exp(-r * T) * norm.cdf(d2))
    return float(K * math.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1))


def collar_premium(vol_ann: float, call_up: float, put_down: float | None,
                   horizon_days: int = 63) -> float:
    """Net premium (% of notional) for buy call +call_up, sell put -put_down.

    S=1 normalised. Scenario price only: vol is trailing realised vol
    times a markup; no skew, no early exercise, r=0.
    """
    T = horizon_days / TRADING_DAYS
    prem = bs_price(1.0, 1.0 + call_up, T, vol_ann, "call")
    if put_down is not None:
        prem -= bs_price(1.0, 1.0 - put_down, T, vol_ann, "put")
    return prem


def collar_payoff(hedge_log_change: float, call_up: float,
                  put_down: float | None) -> float:
    """Payoff in log points on the hedge-portfolio log change.

    Long call pays above log(1+call_up); short put pays (negative) below
    log(1-put_down). Between strikes payoff is zero: the CFO keeps the
    first call_up of cost increase and the first put_down of cost decrease.
    """
    payoff = max(hedge_log_change - math.log1p(call_up), 0.0)
    if put_down is not None:
        payoff -= max(math.log1p(-put_down) - hedge_log_change, 0.0)
    return payoff


# ------------------------------------------------------------ CVaR weights
def cvar_weights(basket_ret: np.ndarray, leg_ret: np.ndarray,
                 q: float = 0.95, max_sum: float = 1.2) -> np.ndarray:
    """Weights minimising CVaR_q of daily net cost change y - Xw.

    Rockafellar-Uryasev LP: min alpha + 1/((1-q)n) sum u_i
    s.t. u_i >= (y_i - x_i.w) - alpha, u_i >= 0, w >= 0, sum w <= max_sum.
    Formation data only. WARNING: at q=0.95 with 252 formation days the
    tail is ~13 observations; these weights can overfit the tail.
    """
    y = np.asarray(basket_ret, dtype=float)
    X = np.asarray(leg_ret, dtype=float)
    n, k = X.shape
    # variables: w (k), alpha (1), u (n)
    c = np.concatenate([np.zeros(k), [1.0],
                        np.full(n, 1.0 / ((1 - q) * n))])
    # u_i + x_i.w + alpha >= y_i  ->  -x_i.w - alpha - u_i <= -y_i
    A_ub = np.hstack([-X, -np.ones((n, 1)), -np.eye(n)])
    b_ub = -y
    # sum w <= max_sum
    A_ub = np.vstack([A_ub, np.concatenate([np.ones(k), [0.0],
                                            np.zeros(n)])])
    b_ub = np.concatenate([b_ub, [max_sum]])
    bounds = [(0, None)] * k + [(None, None)] + [(0, None)] * n
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs")
    if not res.success:
        raise RuntimeError(f"CVaR LP failed: {res.message}")
    return res.x[:k]


def shrink_weights(w_cvar: np.ndarray, w_ols: np.ndarray,
                   lam: float) -> np.ndarray:
    """(1-lam) CVaR weights + lam OLS weights. lam=1 reproduces OLS."""
    return (1 - lam) * np.asarray(w_cvar) + lam * np.asarray(w_ols)


def vol_scaled_coverage(forecast_vol_ann: float, target_vol_ann: float,
                        lo: float = 0.1, hi: float = 1.0) -> float:
    if not np.isfinite(forecast_vol_ann) or forecast_vol_ann <= 0:
        return hi
    return float(np.clip(target_vol_ann / forecast_vol_ann, lo, hi))


# ------------------------------------------------------------- layered hedge
def layered_locked_level(levels_at_locks: list[float]) -> float:
    """Effective locked log level = mean of levels at the lock dates."""
    return float(np.mean(levels_at_locks))


# ------------------------------------------------------------ quarter engine
def run_frontier_quarters(logp: pd.DataFrame, basket: pd.Series,
                          cfg: FrontierConfig | None = None) -> pd.DataFrame:
    """One row per quarterly decision point, same calendar as run_cfo_quarters.

    Columns include everything the policy layer needs, all computed from
    formation data only (weights, vols, CVaR weights, coverages, collar
    premia) plus realised quarter changes and layered-lock levels.
    """
    cfg = cfg or FrontierConfig()
    cfo_cfg = cfg.cfo
    frame = pd.DataFrame({"basket": basket})
    for leg in cfo_cfg.legs:
        frame[leg] = logp[leg]
    frame["BRL"] = logp["BRL"]
    frame = frame.dropna()
    basket_ret = frame["basket"].diff()
    leg_ret = frame[cfo_cfg.legs].diff()

    rows = []
    n = len(frame)
    t = cfo_cfg.formation - 1
    decision_positions = []
    while t + cfo_cfg.horizon < n:
        decision_positions.append(t)
        t += cfo_cfg.step

    # Hedge-portfolio level proxy for layered locks: cumulative sum of
    # daily hedge returns using CURRENT quarter's OLS weights is not a
    # level series across quarters (weights change). For lock levels we
    # use each leg's own log level and the delivery quarter's weights:
    # locked hedge level = w . (mean leg log levels at lock dates).
    for i, t in enumerate(decision_positions):
        form = slice(t - cfo_cfg.formation + 1, t + 1)
        end = t + cfo_cfg.horizon
        weights = _min_variance_weights(basket_ret.iloc[form],
                                        leg_ret.iloc[form])
        form_basket_ret = basket_ret.iloc[form].dropna()
        form_leg_ret = leg_ret.iloc[form].dropna()
        hedge_daily = form_leg_ret.values @ weights
        hedge_vol = float(np.std(hedge_daily, ddof=1) * math.sqrt(TRADING_DAYS))
        basket_vol_252 = float(form_basket_ret.std(ddof=1)
                               * math.sqrt(TRADING_DAYS))
        basket_vol_63 = float(form_basket_ret.tail(63).std(ddof=1)
                              * math.sqrt(TRADING_DAYS))
        basket_change = float(frame["basket"].iloc[end] - frame["basket"].iloc[t])
        leg_changes = (frame[cfo_cfg.legs].iloc[end]
                       - frame[cfo_cfg.legs].iloc[t]).values
        basis_change = float(weights @ leg_changes)

        # CVaR weights on formation daily returns (aligned complete cases)
        aligned = pd.concat([basket_ret.iloc[form], leg_ret.iloc[form]],
                            axis=1).dropna()
        w_cvar = cvar_weights(aligned.iloc[:, 0].values,
                              aligned.iloc[:, 1:].values)
        cvar_changes = {}
        for lam in CVAR_SHRINKAGE:
            w = shrink_weights(w_cvar, weights, lam)
            cvar_changes[lam] = float(w @ leg_changes)

        row = {
            "decision_date": frame.index[t],
            "quarter_end_date": frame.index[end],
            "basket_change": basket_change,
            "basis_hedge_change": basis_change,
            "hedge_vol_252_ann": hedge_vol,
            "basket_vol_252_ann": basket_vol_252,
            "basket_vol_63_ann": basket_vol_63,
            "hedge_weight_sum_ols": float(weights.sum()),
            "hedge_weight_sum_cvar": float(w_cvar.sum()),
            "coverage_vol_scaled_63": vol_scaled_coverage(
                basket_vol_63, cfg.vol_target_ann),
            "coverage_vol_scaled_252": vol_scaled_coverage(
                basket_vol_252, cfg.vol_target_ann),
        }
        for lam, ch in cvar_changes.items():
            row[f"cvar_hedge_change_lam{lam:g}"] = ch
        for leg, w, wc in zip(cfo_cfg.legs, weights, w_cvar):
            row[f"w_ols_{leg}"] = float(w)
            row[f"w_cvar_{leg}"] = float(wc)
        # Collar premia per variant x markup (scenario prices)
        for name, (call_up, put_down) in COLLAR_VARIANTS.items():
            for markup in VOL_MARKUPS:
                row[f"premium_{name}_x{markup:g}"] = collar_premium(
                    hedge_vol * markup, call_up, put_down, cfo_cfg.horizon)
        # Layered locks: 25% of target at each of the 4 decision dates
        # ending at this quarter's start (t_{i-3}..t_i). Needs i>=3.
        # Annual-budget reference: basket level 4 quarters before start.
        if i >= 3:
            lock_pos = decision_positions[i - 3:i + 1]
            avg_lock_legs = frame[cfo_cfg.legs].iloc[lock_pos].mean().values
            row["layered_lock_gap_hedge"] = float(
                weights @ frame[cfo_cfg.legs].iloc[t].values
                - weights @ avg_lock_legs)
            row["layered_lock_gap_basket"] = float(
                frame["basket"].iloc[t]
                - frame["basket"].iloc[lock_pos].mean())
        if i >= 4:
            budget_pos = decision_positions[i - 4]
            row["basket_change_vs_annual_budget"] = float(
                frame["basket"].iloc[end] - frame["basket"].iloc[budget_pos])
            row["hedge_start_vs_annual_budget"] = float(
                weights @ frame[cfo_cfg.legs].iloc[t].values
                - weights @ frame[cfo_cfg.legs].iloc[budget_pos].values)
        rows.append(row)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ metrics
def policy_metrics(net: pd.Series, basket_change: pd.Series,
                   avg_coverage: float, expected_cost: float) -> dict:
    """Frontier metrics for one policy's quarterly net cost changes."""
    df = pd.concat([net.rename("net"), basket_change.rename("basket")],
                   axis=1).dropna()
    var95, cvar95 = var_cvar(df["net"], 0.95)
    down = df[df["basket"] < 0]
    return {
        "n_quarters": int(len(df)),
        "mean_net_cost_change": float(df["net"].mean()),
        "sd_net_cost_change": float(df["net"].std(ddof=1)),
        "var95": var95,
        "cvar95": cvar95,
        "worst_quarter": float(df["net"].max()),
        "avg_coverage": float(avg_coverage),
        "expected_cost_per_quarter": float(expected_cost),
        # Upside participation: mean net cost change when basket fell
        # (more negative = kept more of the cost decrease).
        "upside_participation_down_qtrs": float(down["net"].mean())
        if len(down) else np.nan,
        "n_down_quarters": int(len(down)),
    }


def frontier_efficient(metrics: pd.DataFrame,
                       cost_col: str = "expected_cost_per_quarter",
                       var_col: str = "var95") -> pd.Series:
    """True if no other row has cost <= and VaR <= with one strict."""
    cost = metrics[cost_col].values
    var = metrics[var_col].values
    eff = np.ones(len(metrics), dtype=bool)
    for i in range(len(metrics)):
        dominated = np.any((cost <= cost[i]) & (var <= var[i])
                           & ((cost < cost[i]) | (var < var[i])))
        eff[i] = not dominated
    return pd.Series(eff, index=metrics.index)
