"""Discriminating-power check from a development run: ordering, box use, and projected interval widths at cohort size.

python scripts/dev_power.py results/dev/run-001 --out results/dev/run-001-power.json
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import analyze  # noqa: E402

K_DFPO, K_STRPO = 5, 10


def main(argv=None):
    from scipy import stats
    p = argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("--out", required=True)
    a = p.parse_args(argv)
    res = analyze.summarize(a.run)
    rows = analyze.load_rows(a.run)
    cells = {(c["method"], c["variant"], c["train_seed"]): c for c in res["cells"]}
    paper = analyze.seed_means(res, "dfPO", "paper")
    clip = analyze.seed_means(res, "dfPO", "env_clip")
    strpo = analyze.seed_means(res, "S-TRPO", "default")
    ddpg = analyze.seed_means(res, "DDPG", "default")
    con = res["contrasts"].get("dfPO:env_clip - dfPO:paper")
    d = [x["mean_diff"] for x in con["per_seed"]] if con else []
    out = {
        "run": a.run, "n_rows": len(rows),
        "dfpo_paper_seed_means": paper, "dfpo_env_clip_seed_means": clip,
        "strpo_seed_means": strpo, "ddpg_seed_means": ddpg,
        "ordering_dfpo_below_strpo_all_pairs": bool(paper and strpo and max(paper) < min(strpo)),
        "ordering_dfpo_below_ddpg_all_pairs": bool(paper and ddpg and max(paper) < min(ddpg)),
        "d_per_seed": d,
        "d_state_se_per_seed": [x["se_state"] for x in con["per_seed"]] if con else [],
        "discordant_states_per_seed": [x["a_lower"] + x["a_higher"] for x in con["per_seed"]] if con else [],
        "states_per_seed": [x["n_states"] for x in con["per_seed"]] if con else [],
        "share_trajectories_leaving_box": {f"{m}:{v}:s{s}": c["share_states_exceeding"] for (m, v, s), c in cells.items()},
        "mean_max_abs_action": {f"{m}:{v}:s{s}": c["mean_max_abs_action"] for (m, v, s), c in cells.items()},
    }
    if len(d) >= 2:
        sd_d = analyze._sd(d)
        out["sd_d_between_seeds"] = sd_d
        out["projected_D_halfwidth_k5"] = analyze.T975[K_DFPO - 1] * sd_d / math.sqrt(K_DFPO)
        out["mde_D_k5_power80"] = (analyze.T975[K_DFPO - 1] + float(stats.t.ppf(0.80, K_DFPO - 1))) * sd_d / math.sqrt(K_DFPO)
    if len(paper) >= 2 and len(strpo) >= 2:
        va, vb = analyze._sd(strpo) ** 2 / K_STRPO, analyze._sd(paper) ** 2 / K_DFPO
        df = (va + vb) ** 2 / (va ** 2 / (K_STRPO - 1) + vb ** 2 / (K_DFPO - 1)) if va + vb > 0 else float("inf")
        out["A_dev"] = analyze._mean(strpo) - analyze._mean(paper)
        out["projected_A_halfwidth"] = float(stats.t.ppf(0.975, df)) * math.sqrt(va + vb)
    with open(a.out, "x") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: v for k, v in out.items() if not isinstance(v, dict)}, indent=1))


if __name__ == "__main__":
    main()
