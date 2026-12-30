"""Replay the market-map shortlist with common rules and compare the results."""
import argparse
from dataclasses import replace
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auto_cost_coint.market_map import GROUPS, load_market  # noqa: E402
from auto_cost_coint.pairs import SPLIT  # noqa: E402
from auto_cost_coint.tuning import BASELINE, RULES, PairHistory  # noqa: E402


original = RULES[BASELINE]
RULE_IDS = {
    "baseline": BASELINE,
    "relaxed": RULES.index(replace(original, p_threshold=.20)),
    "faster": RULES.index(replace(original, trade=21, entry_z=1.5, p_threshold=.20)),
}
FX_SYMBOLS = frozenset(GROUPS["FX"])


def run_set(watchlist, prices):
    scores, runs, trades = [], [], []
    for pair in watchlist.itertuples(index=False):
        history = PairHistory(prices, pair.a, pair.b, fx_symbols=FX_SYMBOLS)
        for strategy, rule in RULE_IDS.items():
            standard, *shifts = [history.replay(rule, phase, "test") for phase in range(3)]
            delayed = history.replay(rule, 0, "test", delay=1)
            tag = dict(strategy=strategy, a=pair.a, b=pair.b)
            for run in [standard, *shifts, delayed]:
                runs.append(dict(**tag, delay=int(run is delayed), **run.stats))

            for trade in standard.trades:
                positions = {}
                for side in ("long", "short"):
                    symbol = trade[side]
                    position = {"long": "short", "short": "long"}[side] if symbol in FX_SYMBOLS else side
                    positions[symbol] = position
                # The legacy fields describe spread-quote direction. For FX, the
                # currency direction is the inverse of local-currency units per USD.
                trades.append(dict(**tag, a_position=positions[pair.a],
                                   b_position=positions[pair.b], **trade))

            stats = standard.stats
            years = (pd.Timestamp("2026-12-24") - SPLIT).days / 365.25
            count = stats["trades"]
            test_ends = [t["exit"] for t in standard.trades]
            yearly_count = {f"trades_{year}": sum(date.year == year for date in test_ends)
                            for year in range(2023, 2027)}
            scores.append(dict(
                **tag, name_a=pair.name_a, name_b=pair.name_b,
                group_a=pair.group_a, group_b=pair.group_b,
                **stats, **yearly_count,
                first_session=standard.equity.index[0], last_session=standard.equity.index[-1],
                common_sessions=len(standard.equity),
                trades_per_year=count / years,
                annualized_net=(1 + stats["net"]) ** (1 / years) - 1,
                win_rate=stats["wins"] / count if count else np.nan,
                median_hold_sessions=(np.median([t["days"] for t in standard.trades])
                                      if count else np.nan),
                min_calendar_net=min(run.stats["net"] for run in [standard, *shifts]),
                min_calendar_stress=min(run.stats["stress"] for run in [standard, *shifts]),
                min_calendar_trades=min(run.stats["trades"] for run in [standard, *shifts]),
                delayed_net=delayed.stats["net"], delayed_trades=delayed.stats["trades"],
            ))
        print(f"Replayed {pair.a} / {pair.b}", flush=True)

    ranking = pd.DataFrame(scores)
    grouped = ranking.groupby("strategy", sort=False)
    ranking["net_rank"] = grouped.net.rank(method="min", ascending=False).astype(int)
    ranking["frequency_rank"] = grouped.trades.rank(method="min", ascending=False).astype(int)
    return (
        ranking.sort_values(["strategy", "net_rank", "frequency_rank", "a", "b"]),
        pd.DataFrame(runs),
        pd.DataFrame(trades).rename(columns={"long": "long_quote", "short": "short_quote",
                                             "long_weight": "long_quote_weight"}),
    )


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
    ranking, runs, trades = run_set(watchlist, np.exp(log_prices))
    args.output.mkdir(exist_ok=True, parents=True)
    tables = {"ranking": ranking, "runs": runs, "trades": trades}
    for label, data in tables.items():
        data.to_csv(args.output / f"shortlist_{label}.csv", index=False, float_format="%.10g")
    columns = ["strategy", "a", "b", "net", "stress", "trades", "net_rank", "frequency_rank"]
    payload = ranking[columns].to_json(orient="records").replace("<", r"\u003c")
    template = Path(__file__).with_name("shortlist.html").read_text()
    (args.output / "shortlist.html").write_text(template.replace("__DATA__", payload))


if __name__ == "__main__":
    main()
