"""Apply the established volatility-based window rule to the full shortlist."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auto_cost_coint.market_map import load_market, load_symbol  # noqa: E402
from run_period_comparison import HIGHLIGHTS  # noqa: E402
from run_regime_windows import MODES, study  # noqa: E402


def replay_pair(job):
    case, prices = job
    return study(prices, cases=[case])


def summarize(scores):
    keys = ["a", "b", "period"]
    main = scores[scores.groupby(keys).status.transform(lambda s: (s == "ok").all())]
    # The all-calendar comparison also holds the set of pairs constant.
    complete = main[main.groupby(keys).valid_calendars.transform(lambda s: (s == 3).all())]
    summaries = []
    for label, data in [("main_calendar", main), ("all_calendars", complete)]:
        for period, group in [("All periods", data), *data.groupby("period", sort=False)]:
            for mode in MODES:
                subset = group[group["mode"] == mode]
                active = subset[subset.trades > 0]
                summaries.append(dict(
                    cohort=label, period=period, mode=mode, observations=len(subset),
                    pairs=len(subset[["a", "b"]].drop_duplicates()),
                    traded_cases=len(active), trades=int(subset.trades.sum()),
                    profitable_cases=int((subset.net > 0).sum()),
                    profitable_after_higher_costs=int((subset.stress > 0).sum()),
                    profitable_every_calendar=int((subset.worst_calendar_stress > 0).sum()),
                    median_net=subset.net.median(), median_net_active=active.net.median(),
                    median_annualized_net=subset.annualized_net.median(),
                    median_trades_per_year=subset.trades_per_year.median(),
                ))

    # Pair-period deltas use the same positions and comparison periods across modes.
    baseline = main[main["mode"] == "fixed_long"]
    fields = [*keys, "net", "stress", "trades", "trades_per_year", "worst_calendar_stress"]
    deltas = main.merge(baseline[fields], on=keys, suffixes=("", "_fixed_long"),
                        validate="many_to_one")
    for metric in fields[len(keys):]:
        deltas[f"delta_{metric}"] = deltas[metric] - deltas[f"{metric}_fixed_long"]
    return pd.DataFrame(summaries), deltas


def write_chart(summary, output):
    payload = summary.to_json(orient="records").replace("<", r"\u003c")
    template = Path(__file__).with_name("regime_shortlist.html").read_text()
    (output / "regime_shortlist.html").write_text(template.replace("__DATA__", payload))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--cache", type=Path, default=ROOT / "data/pairs")
    parser.add_argument("--watchlist", type=Path, default=ROOT / "results/map_long_short.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    watchlist = pd.read_csv(args.watchlist)
    if watchlist.empty or watchlist.duplicated(["a", "b"]).any() or args.workers < 1:
        raise ValueError("Expected unique pairs and a positive worker count")
    levels, _ = load_market(args.cache, args.offline)
    prices = np.exp(levels)
    symbols = set(watchlist.a) | set(watchlist.b)
    for symbol in sorted(s for s in symbols if s.endswith("=F")):
        raw, _, _ = load_symbol(symbol, args.cache, args.offline, include_nonpositive=True)
        prices.loc[raw.index, symbol] = raw

    prior = {(a, b): (a, b, strategy, long_fit, z_window)
             for a, b, strategy, long_fit, z_window in HIGHLIGHTS}
    jobs = [(prior.get((a, b), (a, b, "relaxed", 252, 63)), prices[[a, b, "SPY"]])
            for a, b in zip(watchlist.a, watchlist.b)]
    if args.workers == 1:
        results = list(map(replay_pair, jobs))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            results = list(pool.map(replay_pair, jobs))
    tables = [pd.concat(group, ignore_index=True) for group in zip(*results)]
    summary, deltas = summarize(tables[0])
    args.output.mkdir(exist_ok=True, parents=True)
    exports = zip(("scores", "runs", "trades", "refits", "summary", "deltas"),
                  [*tables, summary, deltas])
    for label, table in exports:
        table.to_csv(args.output / f"regime_shortlist_{label}.csv", index=False, float_format="%.10g")
    write_chart(summary, args.output)


if __name__ == "__main__":
    main()
