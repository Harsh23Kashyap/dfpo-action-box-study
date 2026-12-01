"""Auditor's recomputation (stage 17 re-check): every number in claims.json that comes from the raw rows, recomputed with the standard library only.

Reads results/extension/run-1/eval/*.jsonl, the receipts and website/public/cases.json. Imports nothing from src/, scripts/ or validate/.
Usage: python3 validate/audit_recheck.py [--out results/audit-recheck.json]
"""
import glob
import gzip
import json
import math
import os
import statistics as st
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = os.path.join(PKG, "results", "extension", "run-1")


def betacf(a, b, x):
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        for aa in (m * (b - m) * x / ((qam + m2) * (a + m2)), -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))):
            d = 1 + aa * d
            d = 1 / (d if abs(d) > 1e-300 else 1e-300)
            c = 1 + aa / c
            c = c if abs(c) > 1e-300 else 1e-300
            h *= d * c
    return h


def t_cdf(t, df):
    x = df / (df + t * t)
    bt = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2) - math.lgamma(0.5) + (df / 2) * math.log(x) + 0.5 * math.log(1 - x))
    tail = bt * betacf(df / 2, 0.5, x) / (df / 2) if x < (df / 2 + 1) / (df / 2 + 0.5 + 1) else 1 - bt * betacf(0.5, df / 2, 1 - x) / 0.5
    return 1 - tail / 2 if t > 0 else tail / 2


def t975(df):
    lo, hi = 0.0, 50.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if t_cdf(mid, df) < 0.975 else (lo, mid)
    return (lo + hi) / 2


def one_sample(xs):
    m, se = st.mean(xs), st.stdev(xs) / math.sqrt(len(xs))
    q = t975(len(xs) - 1)
    return m, [m - q * se, m + q * se]


def welch(xs, ys):
    vx, vy = st.variance(xs) / len(xs), st.variance(ys) / len(ys)
    df = (vx + vy) ** 2 / (vx ** 2 / (len(xs) - 1) + vy ** 2 / (len(ys) - 1))
    m, q = st.mean(xs) - st.mean(ys), t975(df)
    return m, [m - q * math.sqrt(vx + vy), m + q * math.sqrt(vx + vy)], df


