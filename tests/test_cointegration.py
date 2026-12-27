import numpy as np
import pandas as pd

from auto_cost_coint.backtest import BacktestConfig, run_walk_forward
from auto_cost_coint.cointegration import bh_fdr, half_life, hedge_ratio, screen_pair


def _frame(y, x):
    idx = pd.bdate_range("2020-01-01", periods=len(y))
    return pd.DataFrame({"Y": y, "X": x}, index=idx)


def test_synthetic_cointegrated_pair_recovered():
    rng = np.random.default_rng(7)
    n = 1500
    x = np.cumsum(rng.normal(0, 0.01, n)) + 4.0          # random walk
    spread = np.zeros(n)
    for t in range(1, n):                                 # OU, half-life ~14d
        spread[t] = 0.95 * spread[t - 1] + rng.normal(0, 0.01)
    y = 0.5 + 1.7 * x + spread                            # known beta = 1.7
    df = _frame(y, x)
    alpha, beta = hedge_ratio(df["Y"], df["X"])
    assert abs(beta - 1.7) < 0.15
    row = screen_pair(df, "Y", "X", "test", "synthetic")
    assert row["eg_pvalue"] < 0.05
    assert row["adf_pvalue"] < 0.05
    assert 3 < row["half_life_days"] < 60


def test_independent_random_walks_not_flagged():
    rng = np.random.default_rng(11)
    n = 1500
    x = np.cumsum(rng.normal(0, 0.01, n)) + 4.0
    y = np.cumsum(rng.normal(0, 0.01, n)) + 3.0
    row = screen_pair(_frame(y, x), "Y", "X", "test", "synthetic")
    assert row["eg_pvalue"] > 0.05


def test_half_life_of_white_noise_is_short_and_random_walk_long():
    rng = np.random.default_rng(3)
    wn = pd.Series(rng.normal(0, 1, 1000))
    rw = pd.Series(np.cumsum(rng.normal(0, 1, 1000)))
    assert half_life(wn) < 5
    assert half_life(rw) > half_life(wn)


def test_bh_fdr_monotone_and_bounded():
    p = pd.Series([0.001, 0.01, 0.04, 0.5])
    q = bh_fdr(p)
    assert (q >= p).all() and (q <= 1).all()
    assert q.is_monotonic_increasing


def test_no_lookahead_future_shock_does_not_change_past_weights():
    """Perturbing prices after a cut date must not change weights up to it."""
    rng = np.random.default_rng(5)
    n = 900
    x = np.cumsum(rng.normal(0, 0.01, n)) + 4.0
    spread = np.zeros(n)
    for t in range(1, n):
        spread[t] = 0.92 * spread[t - 1] + rng.normal(0, 0.02)
    y = 1.2 * x + spread
    df = _frame(y, x)
    cfg = BacktestConfig(formation=252, trade=63)
    base = run_walk_forward(df, [("Y", "X")], cfg)
    shocked = df.copy()
    cut = df.index[600]
    shocked.loc[shocked.index > cut, "Y"] += 5.0   # huge future level shift
    shocked.loc[shocked.index > cut, "X"] -= 5.0
    alt = run_walk_forward(shocked, [("Y", "X")], cfg)
    pd.testing.assert_frame_equal(base["weights"].loc[:cut],
                                  alt["weights"].loc[:cut])
    pd.testing.assert_series_equal(base["gross_returns"].loc[:cut],
                                   alt["gross_returns"].loc[:cut])
