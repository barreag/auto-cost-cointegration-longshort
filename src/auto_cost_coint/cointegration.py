"""Engle-Granger screening, OU half-life, multiple-testing adjustment."""
from __future__ import annotations

import numpy as np
import pandas as pd
from statsmodels.regression.linear_model import OLS
from statsmodels.tools.tools import add_constant
from statsmodels.tsa.stattools import adfuller, coint


def hedge_ratio(y: pd.Series, x: pd.Series) -> tuple[float, float]:
    """OLS logY = alpha + beta*logX. Returns (alpha, beta)."""
    fit = OLS(y.values, add_constant(x.values)).fit()
    return float(fit.params[0]), float(fit.params[1])


def half_life(spread: pd.Series) -> float:
    """OU half-life in days from AR(1) on spread changes. inf if no reversion."""
    s = spread.dropna()
    if len(s) < 30:
        return float("inf")
    lag = s.shift(1).dropna()
    delta = s.diff().dropna()
    lag = lag.loc[delta.index]
    fit = OLS(delta.values, add_constant(lag.values)).fit()
    lam = float(fit.params[1])  # delta = a + lam * s_{t-1}; reversion if lam<0
    if lam >= 0:
        return float("inf")
    phi = 1 + lam  # AR(1) coefficient
    if phi <= 0:  # white-noise-like / oscillatory: reverts within a day
        return 0.5
    return float(-np.log(2) / np.log(phi))


def screen_pair(logp: pd.DataFrame, y: str, x: str, layer: str, group: str) -> dict:
    pair = logp[[y, x]].dropna()
    base = {"layer": layer, "group": group, "y": y, "x": x, "n_obs": len(pair),
            "start": str(pair.index.min().date()) if len(pair) else "",
            "end": str(pair.index.max().date()) if len(pair) else ""}
    if len(pair) < 252:
        return {**base, "eg_pvalue": np.nan, "adf_pvalue": np.nan,
                "hedge_ratio_beta": np.nan, "half_life_days": np.nan,
                "spread_std": np.nan, "note": "insufficient history (<252 obs)"}
    alpha, beta = hedge_ratio(pair[y], pair[x])
    spread = pair[y] - alpha - beta * pair[x]
    # Engle-Granger: statsmodels coint (MacKinnon p-values), trend='c'.
    _t, eg_p, _crit = coint(pair[y], pair[x], trend="c", autolag="aic")
    adf_p = float(adfuller(spread, autolag="AIC", result_object=False)[1])
    return {**base, "eg_pvalue": float(eg_p), "adf_pvalue": adf_p,
            "hedge_ratio_beta": beta, "alpha": alpha,
            "half_life_days": half_life(spread),
            "spread_std": float(spread.std()), "note": ""}


def bh_fdr(pvalues: pd.Series) -> pd.Series:
    """Benjamini-Hochberg adjusted p-values (q-values)."""
    p = pvalues.astype(float)
    out = pd.Series(np.nan, index=p.index)
    valid = p.dropna().sort_values()
    m = len(valid)
    if m == 0:
        return out
    q = valid.values * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out.loc[valid.index] = np.clip(q, 0, 1)
    return out


def add_multiple_testing(df: pd.DataFrame) -> pd.DataFrame:
    """Raw p + BH-FDR within layer + Bonferroni within layer + counts."""
    df = df.copy()
    df["eg_qvalue_bh_within_layer"] = np.nan
    df["eg_p_bonferroni_within_layer"] = np.nan
    df["n_tested_in_layer"] = 0
    for layer, idx in df.groupby("layer").groups.items():
        sub = df.loc[idx]
        df.loc[idx, "eg_qvalue_bh_within_layer"] = bh_fdr(sub["eg_pvalue"])
        m = int(sub["eg_pvalue"].notna().sum())
        df.loc[idx, "eg_p_bonferroni_within_layer"] = np.clip(sub["eg_pvalue"] * m, 0, 1)
        df.loc[idx, "n_tested_in_layer"] = m
    return df.sort_values(["layer", "eg_pvalue"]).reset_index(drop=True)