def main(out):
    rows = []
    for path in sorted(glob.glob(os.path.join(RUN, "eval", "*.jsonl"))):
        with open(path) as f:
            rows += [json.loads(line) for line in f]
    cell = {}
    for r in rows:
        cell.setdefault((r["method"], r["variant"], r["train_seed"]), {})[(r["state_seed"], r["state_index"])] = r
    means = {k: st.mean(v["terminal_cost"] for v in c.values()) for k, c in cell.items()}
    dseeds = sorted({k[2] for k in cell if k[0] == "dfPO"})
    sseeds = sorted({k[2] for k in cell if k[0] == "S-TRPO"})
    states = sorted({(r["state_seed"], r["state_index"]) for r in rows})

    def arm(method, variant, seeds):
        return [means[(method, variant, s)] for s in seeds]

    paper, clip, proj, rate0 = (arm("dfPO", v, dseeds) for v in ("paper", "env_clip", "proj_clip", "rate0"))
    sdef, sdet = arm("S-TRPO", "default", sseeds), arm("S-TRPO", "deterministic", sseeds)
    D, D_ci = one_sample([c - p for c, p in zip(clip, paper)])
    A, A_ci, A_df = welch(sdef, paper)
    R, R_ci, _ = welch(sdef, clip)
    r0, r0_ci = one_sample([r - p for r, p in zip(rate0, paper)])
    det, det_ci = one_sample([a - b for a, b in zip(sdet, sdef)])
    per_cohort = []
    for seed in sorted({s for s, _ in states}):
        idx = [s for s in states if s[0] == seed]
        per_cohort.append(st.mean(st.mean(cell[("dfPO", "env_clip", t)][i]["terminal_cost"] - cell[("dfPO", "paper", t)][i]["terminal_cost"] for i in idx) for t in dseeds))
    init_by_state = {}
    for r in rows:
        init_by_state.setdefault((r["state_seed"], r["state_index"]), set()).add(r["initial_cost"])
    s0 = (42, 0)
    receipts = []
    for path in sorted(glob.glob(os.path.join(RUN, "receipts", "*.json.gz"))):
        receipts.append(json.loads(gzip.open(path).read()))
    with open(os.path.join(PKG, "website", "public", "cases.json")) as f:
        cases = json.load(f)
    rep = {
        "rows": len(rows), "cells": len(cell), "states": len(states), "cohort_seeds": sorted({s for s, _ in states}),
        "states_per_cohort_seed": sorted({sum(1 for s in states if s[0] == c) for c in {s for s, _ in states}}),
        "dfpo_seeds": dseeds, "strpo_seeds": sseeds,
        "one_initial_cost_per_state": all(len(v) == 1 for v in init_by_state.values()),
        "C7_D": D, "C7_D_ci95": D_ci, "C8_A": A, "C8_A_ci95": A_ci, "C8_welch_df": A_df,
        "C9_removed_share": D / A, "C9_retained_share": 1 - D / A, "C10_half_of_A": A / 2,
        "C11_clip_mean": st.mean(clip), "C11_strpo_mean": st.mean(sdef), "C11_gap": R, "C11_gap_ci95": R_ci,
        "C12_D_over_0424": D / 0.424, "C12_ci95": [b / 0.424 for b in D_ci],
        "C13_dfpo_seed_means": paper, "C13_dfpo_within_0.30_of_6.046": sum(abs(m - 6.046) <= 0.30 for m in paper),
        "C13_strpo_seed_means": sdef, "C13_strpo_within_0.40_of_6.470": sum(abs(m - 6.470) <= 0.40 for m in sdef),
        "C13_strpo_above_band": sorted(m for m in sdef if m > 6.870),
        "C15_rate0_minus_paper": r0, "C15_ci95": r0_ci, "C15_rate0_mean": st.mean(rate0),
        "C16_proj_equals_env_exact": sum(cell[("dfPO", "proj_clip", t)][i]["terminal_cost"] == cell[("dfPO", "env_clip", t)][i]["terminal_cost"] for t in dseeds for i in states),
        "C16_proj_equals_env_1e-9": sum(abs(cell[("dfPO", "proj_clip", t)][i]["terminal_cost"] - cell[("dfPO", "env_clip", t)][i]["terminal_cost"]) <= 1e-9 for t in dseeds for i in states),
        "C17_det_minus_default": det, "C17_ci95": det_ci,
        "C18_D_per_cohort_seed": per_cohort,
        "C19_changed_states_per_seed": [sum(cell[("dfPO", "env_clip", t)][i]["terminal_cost"] != cell[("dfPO", "paper", t)][i]["terminal_cost"] for i in states) for t in dseeds],
        "C3_paper_rows_outside_box": sum(cell[("dfPO", "paper", t)][i]["max_abs_action"] > 1 for t in dseeds for i in states),
        "C4_strpo_rows_outside_box": sum(r["max_abs_action"] > 1 or r["exceed_frac"] > 0 for r in rows if r["method"] == "S-TRPO"),
        "C4_strpo_rows": sum(r["method"] == "S-TRPO" for r in rows),
        "C27_initial": cell[("dfPO", "paper", dseeds[0])][s0]["initial_cost"],
        "C27_dfpo_paper": st.mean(cell[("dfPO", "paper", t)][s0]["terminal_cost"] for t in dseeds),
        "C27_dfpo_clip": st.mean(cell[("dfPO", "env_clip", t)][s0]["terminal_cost"] for t in dseeds),
        "C27_strpo": st.mean(cell[("S-TRPO", "default", t)][s0]["terminal_cost"] for t in sseeds),
        "C27_peak_range": [min(cell[("dfPO", "paper", t)][s0]["max_abs_action"] for t in dseeds), max(cell[("dfPO", "paper", t)][s0]["max_abs_action"] for t in dseeds)],
        "C22_receipts": len(receipts), "C22_receipts_exit0": sum(r["returncode"] == 0 for r in receipts),
        "C22_receipt_seconds": sum(r["seconds"] for r in receipts), "C22_receipt_minutes": sum(r["seconds"] for r in receipts) / 60,
        "C28_cases_states": len(cases["init"]), "C28_values_per_state": sorted({len(t) for t in cases["term"]}), "C28_scale": cases["scale"],
    }
    with open(out, "w") as f:
        json.dump(rep, f, indent=1)
    print(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(PKG, "results", "audit-recheck.json")))
