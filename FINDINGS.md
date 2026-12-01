# Findings: dfPO held to its baselines' action box on the grid task

Paper: Minh Nguyen and Chandrajit Bajaj, "A Differential and Pointwise Control Approach to Reinforcement Learning", NeurIPS 2025, arXiv 2404.15617v4. Code: mpnguyen2/dfPO at 9dc65e7 (MIT).

Evidence: `separately implemented local validation` and `clean rerun` (same machine, same lockfile). Not `fresh reproduced`. Sources: `results/extension/run-1/summary.json` (the analysis script's output), `results/extension-validation.json` (separate validator), `results/rerun.json` (clean rerun) and `results/arm-means.json` (per-arm means of the summary's seed cells, written for this file by `scripts/arm_means.py`; the validator did not check it).

Metric, as in the paper: the cost F after the last of 20 steps, averaged over the test states. Lower is better. Test states: the paper's 10 Table 4 evaluation seeds, 200 grid states each, 2,000 in all. Every arm and every training seed is scored on all 2,000.

## Primary result

Verdict: **partial**, by the rule fixed in PROTOCOL.md (Primary endpoint) before any test state was generated.

- D, the cost of clipping dfPO's action to [-1, 1] at the environment: the `env_clip` arm minus the unclipped `paper` arm, on the same trained model and states. D is 0.195, 95% t-interval 0.176 to 0.214 over 5 dfPO training seeds. Per seed: 0.184, 0.210, 0.202, 0.173 and 0.205.
- A, dfPO's advantage as released over S-TRPO (sb3-contrib TRPO on the standard reward, the paper's closest grid baseline): the mean of the 10 S-TRPO seed means minus the mean of the 5 dfPO `paper` seed means. A is 0.894, Welch 95% interval 0.805 to 0.983 (12.8 degrees of freedom).
- D is 21.8% of A. Under the box, 78.2% of the advantage remains.
- "Supported" needed D of at least 0.5 x A = 0.447, so that target was missed. "Refuted" needed the whole D interval inside [-0.05, 0.05], and it is not. Rule 4, "partial", applies: the lower bound of D is above 0 and D is under half of A.
- Precision floor, checked before the verdict was read: D half-width 0.019 against the 0.05 margin; A half-width 0.089 against A / 2 = 0.447; the box changed the terminal cost on 1,948, 1,928, 1,952, 1,935 and 1,945 of 2,000 states (floor: 100 per seed); 5 of 5 dfPO and 10 of 10 S-TRPO trainings completed (floor: 4 per method). All four were met, so the verdict is "partial" and not "inconclusive".

## Control, beside the primary result

S-TRPO is the paper's closest grid baseline (Table 4: 6.470 against dfPO's 6.046). It ran as upstream runs it: sb3-contrib TRPO, 100,352 simulator steps per seed (dfPO uses 29,440, so S-TRPO sees 3.4 times as many), scored with the upstream `predict(obs)` default, `deterministic=False`.

| Arm | Training seeds | Mean terminal cost | Range of seed means |
|---|---|---|---|
| dfPO `paper` (as released, unclipped) | 5 | 5.978 | 5.915 to 6.037 |
| dfPO `env_clip` (simulator gets clip(a, -1, 1); the policy keeps its own a) | 5 | 6.172 | 6.120 to 6.221 |
| dfPO `proj_clip` (the policy also carries the clipped a) | 5 | 6.172 | 6.120 to 6.221 |
| dfPO `rate0` (the `rate * a` term removed at evaluation) | 5 | 6.881 | 6.867 to 6.886 |
| S-TRPO, default scoring (control) | 10 | 6.872 | 6.694 to 7.026 |
| S-TRPO, deterministic scoring | 10 | 6.720 | 6.436 to 6.951 |

The mean initial cost is 7.152 in every arm. Held to the box, dfPO's cost is still 0.699 below S-TRPO's (Welch 95% interval 0.612 to 0.787). The table's means are rounded, so 6.872 minus 6.172 shows as 0.700. Unclipped, dfPO is below S-TRPO in 50 of 50 seed pairs.

## Against the paper's numbers (a difference in setup)

