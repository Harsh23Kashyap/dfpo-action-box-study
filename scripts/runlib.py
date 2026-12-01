"""Shared runner logic: a run directory is created once, each worker call leaves a gzip receipt."""
import json
import os
import sys
import time

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLKIT = os.environ.get("PRT_TOOLKIT", os.path.join(os.path.dirname(os.path.dirname(PKG)), "toolkit"))
if TOOLKIT not in sys.path:
    sys.path.insert(0, TOOLKIT)

from prt import integrity  # noqa: E402

PY = os.path.join(PKG, "environment", ".venv", "bin", "python")
WORKER = os.path.join(PKG, "scripts", "worker.py")


def new_run_dir(path):
    """Refuse to reuse a run directory: first outputs are never overwritten."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    os.mkdir(path)
    for sub in ("models", "eval", "receipts"):
        os.mkdir(os.path.join(path, sub))
    return path


def plan_training(run, task, dfpo_seeds, sb3_specs, iters_scale=1.0, sb3_steps=None):
    """sb3_specs: list of (label, method, naive, seed)."""
    jobs = []
    for s in dfpo_seeds:
        model = os.path.join(run, "models", f"dfPO-{task}-s{s}.pth")
        jobs.append({"name": f"train-dfPO-s{s}", "kind": "dfpo", "label": "dfPO", "seed": s, "model": model,
                     "argv": ["train-dfpo", "--task", task, "--seed", str(s), "--out", model, "--iters-scale", str(iters_scale)]})
    for label, method, naive, s in sb3_specs:
        model = os.path.join(run, "models", f"{label}-{task}-s{s}.zip")
        argv = ["train-sb3", "--method", method, "--task", task, "--seed", str(s), "--out", model]
        if naive:
            argv.append("--naive")
        if sb3_steps:
            argv += ["--steps", str(sb3_steps)]
        jobs.append({"name": f"train-{label}-s{s}", "kind": "sb3", "label": label, "method": method, "seed": s,
                     "model": model, "argv": argv})
    return jobs


def plan_evaluation(run, task, trained, state_seeds):
    jobs = []
    for t in trained:
        out = os.path.join(run, "eval", f"{t['label']}-s{t['seed']}.jsonl")
        argv = ["evaluate", "--task", task, "--kind", t["kind"], "--method", t.get("method", t["label"]) if t["kind"] == "sb3" else "dfPO",
                "--label", t["label"], "--model", t["model"], "--seeds", *[str(x) for x in state_seeds], "--train-seed", str(t["seed"]), "--out", out]
        jobs.append({"name": f"eval-{t['label']}-s{t['seed']}", "argv": argv, "out": out, "label": t["label"],
                     "inputs": [t["model"]]})
    return jobs


def execute(run, jobs, timeout=7200):
    progress = os.path.join(run, "progress.jsonl")
    failures = []
    for job in jobs:
        integrity.append_progress(progress, {"event": "start", "job": job["name"], "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
        receipt = os.path.join(run, "receipts", f"{job['name']}.json.gz")
        rec = integrity.run_with_receipt([PY, WORKER, *job["argv"]], receipt, cwd=PKG, timeout=timeout,
                                         inputs=[p for p in job.get("inputs", []) if os.path.exists(p)])
        summary = None
        if rec["returncode"] == 0 and rec["stdout"].strip():
            try:
                summary = json.loads(rec["stdout"].strip().splitlines()[-1])
            except json.JSONDecodeError:
                summary = None
        integrity.append_progress(progress, {"event": "end", "job": job["name"], "returncode": rec["returncode"],
                                             "timed_out": rec["timed_out"], "seconds": rec["seconds"], "summary": summary})
        if rec["returncode"] != 0:
            failures.append(job["name"])
            sys.stderr.write(rec["stderr"][-2000:])
    return failures


def train_and_score(run, task, train_jobs, state_seeds, workers=2):
    """Each unit trains one model and then scores it; units run on a pool of workers, dfPO first."""
    from concurrent.futures import ThreadPoolExecutor

    def unit(job):
        failed = execute(run, [job])
        if failed:
            return failed
        return execute(run, plan_evaluation(run, task, [job], state_seeds))

    ordered = sorted(train_jobs, key=lambda j: (j["kind"] != "dfpo", j["seed"]))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return [f for failed in pool.map(unit, ordered) for f in failed]
