"""Compare the clean rerun with run-1 by PROTOCOL.md, Rerun tolerance, and write results/rerun.json.

python3 validate/compare_rerun.py --first results/extension/run-1 --rerun results/rerun/clean-1 --out results/rerun.json
"""
import argparse
import base64
import json
import os
import pickletools
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import validate_extension as v  # noqa: E402

ROW_TOL = 1e-9
MEAN_TOL = 0.02
NUMERIC = ("initial_cost", "terminal_cost", "max_abs_action", "exceed_frac", "disp_linf", "disp_l2")
KEYS = ("method", "variant", "train_seed", "state_seed", "state_index", "n_steps")


ADDRESS = re.compile(r" at 0x[0-9a-f]+")
# Fields of an SB3 archive's `data` member that hold wall-clock time or process memory addresses.
SB3_VOLATILE = {"start_time"}


def _ep_info_ops(serialized):
    """Pickle opcodes of the episode buffer without unpickling, with each 't' (elapsed seconds) value blanked."""
    ops, last = [], None
    for op, arg, _ in pickletools.genops(base64.b64decode(serialized)):
        if isinstance(arg, str):
            last = arg
        ops.append((op.name, None if last == "t" and op.name == "BINFLOAT" else arg))
    return ops


def sb3_archives_equal(p1, p2):
    """Weights and settings equal; only wall-clock times and memory-address reprs may differ."""
    with zipfile.ZipFile(p1) as a, zipfile.ZipFile(p2) as b:
        ma, mb = {i.filename: i.CRC for i in a.infolist()}, {i.filename: i.CRC for i in b.infolist()}
        if set(ma) != set(mb) or any(ma[k] != mb[k] for k in ma if k != "data"):
            return False, sorted(k for k in set(ma) | set(mb) if ma.get(k) != mb.get(k))
        da, db = json.loads(a.read("data")), json.loads(b.read("data"))
    bad = []
    for k in sorted(set(da) | set(db)):
        x, y = da.get(k), db.get(k)
        if x == y or k in SB3_VOLATILE:
            continue
        if k == "ep_info_buffer" and _ep_info_ops(x[":serialized:"]) == _ep_info_ops(y[":serialized:"]):
            continue
        if isinstance(x, dict) and isinstance(y, dict) and ADDRESS.sub("", json.dumps(x, sort_keys=True)) == ADDRESS.sub("", json.dumps(y, sort_keys=True)):
            continue
        bad.append(f"data.{k}")
    return not bad, bad


