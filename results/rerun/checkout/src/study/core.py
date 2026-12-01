"""Training and evaluation for the dfPO action-box study (surface and grid tasks).

Upstream code: mpnguyen2/dfPO at 9dc65e7 (MIT), vendored in src/dfpo_upstream.
"""
import os
import random
import sys

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import numpy as np
import pandas as pd
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
UPSTREAM = os.path.join(os.path.dirname(HERE), "dfpo_upstream")
if UPSTREAM not in sys.path:
    sys.path.insert(0, UPSTREAM)

from common_nets import Mlp  # noqa: E402
from envs.grid import Grid  # noqa: E402
from envs.surface import Surface  # noqa: E402
from memory import ReplayMemory  # noqa: E402
from policy import Policy  # noqa: E402
from query_system import QuerySystem  # noqa: E402

# benchmarks_run.py lines 143 and 167 to 168.
PAPER_EVAL_SEEDS = [42, 75, 105, 122, 137, 203, 381, 411, 437, 479]
STATES_PER_SEED = 200
STEPS_PER_TRAJ = {"surface": 20, "grid": 20}
# Development slice: initial-state seeds outside the paper's list and outside every training stream.
DEV_SEEDS = [2001]
# Training stream for training seed s is default_rng(TRAIN_ENV_SEED_BASE + s). Upstream uses the fixed
# default_rng(42), whose first 200 draws are the paper's seed-42 test states.
TRAIN_ENV_SEED_BASE = 1000

# benchmarks_run.py lines 160 to 164 and train_benchmarks.py lines 10 to 26 and 43 to 44.
TASK_GAMMA = {"surface": 0.99, "grid": 0.81}
DEFAULT_GAMMA = 0.99
SB3_TOTAL_STEPS = 100_000
SB3_LR = 3e-4
SB3_LOG_INTERVAL = 50

# main.ipynb cells 5 and 8 (zero order): 21 stages, 10000 * 1.05**i iterations, warm-up 15.
DFPO_STAGES = 21
DFPO_WARM_UP = 15
MAX_CLIP_VAL = 1e2  # train.py line 7

DFPO_VARIANTS = ("paper", "env_clip", "proj_clip", "rate0")
SB3_VARIANTS = ("default", "deterministic")


def make_env(task, naive=False):
    if task == "surface":
        return Surface(naive=naive)
    if task == "grid":
        return Grid(naive=naive)
    raise ValueError(f"unknown task {task}")


def _int_list(s):
    return [int(t) for t in s.strip("[]").split(",")]


def train_params(task):
    df = pd.read_csv(os.path.join(UPSTREAM, "params.csv"))
    row = df[df["env_name"] == task].iloc[0]
    return {
        "rate": float(row["rate"]), "num_traj": int(row["num_traj"]), "step_size": float(row["step_size"]),
        "lr": float(row["lr"]), "batch_size": int(row["batch_size"]),
    }


def dfpo_layer_dims(task):
    df = pd.read_csv(os.path.join(UPSTREAM, "arch.csv"))
    return _int_list(df[df["env_name"] == task].iloc[0]["derivative_layer_dims"])


def sb3_arch(env_name, on_policy):
    df = pd.read_csv(os.path.join(UPSTREAM, "benchmarks", "arch.csv"))
    row = df[df["env_name"] == env_name].iloc[0]
    return _int_list(row["actor_dims"]), _int_list(row["v_critic_dims" if on_policy else "q_critic_dims"])


def dfpo_schedule(iters_scale=1.0):
    return [max(1, int(int(10000 * (1.05 ** i)) * iters_scale)) for i in range(DFPO_STAGES)]


