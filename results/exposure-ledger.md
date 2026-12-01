# Exposure ledger

What any agent looked at before the seal. Initial-state sets are named by their generator seed (`core.initial_states(task, seed)`, 200 states each).

Evaluation cohort reserved at the seal: the paper's 10 evaluation seeds 42, 75, 105, 122, 137, 203, 381, 411, 437, 479 (benchmarks_run.py line 143), 2,000 grid states. No run in this package has generated or scored these states before the seal.

Development slice: seed 2001, 200 grid states (20 surface states for the timing preflight).

| When (IST) | What | States | What was seen |
|---|---|---|---|
| 2026-12-01 00:46 | `scripts/preflight.py`, timing only (`results/preflight.json`) | 20 surface and 20 grid states from seed 2001 | Per-call timings; no costs |
| 2026-12-01 00:49 | `results/dev/smoke-001`, pipeline check: dfPO at 0.2% of its gradient steps, S-TRPO and DDPG at 300 environment steps, seed 0 | 200 grid states, seed 2001 | Mean terminal cost: dfPO paper 5.667, dfPO env_clip 5.881, dfPO proj_clip 5.881, dfPO rate0 6.777, S-TRPO 7.036 (default) and 7.031 (deterministic), DDPG 6.801 (both). dfPO's action left [-1, 1] on 200 of 200 states (5.4% of action coordinates), mean per-trajectory max abs action 2.94. Mean initial cost 7.053 |
| 2026-12-01 01:27 | `results/dev/smoke-002`, check of the two-worker runner: dfPO at 0.1% of its gradient steps and S-TRPO at 200 steps, seeds 0 and 1 | 200 grid states, seed 2001 | Job timings only; costs not inspected |
| 2026-12-01 01:28 | `results/dev/smoke-003`, check of the pooled runner: S-TRPO at 100 steps, seed 0 | 200 grid states, seed 2001 | Exit status only; costs not inspected |
| 2026-12-01 02:07 to 02:13 | `results/dev/run-001`, development baseline and discriminating-power check: dfPO and S-TRPO at the full schedule, training seeds 0 and 1 | 200 grid states, seed 2001 | Every arm's mean terminal cost, per-state differences, box-use counts and job timings (BASELINE_FIDELITY.md, Verdict; PROTOCOL.md, Development results) |

Checked again at 02:18 IST, before the seal (6,800 evaluation rows across the dev and smoke runs): no file under `results/` holds rows with a cohort seed (42, 75, 105, 122, 137, 203, 381, 411, 437, 479); every evaluation row in `results/dev/` has `state_seed` 2001.

## After the seal

| When (IST) | What | States | What was seen |
|---|---|---|---|
| 2026-12-01 02:27 to 02:42 | `results/extension/run-1`, the sealed cohort run (PROTOCOL.md, Unrun command): dfPO training seeds 10 to 14, S-TRPO 10 to 19, full schedules; seal PASS before and after | 2,000 grid states, the 10 cohort seeds | Everything the protocol scores: 80,000 evaluation rows, `summary.json` and the primary verdict (`results/extension/RUNS.md`) |

From 02:42 IST on, the cohort is seen. Any analysis of it that PROTOCOL.md did not register is exploratory and must be labelled so.
