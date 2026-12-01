"""Sealed extension run on the evaluation cohort (PROTOCOL.md). Refuses to start unless the seal matches.

python scripts/run_extension.py --out results/extension/run-1
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import analyze  # noqa: E402
import runlib  # noqa: E402
from study import core  # noqa: E402

TASK = "grid"
# Fresh training seeds: not used by the development run (seeds 0 and 1).
DFPO_SEEDS = [10, 11, 12, 13, 14]
STRPO_SEEDS = list(range(10, 20))
DDPG_SEEDS = []
COHORT_SEEDS = core.PAPER_EVAL_SEEDS
WORKERS = 4
DEV_POWER = os.path.join("results", "dev", "run-001-power.json")
# PROTOCOL.md, Development results, conditions (a) and (b).
DEV_BINDING_FLOOR = 10


def dev_check(pkg):
    """Problems with the development check that the cohort run depends on."""
    path = os.path.join(pkg, DEV_POWER)
    if not os.path.exists(path):
        return [f"no development check: {DEV_POWER} is missing"]
    with open(path) as f:
        rec = json.load(f)
    problems = []
    if rec.get("ordering_dfpo_below_strpo_all_pairs") is not True:
        problems.append("development check (a): dfPO is not below S-TRPO for every seed pair")
    binding = rec.get("discordant_states_per_seed") or []
    if len(binding) < 2 or min(binding) < DEV_BINDING_FLOOR:
        problems.append(f"development check (b): the box changes fewer than {DEV_BINDING_FLOOR} development states for some dfPO seed")
    return problems


def readiness(pkg, out):
    """Problems that block the run: a missing or broken seal, a failed development check, or an existing output directory."""
    problems = []
    seal = os.path.join(pkg, "results", "freeze.json")
    if not os.path.exists(seal):
        return ["no seal: results/freeze.json is missing"]
    problems += runlib.integrity.check_seal(pkg)
    with open(seal) as f:
        if "PROTOCOL.md" not in json.load(f).get("files", {}):
            problems.append("seal does not cover PROTOCOL.md")
    problems += dev_check(pkg)
    if os.path.exists(out):
        problems.append(f"output exists, refusing to overwrite: {out}")
    return problems


def jobs(run):
    specs = [("S-TRPO", "TRPO", True, s) for s in STRPO_SEEDS] + [("DDPG", "DDPG", False, s) for s in DDPG_SEEDS]
    return runlib.plan_training(run, TASK, DFPO_SEEDS, specs)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    a = p.parse_args(argv)
    out = os.path.abspath(a.out)
    problems = readiness(runlib.PKG, out)
    if problems:
        print(json.dumps({"refused": problems}))
        return 2
    run = runlib.new_run_dir(out)
    with open(os.path.join(run, "config.json"), "x") as f:
        json.dump({"task": TASK, "dfpo_seeds": DFPO_SEEDS, "strpo_seeds": STRPO_SEEDS, "ddpg_seeds": DDPG_SEEDS,
                   "cohort_seeds": COHORT_SEEDS, "states_per_seed": core.STATES_PER_SEED}, f, indent=1)
    failures = runlib.train_and_score(run, TASK, jobs(run), COHORT_SEEDS, workers=WORKERS)
    summary = analyze.summarize(run)
    summary["primary"] = analyze.primary_endpoint(summary)
    summary["secondary"] = analyze.secondary(summary, analyze.load_rows(run))
    summary["failures"] = failures
    with open(os.path.join(run, "summary.json"), "x") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps({"run": run, "failures": failures, "primary": summary["primary"]}))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
