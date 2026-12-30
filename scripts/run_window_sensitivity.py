"""Compare cointegration and z-score lookbacks on the 38-pair shortlist."""
import argparse
from collections import Counter
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auto_cost_coint.market_map import load_market  # noqa: E402
from auto_cost_coint.tuning import PairHistory  # noqa: E402
from run_shortlist import FX_SYMBOLS, RULE_IDS  # noqa: E402

LOOKBACKS = (126, 252, 504)
FOCUS = {("F", "ALV"), ("F", "PL=F"), ("GM", "CENX"), ("CL=F", "BZ=F"),
         ("ALV", "7259.T"), ("VWAGY", "APTV")}


def compare(watchlist, prices):
    rows, trades = [], []
    for pair in watchlist.itertuples(index=False):
        history = PairHistory(prices, pair.a, pair.b, fx_symbols=FX_SYMBOLS)
        strategies = ["relaxed"]
        if (pair.a, pair.b) in FOCUS:
            strategies.append("faster")
        for strategy in strategies:
            for formation in LOOKBACKS:
                modes = [("refit", formation)]
                modes.extend(("refit", n) for n in (63, 126) if n < formation)
                modes.extend(("daily", n) for n in (63, 126))
                for update, z_window in modes:
                    tag = dict(a=pair.a, b=pair.b, strategy=strategy,
                               z_update=update, z_window=z_window)
                    for phase in range(3):
                        run = history.replay(RULE_IDS[strategy], phase, "test", formation=formation,
                                             z_window=z_window, daily_z=update == "daily")
                        exits = Counter(trade["reason"] for trade in run.trades)
                        z_levels = [abs(trade["z"]) for trade in run.trades]
                        rows.append(dict(**tag, **run.stats, mean_exits=exits["mean"],
                                         stop_exits=exits["stop"], time_exits=exits["time"],
                                         median_entry_z=np.median(z_levels) if z_levels else np.nan))
                        if phase == 0:
                            trades.extend(dict(**tag, formation=formation, **trade)
                                          for trade in run.trades)
        print(f"Finished {pair.a} / {pair.b}", flush=True)

    runs = pd.DataFrame(rows)
    keys = ["a", "b", "strategy", "formation", "z_update", "z_window"]
    calendar = runs.groupby(keys, as_index=False).agg(
        min_calendar_net=("net", "min"), min_calendar_stress=("stress", "min"),
        median_calendar_net=("net", "median"), min_calendar_trades=("trades", "min"))
    scores = runs[runs.phase == 0].merge(calendar, on=keys, validate="one_to_one")
    summary = scores.groupby(keys[2:], as_index=False).agg(
        pairs=("a", "size"), trades=("trades", "sum"), eligible_windows=("eligible", "sum"),
        mean_exits=("mean_exits", "sum"), stop_exits=("stop_exits", "sum"),
        time_exits=("time_exits", "sum"), active_pairs=("trades", lambda x: (x > 0).sum()),
        profitable_pairs=("net", lambda x: (x > 0).sum()),
        profitable_after_higher_costs=("stress", lambda x: (x > 0).sum()),
        positive_on_all_calendars_after_higher_costs=("min_calendar_stress", lambda x: (x > 0).sum()),
        median_pair_net=("net", "median"))
    ledger = pd.DataFrame(trades).rename(columns={"long": "long_quote", "short": "short_quote",
                                                 "long_weight": "long_quote_weight"})
    return summary, scores, runs, ledger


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
    tables = compare(watchlist, np.exp(log_prices))
    args.output.mkdir(exist_ok=True, parents=True)
    for suffix, table in zip(["summary", "scores", "runs", "trades"], tables):
        table.to_csv(args.output / f"window_sensitivity_{suffix}.csv", index=False,
                     float_format="%.10g")
    summary, scores, _, _ = tables
    columns = ["a", "b", "strategy", "formation", "z_update", "z_window", "net",
               "trades", "eligible", "min_calendar_stress", "mean_exits"]
    payload = ",".join([summary.to_json(orient="records"), scores[columns].to_json(orient="records")])
    payload = payload.replace("<", r"\u003c")
    template = Path(__file__).with_name("window_sensitivity.html").read_text()
    (args.output / "window_sensitivity.html").write_text(template.replace("__DATA__", payload))


if __name__ == "__main__":
    main()
