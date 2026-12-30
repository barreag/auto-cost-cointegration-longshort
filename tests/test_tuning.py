import numpy as np
import pandas as pd
import pytest

from auto_cost_coint import pairs, tuning


def test_selection_limits_and_fallback():
    train = pd.DataFrame([
        ("a", "train", rule, phase, trades, net, stress)
        for rule, trades, net, stress in [
            (0, 9, .08, .04), (1, 8, .50, .45), (2, 12, .06, .05),
            (3, 15, .15, .02), (4, 12, .13, .08), (5, 13, .25, -.01)]
        for phase in range(3)
    ], columns=["pair", "period", "rule", "phase", "trades", "net", "stress"])
    train.loc[(train.rule == 5) & (train.phase == 0), "stress"] = .8
    assert tuning.select(train) == 4
    assert tuning.select(train[train.rule <= 2]) == 0
    with pytest.raises(ValueError):
        tuning.select(train.assign(period="test"))
    with pytest.raises(ValueError):
        tuning.select(train.assign(pair=train.phase))


def flat_fit(form, names, cfg):
    return [dict(y="A", x="B", p=.05, beta=.5, alpha=0, mean=0, std=.01)]


@pytest.fixture
def prices(monkeypatch):
    monkeypatch.setattr(tuning, "_select_pairs", flat_fit)
    monkeypatch.setattr(pairs, "_select_pairs", flat_fit)
    idx = pd.bdate_range("2021-06-01", "2023-06-30")
    z = np.resize([0., -2.3, -2.5, -.2, .1, 1.6, 2.3, 1.5, 0.], len(idx))
    return pd.DataFrame({"A": np.exp(z*.01), "B": 1.}, index=idx)


@pytest.mark.parametrize("rule", [0, 9, 12, 21, 26])
def test_cached_replay_matches_existing_runner(prices, rule):
    history = tuning.PairHistory(prices, "A", "B")
    cfg = tuning.RULES[rule]
    for phase in range(3):
        _, _, original = pairs.run_pair(prices, "A", "B", cfg, offset=phase*cfg.trade//3)
        m = original.loc[pairs.SPLIT:, "net"] / original.loc[original.index < pairs.SPLIT, "net"].iloc[-1]
        run = history.replay(rule, phase, "test")
        np.testing.assert_allclose(m, run.equity)
        assert np.prod([1 + t["net"] for t in run.trades]) == pytest.approx(run.stats["net"]+1)


def test_later_data_cannot_change_training(prices):
    history = tuning.PairHistory(prices, "A", "B")
    before = history.replay(0, 0, "train")
    prices.loc[pairs.SPLIT:, "A"] *= 10
    after = tuning.PairHistory(prices, "A", "B").replay(0, 0, "train")
    assert before.stats == after.stats
    assert before.trades == after.trades
    assert before.equity.index.max() < pairs.SPLIT


def test_fill_delay_and_equal_sizing(prices):
    history = tuning.PairHistory(prices, "A", "B")
    for phase in range(3):
        run = history.replay(0, phase, "test", delay=1, equal_dollars=True)
        assert run.trades
        for trade in run.trades:
            assert trade["long_weight"] == .5
            assert prices.index.get_loc(trade["entry"])-prices.index.get_loc(trade["signal"]) == 2
            assert trade["exit"] > trade["entry"]


@pytest.mark.parametrize("daily", [False, True])
def test_zscore_uses_separate_trailing_window(prices, daily):
    prices.iloc[300::11, 0] *= 1.05
    history = tuning.PairHistory(prices, "A", "B")
    run = history.replay(0, 0, "test", formation=126, z_window=63, daily_z=daily)
    assert run.trades
    assert run.stats["formation"] == 126
    assert run.stats["eligible"] == history.replay(0, 0, "test", formation=126).stats["eligible"]
    for trade in run.trades:
        signal = history.pair.index.get_loc(trade["signal"])
        fill = history.pair.index.get_loc(trade["entry"])
        refit = history.split + (fill - history.split) // 63 * 63
        end = signal if daily else refit
        spreads = history.logp.A - .5 * history.logp.B
        reference = spreads.iloc[end-63:end]
        expected = (spreads.iloc[signal] - reference.mean()) / reference.std()
        assert trade["z"] == pytest.approx(expected)


def test_date_bounded_replay_uses_earlier_prices_and_closes_before_end(prices):
    history = tuning.PairHistory(prices, "A", "B")
    start, end = pd.Timestamp("2023-02-01"), pd.Timestamp("2023-04-01")
    run = history.replay(0, 0, "sample", bounds=(start, end))
    assert run.equity.index.equals(prices.loc[start:end].index)
    assert run.trades and run.stats["eligible"] == 1
    for trade in run.trades:
        assert start <= trade["entry"] < trade["exit"] < end


def test_constant_regime_schedule_reproduces_fixed_windows(prices):
    prices.iloc[300::11, 0] *= 1.05
    history = tuning.PairHistory(prices, "A", "B")
    seen = []

    def windows_at(asof):
        seen.append(asof)
        return 126, 42

    fixed = history.replay(0, 0, "test", formation=126, z_window=42, daily_z=True)
    adaptive = history.replay(0, 0, "test", formation=126, z_window=42, daily_z=True,
                              windows_at=windows_at)
    assert seen[0] == prices.index[history.split - 1]
    assert fixed.trades
    assert adaptive.stats == fixed.stats
    assert adaptive.trades == fixed.trades
    pd.testing.assert_series_equal(adaptive.equity, fixed.equity)
