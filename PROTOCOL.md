# Protocol: does dfPO's grid advantage survive the baselines' action box?

## Status at registration

UNRUN; locally frozen. The development run checked this design first (Development results). `python3 -m prt seal` then recorded the sha256 of this file and of the 24 runner, test, vendored, lockfile and development-result files listed at the end of Development results, in `results/freeze.json`, which also holds the seal time. That is a local freeze, not a public pre-registration. Nothing in the evaluation cohort has been generated or scored (`results/exposure-ledger.md`).

## Question

On the grid-based modeling task of arXiv 2404.15617v4, how much of dfPO's reported advantage over its closest baseline remains when dfPO is held to the action box [-1, 1] that the environment declares and that every Stable-Baselines3 baseline is held to?

Contribution: a measurement of one undocumented asymmetry in the paper's comparison, on fresh training seeds and the paper's own 2,000 test initial states. It is not a new method, not a test of the theory, and says nothing about the surface or molecular tasks.

## Hypothesis

dfPO's carried action is multiplied by 1.2 per step on grid before the gradient term (`policy.py` line 24, rate 20 and dt 0.01), so late in a trajectory it can leave the box and move the state further per step than any SB3 baseline can.

- If this is the reason for the advantage, holding dfPO to the box at the environment raises its mean terminal cost by at least half of its advantage over S-TRPO (verdict "supported").
- If it is not, clipped and unclipped dfPO tie within 0.05 cost units (verdict "refuted").
- Between the two: "partial". Rules in Primary endpoint and Analysis plan.

## Data

No downloaded data. The grid simulator (`src/dfpo_upstream/envs/grid.py`, sha256 58b62ddcbf25030eb7c84302239a4a93d61de2a900c4e597ef11112f14bd9c5f, and `envs/bbo.py`, 0cc236e69c2f5de320876b72e92f00b98e968c9ac165fce4da20cf721e560e2a) produces every state. Initial states are 8 x 8 grids drawn by `Grid.reset_at('random')` from numpy `default_rng(seed)` (numpy 2.4.6, PCG64). Upstream commit 9dc65e7 (MIT). Library versions are fixed by `environment/uv.lock`.

## Evaluation cohort

Rule, fixed now: the 2,000 grid initial states produced by `core.initial_states("grid", seed)` for the 10 seeds of the paper's Table 4 (42, 75, 105, 122, 137, 203, 381, 411, 437, 479; benchmarks_run.py line 143), 200 per seed, in generation order. Every arm and every training seed is scored on all 2,000.

- Development slice, used before the seal: seed 2001, 200 states (`results/dev/`). It is never part of the cohort.
- Training streams: `default_rng(1000 + training seed)`, disjoint from the cohort seeds (checked by `tests/test_core.py`). Upstream trains on `default_rng(42)`, whose first 200 draws are the seed-42 test states; this design removes that overlap.
- Exposure ledger: `results/exposure-ledger.md`. Nothing about the cohort was seen before the seal.

## Methods

All on grid, trained by `scripts/run_extension.py` through `scripts/worker.py`:

- dfPO, training seeds 10, 11, 12, 13, 14: the released schedule (21 stages, 357,184 gradient steps, 128 trajectories per stage, 29,440 simulator steps, lr 0.001, batch 32, L1 loss, rate 20, warm-up 15; network [128, 256, 512]).
- Four evaluation arms on each trained dfPO model, same states:
  - `paper`: as released; the simulator receives the policy's action unclipped.
  - `env_clip` (primary arm): the simulator receives clip(a, -1, 1); the policy carries its own unclipped a to the next step, as an actuator limit would.
  - `proj_clip`: the clipped action is also what the policy carries.
  - `rate0`: Eq. (12) as printed, rate 0, unclipped.
- Fixed parameters: 20 steps per trajectory, dt 0.01, one torch thread, evaluation torch seed 7 before each arm.

## Control

S-TRPO (sb3-contrib TRPO, standard reward -F(s), gamma 0.99, lr 3e-4, actor [128, 64, 32, 128], critic [128, 64, 32, 16], 100,000 simulator steps), training seeds 10 to 19. It is the closest baseline to dfPO on grid in both Table 1 (6.48) and Table 4 (6.470 ± 0.098), it sees 3.4 times as many simulator steps as dfPO, and it is scored on the same 2,000 states with the upstream `predict(obs)` default (`deterministic=False`).

