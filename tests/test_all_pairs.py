"""All-pairs exploration: count, EG equivalence, tiers, simulation sanity."""
import itertools

import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import coint

from auto_cost_coint.all_pairs import (
    SERIES, classify_tiers, eg_test, pair_type, screen_all_pairs,
    variance_ratio,
)
from auto_cost_coint.cointegration import bh_fdr


def test_pair_count_is_171_and_types_partition():
    pairs = list(itertools.combinations(SERIES, 2))
    assert len(SERIES) == 19
    assert len(pairs) == 171
    counts = pd.Series([pair_type(a, b) for a, b in pairs]).value_counts()
    assert counts["within_chain"] == 13
    assert counts["cross_commodity"] == 42
    assert counts["commodity_fx"] == 88
    assert counts["fx_fx"] == 28


def test_fast_eg_matches_statsmodels():
    """Gram-matrix EG must reproduce statsmodels coint p-values."""
    rng = np.random.default_rng(42)
    n = 1200
    x = np.cumsum(rng.normal(0, 0.01, n)) + 4.0
    spread = np.zeros(n)
    for t in range(1, n):
        spread[t] = 0.97 * spread[t - 1] + rng.normal(0, 0.01)
    y = 0.5 + 0.8 * x + spread
    z = np.cumsum(rng.normal(0, 0.01, n)) + 3.0  # independent walk
    for a, b in [(y, x), (x, y), (y, z), (z, x)]:
        fast = eg_test(a, b)["p"]
        ref = float(coint(a, b, trend="c", autolag="aic")[1])
        assert abs(fast - ref) < 1e-9


def test_simulated_cointegrated_detected_independent_usually_not():
    rng = np.random.default_rng(7)
    n = 3000
    x = np.cumsum(rng.normal(0, 0.01, n))
    spread = np.zeros(n)
    for t in range(1, n):
        spread[t] = 0.97 * spread[t - 1] + rng.normal(0, 0.01)
    y = 0.8 * x + spread
    assert min(eg_test(y, x)["p"], eg_test(x, y)["p"]) < 0.05
    # Independent walks: min-p<0.05 should be uncommon (~10% by
    # construction over two directions); allow generous bound.
    flags = 0
    reps = 40
    for _ in range(reps):
        a = np.cumsum(rng.normal(0, 0.01, n))
        b = np.cumsum(rng.normal(0, 0.01, n))
        flags += min(eg_test(a, b)["p"], eg_test(b, a)["p"]) < 0.05
    assert flags / reps < 0.35


def test_tier_logic_explicit_criteria():
    base = dict(eg_p_min=1e-5, eg_p_bonferroni_342=0.003,
                eg_q_fdr_171_minp=0.002, half_life_primary_days=20.0,
                beta_yx=0.9, beta_xy=1.05, eg_p_min_first_half=0.01,
                eg_p_min_second_half=0.02, beta_primary_first_half=0.85,
                beta_primary_second_half=0.95)
    rows = [base,
            {**base, "beta_yx": 0.17},               # degenerate beta
            {**base, "eg_p_min_second_half": 0.40},  # no persistence
            {**base, "eg_p_min": 0.20,
             "eg_p_bonferroni_342": 1.0, "eg_q_fdr_171_minp": 0.6}]
    out = classify_tiers(pd.DataFrame(rows))
    assert out["tier"].tolist() == ["A", "B", "B", "C"]


def test_fdr_monotone_and_variance_ratio_stationary_vs_rw():
    p = pd.Series([0.0001, 0.001, 0.01, 0.04, 0.5, 0.9])
    q = bh_fdr(p)
    assert (q >= p).all() and (q <= 1).all() and q.is_monotonic_increasing
    rng = np.random.default_rng(3)
    stationary = pd.Series(rng.normal(0, 1, 3000))
    rw = pd.Series(np.cumsum(rng.normal(0, 1, 3000)))
    assert variance_ratio(stationary, 63) < 0.1
    assert variance_ratio(rw, 63) > 0.4


def test_screen_all_pairs_small_panel_shape():
    """Screen runs end-to-end on a synthetic 19-series panel (short)."""
    rng = np.random.default_rng(1)
    n = 600
    data = {s: np.cumsum(rng.normal(0, 0.01, n)) + 4.0 for s in SERIES}
    idx = pd.bdate_range("2020-01-01", periods=n)
    df = screen_all_pairs(pd.DataFrame(data, index=idx))
    assert len(df) == 171
    assert df["eg_p_min"].between(0, 1).all()
    assert set(df["tier"]) <= {"A", "B", "C"}
    assert (df["eg_p_bonferroni_342"]
            == np.clip(df["eg_p_min"] * 342, 0, 1)).all()
