"""Separate validator for one extension run directory (PROTOCOL.md, Validation scope).

Written from PROTOCOL.md, the paper's metric (mean terminal cost over test initial states) and the raw
rows in <run>/eval/*.jsonl. Standard library only; imports nothing from src/ or scripts/.

python3 validate/validate_extension.py --run results/extension/run-1 --out results/extension-validation.json --reported
"""
import argparse
import gzip
import hashlib
import json
import math
import os
import random
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# PROTOCOL.md: Evaluation cohort, Methods, Control, Primary endpoint, Analysis plan, Secondary measures.
COHORT_SEEDS = [42, 75, 105, 122, 137, 203, 381, 411, 437, 479]
STATES_PER_SEED = 200
DFPO_SEEDS = [10, 11, 12, 13, 14]
STRPO_SEEDS = list(range(10, 20))
DFPO_ARMS = ["paper", "env_clip", "proj_clip", "rate0"]
STRPO_ARMS = ["default", "deterministic"]
DEV_STATE_SEEDS = [2001]
DEV_TRAIN_SEEDS = [0, 1]
TRAIN_STREAM_BASE = 1000
STEPS = 20
MARGIN = 0.05
HALF = 0.5
BINDING_FLOOR = 100
MIN_SEEDS = 4
PAPER_A = 0.424
STRPO_PAPER, STRPO_BAND = 6.470, 0.40
# BASELINE_FIDELITY.md, Tolerance.
DFPO_PAPER, DFPO_BAND = 6.046, 0.30

EXPECTED_KEYS = [(s, i) for s in COHORT_SEEDS for i in range(STATES_PER_SEED)]
EXPECTED_FILES = {f"dfPO-s{s}": ("dfPO", s, DFPO_ARMS) for s in DFPO_SEEDS}
EXPECTED_FILES.update({f"S-TRPO-s{s}": ("S-TRPO", s, STRPO_ARMS) for s in STRPO_SEEDS})
ABS_TOL = 1e-9
P_REL_TOL = 1e-6
# The producer's one-sample intervals use 3-decimal t quantiles (2.776 for 4 df, 2.262 for 9 df, implied by
# its half-widths); exact quantiles move those bounds by under 1e-5. Bounds are compared at this tolerance.
INTERVAL_TOL = 1e-5


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# Student t from the regularized incomplete beta (continued fraction, modified Lentz).
def _betacf(a, b, x):
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 400):
        m2 = 2 * m
        for aa in (m * (b - m) * x / ((qam + m2) * (a + m2)), -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))):
            d = 1.0 + aa * d
            d = 1.0 / (d if abs(d) > tiny else tiny)
            c = 1.0 + aa / c
            c = c if abs(c) > tiny else tiny
            h *= d * c
        if abs(d * c - 1.0) < 1e-16:
            break
    return h


def betainc(a, b, x):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_two_sided_p(t, df):
    return betainc(df / 2.0, 0.5, df / (df + t * t))


def t_q975(df):
    lo, hi = 0.0, 1e4
    for _ in range(300):
        mid = 0.5 * (lo + hi)
        if t_two_sided_p(mid, df) > 0.05:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def mean(xs):
    return math.fsum(xs) / len(xs)


def sd(xs):
    m = mean(xs)
    return math.sqrt(math.fsum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def t_interval(xs):
    m, k = mean(xs), len(xs)
    h = t_q975(k - 1) * sd(xs) / math.sqrt(k)
    return m, [m - h, m + h]


def welch(a, b):
    """Interval for mean(a) - mean(b) over independent seed means."""
    va, vb, na, nb = sd(a) ** 2 / len(a), sd(b) ** 2 / len(b), len(a), len(b)
    se = math.sqrt(va + vb)
    df = (va + vb) ** 2 / (va ** 2 / (na - 1) + vb ** 2 / (nb - 1))
    m = mean(a) - mean(b)
    h = t_q975(df) * se
    return m, [m - h, m + h], df


def one_sample_test(xs):
    m, ci = t_interval(xs)
    t = m / (sd(xs) / math.sqrt(len(xs)))
    return {"mean": m, "ci95": ci, "k": len(xs), "per_seed": list(xs), "p_two_sided": t_two_sided_p(t, len(xs) - 1)}


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    out, running = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(ps) - rank) * ps[i]))
        out[i] = running
    return out


def load(run):
    data, extra = {}, []
    edir = os.path.join(run, "eval")
    for name in sorted(os.listdir(edir)):
        if not name.endswith(".jsonl"):
            extra.append(name)
            continue
        with open(os.path.join(edir, name)) as f:
            lines = f.read().split("\n")
        if lines and lines[-1] == "":
            lines.pop()
        data[name[: -len(".jsonl")]] = [json.loads(line) for line in lines]
    return data, extra


def cells_of(data):
    cells = {}
    for rows in data.values():
        for r in rows:
            cells.setdefault((r.get("method"), r.get("variant"), r.get("train_seed")), []).append(r)
    return cells


def by_key(rows):
    return {(r["state_seed"], r["state_index"]): r for r in rows}


class Checks:
    def __init__(self):
        self.items = []

    def add(self, name, ok, detail):
        self.items.append({"name": name, "ok": bool(ok), "detail": detail})

    def failed(self):
        return [c["name"] for c in self.items if not c["ok"]]


