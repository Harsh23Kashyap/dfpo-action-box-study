"""Per-arm means over training seeds from a run's summary.json, for FINDINGS.md and claims.json.

Descriptive only: the verdict and its intervals come from summary.json["primary"] and the validator.
"""
import argparse
import json
import statistics


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    with open(a.summary) as f:
        cells = json.load(f)["cells"]
    arms = {}
    for c in cells:
        arms.setdefault(f"{c['method']}:{c['variant']}", []).append(c)
    out = {"source": a.summary, "arms": {}}
    for name, cs in sorted(arms.items()):
        means = [c["mean_terminal_cost"] for c in cs]
        out["arms"][name] = {
            "train_seeds": [c["train_seed"] for c in cs],
            "n_states_each": sorted({c["n_states"] for c in cs}),
            "mean_of_seed_means": statistics.fmean(means),
            "min_seed_mean": min(means),
            "max_seed_mean": max(means),
            "between_seed_sd": statistics.stdev(means),
            "mean_initial_cost": statistics.fmean(c["mean_initial_cost"] for c in cs),
            "mean_share_states_exceeding": statistics.fmean(c["share_states_exceeding"] for c in cs),
            "mean_max_abs_action": statistics.fmean(c["mean_max_abs_action"] for c in cs),
        }
    with open(a.out, "x") as f:
        json.dump(out, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