def seed_everything(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def count_env_steps(env):
    """Wrap env.step on the instance so every simulator call is counted."""
    counter = {"steps": 0}
    original = env.step

    def counted(action):
        counter["steps"] += 1
        return original(action)

    env.step = counted
    return counter


def optimize_net(memory, main_net, num_iter, lr, batch_size):
    """train.py lines 9 to 33 without the logging."""
    optim = torch.optim.Adam(main_net.parameters(), lr=lr)
    criterion = torch.nn.L1Loss()
    total = 0.0
    for _ in range(num_iter):
        batch = memory.get_samples(batch_size)
        states_batch = torch.cat([torch.Tensor(s).reshape(1, -1) for s, _ in batch])
        val_predicted = main_net(states_batch)
        val_expected = torch.cat([torch.Tensor(v).reshape(1, -1) for _, v in batch])
        loss = criterion(val_predicted, val_expected)
        optim.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_value_(main_net.parameters(), MAX_CLIP_VAL)
        optim.step()
        total += loss.item()
    return total / max(1, num_iter)


def build_dfpo_net(task, state_dim):
    return Mlp(input_dim=state_dim, output_dim=1, layer_dims=dfpo_layer_dims(task), activation="relu")


def train_dfpo(task, seed, iters_scale=1.0, on_stage=None):
    """train.py lines 35 to 85 (zero order) with explicit seeds. Returns the net and a summary."""
    p = train_params(task)
    seed_everything(seed)
    env = make_env(task)
    env.rng = np.random.default_rng(TRAIN_ENV_SEED_BASE + seed)
    counter = count_env_steps(env)
    query_system = QuerySystem(env)
    memory = ReplayMemory(query_system, True)
    net = build_dfpo_net(task, query_system.state_dim)
    memory.set_policy(Policy(True, net, p["rate"], p["step_size"]))
    schedule = dfpo_schedule(iters_scale)
    losses = []
    for stage, num_iter in enumerate(schedule):
        k = 0 if stage < DFPO_WARM_UP else min(stage // 2, stage - 1)
        memory.add_samples(p["num_traj"], max_step=stage, k=k)
        memory.refresh()
        losses.append(optimize_net(memory, net, num_iter, p["lr"], p["batch_size"]))
        if on_stage:
            on_stage({"stage": stage, "iters": num_iter, "mean_loss": losses[-1], "env_steps": counter["steps"],
                      "memory": len(memory)})
    return net, {"env_steps": counter["steps"], "grad_steps": sum(schedule), "stage_losses": losses,
                 "memory_size": len(memory)}


def load_dfpo(task, path, rate=None):
    p = train_params(task)
    env = make_env(task)
    net = build_dfpo_net(task, env.state_dim)
    net.load_state_dict(torch.load(path, weights_only=True))
    return Policy(True, net, p["rate"] if rate is None else rate, p["step_size"])


def train_sb3(method, task, naive, seed, total_steps=SB3_TOTAL_STEPS):
    """benchmarks/sb3_utils.py train_benchmark_model with lr 3e-4 (train_benchmarks.py) and an explicit seed."""
    from sb3_contrib import TQC, TRPO, CrossQ
    from stable_baselines3 import DDPG, PPO, SAC
    from stable_baselines3.common.noise import NormalActionNoise

    env_name = ("naive_" if naive else "") + task
    gamma = DEFAULT_GAMMA if naive else TASK_GAMMA[task]
    env = make_env(task, naive)
    env.set_gamma(gamma)
    env.rng = np.random.default_rng(TRAIN_ENV_SEED_BASE + seed)
    counter = count_env_steps(env)
    on_policy = method in ("PPO", "TRPO")
    actor, critic = sb3_arch(env_name, on_policy)
    net_arch = dict(pi=actor, vf=critic) if on_policy else dict(pi=actor, qf=critic)
    kwargs = dict(activation_fn=torch.nn.ReLU, net_arch=net_arch)
    common = dict(verbose=0, seed=seed, device="cpu")
    if method == "TRPO":
        model = TRPO("MlpPolicy", env, learning_rate=SB3_LR, gamma=gamma, policy_kwargs=kwargs, **common)
    elif method == "PPO":
        model = PPO("MlpPolicy", env, learning_rate=SB3_LR, gamma=gamma, policy_kwargs=kwargs, **common)
    elif method == "SAC":
        model = SAC("MlpPolicy", env, learning_rate=SB3_LR, gamma=gamma, policy_kwargs=kwargs, **common)
    elif method == "CrossQ":
        model = CrossQ("MlpPolicy", env, learning_rate=SB3_LR, gamma=gamma, policy_kwargs=kwargs, **common)
    elif method == "DDPG":
        n = env.action_space.shape[-1]
        noise = NormalActionNoise(mean=np.zeros(n), sigma=(env.max_act ** 2) * np.ones(n))
        model = DDPG("MlpPolicy", env, action_noise=noise, **common)
    elif method == "TQC":
        kwargs.update({"n_critics": 5, "n_quantiles": 10})
        model = TQC("MlpPolicy", env, top_quantiles_to_drop_per_net=2, policy_kwargs=kwargs, **common)
    else:
        raise ValueError(method)
    model.learn(total_timesteps=total_steps, log_interval=SB3_LOG_INTERVAL)
    return model, {"env_steps": counter["steps"], "gamma": gamma, "env_name": env_name}


def load_sb3(method, path):
    from sb3_contrib import TQC, TRPO, CrossQ
    from stable_baselines3 import DDPG, PPO, SAC
    cls = {"TRPO": TRPO, "PPO": PPO, "SAC": SAC, "DDPG": DDPG, "CrossQ": CrossQ, "TQC": TQC}[method]
    return cls.load(path, device="cpu")


def initial_states(task, seed, n=STATES_PER_SEED):
    """benchmarks_run.py lines 37 to 44: a fresh environment, rng reseeded, n resets."""
    env = make_env(task)
    env.rng = np.random.default_rng(seed)
    return [env.reset()[0] for _ in range(n)]


def rollout(task, obs0, act):
    """test.py lines 15 to 36 for one initial state.

    act(obs, prev_action) returns (env_action, carried_action); upstream passes the same array as both.
    """
    env = make_env(task)
    steps = STEPS_PER_TRAJ[task]
    low, high = env.action_space.low.astype(np.float64), env.action_space.high.astype(np.float64)
    env.reset()
    env.state = obs0.copy()
    prev_action = np.zeros_like(obs0)
    obs, reward, done, _, _ = env.step(prev_action)
    vals = [env.get_val(reward, prev_action)]
    env.reset()
    env.state = obs.copy()
    start = obs.copy()
    max_abs, exceed, coords = 0.0, 0, 0
    for _ in range(steps):
        env_action, carried = act(obs, prev_action)
        out = np.asarray(carried if carried is not None else env_action, dtype=np.float64)
        max_abs = max(max_abs, float(np.max(np.abs(out))))
        exceed += int(np.sum((out < low) | (out > high)))
        coords += out.size
        obs, reward, done, _, _ = env.step(env_action)
        vals.append(env.get_val(reward, env_action))
        prev_action = carried if carried is not None else env_action
        if done:
            break
    disp = np.asarray(obs, dtype=np.float64) - start
    return {
        "initial_cost": float(vals[0]), "terminal_cost": float(vals[-1]), "n_steps": len(vals) - 1,
        "costs": [float(v) for v in vals], "max_abs_action": max_abs,
        "exceed_frac": exceed / max(1, coords), "disp_linf": float(np.max(np.abs(disp))),
        "disp_l2": float(np.linalg.norm(disp)),
    }


def dfpo_actor(policy, variant, task):
    env = make_env(task)
    low, high = env.action_space.low.astype(np.float64), env.action_space.high.astype(np.float64)

    def act(obs, prev_action):
        a = policy.get_action(obs, prev_action)
        if variant in ("paper", "rate0"):
            return a, a
        clipped = np.clip(a, low, high)
        if variant == "env_clip":
            return clipped, a
        if variant == "proj_clip":
            return clipped, clipped
        raise ValueError(variant)

    return act


def sb3_actor(model, variant):
    deterministic = {"default": False, "deterministic": True}[variant]

    def act(obs, prev_action):
        action, _ = model.predict(obs, deterministic=deterministic)
        return action, None

    return act
