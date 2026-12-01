"""Summaries and paired contrasts from evaluation rows (eval/*.jsonl). Pure function of the rows."""
import argparse
import glob
import json
import math
import os
from collections import defaultdict


def load_rows(run):
    rows = []
    for path in sorted(glob.glob(os.path.join(run, "eval", "*.jsonl"))):
        with open(path) as f:
            rows += [json.loads(line) for line in f if line.strip()]
    return rows


def _mean(xs):
    return sum(xs) / len(xs)


def _sd(xs):
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) if len(xs) > 1 else float("nan")


def index(rows):
    """(method, variant, train_seed) -> {(state_seed, state_index): row}"""
    out = defaultdict(dict)
    for r in rows:
        out[(r["method"], r["variant"], r["train_seed"])][(r["state_seed"], r["state_index"])] = r
    return out


def cell_summary(idx):
    out = []
    for (method, variant, seed), cells in sorted(idx.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
        rs = list(cells.values())
        out.append({
            "method": method, "variant": variant, "train_seed": seed, "n_states": len(rs),
            "mean_terminal_cost": _mean([r["terminal_cost"] for r in rs]),
            "sd_terminal_cost": _sd([r["terminal_cost"] for r in rs]),
            "mean_initial_cost": _mean([r["initial_cost"] for r in rs]),
            "mean_exceed_frac": _mean([r["exceed_frac"] for r in rs]),
            "share_states_exceeding": _mean([1.0 if r["exceed_frac"] > 0 else 0.0 for r in rs]),
            "mean_max_abs_action": _mean([r["max_abs_action"] for r in rs]),
            "mean_disp_linf": _mean([r["disp_linf"] for r in rs]),
            "mean_disp_l2": _mean([r["disp_l2"] for r in rs]),
        })
    return out


def paired(idx, a, b, seeds_a=None, seeds_b=None):
    """Per training seed: mean over shared states of cost(a) - cost(b), its state-level SE, and discordant counts.

    a and b are (method, variant). Seeds are paired by position when the two methods have different seed lists.
    """
    sa = sorted(s for (m, v, s) in idx if (m, v) == a) if seeds_a is None else seeds_a
    sb = sorted(s for (m, v, s) in idx if (m, v) == b) if seeds_b is None else seeds_b
    per_seed = []
    for s1, s2 in zip(sa, sb):
        ca, cb = idx[(a[0], a[1], s1)], idx[(b[0], b[1], s2)]
        keys = sorted(set(ca) & set(cb))
        d = [ca[k]["terminal_cost"] - cb[k]["terminal_cost"] for k in keys]
        per_seed.append({"seed_a": s1, "seed_b": s2, "n_states": len(d), "mean_diff": _mean(d),
                         "se_state": _sd(d) / math.sqrt(len(d)), "sd_state": _sd(d),
                         "a_lower": sum(x < 0 for x in d), "a_higher": sum(x > 0 for x in d)})
    means = [p["mean_diff"] for p in per_seed]
    return {"a": list(a), "b": list(b), "per_seed": per_seed, "mean_over_seeds": _mean(means) if means else None,
            "sd_over_seeds": _sd(means) if len(means) > 1 else None, "k": len(means)}


def summarize(run):
    rows = load_rows(run)
    idx = index(rows)
    contrasts = {}
    methods = {(m, v) for (m, v, _) in idx}
    for v in ("env_clip", "proj_clip", "rate0"):
        if ("dfPO", v) in methods:
            contrasts[f"dfPO:{v} - dfPO:paper"] = paired(idx, ("dfPO", v), ("dfPO", "paper"))
    for base in ("S-TRPO", "DDPG"):
        for bv in ("default", "deterministic"):
            if (base, bv) in methods:
                for v in ("paper", "env_clip"):
                    if ("dfPO", v) in methods:
                        contrasts[f"dfPO:{v} - {base}:{bv}"] = paired(idx, ("dfPO", v), (base, bv))
        if (base, "deterministic") in methods and (base, "default") in methods:
            contrasts[f"{base}:deterministic - {base}:default"] = paired(idx, (base, "deterministic"), (base, "default"))
    return {"n_rows": len(rows), "cells": cell_summary(idx), "contrasts": contrasts}


# Decision rule fixed in PROTOCOL.md (Primary endpoint, Analysis plan).
MARGIN = 0.05
HALF = 0.5
BINDING_FLOOR = 100
MIN_SEEDS = 4
# Paper, Table 4: S-TRPO 6.470 minus dfPO 6.046; BASELINE_FIDELITY.md, Tolerance: S-TRPO band 6.470 +/- 0.40.
PAPER_A = 0.424
PAPER_STRPO = 6.470
STRPO_BAND = 0.40
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}