def compare_rows(first, rerun):
    out = {"files_first": len(first), "files_rerun": len(rerun), "rows_compared": 0, "key_mismatches": 0,
           "terminal_over_tol": 0, "rows_bitwise_equal": 0, "max_abs_diff": {f: 0.0 for f in NUMERIC + ("costs",)}}
    diffs = []
    if set(first) != set(rerun):
        diffs.append(f"eval file sets differ: only in run-1 {sorted(set(first) - set(rerun))}, only in rerun {sorted(set(rerun) - set(first))}")
    for name in sorted(set(first) & set(rerun)):
        a, b = first[name], rerun[name]
        if len(a) != len(b):
            diffs.append(f"{name}: {len(a)} rows in run-1, {len(b)} in rerun")
        for ra, rb in zip(a, b):
            out["rows_compared"] += 1
            if any(ra.get(k) != rb.get(k) for k in KEYS):
                out["key_mismatches"] += 1
                continue
            if ra == rb:
                out["rows_bitwise_equal"] += 1
            for f in NUMERIC:
                out["max_abs_diff"][f] = max(out["max_abs_diff"][f], abs(ra[f] - rb[f]))
            if len(ra["costs"]) == len(rb["costs"]):
                out["max_abs_diff"]["costs"] = max([out["max_abs_diff"]["costs"]] + [abs(x - y) for x, y in zip(ra["costs"], rb["costs"])])
            else:
                out["key_mismatches"] += 1
            if not abs(ra["terminal_cost"] - rb["terminal_cost"]) <= ROW_TOL:
                out["terminal_over_tol"] += 1
    if out["key_mismatches"]:
        diffs.append(f"{out['key_mismatches']} rows with different labels, order or path length")
    if out["terminal_over_tol"]:
        diffs.append(f"{out['terminal_over_tol']} rows with terminal cost differing by more than {ROW_TOL}")
    return out, diffs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", default=os.path.join("results", "extension", "run-1"))
    ap.add_argument("--rerun", default=os.path.join("results", "rerun", "clean-1"))
    ap.add_argument("--out", default=os.path.join("results", "rerun.json"))
    a = ap.parse_args(argv)
    absp = lambda p: p if os.path.isabs(p) else os.path.join(v.PKG, p)
    first_dir, rerun_dir, out = absp(a.first), absp(a.rerun), absp(a.out)
    rel = lambda p: os.path.relpath(p, v.PKG)

    first, _ = v.load(first_dir)
    rerun, _ = v.load(rerun_dir)
    rows, differences = compare_rows(first, rerun)

    rec1, rec2 = v.recompute(v.cells_of(first)), v.recompute(v.cells_of(rerun))
    means = []
    for key, c1 in rec1["cells"].items():
        c2 = rec2["cells"].get(key)
        if c2 is None:
            differences.append(f"cell {key} missing from rerun")
            continue
        means.append(abs(c1["mean_terminal_cost"] - c2["mean_terminal_cost"]))
    if means and max(means) > MEAN_TOL:
        differences.append(f"a per-seed, per-arm mean differs by {max(means):.3g} (> {MEAN_TOL})")

    s1 = json.load(open(os.path.join(first_dir, "summary.json")))
    s2 = json.load(open(os.path.join(rerun_dir, "summary.json")))
    verdicts = {"run-1 producer summary": s1["primary"]["verdict"], "rerun producer summary": s2["primary"]["verdict"],
                "run-1 validator recompute": rec1["primary"]["verdict"], "rerun validator recompute": rec2["primary"]["verdict"]}
    if len(set(verdicts.values())) != 1:
        differences.append(f"verdicts differ: {verdicts}")
    if s2.get("failures"):
        differences.append(f"rerun failures: {s2['failures']}")
    primary_diff = {f: abs(rec1["primary"][f] - rec2["primary"][f]) for f in ("D", "A", "retained_share")}
    for f in ("D_ci95", "A_ci95"):
        primary_diff[f] = max(abs(x - y) for x, y in zip(rec1["primary"][f], rec2["primary"][f]))
    if rec1["primary"]["binding_states_per_seed"] != rec2["primary"]["binding_states_per_seed"]:
        differences.append(f"discordant counts differ: {rec1['primary']['binding_states_per_seed']} vs {rec2['primary']['binding_states_per_seed']}")

    cfg1 = json.load(open(os.path.join(first_dir, "config.json")))
    cfg2 = json.load(open(os.path.join(rerun_dir, "config.json")))
    if cfg1 != cfg2:
        differences.append("config.json differs")

    models = {"files": 0, "sha256_equal": 0, "equal_except_times_and_addresses": 0, "differ": []}
    for name in sorted(os.listdir(os.path.join(first_dir, "models"))):
        if name.endswith(".progress.jsonl"):
            continue
        p1, p2 = os.path.join(first_dir, "models", name), os.path.join(rerun_dir, "models", name)
        models["files"] += 1
        if not os.path.exists(p2):
            models["differ"].append(f"{name}: missing in rerun")
            continue
        if v.sha256(p1) == v.sha256(p2):
            models["sha256_equal"] += 1
            continue
        ok, where = sb3_archives_equal(p1, p2) if name.endswith(".zip") else (False, ["bytes"])
        if ok:
            models["equal_except_times_and_addresses"] += 1
        else:
            models["differ"].append(f"{name}: {where}")
    if models["differ"]:
        differences.append(f"model files differ beyond timing and address fields: {models['differ']}")

    logs = os.path.join(v.PKG, "results", "rerun", "logs")
    fresh = open(os.path.join(logs, "freeze-fresh.txt")).read().split()
    old = open(os.path.join(logs, "freeze-run1-env.txt")).read().split()
    home = os.path.join(v.PKG, "results", "rerun", "home")
    home_files = [os.path.relpath(os.path.join(d, f), home) for d, _, fs in os.walk(home) for f in fs]
    checkout = os.path.join(v.PKG, "results", "rerun", "checkout")
    pycache = [os.path.relpath(d, checkout) for d, dn, _ in os.walk(checkout) if os.path.basename(d) == "__pycache__" and "/.venv" not in d]

    record = {
        "label": "clean rerun",
        "environment": ("fresh checkout (results/rerun/checkout: byte copies of the 25 sealed files and results/freeze.json, "
                        "`prt check-seal` PASS); fresh venv built inside it from environment/uv.lock by uv 0.11.31 with UV_NO_CACHE=1 "
                        "and UV_PYTHON_DOWNLOADS=never on Homebrew Python 3.11.15; runner started under sandbox-exec with network denied, "
                        "env -i, an empty HOME (results/rerun/home) and PYTHONDONTWRITEBYTECODE=1; new output directory; same machine "
                        "(macOS arm64) and same lockfile as run-1"),
        "commands": [
            "cd ../../toolkit && python3 -m prt check-seal ../projects/study-003/results/rerun/checkout",
            "cd ../../toolkit && python3 -m prt heavy -- /bin/bash ../projects/study-003/validate/clean_rerun.sh",
            "cd ../../toolkit && python3 -m prt manifest ../projects/study-003/results/rerun/clean-1",
            "python3 validate/validate_extension.py --run results/rerun/clean-1 --out results/rerun/clean-1-validation.json",
            "python3 validate/compare_rerun.py --first results/extension/run-1 --rerun results/rerun/clean-1 --out results/rerun.json",
        ],
        "first_run": rel(first_dir),
        "rerun": rel(rerun_dir),
        "compared": [
            "eval/*.jsonl: every row, in file order: method, variant, train_seed, state_seed, state_index, n_steps (exact)",
            "eval/*.jsonl: terminal_cost per row (PROTOCOL.md tolerance 1e-9 absolute)",
            "eval/*.jsonl: initial_cost, costs[0..20], max_abs_action, exceed_frac, disp_linf, disp_l2 per row (largest difference reported)",
            "per training seed and arm: mean terminal cost over 2,000 states (cross-machine rule, 0.02)",
            "primary: verdict (producer summary.json and validator recompute, both runs), D, A and intervals, discordant counts per seed",
            "config.json",
            "models/*.pth: sha256; models/*.zip (SB3): CRC of every member (policy.pth, policy.optimizer.pth, pytorch_variables.pth, system_info.txt, version) and every field of the data member except the excluded ones",
        ],
        "excluded_fields": [
            "receipts/*.json.gz: seconds, stdout timing fields, absolute paths (timings and locations differ by design)",
            "progress.jsonl: start and end timestamps and durations (timings)",
            "models/*.progress.jsonl: per-stage wall-clock fields (timings)",
            "summary.json bytes: compared through its primary verdict and through the validator's recompute of every row instead",
            "models/*.zip, data member: start_time (wall clock), the 't' elapsed-seconds values in ep_info_buffer, and object reprs carrying process memory addresses ('<function ... at 0x...>') inside policy_class and rollout_buffer_class",
        ],
        "tolerances": {"eval rows, terminal_cost": f"{ROW_TOL} absolute (PROTOCOL.md, Rerun tolerance, same machine)",
                       "per-seed, per-arm mean terminal cost": f"{MEAN_TOL} (PROTOCOL.md, different-machine rule; reported, also met)",
                       "verdict": "exact"},
        "matched": not differences,
        "differences": differences,
        "details": {
            "rows": rows,
            "largest_cell_mean_difference": max(means) if means else None,
            "cells_compared": len(means),
            "primary_abs_differences": primary_diff,
            "verdicts": verdicts,
            "rerun_primary": {k: rec2["primary"][k] for k in ("D", "D_ci95", "A", "A_ci95", "binding_states_per_seed", "verdict")},
            "models": models,
            "fresh_venv_same_packages_as_run1_venv": fresh == old,
            "fresh_venv_packages": len(fresh),
            "files_written_under_empty_home": home_files,
            "pycache_dirs_in_checkout_outside_venv": pycache,
        },
    }
    with open(out, "x") as f:
        json.dump(record, f, indent=1)
        f.write("\n")
    print(json.dumps({"matched": record["matched"], "differences": differences, "rows": rows["rows_compared"],
                      "bitwise_equal": rows["rows_bitwise_equal"], "verdicts": verdicts}, indent=1))
    return 0 if record["matched"] else 1


if __name__ == "__main__":
    sys.exit(main())
