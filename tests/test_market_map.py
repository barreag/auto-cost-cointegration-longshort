from itertools import combinations

import numpy as np
import pandas as pd
import pytest
from statsmodels.tsa.stattools import coint

from auto_cost_coint.market_map import (
    GROUP, GROUPS, adjust, compare_levels, lear_sensitivity, screen,
)


def test_universe_without_duplicates():
    assert len(GROUP) == sum(map(len, GROUPS.values())) == 76
    assert len(GROUPS["OEM"]) * len(GROUPS["Supplier"]) == 494
    assert len(list(combinations(GROUP, 2))) == 2850
    assert "SPY" not in GROUP


def test_two_sided_screen_and_correction():
    rng = np.random.default_rng(543)
    levels = rng.normal(size=(850, 2)).cumsum(axis=0)
    row = compare_levels(levels)
    for i, key in enumerate(("p_ab", "p_ba")):
        assert row[key] == pytest.approx(coint(levels[:, i], levels[:, 1-i])[1], abs=1e-8)
    df = adjust(pd.DataFrame({"p_ab": [.003, .4, .1], "p_ba": [.02, .7, .02]}))
    np.testing.assert_allclose(df.pair_p, [.006, .8, .04])
    np.testing.assert_allclose(df.bonferroni, [.018, 1, .12])
    np.testing.assert_allclose(df.q_bh, [.018, .8, .06])


def test_common_dates_precede_differencing():
    rng = np.random.default_rng(2)
    idx = pd.bdate_range("2016-01-01", periods=900)
    df = pd.DataFrame(rng.normal(size=(900, 3)).cumsum(axis=0), index=idx, columns=list("ABC"))
    df.iloc[::7, 1] = np.nan
    out = screen(df, {"A": "OEM", "B": "Supplier", "C": "FX"})
    assert len(out) == 3
    first = out.iloc[0]
    joint = df[["A", "B"]].dropna()
    assert first.n == len(joint)
    assert first["corr"] == pytest.approx(joint.diff().corr().iloc[0, 1])
    assert out.iloc[1].n == len(df)


def test_controls_remove_common_market_component():
    rng = np.random.default_rng(7)
    data = pd.DataFrame(rng.normal(size=(2000, 6)), index=pd.bdate_range("2015", periods=2000),
                        columns=["LEA", "HG=F", "CPER", "SPY", "GM", "F"])
    for col in ["LEA", "HG=F", "CPER"]:
        data[col] += 3 * data.SPY
    output = lear_sensitivity(data.cumsum()).query("freq=='daily'")
    assert (output.query("controls=='raw'").partial_corr > .8).all()
    assert (output.query("controls=='market_oems'").partial_corr.abs() < .1).all()


def test_relaxation_keeps_global_correction_and_checks_direction():
    from auto_cost_coint.watchlist import investigate

    early = pd.DataFrame(dict(a=["a","b","c"], b=["x"]*3, group_a=["OEM"]*3,
                              group_b=["Supplier"]*3, p_ab=[.02]*3, p_ba=[.7]*3,
                              pair_p=[.04]*3, q_bh=[.6]*3, beta_ab=[1.]*3, corr=[.5]*3))
    recent = early.assign(beta_ab=[1, -1, 1], p_ab=[.02, .04, .5], p_ba=[.5, .3, .07],
                          pair_p=[.04, .08, .14])
    counts, watch = investigate(dict(history=early, recent=recent), early)
    assert len(watch) == 3
    assert counts.repeated.tolist()[:3] == [1, 2, 3]
    assert counts.positive_both.tolist()[:3] == [1, 1, 2]
    assert (counts.positive_fixed_direction == 1).all()
    assert (counts.global_q_recent == 0).all()
