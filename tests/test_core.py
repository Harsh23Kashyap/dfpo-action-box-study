import ast
import hashlib
import importlib.util
import os
import re
import sys

import numpy as np
import pytest

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PKG, "src"))

from study import core  # noqa: E402

UPSTREAM_CLONE = os.path.join(PKG, "private", "third_party", "dfPO")
needs_clone = pytest.mark.skipif(not os.path.isdir(UPSTREAM_CLONE), reason="private upstream clone not present")


def test_grid_config_matches_upstream_files():
    p = core.train_params("grid")
    assert (p["rate"], p["num_traj"], p["step_size"], p["lr"], p["batch_size"]) == (20.0, 128, 0.01, 0.001, 32)
    assert core.dfpo_layer_dims("grid") == [128, 256, 512]
    assert core.sb3_arch("naive_grid", True) == ([128, 64, 32, 128], [128, 64, 32, 16])
    assert core.sb3_arch("grid", False) == ([128, 64, 32, 128], [256, 128, 64, 32, 16])
    assert sum(core.dfpo_schedule()) == 357184
    assert len(core.dfpo_schedule()) == 21


def test_seed_sets_are_disjoint():
    cohort = set(core.PAPER_EVAL_SEEDS)
    assert not cohort & set(core.DEV_SEEDS)
    sys.path.insert(0, os.path.join(PKG, "scripts"))
    import run_extension
    train_streams = {core.TRAIN_ENV_SEED_BASE + s for s in run_extension.DFPO_SEEDS + run_extension.STRPO_SEEDS + run_extension.DDPG_SEEDS + [0, 1]}
    assert not cohort & train_streams
    assert not set(core.DEV_SEEDS) & train_streams
    assert not {0, 1} & set(run_extension.DFPO_SEEDS)


@needs_clone
def test_vendored_files_equal_upstream():
    table = open(os.path.join(PKG, "src", "dfpo_upstream", "VENDORED.md")).read()
    rows = re.findall(r"^\| (\S+) \| ([0-9a-f]{64}) \|$", table, re.M)
    assert len(rows) == 10
    for rel, digest in rows:
        for root in (UPSTREAM_CLONE, os.path.join(PKG, "src", "dfpo_upstream")):
            with open(os.path.join(root, rel), "rb") as f:
                assert hashlib.sha256(f.read()).hexdigest() == digest, (root, rel)


@needs_clone
def test_vendored_memory_differs_only_by_three_comment_lines():
    with open(os.path.join(UPSTREAM_CLONE, "memory.py"), "rb") as f:
        upstream = f.read()
    with open(os.path.join(PKG, "src", "dfpo_upstream", "memory.py"), "rb") as f:
        ours = f.read()
    assert hashlib.sha256(upstream).hexdigest() == "460a2ed90e2f32cfc981c8698ebb42de6dbdabd88431f9998dff69fcecde05f1"
    lines = upstream.decode().splitlines(keepends=True)
    assert all(lines[i].lstrip().startswith("#") for i in (79, 80, 81))
    assert ours.decode() == "".join(lines[:79] + lines[82:])
    assert ast.dump(ast.parse(upstream)) == ast.dump(ast.parse(ours))


@needs_clone
def test_restated_training_loop_keeps_upstream_lines():
    upstream = open(os.path.join(UPSTREAM_CLONE, "train.py")).read()
    ours = open(os.path.join(PKG, "src", "study", "core.py")).read()
    pairs = [
        ("criterion = torch.nn.L1Loss()", "criterion = torch.nn.L1Loss()"),
        ("torch.nn.utils.clip_grad_value_(main_net.parameters(), MAX_CLIP_VAL)", "torch.nn.utils.clip_grad_value_(main_net.parameters(), MAX_CLIP_VAL)"),
        ("optim = torch.optim.Adam(main_net.parameters(), lr=lr)", "optim = torch.optim.Adam(main_net.parameters(), lr=lr)"),
        ("k = 0 if stage < exploit_threshold else min(stage//2, stage-1)", "k = 0 if stage < DFPO_WARM_UP else min(stage // 2, stage - 1)"),
        ("memory.add_samples(num_traj, max_step=stage, k=k)", 'memory.add_samples(p["num_traj"], max_step=stage, k=k)'),
        ("memory.refresh()", "memory.refresh()"),
    ]
    for up, mine in pairs:
        assert up in upstream and mine in ours, up


@needs_clone
def test_rollout_matches_upstream_test_loop():
    spec = importlib.util.spec_from_file_location("upstream_test", os.path.join(UPSTREAM_CLONE, "test.py"))
    up = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(up)
    core.seed_everything(3)
    net = core.build_dfpo_net("grid", 64)
    p = core.train_params("grid")
    policy = core.Policy(True, net, p["rate"], p["step_size"])
    states = core.initial_states("grid", 2001, n=5)
    upstream_vals = up.test_model_through_vals([2001], core.make_env("grid"), policy, {2001: states}, 20)
    ours = [core.rollout("grid", s, core.dfpo_actor(policy, "paper", "grid")) for s in states]
    assert np.allclose(upstream_vals[:, -1], [r["terminal_cost"] for r in ours], rtol=0, atol=1e-12)
    assert np.allclose(upstream_vals[:, 0], [r["initial_cost"] for r in ours], rtol=0, atol=1e-12)


class LargePolicy:
    """Returns 3 * (prev + 1), so actions leave [-1, 1] from the first step."""

    def __init__(self):
        self.seen = []

    def get_action(self, obs, prev):
        self.seen.append(np.array(prev))
        return 3.0 * (prev + 1.0)


def test_env_clip_passes_clipped_action_and_keeps_policy_state():
    pol = LargePolicy()
    act = core.dfpo_actor(pol, "env_clip", "grid")
    env_a, carried = act(np.zeros(64), np.zeros(64))
    assert np.all(env_a == 1.0) and np.all(carried == 3.0)
    pol2 = LargePolicy()
    env_b, carried_b = core.dfpo_actor(pol2, "proj_clip", "grid")(np.zeros(64), np.zeros(64))
    assert np.all(env_b == 1.0) and np.all(carried_b == 1.0)


def test_rollout_records_box_exceedance():
    states = core.initial_states("grid", 2001, n=1)
    rec_paper = core.rollout("grid", states[0], core.dfpo_actor(LargePolicy(), "paper", "grid"))
    rec_clip = core.rollout("grid", states[0], core.dfpo_actor(LargePolicy(), "env_clip", "grid"))
    assert rec_paper["exceed_frac"] == 1.0 and rec_clip["exceed_frac"] == 1.0
    assert rec_clip["disp_linf"] <= 0.01 * 20 + 1e-12
    assert rec_paper["disp_linf"] > rec_clip["disp_linf"]