Ten S-TRPO seeds against five dfPO seeds: one S-TRPO training and scoring job takes about a fifth of a dfPO one here (about 64 s against 346 s, Costs), so extra seeds tighten the interval for A at little cost. DDPG, the second-closest baseline (Table 4: 6.570 ± 0.082), is not trained in this study: it was dropped from the development run before that run started (BASELINE_FIDELITY.md, Ours) and is not part of the cohort run (Unrun).

## Primary endpoint

For dfPO training seed s, d_s = mean over the 2,000 cohort states of [terminal cost of dfPO `env_clip` minus terminal cost of dfPO `paper`]; both arms use the same trained model and the same states. D = mean of d_s over the 5 dfPO seeds, with a 95% t-interval over seeds (4 degrees of freedom).

A = mean over the 10 S-TRPO seeds of the seed's mean terminal cost (default scoring) minus mean over the 5 dfPO seeds of the seed's mean terminal cost (`paper` arm), all on the same 2,000 states, with a Welch 95% interval over seed means. A is dfPO's advantage as released; the paper's value is 0.424.

Numerical targets, applied in this order by `analyze.primary_endpoint`:
1. "inconclusive" if the lower 95% bound of A is at or below 0 (our unclipped dfPO does not beat S-TRPO, so the question cannot be asked).
2. "supported" if the lower 95% bound of D is above 0, D >= 0.5 * A, and the box changes the terminal cost on at least 100 of 2,000 states for every seed.
3. "refuted" if the 95% interval of D lies inside [-0.05, 0.05].
4. "partial" if the lower bound of D is above 0 and D < 0.5 * A.
5. "inconclusive" otherwise.

## Analysis plan

- Independent unit: the training seed (5 dfPO models, 10 S-TRPO models). States are paired within a dfPO seed (every arm sees the same 2,000 states) and clustered by the 10 cohort seeds; the state-level standard error of each d_s is reported but does not enter the interval. dfPO and S-TRPO seeds are independent draws, so A uses an unpaired Welch interval.
- Minimum detectable effect and sample size: 5 dfPO seeds and 10 S-TRPO seeds, each scored on all 2,000 cohort states. With the development between-seed SD of d_s (0.023, from 2 seeds, so itself rough), the minimum detectable D at 80% power and two-sided 5% is 0.038 and the projected 95% half-width of D is 0.028, inside the 0.05 margin; the projected half-width of A is 0.186 (Development results).
- Discordant-pair floor: a state counts as discordant when `env_clip` and `paper` terminal costs differ. A "supported" call needs at least 100 discordant states of 2,000 in every seed. When the box never binds the two trajectories are identical, so a low count means the box rarely matters, which can still support a "refuted" call through the equivalence rule.
- Equivalence margin for a tie: 0.05 cost units, 12% of the paper's 0.424 grid advantage and 0.8% of dfPO's reported 6.046.
- Method: one-sample t-interval over dfPO seeds for D, Welch interval over seed means for A; no state-level test enters the verdict. Sensitivity (reported, not used for the verdict): a two-level bootstrap over seeds, then states, 2,000 resamples.
- Seeds: dfPO training seeds 10 to 14, S-TRPO 10 to 19, evaluation torch seed 7. Seeds 0 and 1 were used in development and are excluded.
- Inconclusive: any case not covered by rules 2 to 4, fewer than 4 completed training seeds per method, or a failed run that is not rerun under Failure handling. Below the precision floor the verdict is "inconclusive", never "supported".

## Secondary measures

Descriptive, each with a 95% t-interval over seeds; the three paired contrasts marked (H) get Holm-adjusted p-values from one-sample t-tests over seeds.
- Retained advantage: S-TRPO minus dfPO `env_clip` seed means (Welch interval), and the retained share (A - D) / A.
- (H) `proj_clip` minus `paper`; (H) `rate0` minus `paper`; (H) S-TRPO deterministic minus default.
- Box use per arm: share of trajectories with any action coordinate outside [-1, 1], share of coordinates outside, mean per-trajectory maximum absolute action, L-infinity and L2 state displacement.
- Between-training-seed standard deviation of dfPO's mean terminal cost, set against the 0.083 evaluation-seed standard deviation of Table 4.
- Mean terminal cost per cohort seed (42, 75, ...), to show whether any one test set drives the result.
- D as a share of the paper's grid advantage: D / 0.424, with the D interval divided by 0.424. Added before the seal because the development A (0.845) was about twice the paper's (BASELINE_FIDELITY.md, Verdict).
- S-TRPO fidelity: the number of the 10 S-TRPO seed means inside 6.470 ± 0.40.
- On the development slice, `proj_clip` and `env_clip` gave the same terminal cost on 200 of 200 states for both seeds, so the `proj_clip` contrast is expected to repeat D. It stays in the Holm family as registered.