def _ci(values):
    k = len(values)
    m = _mean(values)
    if k < 2:
        return m, None, None
    half = T975[k - 1] * _sd(values) / math.sqrt(k)
    return m, m - half, m + half


def seed_means(summary, method, variant):
    return [x["mean_terminal_cost"] for x in sorted(summary["cells"], key=lambda x: x["train_seed"])
            if (x["method"], x["variant"]) == (method, variant)]


def welch(a, b):
    """mean(a) - mean(b) with a Welch 95% interval over training seeds."""
    from scipy import stats
    if len(a) < 2 or len(b) < 2:
        return _mean(a) - _mean(b) if a and b else None, None, None
    va, vb = _sd(a) ** 2 / len(a), _sd(b) ** 2 / len(b)
    diff = _mean(a) - _mean(b)
    se = math.sqrt(va + vb)
    if se == 0:
        return diff, diff, diff
    df = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    half = float(stats.t.ppf(0.975, df)) * se
    return diff, diff - half, diff + half


def primary_endpoint(summary):
    """D = cost(dfPO env_clip) - cost(dfPO paper), paired within each dfPO seed; A = cost(S-TRPO) - cost(dfPO paper), Welch over seeds."""
    c = summary["contrasts"]
    clip = c.get("dfPO:env_clip - dfPO:paper")
    strpo = seed_means(summary, "S-TRPO", "default")
    paper = seed_means(summary, "dfPO", "paper")
    if not clip or not strpo or not paper:
        return {"verdict": "inconclusive", "reason": "missing dfPO or S-TRPO rows"}
    d = [p["mean_diff"] for p in clip["per_seed"]]
    binding = [p["a_lower"] + p["a_higher"] for p in clip["per_seed"]]
    D, d_lo, d_hi = _ci(d)
    A, a_lo, a_hi = welch(strpo, paper)
    out = {"k_dfpo": len(d), "k_strpo": len(strpo), "D": D, "D_ci95": [d_lo, d_hi], "A": A, "A_ci95": [a_lo, a_hi],
           "retained_share": (A - D) / A if A else None, "binding_states_per_seed": binding,
           "margin": MARGIN, "half": HALF, "binding_floor": BINDING_FLOOR}
    if d_lo is None or a_lo is None or min(len(d), len(strpo)) < MIN_SEEDS:
        out.update(verdict="inconclusive", reason=f"fewer than {MIN_SEEDS} completed training seeds for a method")
    elif a_lo <= 0:
        out.update(verdict="inconclusive", reason="unclipped dfPO does not beat S-TRPO with a 95% interval above 0")
    elif d_lo > 0 and D >= HALF * A and min(binding) >= BINDING_FLOOR:
        out.update(verdict="supported", reason="holding dfPO to the box removes at least half of its advantage")
    elif d_lo >= -MARGIN and d_hi <= MARGIN:
        out.update(verdict="refuted", reason="clipped and unclipped dfPO tie within the margin")
    elif d_lo > 0 and D < HALF * A:
        out.update(verdict="partial", reason="the box removes part of the advantage, less than half")
    else:
        out.update(verdict="inconclusive", reason="interval too wide for any call")
    return out


def _seed_stats(contrasts, key, sign=1.0):
    from scipy import stats
    ps = contrasts.get(key)
    if not ps:
        return None
    vals = [sign * p["mean_diff"] for p in ps["per_seed"]]
    m, lo, hi = _ci(vals)
    res = {"mean": m, "ci95": [lo, hi], "k": len(vals), "per_seed": vals}
    if len(vals) > 1 and _sd(vals) > 0:
        t = m / (_sd(vals) / math.sqrt(len(vals)))
        res["p_two_sided"] = float(2 * stats.t.sf(abs(t), len(vals) - 1))
    return res


