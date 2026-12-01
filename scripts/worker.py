"""One expensive call per process: train one model or evaluate one model. Outputs are write-once.

python worker.py train-dfpo --task grid --seed 0 --out M.pth [--iters-scale 1.0]
python worker.py train-sb3 --method TRPO --task grid --naive --seed 0 --out M.zip [--steps 100000]
python worker.py evaluate --task grid --kind dfpo --method dfPO --model M.pth --seeds 2001 --out E.jsonl
"""
import argparse
import json
import os
import sys
import time

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PKG, "src"))

import torch  # noqa: E402

from study import core  # noqa: E402


def _seal_problems():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import runlib
    seal = os.path.join(PKG, "results", "freeze.json")
    return ["no seal"] if not os.path.exists(seal) else runlib.integrity.check_seal(PKG)


def _claim(path):
    """Create the output file exclusively so an existing result is never replaced.

    Outputs under results/extension also require an intact seal.
    """
    if os.path.abspath(path).startswith(os.path.join(PKG, "results", "extension") + os.sep):
        problems = _seal_problems()
        if problems:
            raise SystemExit(f"refusing to write {path}: seal check failed: {problems}")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    return os.fdopen(fd, "wb")


def train_dfpo(a):
    progress = a.out + ".progress.jsonl"
    started = time.time()

    def on_stage(rec):
        rec["seconds"] = round(time.time() - started, 2)
        with open(progress, "a") as f:
            f.write(json.dumps(rec) + "\n")
    with _claim(a.out) as f:
        net, info = core.train_dfpo(a.task, a.seed, iters_scale=a.iters_scale, on_stage=on_stage)
        torch.save(net.state_dict(), f)
    info.update({"task": a.task, "seed": a.seed, "iters_scale": a.iters_scale, "seconds": round(time.time() - started, 2)})
    return info


def train_sb3(a):
    started = time.time()
    with _claim(a.out) as f:
        model, info = core.train_sb3(a.method, a.task, a.naive, a.seed, total_steps=a.steps)
        model.save(f)
    info.update({"method": a.method, "task": a.task, "naive": a.naive, "seed": a.seed, "steps": a.steps,
                 "seconds": round(time.time() - started, 2)})
    return info


def evaluate(a):
    started = time.time()
    variants = a.variants or (core.DFPO_VARIANTS if a.kind == "dfpo" else core.SB3_VARIANTS)
    rows = 0
    with _claim(a.out) as f:
        for variant in variants:
            if a.kind == "dfpo":
                policy = core.load_dfpo(a.task, a.model, rate=0.0 if variant == "rate0" else None)
                act = core.dfpo_actor(policy, variant, a.task)
            else:
                act = core.sb3_actor(core.load_sb3(a.method, a.model), variant)
            core.seed_everything(a.eval_seed)
            for seed in a.seeds:
                for i, obs0 in enumerate(core.initial_states(a.task, seed)):
                    rec = core.rollout(a.task, obs0, act)
                    rec.update({"method": a.label or a.method, "variant": variant, "state_seed": seed, "state_index": i,
                                "train_seed": a.train_seed})
                    f.write((json.dumps(rec) + "\n").encode())
                    rows += 1
    return {"rows": rows, "variants": list(variants), "seconds": round(time.time() - started, 2)}


def main(argv=None):
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    td = sub.add_parser("train-dfpo")
    td.add_argument("--task", required=True)
    td.add_argument("--seed", type=int, required=True)
    td.add_argument("--out", required=True)
    td.add_argument("--iters-scale", type=float, default=1.0)
    ts = sub.add_parser("train-sb3")
    ts.add_argument("--method", required=True)
    ts.add_argument("--task", required=True)
    ts.add_argument("--naive", action="store_true")
    ts.add_argument("--seed", type=int, required=True)
    ts.add_argument("--steps", type=int, default=core.SB3_TOTAL_STEPS)
    ts.add_argument("--out", required=True)
    ev = sub.add_parser("evaluate")
    ev.add_argument("--task", required=True)
    ev.add_argument("--kind", choices=["dfpo", "sb3"], required=True)
    ev.add_argument("--method", required=True)
    ev.add_argument("--model", required=True)
    ev.add_argument("--seeds", type=int, nargs="+", required=True)
    ev.add_argument("--variants", nargs="*")
    ev.add_argument("--label")
    ev.add_argument("--train-seed", type=int, default=-1)
    ev.add_argument("--eval-seed", type=int, default=7)
    ev.add_argument("--out", required=True)
    a = p.parse_args(argv)
    torch.set_num_threads(1)
    info = {"train-dfpo": train_dfpo, "train-sb3": train_sb3, "evaluate": evaluate}[a.cmd](a)
    print(json.dumps(info))


if __name__ == "__main__":
    main()
