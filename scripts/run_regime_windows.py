"""Test adaptive volatility-based lookbacks against fixed-window controls."""
import argparse
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auto_cost_coint.market_map import load_symbol  # noqa: E402
from auto_cost_coint.tuning import NonpositiveTradePrice, PairHistory, RULES  # noqa: E402
from run_period_comparison import HIGHLIGHTS, PERIODS  # noqa: E402
from run_shortlist import FX_SYMBOLS, RULE_IDS  # noqa: E402

MODES = ("fixed_long", "fixed_short", "adaptive_fit", "adaptive_z", "adaptive_both")


def regime(spy):
    vol = np.log(spy).diff().rolling(21).std() * np.sqrt(252)
    cutoff = vol.shift().rolling(252).quantile(.75)
    return pd.DataFrame({"vol": vol, "cutoff": cutoff,
                         "high": (vol > cutoff).where(cutoff.notna())})


def study(assets, cases=HIGHLIGHTS):
    market = regime(assets.SPY.dropna())
    rows, ledger, windows = [], [], []
    for a, b, strategy, long_fit, _ in cases:
        history = PairHistory(assets, a, b, fx_symbols=FX_SYMBOLS)
        rule = RULE_IDS[strategy]
        step = RULES[rule].trade
        # On a date when SPY is closed, only the previous available regime is used.
        state = market.reindex(history.pair.index, method="ffill")
        for period, bounds in PERIODS.items():
            start, stop = history.pair.index.searchsorted(list(bounds))
            years = (pd.Timestamp(bounds[1]) - pd.Timestamp(bounds[0])).days / 365.25
            for phase in range(3):
                cuts = sorted({start, *range(start + phase * step // 3, stop, step), stop})
                for mode in MODES:
                    tag = dict(a=a, b=b, period=period, strategy=strategy, phase=phase, mode=mode)
                    if start < long_fit or stop - start < 3:
                        rows.append(dict(**tag, status="insufficient common history"))
                        continue
                    fits = {}
                    for t in cuts[:-1]:
                        asof = history.pair.index[t-1]
                        label = state.loc[asof]
                        if pd.isna(label.high):
                            raise ValueError(f"SPY regime unavailable on {asof.date()}")
                        high = bool(label.high)
                        short_fit = mode == "fixed_short" or (high and mode in ("adaptive_fit", "adaptive_both"))
                        fast_z = high and mode in ("adaptive_z", "adaptive_both")
                        fits[asof] = dict(refit=history.pair.index[t], asof=asof,
                                          high_vol=high, spy_vol=label.vol, cutoff=label.cutoff,
                                          formation=126 if short_fit else long_fit,
                                          z_window=42 if fast_z else 63)

                    def get_windows(asof):
                        entry = fits[asof]
                        return entry["formation"], entry["z_window"]

                    try:
                        run = history.replay(rule, phase, period, bounds=bounds, formation=126,
                                             z_window=63, daily_z=True, windows_at=get_windows)
                    except NonpositiveTradePrice:
                        rows.append(dict(**tag, status="nonpositive trade price"))
                        continue
                    stats = {k: v for k, v in run.stats.items() if k not in tag and k != "formation"}
                    rows.append(dict(**tag, **stats, status="ok", high_refits=sum(w["high_vol"] for w in fits.values()),
                                     total_refits=len(fits), trades_per_year=stats["trades"]/years,
                                         annualized_net=(1+stats["net"])**(1/years)-1
                                         if stats["net"] >= -1 else np.nan))
                    windows.extend(dict(**tag, **w) for w in fits.values())
                    if phase == 0:
                        by_refit = {w["refit"]: w for w in fits.values()}
                        starts = pd.DatetimeIndex(by_refit)
                        for trade in run.trades:
                            refit = starts[starts.searchsorted(trade["entry"], side="right")-1]
                            ledger.append(dict(**tag, **by_refit[refit], **trade))
        print(f"Completed {a} / {b}", flush=True)
    runs = pd.DataFrame(rows)
    keys = ["a", "b", "period", "strategy", "mode"]
    calendars = runs[runs.status == "ok"].groupby(keys, as_index=False).agg(
        valid_calendars=("phase", "size"), worst_calendar_stress=("stress", "min"))
    scores = runs[runs.phase == 0].merge(calendars, on=keys, how="left", validate="one_to_one")
    scores["worst_calendar_stress"] = scores.worst_calendar_stress.where(scores.valid_calendars == 3)
    return scores, runs, pd.DataFrame(ledger), pd.DataFrame(windows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--cache", type=Path, default=ROOT / "data/pairs")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    assets = sorted({s for a, b, *_ in HIGHLIGHTS for s in (a, b)} | {"SPY"})
    prices = pd.concat([load_symbol(s, args.cache, args.offline, include_nonpositive=s.endswith("=F"))[0]
                        for s in assets], axis=1).sort_index()
    tables = study(prices)
    args.output.mkdir(exist_ok=True, parents=True)
    for label, table in zip(("scores", "runs", "trades", "refits"), tables):
        table.to_csv(args.output / f"regime_windows_{label}.csv", index=False, float_format="%.10g")


if __name__ == "__main__":
    main()