def holm(results, keys):
    ranked = sorted((results[k]["p_two_sided"], k) for k in keys if results.get(k) and "p_two_sided" in results[k])
    running = 0.0
    for i, (p, k) in enumerate(ranked):
        running = max(running, min(1.0, (len(ranked) - i) * p))
        results[k]["p_holm"] = running


def bootstrap_D(rows, reps=2000, seed=0):
    """Two-level bootstrap of D: resample training seeds, then states within each drawn seed."""
    import random as _random
    rng = _random.Random(seed)
    idx = index(rows)
    diffs = []
    for (m, v, s), cells in sorted(idx.items(), key=lambda kv: kv[0][2]):
        if (m, v) == ("dfPO", "env_clip") and ("dfPO", "paper", s) in idx:
            base = idx[("dfPO", "paper", s)]
            diffs.append([cells[k]["terminal_cost"] - base[k]["terminal_cost"] for k in sorted(set(cells) & set(base))])
    if len(diffs) < 2:
        return None
    draws = []
    for _ in range(reps):
        total = 0.0
        for _ in range(len(diffs)):
            d = diffs[rng.randrange(len(diffs))]
            total += _mean([d[rng.randrange(len(d))] for _ in range(len(d))])
        draws.append(total / len(diffs))
    draws.sort()
    return {"reps": reps, "ci95": [draws[int(0.025 * reps)], draws[int(0.975 * reps) - 1]]}


def by_state_seed(rows):
    acc = defaultdict(list)
    for r in rows:
        acc[(r["method"], r["variant"], r["state_seed"])].append(r["terminal_cost"])
    return [{"method": m, "variant": v, "state_seed": s, "n": len(c), "mean_terminal_cost": _mean(c)}
            for (m, v, s), c in sorted(acc.items())]


def secondary(summary, rows):
    c = summary["contrasts"]
    out = {
        "proj_clip_minus_paper": _seed_stats(c, "dfPO:proj_clip - dfPO:paper"),
        "rate0_minus_paper": _seed_stats(c, "dfPO:rate0 - dfPO:paper"),
        "strpo_deterministic_minus_default": _seed_stats(c, "S-TRPO:deterministic - S-TRPO:default"),
        "advantage_vs_ddpg_paper": _seed_stats(c, "dfPO:paper - DDPG:default", sign=-1.0),
        "advantage_vs_ddpg_env_clip": _seed_stats(c, "dfPO:env_clip - DDPG:default", sign=-1.0),
        "ddpg_deterministic_minus_default": _seed_stats(c, "DDPG:deterministic - DDPG:default"),
    }
    holm(out, ["proj_clip_minus_paper", "rate0_minus_paper", "strpo_deterministic_minus_default"])
    A, lo, hi = welch(seed_means(summary, "S-TRPO", "default"), seed_means(summary, "dfPO", "env_clip"))
    out["retained_advantage_vs_strpo"] = {"mean": A, "ci95": [lo, hi]}
    paper_cells = [x["mean_terminal_cost"] for x in summary["cells"] if (x["method"], x["variant"]) == ("dfPO", "paper")]
    out["dfpo_paper_between_seed_sd"] = _sd(paper_cells) if len(paper_cells) > 1 else None
    clip = c.get("dfPO:env_clip - dfPO:paper")
    if clip:
        D, lo, hi = _ci([p["mean_diff"] for p in clip["per_seed"]])
        out["D_over_paper_A"] = {"paper_A": PAPER_A, "mean": D / PAPER_A,
                                 "ci95": [lo / PAPER_A if lo is not None else None, hi / PAPER_A if hi is not None else None]}
    strpo = seed_means(summary, "S-TRPO", "default")
    out["strpo_fidelity"] = {"paper": PAPER_STRPO, "band": STRPO_BAND, "seed_means": strpo,
                             "within_band": sum(abs(x - PAPER_STRPO) <= STRPO_BAND for x in strpo), "k": len(strpo)}
    out["bootstrap_D"] = bootstrap_D(rows)
    out["by_state_seed"] = by_state_seed(rows)
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("--out")
    a = p.parse_args(argv)
    res = summarize(a.run)
    res["primary"] = primary_endpoint(res)
    res["secondary"] = secondary(res, load_rows(a.run))
    text = json.dumps(res, indent=1)
    if a.out:
        with open(a.out, "x") as f:
            f.write(text + "\n")
    else:
        print(text)


if __name__ == "__main__":
    main()
