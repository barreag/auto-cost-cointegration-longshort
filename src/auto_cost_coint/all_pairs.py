"""Exhaustive all-pairs cointegration exploration (EXPLORATORY).

Augusto asked (2026-12-27) to test *all* potential pairs from the 19 series
and to explore the mathematical concept beyond correlation. This module is
that exploration. It is deliberately labelled exploratory everywhere: with
171 unordered pairs (342 directional Engle-Granger tests), false discoveries
are guaranteed by construction, so every claim criterion here is stated
against a multiple-testing correction and against a simulated null.

Mathematics, briefly
--------------------
Correlation is about co-movement of *changes* (returns). Cointegration is
about *levels*: two I(1) series (each with a unit root; shocks permanent,
variance of the level growing with horizon) are cointegrated iff some
linear combination of them is I(0) (stationary; variance bounded as the
horizon grows). That stationary combination is the spread, and by the
Granger representation theorem its existence is equivalent to an
error-correction representation: changes respond to last period's spread
deviation. High return correlation is therefore neither necessary nor
sufficient: two series can move together day to day while their levels
drift arbitrarily far apart (correlated random walks), and a cointegrated
pair can have modest daily correlation if the error-correction is slow.

Engle-Granger (EG) tests this by regressing logY on logX and running an
augmented Dickey-Fuller test on the residuals, with MacKinnon p-values
(the residual-based null distribution is not the usual ADF one). EG is
normalisation-asymmetric: regressing Y on X and X on Y give different
residuals and different p-values, so this module always runs BOTH
directions and treats the family size as 342 directional tests.

Implementation note: ``eg_test`` is a Gram-matrix re-implementation of
statsmodels' ``coint(trend='c', autolag='aic')`` (OLS cointegrating
regression, residual ADF with no constant, AIC lag choice on a common
sample, refit at the chosen lag, MacKinnon p-value with N=2). It exists
because the null simulation needs ~10k EG tests; it is validated against
statsmodels in tests/test_all_pairs.py and reproduces its p-values to
numerical precision on the pairs checked.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
from statsmodels.tsa.adfvalues import mackinnonp
from statsmodels.tsa.stattools import adfuller
from statsmodels.tsa.vector_ar.vecm import coint_johansen

from .cointegration import bh_fdr, half_life
from .universe import COMMODITY_CHAINS, CORE_COMMODITIES, FX

SERIES: list[str] = CORE_COMMODITIES + list(FX)  # 11 commodities + 8 FX = 19
_CHAIN_OF = {t: chain for chain, members in COMMODITY_CHAINS.items()
             for t in members}
_FX_SET = set(FX)


def pair_type(a: str, b: str) -> str:
    """within_chain / cross_commodity / commodity_fx / fx_fx."""
    a_fx, b_fx = a in _FX_SET, b in _FX_SET
    if a_fx and b_fx:
        return "fx_fx"
    if a_fx or b_fx:
        return "commodity_fx"
    if _CHAIN_OF.get(a) == _CHAIN_OF.get(b):
        return "within_chain"
    return "cross_commodity"


def _adf_aic_no_const(e: np.ndarray) -> tuple[float, int]:
    """ADF t-stat (no constant) with AIC lag choice, as in statsmodels."""
    n = len(e)
    maxlag = int(np.ceil(12.0 * (n / 100.0) ** 0.25))
    maxlag = min(n // 2 - 2, maxlag)
    de = np.diff(e)
    # Common sample for lag comparison: rows t = maxlag .. len(de)-1,
    # Y = de[t], regressors e[t], de[t-1], ..., de[t-maxlag].
    y = de[maxlag:]
    cols = [e[maxlag:len(e) - 1]] + [de[maxlag - i:len(de) - i]
                                      for i in range(1, maxlag + 1)]
    x = np.column_stack(cols)
    gram, g, yy, m = x.T @ x, x.T @ y, float(y @ y), len(y)
    best_aic, best_lag = np.inf, 0
    for lag in range(maxlag + 1):
        k = lag + 1
        coef = np.linalg.solve(gram[:k, :k], g[:k])
        rss = yy - float(coef @ g[:k])
        aic = m * np.log(rss / m) + 2 * k
        if aic < best_aic:
            best_aic, best_lag = aic, lag
    # Refit at the chosen lag on its full sample (statsmodels does this).
    lag = best_lag
    y2 = de[lag:]
    cols2 = [e[lag:len(e) - 1]] + [de[lag - i:len(de) - i]
                                   for i in range(1, lag + 1)]
    x2 = np.column_stack(cols2)
    coef, *_ = np.linalg.lstsq(x2, y2, rcond=None)
    resid = y2 - x2 @ coef
    rss = float(resid @ resid)
    cov = (rss / (len(y2) - lag - 1)) * np.linalg.inv(x2.T @ x2)
    return float(coef[0] / np.sqrt(cov[0, 0])), lag


def eg_test(y: np.ndarray, x: np.ndarray) -> dict:
    """One directional Engle-Granger test: logY = alpha + beta*logX."""
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    n = len(y)
    design = np.c_[np.ones(n), x]
    coef, *_ = np.linalg.lstsq(design, y, rcond=None)
    spread = y - design @ coef
    t_stat, lag = _adf_aic_no_const(spread)
    p = float(mackinnonp(t_stat, regression="c", N=2))
    return {"p": p, "t": t_stat, "adf_lag": lag,
            "alpha": float(coef[0]), "beta": float(coef[1]),
            "spread": spread}


def variance_ratio(spread: pd.Series, horizon: int = 63) -> float:
    """Var(spread change over h days) / (h * Var(1d change)).

    For a random-walk spread this is ~1 at every horizon; for a stationary
    (cointegrated) spread it falls toward 0 as h grows, because the spread
    cannot wander further than its stationary distribution allows. It is a
    scale-free visual of the I(0) vs I(1) distinction.
    """
    s = spread.dropna()
    if len(s) <= horizon + 10:
        return float("nan")
    var_1d = s.diff().var()
    if not np.isfinite(var_1d) or var_1d <= 0:
        return float("nan")
    return float(s.diff(horizon).var() / (horizon * var_1d))


def _direction_stats(pair: pd.DataFrame, y: str, x: str) -> dict:
    res = eg_test(pair[y].values, pair[x].values)
    spread = pd.Series(res["spread"], index=pair.index)
    return {**res, "spread_series": spread,
            "half_life": half_life(spread),
            "spread_std": float(spread.std())}


def screen_all_pairs(logp: pd.DataFrame) -> pd.DataFrame:
    """All 171 unordered pairs, both EG directions, stability, tiers."""
    cols = [c for c in SERIES if c in logp.columns]
    rows = []
    for a, b in itertools.combinations(cols, 2):
        pair = logp[[a, b]].dropna()
        fwd = _direction_stats(pair, a, b)   # a on b
        rev = _direction_stats(pair, b, a)   # b on a
        primary = fwd if fwd["p"] <= rev["p"] else rev
        # Split-sample persistence (by observation count) + beta stability
        # in the primary direction.
        py, px = (a, b) if primary is fwd else (b, a)
        half = len(pair) // 2
        first, second = pair.iloc[:half], pair.iloc[half:]
        p_first = min(eg_test(first[a].values, first[b].values)["p"],
                      eg_test(first[b].values, first[a].values)["p"])
        p_second = min(eg_test(second[a].values, second[b].values)["p"],
                       eg_test(second[b].values, second[a].values)["p"])
        beta_first = eg_test(first[py].values, first[px].values)["beta"]
        beta_second = eg_test(second[py].values, second[px].values)["beta"]
        rets = pair.diff().dropna()
        rows.append({
            "y": a, "x": b, "pair_type": pair_type(a, b),
            "chain_y": _CHAIN_OF.get(a, "fx"), "chain_x": _CHAIN_OF.get(b, "fx"),
            "n_obs": len(pair),
            "start": str(pair.index.min().date()),
            "end": str(pair.index.max().date()),
            "eg_p_yx": fwd["p"], "eg_p_xy": rev["p"],
            "eg_p_min": min(fwd["p"], rev["p"]),
            "eg_p_max": max(fwd["p"], rev["p"]),
            "primary_direction": f"{py}~{px}",
            "beta_yx": fwd["beta"], "beta_xy": rev["beta"],
            "adf_p_primary": float(adfuller(
                primary["spread_series"], autolag="AIC",
                result_object=False)[1]),
            "half_life_primary_days": primary["half_life"],
            "half_life_yx_days": fwd["half_life"],
            "half_life_xy_days": rev["half_life"],
            "spread_std_primary": primary["spread_std"],
            "return_corr": float(rets[a].corr(rets[b])),
            "log_level_corr": float(pair[a].corr(pair[b])),
            "variance_ratio_63d": variance_ratio(primary["spread_series"], 63),
            "eg_p_min_first_half": p_first,
            "eg_p_min_second_half": p_second,
            "beta_primary_first_half": beta_first,
            "beta_primary_second_half": beta_second,
        })
    df = pd.DataFrame(rows)
    # Family = 342 directional tests. Bonferroni on the min-p is the
    # primary claim criterion; FDR q across the 171 min-p values is the
    # exploratory companion (it does not price the direction choice).
    df["eg_p_bonferroni_342"] = np.clip(df["eg_p_min"] * 342, 0, 1)
    df["eg_q_fdr_171_minp"] = bh_fdr(df["eg_p_min"])
    df = classify_tiers(df)
    return df.sort_values("eg_p_min").reset_index(drop=True)


def classify_tiers(df: pd.DataFrame) -> pd.DataFrame:
    """Tier A/B/C with explicit, pre-stated criteria (see report).

    Tier A (survives everything): Bonferroni-342 p < 0.05 AND FDR q < 0.05
    AND primary half-life 2..90d AND both directional betas in [0.2, 3]
    (degenerate-hedge guard) AND subsample persistence (min-p < 0.10 in
    both halves, beta same sign and within a factor 2 across halves).
    Tier B: raw min-p < 0.05 but fails at least one Tier A criterion.
    Tier C: the rest. Tiers are about statistical evidence, NOT tradability.
    """
    df = df.copy()
    beta_ratio = df["beta_primary_second_half"] / df["beta_primary_first_half"]
    tier_a = (
        (df["eg_p_bonferroni_342"] < 0.05)
        & (df["eg_q_fdr_171_minp"] < 0.05)
        & df["half_life_primary_days"].between(2, 90)
        & df["beta_yx"].between(0.2, 3.0)
        & df["beta_xy"].between(0.2, 3.0)
        & (df["eg_p_min_first_half"] < 0.10)
        & (df["eg_p_min_second_half"] < 0.10)
        & (np.sign(df["beta_primary_first_half"])
           == np.sign(df["beta_primary_second_half"]))
        & beta_ratio.between(0.5, 2.0)
    )
    df["tier"] = np.where(tier_a, "A",
                          np.where(df["eg_p_min"] < 0.05, "B", "C"))
    return df


def add_johansen(df: pd.DataFrame, logp: pd.DataFrame,
                 top_n: int = 20) -> pd.DataFrame:
    """Bivariate Johansen trace test for the top_n pairs by min-p.

    Johansen is symmetric in the two series (no normalisation choice), so
    it is the natural cross-check on EG's direction asymmetry. det_order=0
    (constant in the cointegrating relation), k_ar_diff=1.
    """
    df = df.copy()
    for col in ["johansen_trace_rank0", "johansen_crit95_rank0",
                "johansen_reject_rank0_95", "johansen_trace_rank1",
                "johansen_crit95_rank1", "johansen_reject_rank1_95"]:
        df[col] = np.nan
    for idx in df.head(top_n).index:
        a, b = df.loc[idx, "y"], df.loc[idx, "x"]
        pair = logp[[a, b]].dropna()
        try:
            res = coint_johansen(pair.values, det_order=0, k_ar_diff=1)
        except Exception:  # noqa: BLE001 - leave NaN, report shows gap
            continue
        df.loc[idx, "johansen_trace_rank0"] = float(res.lr1[0])
        df.loc[idx, "johansen_crit95_rank0"] = float(res.cvt[0, 1])
        df.loc[idx, "johansen_reject_rank0_95"] = float(res.lr1[0] > res.cvt[0, 1])
        df.loc[idx, "johansen_trace_rank1"] = float(res.lr1[1])
        df.loc[idx, "johansen_crit95_rank1"] = float(res.cvt[1, 1])
        df.loc[idx, "johansen_reject_rank1_95"] = float(res.lr1[1] > res.cvt[1, 1])
    return df


def _screen_pvalues(sim: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(p_min per unordered pair, all directional p) for a simulated panel."""
    n_series = sim.shape[1]
    p_min, p_all = [], []
    for i, j in itertools.combinations(range(n_series), 2):
        p_ij = eg_test(sim[:, i], sim[:, j])["p"]
        p_ji = eg_test(sim[:, j], sim[:, i])["p"]
        p_min.append(min(p_ij, p_ji))
        p_all.extend([p_ij, p_ji])
    return np.array(p_min), np.array(p_all)


