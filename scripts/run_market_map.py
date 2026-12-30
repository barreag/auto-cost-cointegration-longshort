"""Build the cross-asset correlation and cointegration datasets."""
import argparse
from pathlib import Path
import sys
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from build_market_map import build  # noqa: E402
from auto_cost_coint.market_map import (  # noqa: E402
    GROUP, PERIODS, lear_sensitivity, load_market, root_checks, screen, oem_controls,
)


def run(cache, out, offline):
    out.mkdir(parents=True, exist_ok=True)
    prices, audit = load_market(cache, offline)
    audit.to_csv(out / "map_universe.csv", index=False)
    for period, start in PERIODS.items():
        sample = prices.loc[start:]
        sensitivity = lear_sensitivity(sample)
        sensitivity.to_csv(out / f"map_lear_{period}.csv", index=False)
        print(f"{period}: testing {len(GROUP)} instruments", flush=True)
        results = screen(sample)
        results.to_csv(out / f"map_{period}.csv", index=False, float_format="%.10g")
        print(results.nsmallest(8, "pair_p")[["a","b","corr","pair_p","bonferroni"]], flush=True)
        oem_controls(sample, audit).to_csv(out / f"map_oem_controls_{period}.csv", index=False)
        roots = root_checks(sample[list(GROUP)])
        roots.to_csv(out / f"map_roots_{period}.csv", index=False)

    earlier = screen(prices.loc[:"2022"], allow_short=True)
    earlier.to_csv(out / "map_early.csv", index=False, float_format="%.10g")
    build(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--cache", type=Path, default=ROOT / "data/pairs")
    p.add_argument("--output", type=Path, default=ROOT / "results")
    args = p.parse_args()
    run(args.cache, args.output, args.offline)
