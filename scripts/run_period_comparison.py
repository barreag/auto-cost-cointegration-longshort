"""Test nearby lookbacks and compare fixed rules across four historical periods."""
import argparse
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auto_cost_coint.market_map import load_market, load_symbol  # noqa: E402
from auto_cost_coint.tuning import NonpositiveTradePrice, PairHistory  # noqa: E402
from run_shortlist import FX_SYMBOLS, RULE_IDS  # noqa: E402
from run_window_sensitivity import FOCUS  # noqa: E402

PERIODS = {
    "2017–2019": ("2017-01-01", "2020-01-01"),
    "2020–2022": ("2020-01-01", "2023-01-01"),
    "2023–2024": ("2023-01-01", "2025-01-01"),
    "2025–2026": ("2025-01-01", "2026-12-25"),
}
SETTINGS = [(252, None)]
SETTINGS += [(fit, 63) for fit in (126, 189, 252, 378, 504)]
SETTINGS += [(fit, z) for fit in (252, 504) for z in (42, 84)]
SETTINGS += [(252, 126)]
HIGHLIGHTS = [
    ("GM", "CENX", "faster", 504, 63),
    ("F", "PL=F", "relaxed", 252, 126),
    ("CL=F", "BZ=F", "relaxed", 252, 126),
    ("F", "ALV", "relaxed", 252, None),
]


def compare(watchlist, prices):
    rows, trades = [], []
    for pair in watchlist.itertuples(index=False):
        symbols = pair.a, pair.b
        history = PairHistory(prices, *symbols, fx_symbols=FX_SYMBOLS)
        strategies = ["relaxed", "faster"] if symbols in FOCUS else ["relaxed"]
        for period, bounds in PERIODS.items():
            years = (pd.Timestamp(bounds[1]) - pd.Timestamp(bounds[0])).days / 365.25
            start, stop = history.pair.index.searchsorted(list(bounds))
            for formation, z_window in SETTINGS:
                required = max(formation, z_window + 1) if z_window else formation
                for strategy in strategies:
                    for phase in range(3):
                        tag = dict(a=pair.a, b=pair.b, period=period, strategy=strategy,
                                   formation=formation, z_window=z_window or formation,
                                   z_update="daily" if z_window else "refit", phase=phase)
                        meta = dict(test_years=years, prior_sessions=start,
                                    common_sessions=stop-start)
                        if start < required or stop - start < 3:
                            rows.append(dict(**tag, **meta, status="insufficient history"))
                            continue
                        try:
                            replay = history.replay(RULE_IDS[strategy], phase, period, bounds=bounds,
                                                    formation=formation, z_window=z_window,
                                                    daily_z=z_window is not None)
                        except NonpositiveTradePrice as exc:
                            rows.append(dict(**tag, **meta, status="nonpositive trade price", detail=str(exc)))
                            continue
                        stats = {key: value for key, value in replay.stats.items() if key not in tag}
                        net = stats["net"]
                        rows.append(dict(**tag, **meta, **stats, status="ok",
                                         annualized_net=(1+net)**(1/years)-1 if net >= -1 else np.nan,
                                         trades_per_year=stats["trades"]/years,
                                         convergence_exits=sum(t["reason"] == "mean" for t in replay.trades)))
                        if phase == 0:
                            trades.extend(dict(**tag, **t) for t in replay.trades)
        print(f"Completed {pair.a} / {pair.b}", flush=True)
    runs = pd.DataFrame(rows)
    ledger = pd.DataFrame(trades).rename(columns={"long": "long_quote", "short": "short_quote",
                                                "long_weight": "long_quote_weight"})
    return runs, ledger


def summarize(runs):
    settings = ["strategy", "formation", "z_update", "z_window"]
    group = ["a", "b", "period", *settings]
    calendars = runs[runs.status == "ok"].groupby(group, as_index=False).agg(
        valid_calendars=("phase", "size"), worst_calendar_stress=("stress", "min"))
    main = runs[runs.phase == 0].merge(calendars, on=group, how="left", validate="one_to_one")
    main["worst_calendar_stress"] = main.worst_calendar_stress.where(main.valid_calendars == 3)
    # Within each strategy, keep the same set of pairs for every period and
    # every setting in the aggregate. Individual results remain available.
    coverage = main.groupby(["strategy", "a", "b"]).status.transform(lambda s: (s == "ok").all())
    cohort = main[coverage]
    summary = cohort.groupby(["period", *settings], as_index=False).agg(
        pairs=("a", "size"), active_pairs=("trades", lambda x: (x > 0).sum()),
        profitable_pairs=("net", lambda x: (x > 0).sum()),
        profitable_high_cost_pairs=("stress", lambda x: (x > 0).sum()),
        median_annualized_net=("annualized_net", "median"),
        median_annualized_trades=("trades_per_year", "median"),
        total_trades=("trades", "sum"),
        total_convergence_exits=("convergence_exits", "sum"))
    return main, summary


def write_chart(main, out):
    panels = []
    for a, b, strategy, formation, z_window in HIGHLIGHTS:
        update = "daily" if z_window else "refit"
        z_value = z_window or formation
        data = main.query("a == @a and b == @b and strategy == @strategy and "
                          "formation == @formation and z_update == @update and "
                          "z_window == @z_value")
        panels.append(data)
    rows = pd.concat(panels, ignore_index=True)
    fields = ["a", "b", "period", "strategy", "formation", "z_window", "z_update",
              "status", "annualized_net", "trades", "trades_per_year", "net", "stress"]
    payload = rows[fields].to_json(orient="records").replace("<", r"\u003c")
    template = Path(__file__).with_name("period_comparison.html").read_text()
    (out / "period_comparison.html").write_text(template.replace("__DATA__", payload))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--cache", type=Path, default=ROOT / "data/pairs")
    parser.add_argument("--watchlist", type=Path, default=ROOT / "results/map_long_short.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    watchlist = pd.read_csv(args.watchlist)
    if watchlist.empty or watchlist.duplicated(["a", "b"]).any():
        raise ValueError("Expected a nonempty shortlist of unique pairs")
    log_prices, _ = load_market(args.cache, args.offline)
    prices = np.exp(log_prices)
    # Preserve price shocks omitted by the log-level screen. An active trade
    # touching a nonpositive mark is flagged by the positive-price simulator.
    for name in prices.columns:
        if name.endswith("=F"):
            original, _, _ = load_symbol(name, args.cache, args.offline, include_nonpositive=True)
            prices.loc[original.index, name] = original
    highlights = set((a, b) for a, b, *_ in HIGHLIGHTS)
    watchlist = watchlist.assign(priority=[(a, b) in highlights for a, b in zip(watchlist.a, watchlist.b)])
    runs, ledger = compare(watchlist.sort_values("priority", ascending=False, kind="stable"), prices)
    main, summary = summarize(runs)
    args.output.mkdir(exist_ok=True, parents=True)
    for suffix, table in [("summary", summary), ("scores", main), ("runs", runs), ("trades", ledger)]:
        table.to_csv(args.output / f"period_comparison_{suffix}.csv", index=False, float_format="%.10g")
    write_chart(main, args.output)


if __name__ == "__main__":
    main()
