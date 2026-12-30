import numpy as np
import pandas as pd
import pytest

from auto_cost_coint.procurement import (
    SERIES, Cover, Exposure, cost_change, evaluate, load_monthly, metrics,
    policies, quarterly_changes,
)


def changes():
    return pd.DataFrame({
        "sheet": [.10, -.10, 0], "bundles": [.20, -.20, .10],
        "steel": [.08, -.12, 0], "scrap": [.15, -.25, .10],
        "fx": [.25, -.10, .05],
    })


def test_uses_only_adjacent_complete_quarters():
    idx = pd.period_range("2020-01", periods=14, freq="M")
    frame = pd.DataFrame(100., index=idx, columns=list(SERIES))
    frame.loc["2020-05", "bundles"] = np.nan
    frame.loc["2020-12", "sheet"] = 130
    for sample in (frame, frame.drop("2020-05")):
        q = quarterly_changes(sample)
        assert list(q.index.astype(str)) == ["2020Q4"]
        assert q.sheet.iloc[0] == pytest.approx(.10)


def test_cash_flows_and_hedge_signs():
    q = changes()
    mix = Exposure(.2, .1, .5)
    # Reprice a 20 BRL purchase and 2 BRL credit with half of both USD-linked.
    expected = ((22 - 2.4) * 1.125 - 18) / 100
    assert cost_change(q, mix, Cover())[0] == pytest.approx(expected)
    net = cost_change(q, mix, Cover(.5, .75, 1), 25)[0]
    hedge = (20 * .5 * .08 - 2 * .75 * .15) * 1.125 + 9 * .25
    assert net == pytest.approx(expected - hedge / 100 + (10 + 1.5 + 9) * .0025 / 100)


def test_matched_hedges_cancel_and_missing_exposures_cost_nothing():
    q = changes()
    q["steel"], q["scrap"] = q.sheet, q.bundles
    mix = Exposure(.30, .15, .5)
    np.testing.assert_allclose(cost_change(q, mix, Cover(1, 1, 1)), 0, atol=1e-15)
    local = Exposure(.25, 0, 0)
    pd.testing.assert_series_equal(cost_change(q, local, Cover(1, 1, 1), 100),
                                   cost_change(q, local, Cover(1), 100))
    assert policies(mix, .5)["net_steel_fx"].long == pytest.approx(.425)


def test_worst_five_percent_and_scaling():
    stats = metrics(pd.Series(range(47)))
    assert stats["tail_mean"] == 45
    a, b = (evaluate(changes(), [Exposure(s, .1, .5)], .75, [25]) for s in (.1, .2))
    for field in ("sd", "mean", "mae", "p95", "tail_mean", "worst"):
        np.testing.assert_allclose(b[field], 2 * a[field])


def test_invalid_shares_and_negative_charges():
    with pytest.raises(ValueError):
        cost_change(changes(), Exposure(.1, -.1, 1), Cover())
    with pytest.raises(ValueError):
        cost_change(changes(), Exposure(.1, 0, 1), Cover(1.2))
    with pytest.raises(ValueError):
        cost_change(changes(), Exposure(.1, 0, 1), Cover(), -5)


def test_cached_data_integrity(tmp_path):
    for code in SERIES.values():
        (tmp_path / f"{code}.csv").write_text(
            f"observation_date,{code}\n2001-01-01,1\n2001-02-01,2\n")
    assert load_monthly(tmp_path).shape == (2, 5)
    with (tmp_path / "WPU1012.csv").open("a") as f:
        f.write("2001-02-01,2\n")
    with pytest.raises(ValueError, match="WPU1012"):
        load_monthly(tmp_path)
