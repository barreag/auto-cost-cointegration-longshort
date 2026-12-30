import numpy as np
import pandas as pd
import pytest

from auto_cost_coint.procurement import Cover, Exposure, cost_change
from auto_cost_coint.steel import (
    GRID, MIXES, STRESSES, apply_cover, cash_matrix, compare, read_changes,
    replay, resample_indices, sensitivity,
)


def sample():
    rng = np.random.default_rng(123)
    return pd.DataFrame(rng.normal(0, .12, (50, 5)), columns=STRESSES.columns,
                        index=pd.period_range("2006Q1", periods=50, freq="Q"))


def test_all_grid_paths_match_pilot():
    mix = Exposure(.2, .1, .5)
    cash = cash_matrix(STRESSES, mix, 25)
    assert len(np.unique(GRID, axis=0)) == 125
    for cover in GRID:
        np.testing.assert_allclose(apply_cover(cash, cover),
                                   cost_change(STRESSES, mix, Cover(*cover), 25), atol=1e-15)


def test_decisions_unaffected_by_publication_gap_or_future():
    q = sample()
    other = q.copy()
    other.loc["2015Q3":] *= -3
    for a, b in zip(replay(q, 25), replay(other, 25)):
        for key in ("frozen", "robust", "tailored", "tailored_no_short"):
            # 2016Q1 can use at most 2015Q2.
            np.testing.assert_array_equal(a[2][key][:5], b[2][key][:5])
        assert (a[2]["tailored_no_short"][:, 1] == 0).all()
        assert (a[2]["frozen"] == a[2]["robust"][0]).all()


def test_worst_mix_and_individual_fit():
    runs = list(replay(sample(), 100))
    loss = np.stack([grid.train_rmse for _, _, _, grid in runs])
    assert len(runs) == len(MIXES)
    for i, (mix, cash, choices, grid) in enumerate(runs):
        np.testing.assert_array_equal(choices["robust"][0], GRID[loss.max(axis=0).argmin()])
        np.testing.assert_array_equal(choices["tailored"][0], GRID[loss[i].argmin()])
        if mix.credit == 0:
            assert (choices["tailored"][:, 1] == 0).all()
        if mix.usd_share == 0:
            assert (choices["tailored"][:, 2] == 0).all()


def test_paired_blocks_and_volume():
    q = sample()
    idx = q.loc["2015Q1":].index
    mix, cash, choices, grid = next(replay(q, 25))
    blocks = resample_indices(len(idx), draws=100)
    np.testing.assert_array_equal(np.diff(blocks[:, :4], axis=1) % len(idx), 1)
    scores, net = compare(idx, cash, choices, blocks)
    ref = scores.set_index("policy").loc["steel_fx"]
    assert ref.delta_low == ref.delta_high == 0
    risk = sensitivity(idx, net, blocks).set_index(["usage", "policy"])
    assert risk.loc[(.7, "open"), "rmse"] == pytest.approx(.7*risk.loc[(1, "open"), "rmse"])
    assert risk.loc[(1, "steel_fx"), "rmse"] == pytest.approx(ref.rmse)
    assert risk.loc[(1, "spread_fx_100"), "delta_vs_full"] == pytest.approx(0)


@pytest.mark.parametrize("issue", ["gap", "duplicate", "nonfinite", "invalid_price"])
def test_reject_broken_quarter_history(tmp_path, issue):
    q = sample()
    if issue == "gap":
        q = q.drop(q.index[5])
    elif issue == "duplicate":
        q = pd.concat([q, q.iloc[[-1]]])
    else:
        q.iloc[0, 0] = np.nan if issue == "nonfinite" else -1
    path = tmp_path / "q.csv"
    q.to_csv(path, index_label="quarter")
    with pytest.raises(ValueError, match="contiguous"):
        read_changes(path)
