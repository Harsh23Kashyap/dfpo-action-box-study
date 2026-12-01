"""Short timing and import preflight (under about a minute of CPU). Writes results/preflight.json once."""
import json
import os
import platform
import sys
import time

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PKG, "src"))

import numpy as np  # noqa: E402
import torch  # noqa: E402

from study import core  # noqa: E402


class ListMemory:
    def __init__(self, samples):
        self.samples = samples

    def get_samples(self, batch_size):
        idx = np.random.randint(0, len(self.samples), batch_size)
        return [self.samples[i] for i in idx]


def per_call_ms(fn, n):
    t = time.perf_counter()
    for _ in range(n):
        fn()
    return 1000 * (time.perf_counter() - t) / n


def main():
    torch.set_num_threads(1)
    out_path = os.path.join(PKG, "results", "preflight.json")
    rec = {"python": platform.python_version(), "torch": torch.__version__, "threads": torch.get_num_threads(),
           "machine": platform.machine(), "tasks": {}}
    for task in ("surface", "grid"):
        r = {}
        states = core.initial_states(task, core.DEV_SEEDS[0], n=20)
        env = core.make_env(task)
        it = iter(range(10 ** 9))

        def env_step():
            i = next(it)
            if i % 20 == 0:
                env.reset()
                env.state = states[(i // 20) % len(states)].copy()
            env.step(np.zeros_like(states[0]))
        r["env_step_ms"] = per_call_ms(env_step, 400)
        p = core.train_params(task)
        net = core.build_dfpo_net(task, env.state_dim)
        pol = core.Policy(True, net, p["rate"], p["step_size"])
        r["policy_call_ms"] = per_call_ms(lambda: pol.get_action(states[0], np.zeros_like(states[0])), 400)
        mem = ListMemory([(s, np.array([1.0])) for s in states])
        t = time.perf_counter()
        core.optimize_net(mem, net, 500, p["lr"], p["batch_size"])
        r["grad_step_ms"] = 1000 * (time.perf_counter() - t) / 500
        r["dfpo_env_steps"] = 29440
        r["dfpo_grad_steps"] = sum(core.dfpo_schedule(1.0))
        r["dfpo_estimate_min"] = (29440 * (r["env_step_ms"] + r["policy_call_ms"]) + r["dfpo_grad_steps"] * r["grad_step_ms"]) / 60000
        for method, naive, steps in (("TRPO", True, 2048), ("CrossQ", False, 600), ("DDPG", False, 600), ("TQC", True, 600)):
            t = time.perf_counter()
            core.train_sb3(method, task, naive, seed=0, total_steps=steps)
            r[f"{method}_{steps}_steps_s"] = time.perf_counter() - t
        rec["tasks"][task] = r
        print(task, json.dumps(r), flush=True)
    with open(out_path, "x") as f:
        json.dump(rec, f, indent=1)


if __name__ == "__main__":
    main()