class Compare:
    """Recomputed value against the producer's summary.json value."""

    def __init__(self, abs_tol=ABS_TOL):
        self.n, self.bad, self.worst, self.abs_tol = 0, [], 0.0, abs_tol

    def __call__(self, path, ours, theirs, p_value=False):
        if isinstance(ours, (list, tuple)) or isinstance(theirs, (list, tuple)):
            if not isinstance(ours, (list, tuple)) or not isinstance(theirs, (list, tuple)) or len(ours) != len(theirs):
                self.n += 1
                self.bad.append(f"{path}: {ours!r} vs {theirs!r}")
                return
            for i, (x, y) in enumerate(zip(ours, theirs)):
                self(f"{path}[{i}]", x, y, p_value)
            return
        self.n += 1
        if ours is None or theirs is None or isinstance(ours, (str, bool)) or isinstance(theirs, (str, bool)):
            if ours != theirs:
                self.bad.append(f"{path}: {ours!r} vs {theirs!r}")
            return
        if isinstance(ours, int) and isinstance(theirs, int):
            if ours != theirs:
                self.bad.append(f"{path}: {ours} vs {theirs}")
            return
        diff = abs(ours - theirs)
        tol = P_REL_TOL * max(abs(ours), abs(theirs)) if p_value else self.abs_tol
        if not p_value:
            self.worst = max(self.worst, diff)
        if not diff <= tol:
            self.bad.append(f"{path}: {ours!r} vs {theirs!r}")


def structure_checks(data, extra, ck):
    names = set(data)
    ck.add("eval files are exactly the 15 planned (dfPO-s10..s14, S-TRPO-s10..s19)",
           names == set(EXPECTED_FILES) and not extra,
           f"found {len(names)} jsonl files; missing {sorted(set(EXPECTED_FILES) - names)}; unexpected {sorted(names - set(EXPECTED_FILES)) + extra}")
    total = sum(len(v) for v in data.values())
    ck.add("80,000 rows in total", total == 80000, f"{total} rows")
    label_bad, count_bad, order_bad = [], [], []
    for name, rows in sorted(data.items()):
        if name not in EXPECTED_FILES:
            continue
        method, seed, arms = EXPECTED_FILES[name]
        wrong = sum(1 for r in rows if r.get("method") != method or r.get("train_seed") != seed)
        if wrong:
            label_bad.append(f"{name}: {wrong} rows with another method or train_seed")
        found_arms = sorted({r.get("variant") for r in rows}, key=str)
        if found_arms != sorted(arms):
            label_bad.append(f"{name}: arms {found_arms}")
        for arm in arms:
            keys = [(r.get("state_seed"), r.get("state_index")) for r in rows if r.get("variant") == arm]
            if len(keys) != len(EXPECTED_KEYS):
                count_bad.append(f"{name}/{arm}: {len(keys)} rows")
            if keys != EXPECTED_KEYS:
                first = next((i for i, (a, b) in enumerate(zip(keys, EXPECTED_KEYS)) if a != b), min(len(keys), len(EXPECTED_KEYS)))
                order_bad.append(f"{name}/{arm}: first difference at position {first}")
    ck.add("every row's method and train_seed match its file; arms are exactly the planned ones", not label_bad,
           "; ".join(label_bad) or "15 of 15 files")
    ck.add("2,000 rows per training seed and arm (5 dfPO seeds x 4 arms, 10 S-TRPO seeds x 2 arms)", not count_bad,
           "; ".join(count_bad) or "40 of 40 seed-arm cells have 2,000 rows")
    ck.add("each seed-arm cell lists the 2,000 cohort states in generation order (cohort seeds 42..479, indices 0..199)",
           not order_bad, "; ".join(order_bad[:6]) or "40 of 40 cells in order, no missing, extra or repeated state")


def row_checks(data, ck):
    bad, box_bad = [], []
    for name, rows in sorted(data.items()):
        for pos, r in enumerate(rows):
            costs = r.get("costs") or []
            nums = [r.get(k) for k in ("initial_cost", "terminal_cost", "max_abs_action", "exceed_frac", "disp_linf", "disp_l2")] + costs
            if (r.get("n_steps") != STEPS or len(costs) != STEPS + 1 or costs[0] != r.get("initial_cost")
                    or costs[-1] != r.get("terminal_cost") or not all(isinstance(x, (int, float)) and math.isfinite(x) for x in nums)):
                bad.append(f"{name} row {pos}")
            if r.get("method") == "S-TRPO" and (r.get("max_abs_action", 0) > 1.0 + 1e-12 or r.get("exceed_frac") != 0):
                box_bad.append(f"{name} row {pos}")
    ck.add("row identities: 20 steps, 21 costs, costs[0] = initial_cost, costs[20] = terminal_cost, all finite",
           not bad, f"{len(bad)} bad rows" + (f", first {bad[:3]}" if bad else " of 80,000"))
    ck.add("S-TRPO actions stay inside [-1, 1] (max |a| <= 1, exceed_frac 0)", not box_bad,
           f"{len(box_bad)} S-TRPO rows outside the box" + (f", first {box_bad[:3]}" if box_bad else ""))


def identity_checks(cells, ck):
    ref, mism = {}, 0
    for rows in cells.values():
        for r in rows:
            key = (r.get("state_seed"), r.get("state_index"))
            if key in ref and ref[key] != r.get("initial_cost"):
                mism += 1
            ref.setdefault(key, r.get("initial_cost"))
    ck.add("same initial state in every arm and model: initial_cost identical per (state_seed, state_index) across all 40 cells",
           mism == 0, f"{mism} rows disagree with the first row of their state; {len(ref)} distinct states")
    return ref


