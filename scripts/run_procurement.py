"""Run the steel, scrap credit and USD/BRL scenario grid using public FRED data."""
import argparse
import json
import sys
from itertools import product
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auto_cost_coint.procurement import (  # noqa: E402
    SERIES, Exposure, evaluate, load_monthly, quarterly_changes,
)


def dashboard(results, path):
    # All metrics scale linearly with the share of gross spend. Store one
    # unit of exposure so the viewer can change that share continuously.
    fields = ["sd", "mae", "p95", "tail_mean", "worst", "mean"]
    table = {}
    one = results[results.steel_share == 1]
    for row in one.itertuples():
        key = f"{row.window}/{row.credit:g}/{row.usd_share:g}/{row.coverage:g}/{row.carry_bps:g}"
        table.setdefault(key, {})[row.policy] = [
            round(getattr(row, field), 8) for field in fields]
    template = Path(__file__).with_name("procurement.html").read_text()
    path.write_text(template.replace("__TABLE__", json.dumps(table, separators=(",", ":"))))


def fetch_changes(out, refresh):
    monthly = load_monthly(ROOT / "data/fred", refresh)
    q = quarterly_changes(monthly)
    q.to_csv(out / "procurement_changes.csv", index_label="quarter", float_format="%.17g")
    audit = []
    for name, code in SERIES.items():
        data = monthly[name].dropna()
        first, last = data.index[[0, -1]]
        audit.append(dict(role=name, series=code, first=first, last=last, months=len(data),
                          missing_within_range=last.ordinal-first.ordinal+1-len(data),
                          url=f"https://fred.stlouisfed.org/series/{code}"))
    pd.DataFrame(audit).to_csv(out / "procurement_data.csv", index=False)

    return q


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--offline", action="store_true", help="Use committed quarterly changes")
    source.add_argument("--refresh", action="store_true", help="Re-fetch monthly observations")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    out = args.output
    out.mkdir(exist_ok=True, parents=True)
    if args.offline:
        q = pd.read_csv(ROOT / "results/procurement_changes.csv", index_col="quarter",
                        float_precision="round_trip")
        q.index = pd.PeriodIndex(q.index, freq="Q")
    else:
        q = fetch_changes(out, args.refresh)

    # Compute per steel dollar once, then scale to the selected gross budget shares.
    mixes = [Exposure(1, r, u) for r, u in product([0, .05, .10, .15], [0, .50, 1])]
    runs = []
    for sample in (q, q.loc["2015Q1":]):
        window = f"{sample.index[0]}–{sample.index[-1]} ({len(sample)})"
        for h in [.5, .75, 1]:
            runs.append(evaluate(sample, mixes, h, [0, 25, 100]).assign(window=window, coverage=h))
    unit = pd.concat(runs, ignore_index=True)
    dashboard(unit, out / "procurement.html")
    scaled = []
    for share in [.10, .20, .30]:
        part = unit.assign(steel_share=share)
        part[["mean", "sd", "mae", "p95", "tail_mean", "worst"]] *= share
        scaled.append(part)
    grid = pd.concat(scaled, ignore_index=True)
    grid.to_csv(out / "procurement_grid.csv", index=False, float_format="%.10g")
    print(f"{len(q)} changes, {len(grid)} policy cases")
    # Each mix counts once irrespective of the gross spend scaling.
    for window, rows in unit.query("credit > 0 & carry_bps == 25").groupby("window"):
        for field in ["sd", "p95", "tail_mean", "worst"]:
            values = rows.pivot(index=["credit", "usd_share", "coverage"],
                                columns="policy", values=field)
            wins = (values.spread_fx < values.steel_fx).sum()
            print(f"{window}  Short scrap reduces {field} in {wins}/{len(values)} scenarios")
    print(grid.query("steel_share == .2 & credit == .1 & usd_share == .5 & "
                     "coverage == .75 & carry_bps == 25")
          [["window", "policy", "sd", "p95", "tail_mean", "worst"]].to_string(index=False))


if __name__ == "__main__":
    main()