## Costs

Measured in the development run (`results/dev/run-001`, receipt field `seconds`; one torch thread per job, two jobs in parallel, machine shared with other heavy jobs):
- dfPO training: 310 and 311 s per seed (357,184 gradient steps, 29,440 simulator steps).
- S-TRPO training: 33 s per seed (100,352 simulator steps).
- Scoring: 5.7 and 5.9 s per dfPO model (4 arms, 800 rows) and 5.5 s per S-TRPO model (2 arms, 400 rows), of which about 2.5 s is process start.

Cohort estimate, with scoring scaled by 10 for 2,000 states: 5 x (310 + 36) + 10 x (33 + 31) s, about 2,370 CPU seconds (40 CPU minutes). With `WORKERS = 4` in `scripts/run_extension.py` that is about 12 minutes of wall time plus queue time; a clean rerun costs the same. Actual costs are recorded per job in `results/extension/run-1/receipts/*.json.gz` and summed in the findings. No GPU, no paid service.

## Rerun tolerance

- Same machine, same lockfile, one torch thread: every evaluation row's terminal cost equal to the first run within 1e-9 absolute, and the same verdict.
- Different machine or operating system: every per-seed, per-arm mean terminal cost within 0.02 of the first run, and the same verdict. A rerun that changes the verdict is reported as a failed rerun, not averaged.

## Failure handling

- A failed or timed-out job keeps its receipt and log in the run directory; nothing is deleted or overwritten.
- No primary analysis on a partial run. The fix is written as `AMENDMENT-<n>.md` (date, cause, change) and the whole run repeats in a new directory (`results/extension/run-2`).
- A training seed that fails twice is reported as failed; if fewer than 4 seeds per method complete, the verdict is "inconclusive".
- Stopping rule: one full run. No extra seeds are added after seeing cohort results; any later addition is exploratory and labelled so.

## Validation scope

Stage 10 writes a separate validator from this file, the paper's metric definition and the raw rows in `results/extension/run-1/eval/*.jsonl`, importing nothing from `src/` or `scripts/`. It must:
- recompute D, A, their intervals, the discordant counts and the verdict from the rows, and the two paper-reference readings (D / 0.424 and the S-TRPO fidelity count);
- check counts: 2,000 rows per seed and arm (5 dfPO seeds x 4 arms, 10 S-TRPO seeds x 2), and the cohort seeds and indices listed above;
- check that `env_clip` and `paper` terminal costs are equal on every state where the `paper` row has `exceed_frac` 0;
- reject planted corruptions: shuffled state order across arms, a changed cost, a dropped state, a swapped arm label.

Publication boundary: results stay on this laptop until Harsh approves them; the released dfPO models and the paper PDF are not redistributed.

## Unrun

- Everything above: no cohort run has started.
- Surface and molecular tasks; DDPG (dropped from both the development run and the cohort run); CrossQ, TQC, SAC and PPO on grid; the other baselines of Table 1.
- Training dfPO itself under the box (only evaluation-time clipping is tested).
- Command for the extension run:

```
cd <workspace>/toolkit && python3 -m prt heavy -- \
  /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
  /usr/bin/env -i HOME=/tmp PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
  ./environment/.venv/bin/python \
  ./scripts/run_extension.py \
  --out ./results/extension/run-1
```

On another machine, replace the two absolute roots; the runner finds the toolkit at `../../toolkit` from the package or through `PRT_TOOLKIT`.

## Development results

`results/dev/run-001`: development slice only (seed 2001, 200 grid states), dfPO and S-TRPO training seeds 0 and 1, full schedules, run on 2026-12-01 from 02:07:39 to 02:13:35 IST through `prt heavy` after 16.7 minutes in the queue; 8 of 8 jobs exited 0; 2,400 rows. Summary `results/dev/run-001-summary.json` (written by `scripts/analyze.py` before the two secondary readings above were added), check `results/dev/run-001-power.json`. Commands: BASELINE_FIDELITY.md, Verdict.

