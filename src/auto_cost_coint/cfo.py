"""CFO cost-risk evaluation: quarterly budget horizon, VaR95.

Framing (Augusto, 2026-12-27): the objective is not trading profit. It is
predicting next-quarter input cost and reducing the variance / VaR95 of the
net cost change versus budget. A long hedge (futures or fixed-price supplier
contract) gains when input prices rise, offsetting the physical cost increase:

    net cost change = basket log change - h * hedge log change
                      + h * carry            (carry scenario, per quarter)

Sign convention: positive net cost change = cost overrun vs today's level.
VaR95 = 95th percentile of quarterly net cost change (cost-up tail).

Walk-forward discipline: at each quarterly decision date t, coverage, hedge
weights, signal z-scores and forecast coefficients use only data <= t.
The quarter evaluated is t+1..t+63 trading days. Non-overlapping quarters
are primary; monthly-start overlapping quarters are a robustness check
(overlapping observations are not independent — see report caveat).

Cointegration's role here is limited by construction: cointegration signals
are relative (one leg vs another) and carry no sign for whether the whole
basket is cheap or expensive, so the primary cheap/expensive signal is the
basket level z-score vs its formation window. An energy-chain z-score is
run as a secondary signal variant, labelled as such.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

LIQUID_LEGS = ["CL=F", "BZ=F", "HG=F", "ALI=F", "HRC=F", "PL=F"]

# Coverage tiers: list of (z_upper_bound_exclusive, coverage), checked in
# order; final entry catches z above the last bound. z < 0 = basket cheap
# vs its formation-window anchor -> lock more coverage.
TIER_VARIANTS: dict[str, list[tuple[float, float]]] = {
    # z<=-2:100%  -2<z<=-1:75%  -1<z<=0:50%  z>0:25%
    "dynamic_base": [(-2.0, 1.00), (-1.0, 0.75), (0.0, 0.50), (np.inf, 0.25)],
    "dynamic_aggressive": [(-2.0, 1.00), (-1.0, 1.00), (0.0, 0.75), (np.inf, 0.50)],
    "dynamic_conservative": [(-2.0, 0.75), (-1.0, 0.50), (0.0, 0.25), (np.inf, 0.00)],
    # Same coverage ladder, thresholds shifted +0.5 z (locks earlier).
    "dynamic_shifted_z": [(-1.5, 1.00), (-0.5, 0.75), (0.5, 0.50), (np.inf, 0.25)],
}


@dataclass
class CfoConfig:
    formation: int = 252        # trading days of history at decision date
    horizon: int = 63           # one budget quarter
    step: int = 63              # 63 = non-overlapping; 21 = monthly starts
    legs: list[str] = field(default_factory=lambda: list(LIQUID_LEGS))
    min_forecast_quarters: int = 8


def coverage_from_z(z: float, tiers: list[tuple[float, float]]) -> float:
    """Map cheap/expensive z to hedge coverage in [0, 1].

    Bounds are inclusive on the cheap side: z == -2 earns the top tier.
    """
    for bound, cov in tiers:
        if z <= bound:
            return cov
    return tiers[-1][1]


def var_cvar(x: pd.Series | np.ndarray, q: float = 0.95) -> tuple[float, float]:
    """VaR_q and CVaR_q of cost change (upper tail = cost overrun)."""
    a = np.asarray(x, dtype=float)
    a = a[~np.isnan(a)]
    if len(a) == 0:
        return float("nan"), float("nan")
    var = float(np.quantile(a, q))
    tail = a[a >= var]
    return var, float(tail.mean()) if len(tail) else var


def net_cost_change(basket_change: float, hedge_change: float,
                    coverage: float, carry: float = 0.0) -> float:
    """Net quarterly cost change. Hedge gain offsets cost increase."""
    return basket_change - coverage * hedge_change + coverage * carry


def _min_variance_weights(basket_ret: pd.Series, leg_ret: pd.DataFrame) -> np.ndarray:
    """OLS of basket daily returns on leg daily returns (formation only)."""
    df = pd.concat([basket_ret, leg_ret], axis=1).dropna()
    y = df.iloc[:, 0].values
    X = np.c_[np.ones(len(df)), df.iloc[:, 1:].values]
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta[1:]


def _zscore(level: pd.Series, formation_idx: slice, t_pos: int) -> float:
    window = level.iloc[formation_idx]
    sd = window.std(ddof=1)
    if not np.isfinite(sd) or sd == 0:
        return 0.0
    return float((level.iloc[t_pos] - window.mean()) / sd)


def run_cfo_quarters(logp: pd.DataFrame, basket: pd.Series,
                     cfg: CfoConfig | None = None) -> pd.DataFrame:
    """One row per quarterly decision point, walk-forward, no lookahead.

    logp: log prices incl. cfg.legs and 'BRL' (log foreign-per-USD).
    basket: log-level auto input-cost basket aligned to logp.index.
    Rows with any missing basket/leg/BRL value are dropped up front
    (e.g. the masked negative-WTI day), so positions are trading days of
    the complete-case calendar.
    """
    cfg = cfg or CfoConfig()
    frame = pd.DataFrame({"basket": basket})
    for leg in cfg.legs:
        frame[leg] = logp[leg]
    frame["BRL"] = logp["BRL"]
    energy_cols = [c for c in ["CL=F", "BZ=F", "NG=F", "RB=F", "HO=F"]
                   if c in logp.columns]
    frame["energy"] = logp[energy_cols].mean(axis=1)
    frame = frame.dropna()
    basket_ret = frame["basket"].diff()
    leg_ret = frame[cfg.legs].diff()

    rows = []
    n = len(frame)
    t = cfg.formation - 1
    while t + cfg.horizon < n:
        form = slice(t - cfg.formation + 1, t + 1)
        end = t + cfg.horizon
        z = _zscore(frame["basket"], form, t)
        z_energy = _zscore(frame["energy"], form, t)
        weights = _min_variance_weights(
            basket_ret.iloc[form], leg_ret.iloc[form])
        basket_change = float(frame["basket"].iloc[end] - frame["basket"].iloc[t])
        leg_changes = (frame[cfg.legs].iloc[end] - frame[cfg.legs].iloc[t]).values
        basis_hedge_change = float(weights @ leg_changes)
        brl_change = float(frame["BRL"].iloc[end] - frame["BRL"].iloc[t])
        row = {
            "decision_date": frame.index[t],
            "quarter_end_date": frame.index[end],
            "z_basket": z,
            "z_energy": z_energy,
            "basket_change": basket_change,
            "basis_hedge_change": basis_hedge_change,
            "perfect_hedge_change": basket_change,
            "brl_change": brl_change,
            "cost_brl_change_unhedged": basket_change + brl_change,
            "hedge_weight_sum": float(weights.sum()),
        }
        for leg, w in zip(cfg.legs, weights):
            row[f"w_{leg}"] = float(w)
        for name, tiers in TIER_VARIANTS.items():
            row[f"coverage_{name}"] = coverage_from_z(z, tiers)
        row["coverage_dynamic_energy_z"] = coverage_from_z(
            z_energy, TIER_VARIANTS["dynamic_base"])
        rows.append(row)
        t += cfg.step
    out = pd.DataFrame(rows)
    # Budget forecasts: expanding regression on PAST quarters only.
    out = _add_forecasts(out, cfg)
    return out


def _ec_forecast(past: pd.DataFrame, target: str, z_now: float,
                 min_q: int) -> float:
    """Mean-reversion forecast: target_change ~ a + b*z, past quarters only."""
    if len(past) < min_q:
        return np.nan
    X = np.c_[np.ones(len(past)), past["z_basket"].values]
    beta, *_ = np.linalg.lstsq(X, past[target].values, rcond=None)
    return float(beta[0] + beta[1] * z_now)


def _add_forecasts(q: pd.DataFrame, cfg: CfoConfig) -> pd.DataFrame:
    fc_basket, fc_basis = [], []
    for i in range(len(q)):
        past = q.iloc[:i]
        fc_basket.append(_ec_forecast(past, "basket_change",
                                      q["z_basket"].iloc[i],
                                      cfg.min_forecast_quarters))
        fc_basis.append(_ec_forecast(past, "basis_hedge_change",
                                     q["z_basket"].iloc[i],
                                     cfg.min_forecast_quarters))
    q["forecast_basket_change_ec"] = fc_basket
    q["forecast_basis_hedge_change_ec"] = fc_basis
    q["forecast_basket_change_rw"] = 0.0
    return q


def policy_net_changes(q: pd.DataFrame, hedge_col: str,
                       coverage: pd.Series | float,
                       carry_bps: float = 0.0) -> pd.Series:
    h = coverage if isinstance(coverage, pd.Series) else pd.Series(
        float(coverage), index=q.index)
    return (q["basket_change"] - h * q[hedge_col]
            + h * carry_bps / 10_000.0)


def summarise_policy(net: pd.Series, coverage: pd.Series | float) -> dict:
    net = net.dropna()
    h = (coverage if isinstance(coverage, pd.Series)
         else pd.Series(float(coverage), index=net.index)).loc[net.index]
    var95, cvar95 = var_cvar(net, 0.95)
    return {
        "n_quarters": int(len(net)),
        "mean_net_cost_change": float(net.mean()),
        "sd_net_cost_change": float(net.std(ddof=1)),
        "variance_net_cost_change": float(net.var(ddof=1)),
        "var95": var95,
        "cvar95": cvar95,
        "worst_quarter": float(net.max()),
        "avg_coverage": float(h.mean()),
        "coverage_turnover": float(h.diff().abs().mean()),
    }


def forecast_metrics(realised: pd.Series, forecast: pd.Series) -> dict:
    df = pd.concat([realised, forecast], axis=1).dropna()
    err = df.iloc[:, 0] - df.iloc[:, 1]      # positive = cost overrun vs budget
    var95, cvar95 = var_cvar(err, 0.95)
    return {
        "n_quarters": int(len(df)),
        "mae": float(err.abs().mean()),
        "rmse": float(np.sqrt((err ** 2).mean())),
        "bias_mean_error": float(err.mean()),
        "error_var95": var95,
        "error_cvar95": cvar95,
        "worst_overrun": float(err.max()),
    }
