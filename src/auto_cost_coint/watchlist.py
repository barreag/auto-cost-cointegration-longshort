"""Exploratory thresholds on existing map panels. Never recompute q after filtering."""
import pandas as pd


def investigate(panels, early):
    split = early.merge(panels["recent"], on=["a", "b", "group_a", "group_b"],
                        suffixes=("_early", "_recent"), validate="one_to_one")
    split["max_pair_p"] = split[["pair_p_early", "pair_p_recent"]].max(axis=1)
    split["positive_both"] = ((split.beta_ab_early > 0) & (split.beta_ab_recent > 0))
    split["same_direction_p"] = (2 * pd.concat([
        split[["p_ab_early", "p_ab_recent"]].max(axis=1),
        split[["p_ba_early", "p_ba_recent"]].max(axis=1)
    ], axis=1).min(axis=1)).clip(upper=1)
    split["min_abs_corr"] = split[["corr_early", "corr_recent"]].abs().min(axis=1)
    split["beta_ratio"] = (split.beta_ab_recent / split.beta_ab_early).where(split.positive_both)
    counts = []
    for scope in ["all", "OEM_supplier"]:
        def subset(df):
            return df if scope == "all" else df[(df.group_a == "OEM") & (df.group_b == "Supplier")]
        aligned = subset(split)
        for threshold in [.05, .1, .2]:
            row = dict(scope=scope, threshold=threshold, comparable=len(aligned))
            for label, panel in panels.items():
                part = subset(panel)
                row[f"n_{label}"] = len(part)
                row[f"pair_{label}"] = int((part.pair_p <= threshold).sum())
                row[f"global_q_{label}"] = int((part.q_bh <= threshold).sum())
            repeat = aligned[aligned.max_pair_p <= threshold]
            row["repeated"] = len(repeat)
            row["positive_both"] = int(repeat.positive_both.sum())
            row["positive_fixed_direction"] = int(
                (repeat.positive_both & (repeat.same_direction_p <= threshold)).sum())
            counts.append(row)
    return pd.DataFrame(counts), split[split.max_pair_p <= .2].sort_values("max_pair_p")