def split_checks(run, ck):
    cfg_path = os.path.join(run, "config.json")
    cfg = json.load(open(cfg_path)) if os.path.exists(cfg_path) else {}
    ok_cfg = (cfg.get("dfpo_seeds") == DFPO_SEEDS and cfg.get("strpo_seeds") == STRPO_SEEDS and cfg.get("ddpg_seeds") == []
              and cfg.get("cohort_seeds") == COHORT_SEEDS and cfg.get("states_per_seed") == STATES_PER_SEED and cfg.get("task") == "grid")
    ck.add("run config.json matches PROTOCOL.md (grid; dfPO 10-14; S-TRPO 10-19; no DDPG; 10 cohort seeds x 200)", ok_cfg, json.dumps(cfg, sort_keys=True))
    streams = {TRAIN_STREAM_BASE + s for s in set(DFPO_SEEDS) | set(STRPO_SEEDS)}
    clash = streams & (set(COHORT_SEEDS) | set(DEV_STATE_SEEDS))
    dev_cfg_path = os.path.join(PKG, "results", "dev", "run-001", "config.json")
    dev = json.load(open(dev_cfg_path)) if os.path.exists(dev_cfg_path) else {}
    dev_states = dev.get("state_seeds")
    dev_train = set(dev.get("dfpo_seeds", [])) | set(dev.get("trpo_seeds", []))
    ok = (not clash and dev_states == DEV_STATE_SEEDS and not set(dev_states or []) & set(COHORT_SEEDS)
          and dev_train == set(DEV_TRAIN_SEEDS) and not dev_train & (set(DFPO_SEEDS) | set(STRPO_SEEDS)))
    ck.add("splits: training streams 1010-1019 disjoint from cohort and development state seeds; development slice (seed 2001, training seeds 0 and 1) disjoint from the cohort run",
           ok, f"training streams {sorted(streams)}; clashes {sorted(clash)}; development state seeds {dev_states}, training seeds {sorted(dev_train)}")


def hash_checks(run, ck, reported):
    man = os.path.join(run, "MANIFEST.sha256")
    problems, listed = [], set()
    if os.path.exists(man):
        for line in open(man):
            if not line.strip():
                continue
            digest, rel = line.rstrip("\n").split("  ", 1)
            listed.add(rel)
            path = os.path.join(run, rel)
            if not os.path.exists(path):
                problems.append(f"missing {rel}")
            elif sha256(path) != digest:
                problems.append(f"hash mismatch {rel}")
        for dirpath, dirnames, filenames in os.walk(run):
            dirnames[:] = [d for d in dirnames if d not in {"__pycache__", ".venv"}]
            for fn in filenames:
                rel = os.path.relpath(os.path.join(dirpath, fn), run)
                if rel != "MANIFEST.sha256" and fn != ".DS_Store" and rel not in listed:
                    problems.append(f"not in manifest {rel}")
    else:
        problems.append("no MANIFEST.sha256")
    ck.add("run directory matches MANIFEST.sha256 (every file listed, every hash equal)", not problems,
           f"{len(listed)} files listed; problems: {problems[:5]}" if problems else f"{len(listed)} of {len(listed)} files match")

    seal = json.load(open(os.path.join(PKG, "results", "freeze.json")))
    changed = [rel for rel, d in seal["files"].items() if not os.path.exists(os.path.join(PKG, rel)) or sha256(os.path.join(PKG, rel)) != d]
    ck.add("protocol seal intact (results/freeze.json covers PROTOCOL.md; every sealed file unchanged)",
           "PROTOCOL.md" in seal["files"] and not changed, f"{len(seal['files'])} sealed files, changed {changed}")

    rdir = os.path.join(run, "receipts")
    rec_names = sorted(os.listdir(rdir)) if os.path.isdir(rdir) else []
    bad, model_bad = [], []
    for name in rec_names:
        rec = json.loads(gzip.open(os.path.join(rdir, name)).read())
        if rec.get("returncode") != 0 or rec.get("timed_out"):
            bad.append(name)
        for path, digest in rec.get("input_sha256", {}).items():
            local = os.path.join(run, "models", os.path.basename(path))
            if not os.path.exists(local) or sha256(local) != digest:
                model_bad.append(name)
    want = {f"train-{n}.json.gz" for n in EXPECTED_FILES} | {f"eval-{n}.json.gz" for n in EXPECTED_FILES}
    ck.add("30 receipts (15 trainings, 15 scorings), each exit 0 and not timed out", set(rec_names) == want and not bad,
           f"{len(rec_names)} receipts; failed {bad}; missing {sorted(want - set(rec_names))}")
    n_inputs = sum(1 for n in rec_names if n.startswith("eval-"))
    ck.add("each scoring receipt's model sha256 equals the model file in models/", not model_bad,
           f"{n_inputs - len(set(model_bad))} of {n_inputs} scoring receipts match" + (f"; bad {model_bad}" if model_bad else ""))
    if reported:
        got = {"MANIFEST.sha256": sha256(man) if os.path.exists(man) else None, "summary.json": sha256(os.path.join(run, "summary.json"))}
        want_h = {"MANIFEST.sha256": "b62bd808a616aaeaafb1cdd8df812ce93c17437364e019c835e330ce1c09eef7",
                  "summary.json": "1473cb127c2437e1c377ac54d67967ec2bcfd0bf555a038c927747c080d50dd4"}
        ck.add("MANIFEST.sha256 and summary.json hashes equal the ones stated in results/extension/RUNS.md", got == want_h, json.dumps(got))


