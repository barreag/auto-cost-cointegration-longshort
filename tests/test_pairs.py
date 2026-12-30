import numpy as np
import pandas as pd
import pytest

from auto_cost_coint import pairs
from auto_cost_coint.backtest import BacktestConfig


def test_next_close_stop_block_and_mean_cross():
    z = np.array([4.3, 3, 0, -2, -2.5, 1.1, 2, 4, 3, .1, 2.5, 3, 3])
    assert list(pairs.signals(z, 1, len(z), BacktestConfig())) == [
        (4, 6, -1, "mean"), (7, 8, 1, "stop"), (11, 12, 1, "time")]


def test_unfinished_window_keeps_open_trade_and_pending_next_close():
    cfg = BacktestConfig(trade=7)
    assert list(pairs.signals(np.array([2.5]), 1, 8, cfg, observed_stop=1)) == [
        (1, 7, 1, "time")]
    assert list(pairs.signals(np.array([2.5, 2.1]), 1, 8, cfg, observed_stop=2)) == [
        (1, 7, 1, "time")]
    assert list(pairs.signals(np.array([2.5, 2.1, .3]), 1, 8, cfg, observed_stop=3)) == [
        (1, 3, 1, "mean")]


def test_fixed_units_and_borrow():
    # Short one third of equity, long two thirds of future.
    prices = pd.DataFrame([[100, 50], [90, 55]], index=pd.to_datetime(["2025-01-03", "2025-01-06"]))
    path, turnover, borrow = pairs.trade_path(prices, beta=2., side=1., symbols=("LEA", "HG=F"))
    assert turnover == pytest.approx(1 + .9/3 + 1.1*2/3)
    assert borrow == pytest.approx(1/365)
    assert path[0, 1] == pytest.approx(-.001)
    assert path[-1, 0] == pytest.approx(.1)
    assert path[-1, 1] == pytest.approx(.1 - turnover*.001 - borrow*.02)
    assert path[-1, 2] == pytest.approx(.1 - turnover*.0025 - borrow*.05)
    assert pairs.trade_path(prices, beta=2, side=-1, symbols=("LEA", "HG=F"))[2] == 0


def test_fx_leg_uses_usd_value_of_currency_and_keeps_equity_borrow():
    dates = pd.to_datetime(["2025-01-03", "2025-01-06"])
    prices = pd.DataFrame([[100, 150], [90, 120]], index=dates)
    path, turnover, borrow = pairs.trade_path(
        prices, beta=1., side=1., symbols=("ALV", "JPY"), fx_symbols={"JPY"})
    # Short half a dollar of ALV and half a dollar of JPY.
    assert path[-1, 0] == pytest.approx(.05 - .125)
    assert turnover == pytest.approx(1 + .45 + .625)
    assert borrow == pytest.approx(1.5 / 365)
    assert pairs.trade_path(prices, beta=1., side=1., symbols=("CAD", "JPY"),
                            fx_symbols={"CAD", "JPY"})[2] == 0


def test_marks_and_period_split(monkeypatch):
    dates = pd.bdate_range("2022-12-16", periods=25)
    z = np.tile([0, 2.5, 2.1, 0, 0], 5)
    prices = pd.DataFrame({"a": np.exp(z*.01), "b": 1.}, index=dates)
    def fit(form, names, cfg):
        return [dict(y="a", x="b", beta=1., mean=0., alpha=0., std=.01)]
    monkeypatch.setattr(pairs, "_select_pairs", fit)
    cfg = BacktestConfig(formation=4, trade=7)
    trades, windows, marks = pairs.run_pair(prices, "a", "b", cfg)
    assert len(trades) > 1
    assert (trades.entry > trades.signal).all()
    assert (trades.exit > trades.entry).all()
    assert (trades.entry.dt.year == trades.exit.dt.year).all()
    assert not marks.isna().any().any()
    for key in marks:
        assert marks[key].iloc[-1] == pytest.approx((1 + trades[key]).prod())
    row = pairs.summarize("demo", "a", "b", trades, windows, marks)
    assert (1 + row["early_net"])*(1 + row["late_net"]) == pytest.approx(1+row["net"])


def test_no_duplicates_and_no_fx():
    names = [frozenset((y, x)) for _, y, x in pairs.candidates()]
    assert len(names) == len(set(names))
    assert all(len(name)==2 for name in names)
    assert all("BRL" not in name for name in names)


def test_reject_invalid_calendar_shift():
    with pytest.raises(ValueError, match="Offset"):
        pairs.run_pair(None, "y", "x", offset=63)


def test_trade_count_rule_does_not_pass_sparse_late_results():
    trades = pd.DataFrame({"entry": pd.to_datetime(["2021-01-01"]*12 + ["2025-01-02"]*3),
                           "net": [.03]*15})
    windows = pd.DataFrame({"eligible": [True]})
    net = (1+trades.net).cumprod()
    marks = pd.DataFrame({"gross": net, "net": net, "stress": net})
    row = pairs.summarize("example", "a", "b", trades, windows, marks)
    assert row["early_screen"] and not row["passes"]