def _summarise_screen(p_min: np.ndarray, p_all: np.ndarray) -> dict:
    q = bh_fdr(pd.Series(p_min)).values
    return {
        "n_pairs_minp_lt_005": int((p_min < 0.05).sum()),
        "n_directional_p_lt_005": int((p_all < 0.05).sum()),
        "min_p": float(p_min.min()),
        "n_fdr_q_lt_005": int((q < 0.05).sum()),
        "n_bonferroni342_lt_005": int((p_min * 342 < 0.05).sum()),
    }


def null_simulation(logp: pd.DataFrame, reps: int = 50,
                    seed: int = 20261227) -> pd.DataFrame:
    """Independent random walks, matched length/vol: the mining null.

    19 driftless random walks, length = median observed series length,
    innovation sd = each series' observed daily log-change sd. The exact
    same 171-pair / 342-direction screen is run per replication. Under
    this null there is NO cointegration anywhere, so every 'discovery'
    is a false discovery — this is the distribution the observed counts
    must beat, not a rhetorical warning.
    """
    cols = [c for c in SERIES if c in logp.columns]
    vols = logp[cols].diff().std().values
    length = int(np.median(logp[cols].count().values))
    rng = np.random.default_rng(seed)
    rows = []
    for rep in range(reps):
        sim = np.cumsum(rng.normal(0.0, 1.0, size=(length, len(cols)))
                        * vols, axis=0)
        p_min, p_all = _screen_pvalues(sim)
        rows.append({"rep": rep, "length": length,
                     **_summarise_screen(p_min, p_all)})
    return pd.DataFrame(rows)


