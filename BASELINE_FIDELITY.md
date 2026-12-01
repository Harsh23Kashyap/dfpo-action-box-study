# Baseline fidelity: dfPO and its closest baselines on the grid task

Sections Reported, Ours and Tolerance were written on 2026-12-01 at 00:53 IST (2026-11-30 19:23 UTC), before the development run `results/dev/run-001` started. One earlier pipeline check, `results/dev/smoke-001`, trained dfPO for 0.2% of its gradient steps and the SB3 models for 300 steps; its numbers are in `results/exposure-ledger.md`. They are not used as the baseline.

## Reported

Paper: arXiv 2404.15617v4. Metric: mean cost F at the terminal step of 20-step test trajectories, 200 test initial states per evaluation seed, lower is better. Grid-based modeling task.

| Method | Table 1, page 8 (evaluation seed 42) | Table 4, page 21 (mean ± std over 10 evaluation seeds) |
|---|---|---|
| dfPO | 6.06 | 6.046 ± 0.083 |
| S-TRPO (closest baseline) | 6.48 | 6.470 ± 0.098 |
| DDPG (second closest) | 6.58 | 6.570 ± 0.082 |

Figure 1(b), page 8, read from the 300 dpi image: grid curves start near 7.1 to 7.2; the dfPO curve stays flat until about t = 0.6 of the trajectory and then falls to about 6.0 at t = 1.

The 10 evaluation seeds of Table 4 vary only the test initial states; each method has one trained model (benchmarks_run.py line 66), so the reported std contains no training-seed variation.

## Ours

Same as the paper and released code:
- Simulator `envs/grid.py` and `envs/bbo.py` unchanged from commit 9dc65e7; 8 x 8 state grid, 20 steps, dt 0.01.
- dfPO: zero-order score network with layers [128, 256, 512] (arch.csv), rate 20, 128 trajectories per stage, lr 0.001, batch 32, L1 loss, 21 stages of int(10000 * 1.05^i) gradient steps (357,184 in total), warm-up 15 (main.ipynb cell 8).
- S-TRPO: sb3-contrib TRPO on the standard reward -F(s), gamma 0.99, lr 3e-4, actor [128, 64, 32, 128], critic [128, 64, 32, 16], 100,000 environment steps (train_benchmarks.py, benchmarks/arch.csv).
- DDPG: reshaped reward with gamma 0.81 in the environment, SB3 defaults for the agent (sb3_utils.py builds DDPG without gamma, learning rate or architecture), Gaussian action noise with sigma 1, 100,000 steps.
- Evaluation loop restated from test.py; SB3 models are scored through `predict(obs)` with the library default `deterministic=False`, as upstream.

Different from the paper:
- Hardware and software: Apple laptop CPU (arm64), one torch thread, Python 3.11.15, torch 2.15.0, stable-baselines3 2.9.2, sb3-contrib 2.9.2, gymnasium 1.4.0 (locked in `environment/uv.lock`). The paper used one NVIDIA A100; the released code pins no versions.
- Models: trained here with explicit seeds (dfPO seeds 0 and 1, S-TRPO seeds 0 and 1). DDPG was planned for seed 0 and dropped at 01:25 IST, before the run started, to fit the time box after 30 minutes in the heavy-job queue; its rows below stay as the paper's reference only. The released trained models are not used: they have no license and are pickle files.
- Training initial states: drawn from `default_rng(1000 + seed)`. Upstream draws them from the environment's fixed `default_rng(42)`, whose first 200 draws are exactly the 200 seed-42 test states of Table 1.
- Test states: the development slice, 200 initial states from seed 2001. The paper's 10 evaluation seeds are reserved for the sealed cohort and are not touched before the seal.
- Two development seeds per method at most, so between-training-seed spread is only glimpsed here.

## Tolerance

Fixed before the run:
- dfPO: mean terminal cost on the development slice within 6.046 ± 0.30 (5.75 to 6.35) for each training seed. The 0.30 allows the 0.083 evaluation-seed std about three times over plus an unknown training-seed spread.
- S-TRPO and DDPG: within ± 0.40 of 6.470 and 6.570. The wider band allows for training-seed spread, which the paper does not report for any method.
- Ordering: dfPO's mean cost is below the S-TRPO mean for every training-seed pair. This is the qualitative claim the study builds on.
- Outside tolerance: check the schedule, step counts and seeds against the upstream code; if the gap stays, record the discrepancy decision here before sealing PROTOCOL.md and either make the discrepancy the finding or change the design.

## Verdict