def recompute(cells):
    """Every number the protocol asks for, from the rows alone."""
    out = {"cells": {}}
    for (method, variant, seed), rows in sorted(cells.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        term = [r["terminal_cost"] for r in rows]
        out["cells"][(method, variant, seed)] = {
            "n_states": len(rows), "mean_terminal_cost": mean(term), "sd_terminal_cost": sd(term),
            "mean_initial_cost": mean([r["initial_cost"] for r in rows]),
            "mean_exceed_frac": mean([r["exceed_frac"] for r in rows]),
            "share_states_exceeding": sum(1 for r in rows if r["exceed_frac"] > 0) / len(rows),
            "mean_max_abs_action": mean([r["max_abs_action"] for r in rows]),
            "mean_disp_linf": mean([r["disp_linf"] for r in rows]), "mean_disp_l2": mean([r["disp_l2"] for r in rows])}

    def seed_mean(method, variant, seed):
        return out["cells"][(method, variant, seed)]["mean_terminal_cost"]

    def paired(a, b, sa, sb):
        ka, kb = by_key(cells[(a[0], a[1], sa)]), by_key(cells[(b[0], b[1], sb)])
        diffs = [ka[k]["terminal_cost"] - kb[k]["terminal_cost"] for k in EXPECTED_KEYS]
        s = sd(diffs)
        return {"seed_a": sa, "seed_b": sb, "n_states": len(diffs), "mean_diff": mean(diffs), "se_state": s / math.sqrt(len(diffs)),
                "sd_state": s, "a_lower": sum(1 for d in diffs if d < 0), "a_higher": sum(1 for d in diffs if d > 0)}

    out["paired"] = paired
    d_s = [paired(("dfPO", "env_clip"), ("dfPO", "paper"), s, s) for s in DFPO_SEEDS]
    D, D_ci = t_interval([x["mean_diff"] for x in d_s])
    strpo = [seed_mean("S-TRPO", "default", s) for s in STRPO_SEEDS]
    dfpo = [seed_mean("dfPO", "paper", s) for s in DFPO_SEEDS]
    A, A_ci, A_df = welch(strpo, dfpo)
    binding = [x["a_lower"] + x["a_higher"] for x in d_s]
    k_d, k_s = len(dfpo), len(strpo)
    if k_d < MIN_SEEDS or k_s < MIN_SEEDS:
        verdict = "inconclusive"
    elif A_ci[0] <= 0:
        verdict = "inconclusive"
    elif D_ci[0] > 0 and D >= HALF * A and min(binding) >= BINDING_FLOOR:
        verdict = "supported"
    elif -MARGIN <= D_ci[0] and D_ci[1] <= MARGIN:
        verdict = "refuted"
    elif D_ci[0] > 0 and D < HALF * A:
        verdict = "partial"
    else:
        verdict = "inconclusive"
    out["primary"] = {"k_dfpo": k_d, "k_strpo": k_s, "D": D, "D_ci95": D_ci, "A": A, "A_ci95": A_ci, "A_welch_df": A_df,
                      "retained_share": (A - D) / A, "binding_states_per_seed": binding, "verdict": verdict,
                      "d_s": [x["mean_diff"] for x in d_s]}

    sec = {}
    tests = {
        "proj_clip_minus_paper": [paired(("dfPO", "proj_clip"), ("dfPO", "paper"), s, s)["mean_diff"] for s in DFPO_SEEDS],
        "rate0_minus_paper": [paired(("dfPO", "rate0"), ("dfPO", "paper"), s, s)["mean_diff"] for s in DFPO_SEEDS],
        "strpo_deterministic_minus_default": [paired(("S-TRPO", "deterministic"), ("S-TRPO", "default"), s, s)["mean_diff"] for s in STRPO_SEEDS],
    }
    for name, xs in tests.items():
        sec[name] = one_sample_test(xs)
    for name, p in zip(tests, holm([sec[n]["p_two_sided"] for n in tests])):
        sec[name]["p_holm"] = p
    env = [seed_mean("dfPO", "env_clip", s) for s in DFPO_SEEDS]
    r_m, r_ci, _ = welch(strpo, env)
    sec["retained_advantage_vs_strpo"] = {"mean": r_m, "ci95": r_ci}
    sec["dfpo_paper_between_seed_sd"] = sd(dfpo)
    sec["D_over_paper_A"] = {"paper_A": PAPER_A, "mean": D / PAPER_A, "ci95": [D_ci[0] / PAPER_A, D_ci[1] / PAPER_A]}
    inside = [m for m in strpo if STRPO_PAPER - STRPO_BAND <= m <= STRPO_PAPER + STRPO_BAND]
    sec["strpo_fidelity"] = {"paper": STRPO_PAPER, "band": STRPO_BAND, "seed_means": strpo, "within_band": len(inside), "k": len(strpo),
                             "nearest_edge_distance": min(min(abs(m - (STRPO_PAPER - STRPO_BAND)), abs(m - (STRPO_PAPER + STRPO_BAND))) for m in strpo)}
    sec["dfpo_fidelity_within_band"] = sum(1 for m in dfpo if DFPO_PAPER - DFPO_BAND <= m <= DFPO_PAPER + DFPO_BAND)
    sec["ordering_pairs"] = sum(1 for a in dfpo for b in strpo if a < b)
    sec["ordering_smallest_gap"] = min(b - a for a in dfpo for b in strpo)
    bss = []
    for method, variant in [("S-TRPO", "default"), ("S-TRPO", "deterministic")] + [("dfPO", v) for v in DFPO_ARMS]:
        seeds = STRPO_SEEDS if method == "S-TRPO" else DFPO_SEEDS
        for st in COHORT_SEEDS:
            vals = [r["terminal_cost"] for s in seeds for r in cells[(method, variant, s)] if r["state_seed"] == st]
            bss.append({"method": method, "variant": variant, "state_seed": st, "n": len(vals), "mean_terminal_cost": mean(vals)})
    sec["by_state_seed"] = bss
    per_cohort = []
    for st in COHORT_SEEDS:
        e = [x for x in bss if x["state_seed"] == st and x["method"] == "dfPO"]
        per_cohort.append(next(x for x in e if x["variant"] == "env_clip")["mean_terminal_cost"] - next(x for x in e if x["variant"] == "paper")["mean_terminal_cost"])
    sec["D_per_cohort_seed"] = per_cohort
    inside_states, equal_inside, pe_equal = 0, 0, 0
    for s in DFPO_SEEDS:
        p, e, j = by_key(cells[("dfPO", "paper", s)]), by_key(cells[("dfPO", "env_clip", s)]), by_key(cells[("dfPO", "proj_clip", s)])
        for k in EXPECTED_KEYS:
            if p[k]["exceed_frac"] == 0:
                inside_states += 1
                equal_inside += p[k]["terminal_cost"] == e[k]["terminal_cost"] and p[k]["costs"] == e[k]["costs"]
            pe_equal += j[k]["terminal_cost"] == e[k]["terminal_cost"]
    sec["paper_inside_box_states"] = inside_states
    sec["env_clip_equals_paper_where_inside"] = equal_inside
    sec["proj_clip_equals_env_clip"] = pe_equal
    out["secondary"] = sec
    return out


def compare_summary(rec, summary, cells, ck):
    points, bounds = Compare(), Compare(INTERVAL_TOL)

    def cmp(path, ours, theirs, p_value=False):
        (bounds if "ci95" in path else points)(path, ours, theirs, p_value)

    cmp("n_rows", sum(len(v) for v in cells.values()), summary.get("n_rows"))
    seen = set()
    for c in summary.get("cells", []):
        key = (c["method"], c["variant"], c["train_seed"])
        seen.add(key)
        ours = rec["cells"].get(key)
        if ours is None:
            cmp(f"cells{key}", None, "present")
            continue
        for f in ("n_states", "mean_terminal_cost", "sd_terminal_cost", "mean_initial_cost", "mean_exceed_frac",
                  "share_states_exceeding", "mean_max_abs_action", "mean_disp_linf", "mean_disp_l2"):
            cmp(f"cells{key}.{f}", ours[f], c.get(f))
    cmp("cells: same set of seed-arm cells", sorted(map(str, rec["cells"])), sorted(map(str, seen)))
    for name, con in summary.get("contrasts", {}).items():
        a, b = tuple(con["a"]), tuple(con["b"])
        per = []
        for ps in con["per_seed"]:
            try:
                ours = rec["paired"](a, b, ps["seed_a"], ps["seed_b"])
            except KeyError:
                cmp(f"contrasts[{name}] seeds {ps['seed_a']},{ps['seed_b']}", None, "present")
                continue
            per.append(ours["mean_diff"])
            for f in ("n_states", "mean_diff", "se_state", "sd_state", "a_lower", "a_higher"):
                cmp(f"contrasts[{name}].s{ps['seed_a']}.{f}", ours[f], ps.get(f))
        if per:
            cmp(f"contrasts[{name}].mean_over_seeds", mean(per), con.get("mean_over_seeds"))
            cmp(f"contrasts[{name}].sd_over_seeds", sd(per), con.get("sd_over_seeds"))
            cmp(f"contrasts[{name}].k", len(per), con.get("k"))
    sp, rp = summary.get("primary", {}), rec["primary"]
    for f in ("k_dfpo", "k_strpo", "D", "D_ci95", "A", "A_ci95", "retained_share", "binding_states_per_seed", "verdict"):
        cmp(f"primary.{f}", rp[f], sp.get(f))
    cmp("primary.margin", MARGIN, sp.get("margin"))
    cmp("primary.half", HALF, sp.get("half"))
    cmp("primary.binding_floor", BINDING_FLOOR, sp.get("binding_floor"))
    ss, rs = summary.get("secondary", {}), rec["secondary"]
    for name in ("proj_clip_minus_paper", "rate0_minus_paper", "strpo_deterministic_minus_default"):
        for f in ("mean", "ci95", "k", "per_seed"):
            cmp(f"secondary.{name}.{f}", rs[name][f], ss.get(name, {}).get(f))
        for f in ("p_two_sided", "p_holm"):
            cmp(f"secondary.{name}.{f}", rs[name][f], ss.get(name, {}).get(f), p_value=True)
    for f in ("mean", "ci95"):
        cmp(f"secondary.retained_advantage_vs_strpo.{f}", rs["retained_advantage_vs_strpo"][f], ss.get("retained_advantage_vs_strpo", {}).get(f))
    cmp("secondary.dfpo_paper_between_seed_sd", rs["dfpo_paper_between_seed_sd"], ss.get("dfpo_paper_between_seed_sd"))
    for f in ("paper_A", "mean", "ci95"):
        cmp(f"secondary.D_over_paper_A.{f}", rs["D_over_paper_A"][f], ss.get("D_over_paper_A", {}).get(f))
    for f in ("paper", "band", "seed_means", "within_band", "k"):
        cmp(f"secondary.strpo_fidelity.{f}", rs["strpo_fidelity"][f], ss.get("strpo_fidelity", {}).get(f))
    for f in ("advantage_vs_ddpg_paper", "advantage_vs_ddpg_env_clip", "ddpg_deterministic_minus_default"):
        cmp(f"secondary.{f} (no DDPG in this run)", None, ss.get(f))
    theirs = {(x["method"], x["variant"], x["state_seed"]): x for x in ss.get("by_state_seed", [])}
    cmp("secondary.by_state_seed: count", len(rs["by_state_seed"]), len(theirs))
    for x in rs["by_state_seed"]:
        t = theirs.get((x["method"], x["variant"], x["state_seed"]), {})
        cmp(f"secondary.by_state_seed{(x['method'], x['variant'], x['state_seed'])}.n", x["n"], t.get("n"))
        cmp(f"secondary.by_state_seed{(x['method'], x['variant'], x['state_seed'])}.mean", x["mean_terminal_cost"], t.get("mean_terminal_cost"))
    cmp("failures", [], summary.get("failures"))
    ck.add("summary.json: every recomputed point value equals the producer's (floats within 1e-9 absolute, p-values within 1e-6 relative, counts and verdict exact)",
           not points.bad, f"{points.n - len(points.bad)} of {points.n} values match; largest float difference {points.worst:.3g}"
           + (f"; mismatches {points.bad[:4]}" if points.bad else ""))
    ck.add("summary.json: every recomputed 95% interval bound equals the producer's within 1e-5 (validator uses exact t quantiles)",
           not bounds.bad, f"{bounds.n - len(bounds.bad)} of {bounds.n} bounds match; largest difference {bounds.worst:.3g}"
           + (f"; mismatches {bounds.bad[:4]}" if bounds.bad else ""))
    return points.worst, bounds.worst


# Rounded values stated in results/extension/RUNS.md, BASELINE_FIDELITY.md (Verdict, cohort check),
# CONTINUATION.md and LOCAL_STATUS.json (stage 9). Each is (name, recomputed, stated, decimals; None = exact).
def reported_checks(rec, ck):
    p, s = rec["primary"], rec["secondary"]
    items = [
        ("D", p["D"], 0.195, 3), ("D lower", p["D_ci95"][0], 0.176, 3), ("D upper", p["D_ci95"][1], 0.214, 3),
        ("A", p["A"], 0.894, 3), ("A lower", p["A_ci95"][0], 0.805, 3), ("A upper", p["A_ci95"][1], 0.983, 3),
        ("0.5 x A", HALF * p["A"], 0.447, 3), ("D as percent of A", 100 * p["D"] / p["A"], 21.8, 1),
        ("retained share", p["retained_share"], 0.782, 3),
        ("retained advantage", s["retained_advantage_vs_strpo"]["mean"], 0.699, 3),
        ("retained lower", s["retained_advantage_vs_strpo"]["ci95"][0], 0.612, 3), ("retained upper", s["retained_advantage_vs_strpo"]["ci95"][1], 0.787, 3),
        ("D half-width", (p["D_ci95"][1] - p["D_ci95"][0]) / 2, 0.019, 3), ("A half-width", (p["A_ci95"][1] - p["A_ci95"][0]) / 2, 0.089, 3),
        ("D / 0.424", s["D_over_paper_A"]["mean"], 0.459, 3), ("D / 0.424 lower", s["D_over_paper_A"]["ci95"][0], 0.414, 3),
        ("D / 0.424 upper", s["D_over_paper_A"]["ci95"][1], 0.505, 3),
        ("rate0 - paper", s["rate0_minus_paper"]["mean"], 0.903, 3), ("rate0 lower", s["rate0_minus_paper"]["ci95"][0], 0.851, 3),
        ("rate0 upper", s["rate0_minus_paper"]["ci95"][1], 0.956, 3),
        ("proj_clip - paper", s["proj_clip_minus_paper"]["mean"], 0.195, 3),
        ("S-TRPO deterministic - default", s["strpo_deterministic_minus_default"]["mean"], -0.152, 3),
        ("det lower", s["strpo_deterministic_minus_default"]["ci95"][0], -0.202, 3), ("det upper", s["strpo_deterministic_minus_default"]["ci95"][1], -0.101, 3),
        ("dfPO between-seed SD", s["dfpo_paper_between_seed_sd"], 0.047, 3),
        ("D per cohort seed, smallest", min(s["D_per_cohort_seed"]), 0.174, 3), ("D per cohort seed, largest", max(s["D_per_cohort_seed"]), 0.231, 3),
        ("S-TRPO seed means above band, smallest", min(m for m in s["strpo_fidelity"]["seed_means"] if m > STRPO_PAPER + STRPO_BAND), 6.894, 3),
        ("S-TRPO seed means above band, largest", max(s["strpo_fidelity"]["seed_means"]), 7.026, 3),
        ("S-TRPO mean of 10 seed means", mean(s["strpo_fidelity"]["seed_means"]), 6.872, 3),
        ("S-TRPO smallest seed mean", min(s["strpo_fidelity"]["seed_means"]), 6.694, 3),
        ("ordering smallest gap", s["ordering_smallest_gap"], 0.658, 3),
        ("mean initial cost", mean([c["mean_initial_cost"] for c in rec["cells"].values()]), 7.152, 3),
        ("discordant smallest", min(p["binding_states_per_seed"]), 1928, None), ("discordant largest", max(p["binding_states_per_seed"]), 1952, None),
        ("discordant per seed", p["binding_states_per_seed"], [1948, 1928, 1952, 1935, 1945], None),
        ("S-TRPO fidelity count", s["strpo_fidelity"]["within_band"], 5, None),
        ("dfPO fidelity count (6.046 +/- 0.30)", s["dfpo_fidelity_within_band"], 5, None),
        ("ordering pairs (of 50)", s["ordering_pairs"], 50, None),
        ("proj_clip equals env_clip (of 10,000)", s["proj_clip_equals_env_clip"], 9997, None),
        ("paper inside the box (of 10,000)", s["paper_inside_box_states"], 140, None),
        ("env_clip equals paper where inside", s["env_clip_equals_paper_where_inside"], 140, None),
        ("verdict", p["verdict"], "partial", None),
    ]
    bad = []
    for name, ours, stated, dec in items:
        ok = ours == stated if dec is None else abs(ours - stated) <= 0.5 * 10 ** -dec + 1e-12
        if not ok:
            bad.append(f"{name}: recomputed {ours!r}, stated {stated!r}")
    for name, stated in (("rate0_minus_paper", 3.4e-6), ("proj_clip_minus_paper", 1.9e-5), ("strpo_deterministic_minus_default", 7.9e-5)):
        if f"{s[name]['p_holm']:.1e}" != f"{stated:.1e}":
            bad.append(f"Holm p {name}: recomputed {s[name]['p_holm']:.3g}, stated {stated}")
    ck.add("values stated in RUNS.md, BASELINE_FIDELITY.md, CONTINUATION.md and LOCAL_STATUS.json round from the recomputed ones",
           not bad, f"{len(items) + 3 - len(bad)} of {len(items) + 3} stated values agree" + (f"; {bad}" if bad else ""))


def semantic_checks(data, extra, summary, run, reported, with_files=True):
    ck = Checks()
    structure_checks(data, extra, ck)
    row_checks(data, ck)
    cells = cells_of(data)
    identity_checks(cells, ck)
    if with_files:
        split_checks(run, ck)
    rec = None
    try:
        rec = recompute(cells)
    except (KeyError, ZeroDivisionError, ValueError, TypeError) as exc:
        ck.add("recompute from rows", False, f"{type(exc).__name__}: {exc}")
    if rec is not None:
        s = rec["secondary"]
        ck.add("Validation scope: env_clip and paper terminal costs (and whole cost paths) equal on every state where paper exceed_frac is 0",
               s["env_clip_equals_paper_where_inside"] == s["paper_inside_box_states"],
               f"{s['env_clip_equals_paper_where_inside']} of {s['paper_inside_box_states']} such seed-state pairs equal")
        rec["largest_differences"] = compare_summary(rec, summary, cells, ck)
        if reported:
            reported_checks(rec, ck)
    return ck, rec


def self_test(ck):
    # Reference values printed by scipy 1.17.1 (stats.t.ppf(0.975, df) and 2 * stats.t.sf(10, 4)).
    ref = {1: 12.706204736174694, 4: 2.7764451051977934, 9: 2.262157162798205, 30: 2.0422724563012378}
    worst = max(abs(t_q975(df) - q) for df, q in ref.items())
    p = t_two_sided_p(10.0, 4)
    ck.add("t quantile and tail self-test against reference values", worst < 1e-9 and abs(p - 0.000562003622715991) < 1e-12,
           f"largest quantile error {worst:.2g}; two-sided p(t=10, df=4) = {p:.9f}")


def corruption_tests(data, extra, summary, run):
    rng = random.Random(20261201)
    tests = []

    def clone(name):
        out = dict(data)
        out[name] = [dict(r) for r in data[name]]
        return out

    def reorder():
        d = clone("dfPO-s12")
        idx = [i for i, r in enumerate(d["dfPO-s12"]) if r["variant"] == "env_clip"]
        rows = [d["dfPO-s12"][i] for i in idx]
        rng.shuffle(rows)
        for i, r in zip(idx, rows):
            d["dfPO-s12"][i] = r
        return d

    def payload_shuffle():
        d = clone("dfPO-s11")
        idx = [i for i, r in enumerate(d["dfPO-s11"]) if r["variant"] == "env_clip" and r["state_seed"] == 105]
        keys = [(d["dfPO-s11"][i]["state_seed"], d["dfPO-s11"][i]["state_index"]) for i in idx]
        rows = [d["dfPO-s11"][i] for i in idx]
        rows = rows[1:] + rows[:1]
        for i, r, k in zip(idx, rows, keys):
            d["dfPO-s11"][i] = dict(r, state_seed=k[0], state_index=k[1])
        return d

    def score_change():
        d = clone("dfPO-s10")
        i = next(i for i, r in enumerate(d["dfPO-s10"]) if r["variant"] == "paper" and r["state_index"] == 17 and r["state_seed"] == 203)
        r = d["dfPO-s10"][i]
        r["costs"] = r["costs"][:-1] + [r["costs"][-1] + 0.01]
        r["terminal_cost"] = r["costs"][-1]
        return d

    def terminal_only_change():
        d = clone("S-TRPO-s13")
        d["S-TRPO-s13"][5]["terminal_cost"] -= 0.002
        return d

    def drop_state():
        d = clone("S-TRPO-s15")
        i = next(i for i, r in enumerate(d["S-TRPO-s15"]) if r["variant"] == "default" and r["state_seed"] == 381 and r["state_index"] == 50)
        del d["S-TRPO-s15"][i]
        return d

    def foreign_state():
        d = clone("dfPO-s13")
        i = next(i for i, r in enumerate(d["dfPO-s13"]) if r["variant"] == "paper" and r["state_seed"] == 479 and r["state_index"] == 199)
        d["dfPO-s13"][i] = dict(d["dfPO-s13"][i], state_seed=DEV_STATE_SEEDS[0], state_index=0)
        return d

    def duplicate_state():
        d = clone("S-TRPO-s18")
        rows = d["S-TRPO-s18"]
        pos = {(r["variant"], r["state_seed"], r["state_index"]): i for i, r in enumerate(rows)}
        rows[pos[("deterministic", 42, 4)]] = dict(rows[pos[("deterministic", 42, 3)]])
        return d

    def arm_label_flip():
        d = clone("dfPO-s14")
        swap = {"env_clip": "paper", "paper": "env_clip"}
        d["dfPO-s14"] = [dict(r, variant=swap.get(r["variant"], r["variant"])) for r in d["dfPO-s14"]]
        return d

    def control_label_flip():
        d = clone("S-TRPO-s16")
        swap = {"default": "deterministic", "deterministic": "default"}
        d["S-TRPO-s16"] = [dict(r, variant=swap[r["variant"]]) for r in d["S-TRPO-s16"]]
        return d

    def seed_label_flip():
        d = dict(data)
        d["dfPO-s10"] = [dict(r, train_seed=10) for r in data["dfPO-s11"]]
        d["dfPO-s11"] = [dict(r, train_seed=11) for r in data["dfPO-s10"]]
        return d

    plans = [
        ("reorder: shuffle the 2,000 env_clip rows of dfPO seed 12 (states no longer in generation order)", reorder),
        ("reorder across arms: rotate env_clip results by one state within cohort seed 105 of dfPO seed 11, labels kept in order", payload_shuffle),
        ("score change: one paper terminal cost of dfPO seed 10 raised by 0.01, cost path edited to match", score_change),
        ("score change: one S-TRPO seed 13 terminal cost lowered by 0.002, cost path left as is", terminal_only_change),
        ("membership: drop one state (seed 381, index 50) from S-TRPO seed 15 default", drop_state),
        ("membership: replace dfPO seed 13 paper state (479, 199) with a development-slice state (2001, 0)", foreign_state),
        ("membership: duplicate state (42, 3) over (42, 4) in S-TRPO seed 18 deterministic", duplicate_state),
        ("label flip: swap env_clip and paper labels in dfPO seed 14", arm_label_flip),
        ("label flip: swap default and deterministic labels in S-TRPO seed 16", control_label_flip),
        ("label flip: exchange the rows of dfPO training seeds 10 and 11 under each other's train_seed", seed_label_flip),
    ]
    control, _ = semantic_checks(dict(data), extra, summary, run, reported=False, with_files=False)
    for name, make in plans:
        ck, _ = semantic_checks(make(), extra, summary, run, reported=False, with_files=False)
        failed = ck.failed()
        tests.append({"name": name, "rejected": bool(failed), "rejected_by": failed})
    return tests, control.failed()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=os.path.join("results", "extension", "run-1"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--reported", action="store_true", help="also check the rounded values stated in RUNS.md and CONTINUATION.md (run-1 only)")
    ap.add_argument("--no-corruption", action="store_true")
    a = ap.parse_args(argv)
    run = a.run if os.path.isabs(a.run) else os.path.join(PKG, a.run)
    out = a.out if os.path.isabs(a.out) else os.path.join(PKG, a.out)
    data, extra = load(run)
    summary = json.load(open(os.path.join(run, "summary.json")))
    ck = Checks()
    self_test(ck)
    hash_checks(run, ck, a.reported)
    sem, rec = semantic_checks(data, extra, summary, run, a.reported)
    ck.items += sem.items
    corr, control_failed = ([], []) if a.no_corruption else corruption_tests(data, extra, summary, run)
    if not a.no_corruption:
        ck.add("control for the corruption tests: the unmodified rows pass the same in-memory checks, so each rejection below comes from the planted change",
               not control_failed, f"failed on unmodified rows: {control_failed}" if control_failed else "0 failed checks on unmodified rows")
    rel = lambda p: os.path.relpath(p, PKG)
    inputs = {rel(os.path.join(run, "eval", f"{n}.jsonl")): sha256(os.path.join(run, "eval", f"{n}.jsonl")) for n in sorted(data)}
    for extra_in in ("summary.json", "config.json", "MANIFEST.sha256"):
        path = os.path.join(run, extra_in)
        if os.path.exists(path):
            inputs[rel(path)] = sha256(path)
    inputs["PROTOCOL.md"] = sha256(os.path.join(PKG, "PROTOCOL.md"))
    inputs["results/freeze.json"] = sha256(os.path.join(PKG, "results", "freeze.json"))
    p = rec["primary"] if rec else {}
    s = rec["secondary"] if rec else {}
    record = {
        "validator": rel(os.path.abspath(__file__)),
        "label": "separately implemented local validation",
        "run": rel(run),
        "inputs": inputs,
        "passed": not ck.failed() and all(t["rejected"] for t in corr) and bool(corr or a.no_corruption),
        "checks": ck.items,
        "corruption_tests": corr,
        "recomputed": {
            "primary_endpoint": p.get("D"),
            "D": p.get("D"), "D_ci95": p.get("D_ci95"), "d_s": p.get("d_s"),
            "A": p.get("A"), "A_ci95": p.get("A_ci95"), "A_welch_df": p.get("A_welch_df"),
            "retained_share": p.get("retained_share"),
            "discordant_states_per_seed": p.get("binding_states_per_seed"),
            "verdict": p.get("verdict"),
            "D_over_paper_A": s.get("D_over_paper_A"),
            "strpo_fidelity_within_band": s.get("strpo_fidelity", {}).get("within_band"),
            "strpo_fidelity_nearest_edge_distance": s.get("strpo_fidelity", {}).get("nearest_edge_distance"),
            "dfpo_fidelity_within_band": s.get("dfpo_fidelity_within_band"),
            "ordering_pairs_dfpo_below_strpo": s.get("ordering_pairs"),
            "paper_inside_box_states": s.get("paper_inside_box_states"),
            "env_clip_equals_paper_where_inside": s.get("env_clip_equals_paper_where_inside"),
            "proj_clip_equals_env_clip": s.get("proj_clip_equals_env_clip"),
            "holm_p": {n: s.get(n, {}).get("p_holm") for n in ("proj_clip_minus_paper", "rate0_minus_paper", "strpo_deterministic_minus_default")},
            "D_per_cohort_seed": dict(zip(map(str, COHORT_SEEDS), s.get("D_per_cohort_seed", []))),
        },
        "differences_found": [{
            "what": "one-sample 95% t-intervals (D, proj_clip minus paper, rate0 minus paper, S-TRPO deterministic minus default)",
            "producer": "t quantiles from a 3-decimal table: 2.776 for 4 df and 2.262 for 9 df (implied by the summary.json half-widths and listed as T975 in the producer's analysis script)",
            "validator": "exact quantiles 2.7764451 (4 df) and 2.2621572 (9 df)",
            "largest_bound_difference": rec["largest_differences"][1] if rec else None,
            "effect": "no value stated to 3 decimals and no verdict changes; the Welch intervals (A, retained advantage) agree within 1e-9"}],
        "not_recomputed": [
            "secondary.bootstrap_D: the producer's resampling stream is not part of the protocol, so its interval cannot be matched exactly; it is a sensitivity reading that does not enter the verdict",
            "box-use readings per trajectory beyond the row fields (per-step actions were not logged)",
        ],
    }
    with open(out, "x") as f:
        json.dump(record, f, indent=1)
        f.write("\n")
    print(json.dumps({"passed": record["passed"], "failed_checks": ck.failed(),
                      "corruption_rejected": f"{sum(t['rejected'] for t in corr)} of {len(corr)}",
                      "verdict": p.get("verdict"), "D": p.get("D"), "A": p.get("A")}, indent=1))
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