These readings were added to PROTOCOL.md before the seal, because on the development slice our A was about twice the paper's.

- The paper's Table 4 (10 evaluation seeds, one trained model per method): dfPO 6.046 ± 0.083, S-TRPO 6.470 ± 0.098, a gap of 0.424.
- dfPO lands within tolerance: 5 of 5 retrained seed means fall within 6.046 ± 0.30.
- S-TRPO does not, on half the seeds: 5 of 10 retrained seed means fall within 6.470 ± 0.40 and the other 5 lie above that band (6.894 to 7.026). Our S-TRPO mean, 6.872, is 0.40 above the paper's figure, so our A is about 2.1 times the paper's 0.424.
- D against the paper's gap: D / 0.424 = 0.459, 95% interval 0.414 to 0.505. On this reading the clipping effect is close to half the reported gap, and the interval includes one half.

dfPO is below S-TRPO both unclipped (50 of 50 seed pairs) and clipped (0.699 lower on average). What differs from the paper is the S-TRPO level, and the setups differ in ways that could move it. Here the training initial states come from `default_rng(1000 + seed)`, disjoint from the test states, while upstream trains on the environment's `default_rng(42)`, whose first 200 draws are the 200 seed-42 test states. This study also used explicit training seeds, a laptop CPU (arm64, one torch thread) instead of one A100, and library versions locked in `environment/uv.lock`, where upstream pins none. The S-TRPO constructor, step count and scoring call match upstream (BASELINE_FIDELITY.md, Verdict). This study does not separate which of these differences, if any, explains the higher S-TRPO cost.

## Secondary readings

All registered in PROTOCOL.md, Secondary measures. The three paired contrasts carry Holm-adjusted p-values over seeds.

- `rate0` minus `paper`: 0.903, 95% interval 0.851 to 0.956, Holm p 3.4e-6. Without the `rate * a` term, dfPO's mean cost is 6.881, level with S-TRPO's 6.872. These models were trained with rate 20, so the contrast shows how much the trained policies rely on the term. It does not show how a dfPO trained under Eq. (12) as printed would do.
- `proj_clip` minus `paper`: 0.195, 95% interval 0.176 to 0.214, Holm p 1.9e-5. `proj_clip` and `env_clip` give the same terminal cost on 9,997 of 10,000 seed-state pairs, so this design cannot tell the two clipping rules apart. Per-step actions were not logged. The likely reason comes from the update rule and was not checked: once a coordinate passes 1, its next value under either rule is at least 1.2 minus 0.01 times that coordinate of grad g, so the simulator keeps receiving 1.
- S-TRPO deterministic minus default: -0.152, 95% interval -0.202 to -0.101, Holm p 7.9e-5. A uses the upstream default. With deterministic scoring S-TRPO's cost is lower, so A, and D's share of it, depend on how the baseline is scored. A under deterministic scoring was not a registered reading and is not computed here.
- Box use in the `paper` arm: dfPO's carried action leaves [-1, 1] on 9,860 of 10,000 seed-state trajectories, with a mean per-trajectory peak |a| of 3.29. On the other 140, `env_clip` and `paper` give the same cost at every step (140 of 140), as clipping a box that never binds should.
- D per evaluation seed, 200 states each: 0.174 to 0.231 across the 10 seeds. No single test set drives the result.
- dfPO's between-training-seed SD: 0.047 over 5 seeds, each averaged over 2,000 states. Table 4's 0.083 is a spread over evaluation seeds for one model, each over 200 states, so the two numbers measure different things.
- Two-level bootstrap interval for D (2,000 resamples, seeds then states): 0.181 to 0.208. Only the analysis script computed it; the validator did not, because the resampling stream is not part of the protocol.

## How the result was checked