def positive_control(reps: int = 50, seed: int = 20261228,
                     n_true_pairs: int = 5, phi: float = 0.97,
                     length: int = 3000) -> pd.DataFrame:
    """Inject known cointegrated pairs; measure detection vs false alarms.

    Each rep: 19 series, of which n_true_pairs disjoint pairs are
    cointegrated by construction (y = 0.8*x + AR(1) spread, phi=0.97,
    half-life ~23d); the rest are independent random walks. Reports how
    often the screen finds the true pairs (raw and Bonferroni) and how
    many false pairs it flags alongside.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for rep in range(reps):
        sim = np.cumsum(rng.normal(0, 0.01, size=(length, 19)), axis=0)
        true_idx = []
        for k in range(n_true_pairs):
            i, j = 2 * k, 2 * k + 1
            spread = np.zeros(length)
            shocks = rng.normal(0, 0.01, length)
            for t in range(1, length):
                spread[t] = phi * spread[t - 1] + shocks[t]
            sim[:, i] = 0.8 * sim[:, j] + spread
            true_idx.append((i, j))
        p_min, _p_all = _screen_pvalues(sim)
        pair_list = list(itertools.combinations(range(19), 2))
        true_mask = np.array([p in true_idx for p in pair_list])
        rows.append({
            "rep": rep,
            "true_detected_raw_005": int((p_min[true_mask] < 0.05).sum()),
            "true_detected_bonferroni342":
                int((p_min[true_mask] * 342 < 0.05).sum()),
            "false_flagged_raw_005": int((p_min[~true_mask] < 0.05).sum()),
            "false_bonferroni342":
                int((p_min[~true_mask] * 342 < 0.05).sum()),
            "n_true_pairs": n_true_pairs,
        })
    return pd.DataFrame(rows)
