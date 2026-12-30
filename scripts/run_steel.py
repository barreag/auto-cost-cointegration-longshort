"""Replay the steel scenario policies offline, with a fixed 2015 evaluation start."""
import argparse
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auto_cost_coint.steel import (  # noqa: E402
    GAP, STRESSES, cash_matrix, compare, read_changes, relationships, replay,
    resample_indices, sensitivity,
)


def run(q, out):
    out.mkdir(parents=True, exist_ok=True)
    idx = q.loc["2015Q1":].index
    indices = resample_indices(len(idx))
    tables = {k: [] for k in ["scores", "paths", "grid", "stress", "decisions", "sensitivity"]}
    for bps in (0, 25, 100):
        for mix, cash, choices, grid in replay(q, bps):
            tags = dict(credit=mix.credit, usd_share=mix.usd_share, carry_bps=bps)
            scores, paths = compare(idx, cash, choices, indices)
            tables["sensitivity"].append(sensitivity(idx, paths, indices).assign(**tags))
            tables["scores"].append(scores.assign(**tags))
            tables["paths"].append(paths.reset_index().assign(**tags))
            tables["grid"].append(grid.assign(**tags))
            shocks = cash_matrix(STRESSES, mix, bps)
            # Stress the positions used at the last historical decision.
            stress = {}
            for name, cover in choices.items():
                stress[name] = shocks[:, 0] + shocks[:, 1:] @ cover[-1]
                if name in ("tailored", "tailored_no_short", "robust", "frozen"):
                    decision = pd.DataFrame(cover, columns=["long", "short", "fx"])
                    cutoff = idx - GAP - 1
                    decision["through"] = cutoff[0] if name == "frozen" else cutoff
                    tables["decisions"].append(decision.assign(quarter=idx, policy=name, **tags))
            tables["stress"].append(pd.DataFrame(stress, index=STRESSES.index)
                                    .rename_axis("shock").reset_index().assign(**tags))
    frames = {k: pd.concat(items, ignore_index=True) for k, items in tables.items()}
    frames["relationships"] = relationships(q)
    for name, frame in frames.items():
        frame.to_csv(out / f"steel_{name}.csv", index=False, float_format="%.10g")
    template = Path(__file__).with_name("steel.html").read_text()
    viewer = template.replace("__QUARTERS__", q.loc[idx].to_json(orient="values", double_precision=15))
    viewer = viewer.replace("__STRESSES__", STRESSES.to_json(orient="split"))
    viewer = viewer.replace("__END__", str(idx[-1]))
    (out / "steel.html").write_text(viewer)
    return frames


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--changes", type=Path, default=ROOT / "results/procurement_changes.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    frames = run(read_changes(args.changes), args.output)
    print(frames["scores"].query("credit == .1 & usd_share == .5 & carry_bps == 25")
          .set_index("policy")[["rmse", "p95", "worst", "delta_low", "delta_high"]])
    print(frames["relationships"].to_string(index=False))
