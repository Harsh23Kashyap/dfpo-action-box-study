"""Development-slice run before the seal: baseline fidelity and discriminating power.

Uses only the development initial-state seeds (core.DEV_SEEDS); never the evaluation cohort.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import runlib  # noqa: E402
from study import core  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--task", default="grid")
    p.add_argument("--dfpo-seeds", type=int, nargs="*", default=[0, 1])
    p.add_argument("--trpo-seeds", type=int, nargs="*", default=[0, 1])
    p.add_argument("--ddpg-seeds", type=int, nargs="*", default=[])
    p.add_argument("--iters-scale", type=float, default=1.0)
    p.add_argument("--sb3-steps", type=int, default=None)
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args(argv)
    assert not set(core.DEV_SEEDS) & set(core.PAPER_EVAL_SEEDS)
    run = runlib.new_run_dir(a.out)
    with open(os.path.join(run, "config.json"), "x") as f:
        json.dump(vars(a) | {"state_seeds": core.DEV_SEEDS, "slice": "development"}, f, indent=1)
    specs = [("S-TRPO", "TRPO", True, s) for s in a.trpo_seeds] + [("DDPG", "DDPG", False, s) for s in a.ddpg_seeds]
    train_jobs = runlib.plan_training(run, a.task, a.dfpo_seeds, specs, a.iters_scale, a.sb3_steps)
    failures = runlib.train_and_score(run, a.task, train_jobs, core.DEV_SEEDS, workers=a.workers)
    print(json.dumps({"run": run, "failures": failures}))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