- Seal: PROTOCOL.md and 24 code, test, lockfile and development-result files were hashed into `results/freeze.json` (sealed_at 2026-12-01T02:20:03+0530) before the test states were generated (`results/exposure-ledger.md`). `prt check-seal` passed before the run, after it and after the rerun. This is a local freeze, not a public pre-registration.
- Validation: `validate/validate_extension.py` uses the standard library only and imports nothing from `src/` or `scripts/`. It passed 21 of 21 checks and rejected 10 of 10 planted corruptions: a reordered cell, a cross-arm misalignment, two score changes, a dropped, a foreign and a duplicated state, and three label flips. The unmodified rows pass the same checks. From the raw rows it matched 883 of 883 point values in `summary.json` within 1e-9 and 14 of 14 interval bounds within 1e-5. One difference: the analysis script's one-sample intervals use 3-decimal t quantiles (2.776 at 4 degrees of freedom, 2.262 at 9), which moves bounds by at most 8.4e-6. No value stated to 3 decimals and no verdict changes. The validator was written by the same model family as the analysis code, so it is a separate implementation, not an independent replication.
- Clean rerun, `results/rerun/clean-1`: a checkout of the 25 sealed files and a new virtual environment built from `environment/uv.lock` with the uv cache disabled, so uv fetched the packages from PyPI again; then the sealed runner with no network, `env -i` and an empty HOME, on the same machine. 80,000 of 80,000 rows are bitwise equal, 40 of 40 seed-arm means are equal, and the verdict is "partial" in both runs, by both the analysis script and the validator. The 5 dfPO models have identical sha256; the 10 S-TRPO archives are equal except for wall-clock and memory-address fields.
- Cost: the sealed run's receipts sum to 3,152 s (52.5 CPU minutes, against 40 estimated), with 15.1 minutes of wall time after 4.4 minutes in the queue. The rerun took 2,946 s (49.1 CPU minutes). No GPU.

## What failed

- The hypothesis's "supported" target. Clipping removed 0.195 of a 0.894 advantage, under the 0.447 needed.
- S-TRPO fidelity. 5 of 10 cohort seeds landed above the tolerance band written before the baseline run; on the development slice it was 1 of 2.
- The first attempt at the development baseline never started. It waited 51 minutes in the heavy-job queue over three attempts (`results/logs/queue-attempt-*-cancelled.log`); the second pass ran it.
- The cost estimate. The run used 52.5 CPU minutes against 40: dfPO training took 373.5 to 456.6 s per seed, against 310 and 311 in development. Another package's heavy job held the second `prt heavy` slot when checked at 02:31 IST; whether that slowed training was not measured.
- DDPG, the second-closest baseline (Table 4: 6.570), was dropped before the development run to fit the time box, so no second control exists.
- One novelty source. The authors' later workshop paper on stochastic differential policy optimization (OpenReview W2TVe58Rp2) returned HTTP 403 and was not read.

## Limits

- One task, grid. The surface and molecular tasks are untested; the molecular task needs PyRosetta, which is not on PyPI and carries its own license.
- Clipping is applied at evaluation to models trained without it, so D is the box's cost to these models. A dfPO trained under the box might recover part of it or lose more; none was trained.
- One baseline, S-TRPO, at the upstream hyperparameters, with 10 training seeds against 5 for dfPO.
- A depends on the S-TRPO level, which is higher here than in the paper, and on the scoring rule.
- Both runs used one machine and one lockfile, so the result is a `clean rerun`, not `fresh reproduced`.
- The test states are the paper's 10 Table 4 seeds. They have now been seen, so any new cut of them is exploratory.
- The released trained models were not used (no license, pickle files). Every model here was trained locally.

## Unrun

- Fresh reproduction on a second machine. Run the PROTOCOL.md Unrun command through `prt heavy` with the two absolute roots replaced and a new `--out` directory. Then run `cd <toolkit> && python3 -m prt manifest <new dir>`, and from the package directory `python3 validate/validate_extension.py --run <new dir> --out <new dir>-validation.json`. The cross-machine rule is in PROTOCOL.md, Rerun tolerance: every seed-arm mean within 0.02 and the same verdict. `validate/compare_rerun.py` also applies the same-machine 1e-9 row rule, so on another machine its per-cell mean differences decide, not its `matched` flag.
- dfPO trained under the box. No command is written.
- The surface and molecular tasks, and DDPG, CrossQ, TQC, SAC, PPO and the other Table 1 baselines on grid. No command exists in this package.
- A under deterministic S-TRPO scoring, as a registered reading. Not registered; any computation now is exploratory.
- The bootstrap interval for D in the validator, for the reason given above.
