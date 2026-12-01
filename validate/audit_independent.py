"""Auditor recomputation from the raw run-1 rows only (standard library; no package imports).

Usage: python3 validate/audit_independent.py <package_dir> <out.json>
"""
import json
import math
import sys
from pathlib import Path


def t_cdf(x, df):
    # Regularized incomplete beta through a continued fraction (Numerical Recipes betacf).
    a, b = df / 2.0, 0.5
    z = df / (df + x * x)
    lbeta = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
    front = math.exp(a * math.log(z) + b * math.log(1 - z) - lbeta) / a
    f, c, d = 1.0, 1.0, 0.0
    for i in range(400):
        m = i // 2
        if i == 0:
            num = 1.0
        elif i % 2 == 0:
            num = (m * (b - m) * z) / ((a + 2 * m - 1) * (a + 2 * m))
        else:
            num = -((a + m) * (a + b + m) * z) / ((a + 2 * m) * (a + 2 * m + 1))
        d = 1.0 + num * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + num / (c if abs(c) > 1e-300 else 1e-300)
        f *= c * d
        if abs(1.0 - c * d) < 1e-15:
            break
    tail = front * (f - 1.0) / 2.0
    return 1.0 - tail if x > 0 else tail


def t_q975(df):
    lo, hi = 0.0, 50.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if t_cdf(mid, df) < 0.975:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def mean(v):
    return sum(v) / len(v)


def var(v):
    m = mean(v)
    return sum((x - m) ** 2 for x in v) / (len(v) - 1)


def one_sample(v):
    h = t_q975(len(v) - 1) * math.sqrt(var(v) / len(v))
    return mean(v), [mean(v) - h, mean(v) + h]


def welch(x, y):
    vx, vy = var(x) / len(x), var(y) / len(y)
    df = (vx + vy) ** 2 / (vx ** 2 / (len(x) - 1) + vy ** 2 / (len(y) - 1))
    diff = mean(x) - mean(y)
    h = t_q975(df) * math.sqrt(vx + vy)
    return diff, [diff - h, diff + h], df


def main(pkg, out):
    rows = {}
    for f in sorted((Path(pkg) / "results/extension/run-1/eval").glob("*.jsonl")):
        for line in f.read_text().splitlines():
            r = json.loads(line)
            rows[(r["method"], r["variant"], r["train_seed"], r["state_seed"], r["state_index"])] = r
    cells = {}
    for (m, v, s, ss, si), r in rows.items():
        cells.setdefault((m, v, s), {})[(ss, si)] = r
    states = sorted(next(iter(cells.values())).keys())
    seed_mean = {k: mean([c[st]["terminal_cost"] for st in states]) for k, c in cells.items()}
    dseeds = sorted({s for (m, v, s) in cells if m == "dfPO"})
    sseeds = sorted({s for (m, v, s) in cells if m == "S-TRPO"})

    def arm(m, v, seeds):
        return [seed_mean[(m, v, s)] for s in seeds]

    d_s = [a - b for a, b in zip(arm("dfPO", "env_clip", dseeds), arm("dfPO", "paper", dseeds))]
    D, D_ci = one_sample(d_s)
    A, A_ci, A_df = welch(arm("S-TRPO", "default", sseeds), arm("dfPO", "paper", dseeds))
    R, R_ci, _ = welch(arm("S-TRPO", "default", sseeds), arm("dfPO", "env_clip", dseeds))
    rate0, rate0_ci = one_sample([a - b for a, b in zip(arm("dfPO", "rate0", dseeds), arm("dfPO", "paper", dseeds))])
    det, det_ci = one_sample([a - b for a, b in zip(arm("S-TRPO", "deterministic", sseeds), arm("S-TRPO", "default", sseeds))])
    per_cohort = {}
    for ss in sorted({st[0] for st in states}):
        sub = [st for st in states if st[0] == ss]
        per_cohort[ss] = mean([mean([cells[("dfPO", "env_clip", s)][st]["terminal_cost"] - cells[("dfPO", "paper", s)][st]["terminal_cost"] for st in sub]) for s in dseeds])
    discordant = {s: sum(cells[("dfPO", "env_clip", s)][st]["terminal_cost"] != cells[("dfPO", "paper", s)][st]["terminal_cost"] for st in states) for s in dseeds}
    proj_eq = sum(cells[("dfPO", "proj_clip", s)][st]["terminal_cost"] == cells[("dfPO", "env_clip", s)][st]["terminal_cost"] for s in dseeds for st in states)
    paper_out = sum(cells[("dfPO", "paper", s)][st]["max_abs_action"] > 1 for s in dseeds for st in states)
    strpo_out = sum(r["max_abs_action"] > 1 for (m, v, s, ss, si), r in rows.items() if m == "S-TRPO")
    strpo_n = sum(1 for k in rows if k[0] == "S-TRPO")
    s0 = (42, 0)
    example = {
        "initial_cost": [cells[k][s0]["initial_cost"] for k in cells],
        "paper": mean([cells[("dfPO", "paper", s)][s0]["terminal_cost"] for s in dseeds]),
        "env_clip": mean([cells[("dfPO", "env_clip", s)][s0]["terminal_cost"] for s in dseeds]),
        "strpo_default": mean([cells[("S-TRPO", "default", s)][s0]["terminal_cost"] for s in sseeds]),
        "paper_peak_action": [cells[("dfPO", "paper", s)][s0]["max_abs_action"] for s in dseeds],
    }
    res = {
        "rows": len(rows), "cells": len(cells), "states": len(states),
        "D": D, "D_ci95": D_ci, "A": A, "A_ci95": A_ci, "A_welch_df": A_df,
        "removed_share": D / A, "retained_share": (A - D) / A, "half_A": A / 2,
        "verdict_partial": D_ci[0] > 0 and D < 0.5 * A,
        "clipped_dfpo_mean": mean(arm("dfPO", "env_clip", dseeds)), "strpo_mean": mean(arm("S-TRPO", "default", sseeds)),
        "retained_advantage": R, "retained_advantage_ci95": R_ci,
        "D_over_0424": D / 0.424, "D_over_0424_ci95": [x / 0.424 for x in D_ci],
        "dfpo_paper_seed_means": arm("dfPO", "paper", dseeds), "strpo_default_seed_means": arm("S-TRPO", "default", sseeds),
        "strpo_within_0.40_of_6.470": sum(abs(x - 6.470) <= 0.40 for x in arm("S-TRPO", "default", sseeds)),
        "dfpo_within_0.30_of_6.046": sum(abs(x - 6.046) <= 0.30 for x in arm("dfPO", "paper", dseeds)),
        "rate0_minus_paper": rate0, "rate0_ci95": rate0_ci, "rate0_mean": mean(arm("dfPO", "rate0", dseeds)),
        "strpo_det_minus_default": det, "strpo_det_ci95": det_ci,
        "D_per_cohort_seed": per_cohort, "discordant_per_seed": discordant,
        "proj_clip_equals_env_clip": proj_eq, "paper_outside_box": paper_out,
        "strpo_outside_box": strpo_out, "strpo_rows": strpo_n, "example_seed42_state0": example,
    }
    Path(out).write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: res[k] for k in ["rows", "D", "D_ci95", "A", "A_ci95", "removed_share", "verdict_partial"]}))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