Filled on 2026-12-01 at 02:18 IST from `results/dev/run-001`: development slice only (seed 2001, 200 grid states), dfPO and S-TRPO at the full schedule, training seeds 0 and 1. The run waited 16.7 minutes in the `prt heavy` queue (queued 01:50:59), ran from 02:07:39 to 02:13:35 IST, and all 8 jobs exited 0. Receipts: `results/dev/run-001/receipts/` (8 files). Queue and exit log: `results/logs/run-001.log`. Summary: `results/dev/run-001-summary.json`. Check: `results/dev/run-001-power.json`.

| Method, training seed | Mean terminal cost, 200 development states | Tolerance band | Within |
|---|---|---|---|
| dfPO, 0 | 5.909 | 5.75 to 6.35 | yes |
| dfPO, 1 | 6.005 | 5.75 to 6.35 | yes |
| S-TRPO, 0 | 6.979 | 6.07 to 6.87 | no, 0.11 above the band |
| S-TRPO, 1 | 6.625 | 6.07 to 6.87 | yes |

Mean initial cost is 7.053 for every arm (same states). Ordering: dfPO is below S-TRPO in all 4 seed pairs; the smallest gap is 0.620 (dfPO seed 1 against S-TRPO seed 1). DDPG did not run (dropped before the run, see Ours).

Result: dfPO is within tolerance for 2 of 2 training seeds, S-TRPO for 1 of 2, and the ordering holds for 4 of 4 pairs.

Discrepancy check for S-TRPO seed 0, as the Tolerance requires. Against `benchmarks/train_benchmarks.py` and `benchmarks/sb3_utils.py` at 9dc65e7: same constructor (`TRPO("MlpPolicy", env, learning_rate=3e-4, gamma=0.99, policy_kwargs=...)` with ReLU and the `naive_grid` row of `benchmarks/arch.csv`), same `total_timesteps` of 100,000 (100,352 simulator steps counted, 49 rollouts of the default 2,048), same evaluation environment and `predict(obs)` default. The only differences are the ones listed under Ours: an explicit SB3 seed, the training stream `default_rng(1000 + seed)` instead of the fixed `default_rng(42)`, and CPU instead of an A100. The two S-TRPO seeds differ by 0.354 on the same 200 states (between-seed SD 0.25 from 2 seeds), while the 0.098 std of Table 4 covers evaluation seeds of one model only. The miss fits training-seed spread, which the paper does not measure; two seeds cannot separate that from a systematic difference.

Decision, taken before the seal: keep the design and report the S-TRPO level as a finding.
- The cohort trains 10 S-TRPO seeds, so A includes training-seed spread.
- Our development advantage A is 0.845, about twice the paper's 0.424, so PROTOCOL.md adds two pre-specified secondary readings: D as a share of the paper's 0.424, and how many of the 10 S-TRPO seeds land within 6.470 ± 0.40.
- The primary rule is unchanged.

Earlier attempt, kept for the record: on the first pass of this stage the same run waited 51 minutes over three queue attempts (00:51 to 01:45 IST, `results/logs/queue-attempt-1-cancelled.log` to `queue-attempt-3-cancelled.log`) and never started. The smoke checks `results/dev/smoke-001` to `smoke-003` (0.1% to 0.2% of the dfPO schedule, 100 to 300 SB3 steps) are pipeline checks and are not used here.

Commands that produced this verdict:

```
cd <workspace>/toolkit && python3 -m prt heavy -- \
  /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
  /usr/bin/env -i HOME=/tmp PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
  ./environment/.venv/bin/python \
  ./scripts/run_dev.py \
  --out ./results/dev/run-001
cd . && environment/.venv/bin/python scripts/analyze.py results/dev/run-001 --out results/dev/run-001-summary.json
cd . && environment/.venv/bin/python scripts/dev_power.py results/dev/run-001 --out results/dev/run-001-power.json
```

Cohort check, added on 2026-12-01 at 02:47 IST after the sealed run `results/extension/run-1` (2,000 cohort states, fresh training seeds). It changes nothing in the design or the verdict rule; it records where the two methods landed on the paper's own test states (`results/extension/run-1/summary.json`).

| Method | Training seeds | Seed means on the 2,000 cohort states | Tolerance band | Within |
|---|---|---|---|---|
| dfPO, `paper` arm | 10 to 14 | 5.915 to 6.037 (mean 5.978, between-seed SD 0.047) | 5.75 to 6.35 | 5 of 5 |
| S-TRPO, default scoring | 10 to 19 | 6.694 to 7.026 (mean 6.872, between-seed SD 0.112) | 6.07 to 6.87 | 5 of 10; the other 5 are above the band (6.894 to 7.026) |

Ordering: dfPO is below S-TRPO in 50 of 50 seed pairs; the smallest gap is 0.658. Mean initial cost is 7.152 for every arm. Our S-TRPO mean is 0.40 above the paper's 6.470, so our A (0.894) is about twice the paper's 0.424, as on the development slice; PROTOCOL.md reports D against both.
