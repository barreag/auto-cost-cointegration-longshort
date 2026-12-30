"""Rebuild offline pair maps and comparison tables from the scan exports."""
from pathlib import Path
import json
import sys
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auto_cost_coint.market_map import GROUPS  # noqa: E402
from auto_cost_coint.watchlist import investigate  # noqa: E402
from print_market_map import print_maps  # noqa: E402


def build(out):
    template = Path(__file__).with_name("market_map.html").read_text()
    universe = pd.read_csv(out / "map_universe.csv", keep_default_na=False)
    names = dict(zip(universe.symbol, universe.name))
    names.update({"HG=F": "Copper futures", "BZ=F": "Brent futures", "CL=F": "WTI futures",
                  "HRC=F": "Hot-rolled coil", "6902.T": "Denso", "7259.T": "Aisin",
                  "BMW.DE": "BMW", "CON.DE": "Continental", "005380.KS": "Hyundai Motor",
                  "CPER": "United States Copper Index Fund", "LEA": "Lear"})
    names.update({s: f"{s} per US dollar" for s in GROUPS["FX"]})
    rows, summaries, panels = {}, [], {}
    for period in ("history", "recent"):
        df = pd.read_csv(out / f"map_{period}.csv")
        panels[period] = df
        roots = pd.read_csv(out / f"map_roots_{period}.csv").set_index("symbol")
        for r in df.itertuples():
            ok = bool(roots.at[r.a, "i1_compatible"] and roots.at[r.b, "i1_compatible"])
            vals = [r.corr, r.weekly_corr, r.pair_p, r.q_bh]
            key = "|".join(sorted([r.a, r.b]))
            rows.setdefault(key, []).append([float(f"{v:.6g}") for v in vals] +
                                             [r.n, r.start, r.end, float(f"{r.bonferroni:.6g}"), ok])
        for (a, b), group in df.groupby(["group_a", "group_b"]):
            high = group.loc[group["corr"].abs().idxmax()]
            low = group.loc[group.pair_p.idxmin()]
            summaries.append(dict(period=period, group_a=a, group_b=b, pairs=len(group),
                                  abs_corr_leader=f"{high.a}/{high.b}", signed_corr=high["corr"],
                                  smallest_pair_p=f"{low.a}/{low.b}", p=low.pair_p,
                                  nominal=(group.pair_p < .05).sum(),
                                  global_bh=(group.q_bh < .05).sum()))
    if any(len(v) != 2 for v in rows.values()):
        raise ValueError("Missing period in map")
    print_maps(out, panels)
    pd.DataFrame(summaries).to_csv(out / "map_groups.csv", index=False)
    counts, both = investigate(panels, pd.read_csv(out / "map_early.csv"))
    counts.to_csv(out / "map_thresholds.csv", index=False)
    both.to_csv(out / "map_watchlist.csv", index=False)
    shortlist = both[both.positive_both & (both.same_direction_p <= .20)].copy()
    shortlist.insert(2, "name_a", shortlist.a.map(names))
    shortlist.insert(3, "name_b", shortlist.b.map(names))
    shortlist.sort_values("same_direction_p").to_csv(out / "map_long_short.csv", index=False)
    both.query("group_a == 'OEM' and group_b == 'Supplier'").to_csv(
        out / "oem_watchlist.csv", index=False)
    both.query("pair_p_early < .05 and pair_p_recent < .05").to_csv(
        out / "map_repeat.csv", index=False)
    for focus, filename in [(True, "oem_suppliers"), (False, "market_map")]:
        groups = {k: v for k,v in GROUPS.items() if not focus or k in ("OEM", "Supplier")}
        labels = {s: names[s] for group in groups.values() for s in group}
        data = ({"|".join(sorted([a,b])): rows["|".join(sorted([a,b]))]
                 for a in groups["OEM"] for b in groups["Supplier"]} if focus else rows)
        scope = "OEM_supplier" if focus else "all"
        stats = counts.loc[counts.scope == scope, ["threshold", "positive_fixed_direction"]]
        payload = json.dumps(dict(focus=focus, names=labels, groups=groups, data=data,
                                  counts=stats.values.tolist()),
                             separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
        (out / f"{filename}.html").write_text(template.replace("__MODEL__", payload))


if __name__ == "__main__":
    build(ROOT / "results")