Mean terminal cost on the 200 development states (mean initial cost 7.053):

| Arm | Seed 0 | Seed 1 |
|---|---|---|
| dfPO `paper` | 5.909 | 6.005 |
| dfPO `env_clip` | 6.095 | 6.159 |
| dfPO `proj_clip` | 6.095 | 6.159 |
| dfPO `rate0` | 6.782 | 6.835 |
| S-TRPO default | 6.979 | 6.625 |
| S-TRPO deterministic | 6.903 | 6.503 |

- d_s (`env_clip` minus `paper`): 0.186 and 0.154, state-level SE 0.022 and 0.016. The box changes the terminal cost on 191 and 194 of 200 states; `env_clip` is worse on 157 and 170 and better on 34 and 24.
- Box use: dfPO's carried action leaves [-1, 1] on 196 and 197 of 200 trajectories (`paper`), with a mean per-trajectory maximum |a| of 3.21 and 3.15. S-TRPO stays inside the box by construction.
- `proj_clip` equals `env_clip` on 200 of 200 states for both seeds. Per-step actions were not logged, so the reason is inferred, not checked: once a coordinate passes 1, the next value under either rule is at least 1.2 minus 0.01 times that coordinate of grad g, which stays above 1 unless the gradient coordinate exceeds 20, so the simulator would receive the same clipped actions.
- On the 4 and 3 states where the `paper` action never left the box, `env_clip` and `paper` terminal costs are equal, as Validation scope requires.

Discriminating power, against the three conditions written before the run:
- (a) Ordering: both dfPO seeds are below both S-TRPO seeds; the smallest gap is 0.620. Pass.
- (b) The box changes the terminal cost on at least 10 of 200 states for each dfPO seed: 191 and 194. Pass.
- (c) Projected 95% half-width for D at 5 dfPO seeds: 0.028, under 0.05. Projected half-width for A at 10 S-TRPO and 5 dfPO seeds: 0.186, under A / 2 = 0.422 (development A 0.845). Pass. Both projections rest on between-seed SDs from 2 seeds each (1 degree of freedom). If the cohort intervals come out wider than projected, the Primary endpoint rules apply unchanged and any case they do not cover is "inconclusive"; seeds are not added after the seal.

Decision: the design stays as written (5 dfPO seeds, 10 S-TRPO seeds, the same arms and the same rule). Changes made before the seal, each with its reason:
- Two secondary readings (D / 0.424 and S-TRPO fidelity), because our S-TRPO misses the fidelity band on 1 of 2 seeds and our A is about twice the paper's.
- `WORKERS` in `scripts/run_extension.py` raised from 2 to 4 to shorten wall time. Each job is a separate single-thread process with fixed seeds, so results do not depend on it.
- `scripts/run_extension.py` refuses to start unless `results/dev/run-001-power.json` passes (a) and (b) (`tests/test_runners.py`).
- Three commented-out lines removed from the vendored `memory.py` before this run, so that the package passes the comment scanner; no code changed (`src/dfpo_upstream/VENDORED.md`).

What the development numbers suggest, which is not a result: D near 0.17 against A near 0.85 would fall under "partial", and D / 0.424 would be near 0.40. The cohort, with 5 fresh dfPO seeds, 10 fresh S-TRPO seeds and 10 times the states, decides.

Seal command, run after this section was written:

```
cd <workspace>/toolkit && python3 -m prt seal . PROTOCOL.md scripts/run_extension.py scripts/worker.py scripts/runlib.py scripts/analyze.py scripts/run_dev.py scripts/dev_power.py src/study/core.py src/dfpo_upstream/envs/__init__.py src/dfpo_upstream/envs/bbo.py src/dfpo_upstream/envs/grid.py src/dfpo_upstream/envs/surface.py src/dfpo_upstream/policy.py src/dfpo_upstream/memory.py src/dfpo_upstream/query_system.py src/dfpo_upstream/common_nets.py src/dfpo_upstream/params.csv src/dfpo_upstream/arch.csv src/dfpo_upstream/benchmarks/arch.csv tests/test_core.py tests/test_runners.py environment/uv.lock environment/pyproject.toml results/dev/run-001-summary.json results/dev/run-001-power.json
```
