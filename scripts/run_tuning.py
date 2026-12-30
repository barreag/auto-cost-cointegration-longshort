"""Historical parameter study. Reuse the raw Yahoo price cache from run_pairs.py."""
import argparse
from dataclasses import replace
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auto_cost_coint.tuning import BASELINE, PAIRS, RULES, PairHistory, select  # noqa: E402
from run_pairs import read_price  # noqa: E402


def viewer(results, out):
    template = Path(__file__).with_name("tuning.html").read_text()
    fields = ["pair", "role", "phase", "trades", "net", "stress", "max_drawdown", "without_best"]
    payload = results[fields].to_json(orient="records", double_precision=8)
    (out / "tuning.html").write_text(template.replace("__DATA__", payload))


def study(prices, earlier, out):
    out.mkdir(exist_ok=True, parents=True)
    rows, decisions, ledger, curves, checks = [], [], [], [], []
    for y, x in PAIRS:
        history = PairHistory(prices, y, x)
        train = pd.DataFrame([history.replay(rule, phase, "train").stats
                              for rule in range(len(RULES)) for phase in range(3)])
        pick = select(train)
        print(f"{y}/{x}: selected {pick}", flush=True)
        rows.append(train)
        previous = PairHistory(earlier, y, x)
        # Isolate individual changes to the original rule on the default schedule.
        for i, cfg in enumerate(RULES):
            changed = [field for field in vars(cfg) if getattr(cfg, field) != getattr(RULES[0], field)]
            if len(changed) == 1:
                one = history.replay(i, 0, "test")
                checks.append(dict(role="single_change", check=changed[0], **one.stats))

        # A common single-change comparator, evaluated after the initial screen.
        simple = RULES.index(replace(RULES[BASELINE], entry_z=1.5))
        for role, rule in [("original", BASELINE), ("selected", pick), ("entry_only", simple)]:
            for phase in range(3):
                run = history.replay(rule, phase, "test")
                decisions.append(dict(role=role, **run.stats))
                if phase == 0:
                    for label, kwargs in [("extra_day", dict(delay=1)),
                                          ("equal_dollars", dict(equal_dollars=True))]:
                        alternative = history.replay(rule, phase, "test", **kwargs)
                        checks.append(dict(role=role, check=label, **alternative.stats))
                    old = previous.replay(rule, phase, "earlier")
                    checks.append(dict(role=role, check="earlier", **old.stats))
                    tag = dict(pair=f"{y}/{x}", rule=rule, role=role)
                    ledger.extend(dict(**tag, **trade) for trade in run.trades)
                    curves.append(run.equity.rename(f"{y}/{x} {role}"))
    results = pd.DataFrame(decisions)
    for name, table in [("training", pd.concat(rows)), ("evaluation", results),
                        ("trades", pd.DataFrame(ledger)), ("checks", pd.DataFrame(checks)),
                        ("equity", pd.concat(curves, axis=1).sort_index().ffill().fillna(1)
                         .rename_axis("date").reset_index())]:
        table.to_csv(out / f"tuning_{name}.csv", index=False, float_format="%.10g")
    viewer(results, out)
    print(results[["pair", "role", "phase", "rule", "trades", "net", "stress", "max_drawdown"]]
          .to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--cache", type=Path, default=ROOT / "data/pairs")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    args.cache.mkdir(exist_ok=True, parents=True)
    prices = pd.concat([read_price(s, args.cache, args.offline)
                        for s in sorted({s for pair in PAIRS for s in pair})], axis=1)
    old_cache = args.cache.parent / "earlier"
    old_cache.mkdir(exist_ok=True, parents=True)
    earlier = pd.concat([read_price(s, old_cache, args.offline, earlier=True)
                         for s in prices.columns], axis=1)
    study(prices, earlier, args.output)
