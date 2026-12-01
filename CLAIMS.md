# Claims

Every sentence and number meant for the site or the email, with its evidence. `claims.json` holds the same claims in machine form; the text below is generated from it, so the two agree word for word. Numbers are rounded to 3 decimals from the unrounded values at the evidence pointers; differences of rounded numbers can be off by 0.001 (C11: 6.872 minus 6.172 shows as 0.700, the unrounded difference is 0.699).

Evidence pointers: `file#/json/pointer` for JSON, `file#Heading` for Markdown sections, `file#Ln` for a line of code. `results/arm-means.json` holds per-arm means of the `summary.json` seed cells, computed by `scripts/arm_means.py` for these claims; the validator did not check that file, but each mean is a plain average of 5 or 10 validated cell values.

## Rules for using these claims

- `sensitive_finding` is set in LOCAL_STATUS.json. C12, C13, C14 and C15 compare this study with the paper's numbers or printed equation. They go in the methods and limits part of the site and never in a headline, a page title or the email's opening line. Hold deployment until Harsh decides whether to tell Professor Bajaj privately first.
- A headline may use C5, C7, C8, C9 or C11. Any sentence that uses C7 or C9 keeps the comparison with S-TRPO (C8 or C11) on the same screen.
- A limit stays next to the claim it limits: C15 keeps its last sentence, C20 keeps its last sentence, and C24 appears on any page that shows C7.
- Labels follow PACKAGE_STANDARD.md, Evidence labels. `clean rerun` here means the validator passed on the run's rows and the same-machine rerun reproduced them bit for bit; it does not mean `fresh reproduced`.
- C27, C28 and C29 were added by the site stage from the raw rows and the code (`website/build/site_claims.py`): C27 is the saved example, C28 describes the case bench data, C29 describes the grid task. They are not headline claims.

## Claims

### C1

The metric is the paper's: the cost F after the last of 20 steps, averaged over the test states. Lower is better.

- Label: `locally frozen`
- Evidence: `BASELINE_FIDELITY.md#Reported`; `PROTOCOL.md#Primary endpoint`
- Display values: 20

### C2

This study retrained the released dfPO code (mpnguyen2/dfPO, commit 9dc65e7, MIT license) from Nguyen and Bajaj's NeurIPS 2025 paper (arXiv 2404.15617v4) with 5 new training seeds and scored it on the paper's 2,000 grid test states, 200 for each of the 10 evaluation seeds in its Table 4.

- Label: `clean rerun`
- Evidence: `SOURCES.md#Chosen paper and its code`; `PROTOCOL.md#Evaluation cohort`; `results/extension/run-1/config.json#/cohort_seeds`; `results/extension/run-1/config.json#/dfpo_seeds`; `results/rerun.json#/matched`
- Display values: 2025, 2404, 5, 2,000, 200, 10, 4

### C3

In the released code the grid policy step is a + dt * (rate * a minus grad g) with rate 20 and dt 0.01 (policy.py line 24 and params.csv), which multiplies the carried action by 1.2 per step before the gradient term. The rate * a term is not in the paper's Eq. (12). In the runs here, that action left the [-1, 1] box on 9,860 of 10,000 test trajectories (5 seeds x 2,000 states).

- Label: `clean rerun`
- Evidence: `src/dfpo_upstream/policy.py#L24`; `src/dfpo_upstream/params.csv`; `GAP.md#Weakness`; `results/extension-validation.json#/recomputed/paper_inside_box_states`; `results/rerun.json#/details/rows/rows_bitwise_equal`
- Display values: 20, 0.01, 24, 1.2, 12, 1, 9,860, 10,000, 5, 2,000

### C4

S-TRPO, the closest baseline in the paper, acts through Stable-Baselines3's predict(), which clips every action into the box: none of its 40,000 scored trajectories left [-1, 1].

- Label: `separately implemented local validation`
- Evidence: `GAP.md#Weakness`; `PROTOCOL.md#Control`; `results/extension-validation.json#/checks/12/detail`
- Display values: 40,000, 1

### C5

The question: how much of dfPO's grid advantage over S-TRPO remains when the environment clips dfPO's action to the same box?

- Label: `locally frozen`
- Evidence: `PROTOCOL.md#Question`; `results/freeze.json#/sealed_at`
- Display values: none

### C6

Before any test state was generated, the protocol, the code, the tests, the lockfile and the development results (25 files) were sealed by sha256, with 5 dfPO and 10 S-TRPO training seeds, 4 dfPO evaluation arms on the same trained models and the verdict rule fixed.

- Label: `locally frozen`
- Evidence: `results/freeze.json#/files`; `results/exposure-ledger.md#After the seal`; `PROTOCOL.md#Methods`; `PROTOCOL.md#Primary endpoint`
- Display values: 25, 5, 10, 4

### C7

Clipping dfPO's action at the environment raised its mean terminal cost by 0.195 (95% interval 0.176 to 0.214, over 5 training seeds).

- Label: `clean rerun`
- Evidence: `results/extension/run-1/summary.json#/primary/D`; `results/extension/run-1/summary.json#/primary/D_ci95`; `results/extension-validation.json#/recomputed/D`; `results/extension-validation.json#/recomputed/D_ci95`; `results/rerun.json#/details/primary_abs_differences/D`
- Display values: 0.195, 95%, 0.176, 0.214, 5

### C8

Without clipping, dfPO's mean terminal cost was 0.894 below S-TRPO's (Welch 95% interval 0.805 to 0.983; 5 dfPO seeds against 10 S-TRPO seeds).

- Label: `clean rerun`
- Evidence: `results/extension/run-1/summary.json#/primary/A`; `results/extension/run-1/summary.json#/primary/A_ci95`; `results/extension-validation.json#/recomputed/A`; `results/extension-validation.json#/recomputed/A_ci95`; `results/rerun.json#/details/primary_abs_differences/A`
- Display values: 0.894, 95%, 0.805, 0.983, 5, 10

### C9

Clipping therefore removed 21.8% of dfPO's advantage and left 78.2% of it.

- Label: `clean rerun`
- Evidence: `results/extension/run-1/summary.json#/primary/retained_share`; `results/extension-validation.json#/recomputed/retained_share`
- Display values: 21.8%, 78.2%

### C10

By the rule fixed before the run the verdict is partial: the hypothesis needed clipping to remove at least half of the advantage (0.447), and a tie needed the whole interval within 0.05 of zero.

- Label: `clean rerun`
- Evidence: `PROTOCOL.md#Primary endpoint`; `results/extension/run-1/summary.json#/primary/verdict`; `results/extension-validation.json#/recomputed/verdict`; `results/rerun.json#/details/verdicts`
- Display values: 0.447, 0.05

### C11

Clipped, dfPO's mean terminal cost (6.172) was still 0.699 below S-TRPO's (6.872), Welch 95% interval 0.612 to 0.787.

- Label: `clean rerun`
- Evidence: `results/extension/run-1/summary.json#/secondary/retained_advantage_vs_strpo`; `results/arm-means.json#/arms/dfPO:env_clip/mean_of_seed_means`; `results/arm-means.json#/arms/S-TRPO:default/mean_of_seed_means`
- Display values: 6.172, 0.699, 6.872, 95%, 0.612, 0.787

### C12

Measured against the gap the paper reports (0.424, Table 4) instead of the one measured here, the clipping effect is 0.459 of that gap (95% interval 0.414 to 0.505), an interval that reaches one half.

- Label: `clean rerun`
- Evidence: `results/extension/run-1/summary.json#/secondary/D_over_paper_A`; `results/extension-validation.json#/recomputed/D_over_paper_A`; `BASELINE_FIDELITY.md#Reported`
- Display values: 0.424, 4, 0.459, 95%, 0.414, 0.505

### C13

On the same states the 5 retrained dfPO seed means (5.915 to 6.037) all fall within 0.30 of the paper's 6.046, while 5 of the 10 retrained S-TRPO seed means fall within 0.40 of the paper's 6.470 and the other 5 lie above that band (6.894 to 7.026).

- Label: `clean rerun`
- Evidence: `BASELINE_FIDELITY.md#Verdict`; `results/extension-validation.json#/recomputed/dfpo_fidelity_within_band`; `results/extension-validation.json#/recomputed/strpo_fidelity_within_band`; `results/extension/run-1/summary.json#/secondary/strpo_fidelity/seed_means`; `results/arm-means.json#/arms/dfPO:paper/min_seed_mean`; `results/arm-means.json#/arms/dfPO:paper/max_seed_mean`
- Display values: 5, 5.915, 6.037, 0.30, 6.046, 10, 0.40, 6.470, 6.894, 7.026

### C14

The setups differ in ways that could move S-TRPO's cost: here the training states come from a stream disjoint from the test states (upstream's first 200 training states are its seed-42 test states), and this study used explicit seeds, a laptop CPU and pinned library versions. It does not separate which of these, if any, explains the higher S-TRPO cost.

- Label: `locally frozen`
- Evidence: `PROTOCOL.md#Evaluation cohort`; `BASELINE_FIDELITY.md#Ours`; `BASELINE_FIDELITY.md#Verdict`; `environment/uv.lock`
- Display values: 200

### C15

Removing the rate * a term at evaluation raised dfPO's cost by 0.903 (95% interval 0.851 to 0.956) to 6.881. The models were trained with the term, so this does not test training under Eq. (12) as printed.

- Label: `clean rerun`
- Evidence: `results/extension/run-1/summary.json#/secondary/rate0_minus_paper`; `results/arm-means.json#/arms/dfPO:rate0/mean_of_seed_means`; `PROTOCOL.md#Methods`
- Display values: 0.903, 95%, 0.851, 0.956, 6.881, 12

### C16

Clipping the action the policy carries forward, as well as the one the simulator receives, gave the same terminal cost as clipping only at the simulator on 9,997 of 10,000 trajectories.

- Label: `clean rerun`
- Evidence: `results/extension-validation.json#/recomputed/proj_clip_equals_env_clip`; `results/extension/run-1/summary.json#/secondary/proj_clip_minus_paper`
- Display values: 9,997, 10,000

### C17

Scoring S-TRPO with deterministic actions instead of the upstream default lowered its cost by 0.152 (95% interval 0.101 to 0.202), so the size of dfPO's advantage depends on how the baseline is scored.

- Label: `clean rerun`
- Evidence: `results/extension/run-1/summary.json#/secondary/strpo_deterministic_minus_default`
- Display values: 0.152, 95%, 0.101, 0.202

### C18

The clipping effect stayed between 0.174 and 0.231 on each of the 10 sets of 200 test states.

- Label: `clean rerun`
- Evidence: `results/extension-validation.json#/recomputed/D_per_cohort_seed`
- Display values: 0.174, 0.231, 10, 200

### C19

Clipping changed the terminal cost on 1,928 to 1,952 of the 2,000 states for each dfPO seed.

- Label: `clean rerun`
- Evidence: `results/extension/run-1/summary.json#/primary/binding_states_per_seed`; `results/extension-validation.json#/recomputed/discordant_states_per_seed`
- Display values: 1,928, 1,952, 2,000

### C20

A validator written separately from the analysis code recomputed the verdict, both effects and their intervals from the 80,000 raw rows, passed 21 of 21 checks and rejected 10 of 10 planted corruptions. It was written by the same model family as the analysis code, so it is a separate implementation, not an independent replication.

- Label: `separately implemented local validation`
- Evidence: `results/extension-validation.json#/passed`; `results/extension-validation.json#/checks`; `results/extension-validation.json#/corruption_tests`; `validate/validate_extension.py`
- Display values: 80,000, 21, 10

### C21

A clean rerun on the same machine reproduced all 80,000 rows bit for bit and the same verdict. Its new environment was built from the lockfile without the uv cache, and the run itself had the network off.

- Label: `clean rerun`
- Evidence: `results/rerun.json#/matched`; `results/rerun.json#/details/rows/rows_bitwise_equal`; `results/rerun.json#/details/verdicts`; `results/rerun.json#/environment`
- Display values: 80,000

### C22

The sealed run took 52.5 CPU minutes and 15.1 minutes of wall time on a laptop CPU, with no GPU.

- Label: `actual local execution`
- Evidence: `results/extension/RUNS.md#run-1`; `results/extension/run-1/receipts`
- Display values: 52.5, 15.1

### C23

The test states were not generated before the seal. They have now been seen, so any new analysis of them is exploratory.

- Label: `locally frozen`
- Evidence: `results/exposure-ledger.md#After the seal`
- Display values: none

### C24

Limits: the grid task only; dfPO was clipped at evaluation but never trained under the box; one S-TRPO configuration, the upstream one; and both runs used one machine and one lockfile, so nothing here has been reproduced on a second machine.

- Label: `unrun`
- Evidence: `PROTOCOL.md#Unrun`; `results/rerun.json#/environment`
- Display values: none

### C25

Not run: the surface and molecular tasks, DDPG and the other baselines of the paper's Table 1, and a dfPO trained under the box.

- Label: `unrun`
- Evidence: `PROTOCOL.md#Unrun`
- Display values: 1

### C26

S-TRPO trained on 100,352 simulator steps per seed against dfPO's 29,440, about 3.4 times as many.

- Label: `actual local execution`
- Evidence: `PROTOCOL.md#Control`; `BASELINE_FIDELITY.md#Verdict`; `GAP.md#Weakness`
- Display values: 100,352, 29,440, 3.4

### C27

Saved example, picked by position and not by outcome: the first test state (evaluation seed 42, state 0) starts at cost 6.932. Averaged over training seeds, it ends at 5.769 for dfPO as released, 5.931 for dfPO clipped to the box and 6.609 for S-TRPO. Across the 5 dfPO seeds, the carried action peaked at 3.21 to 6.10, against the box bound of 1.

- Label: `clean rerun`
- Evidence: `results/extension/run-1/eval/dfPO-s10.jsonl#L1`; `results/extension/run-1/eval/dfPO-s10.jsonl#L2001`; `results/extension/run-1/eval/S-TRPO-s10.jsonl#L1`; `results/extension-validation.json#/passed`; `results/rerun.json#/matched`; `website/build/site_claims.py`
- Display values: 42, 0, 6.932, 5.769, 5.931, 6.609, 5, 3.21, 6.10, 1

### C28

The case bench holds all 2,000 test states: for each, the starting cost and the terminal cost of every arm and training seed (40 values), rounded to 4 decimals from the 80,000 validated rows. Its export names the source row of every value, and tools/check_case_export.py compares each one with those rows.

- Label: `locally QA checked`
- Evidence: `website/build/project_data.py`; `website/build/check_projection.py`; `tools/check_case_export.py`; `results/extension-validation.json#/passed`; `results/rerun.json#/details/rows/rows_bitwise_equal`
- Display values: 2,000, 40, 4, 80,000

### C29

On the grid task a state is 64 values on an 8 by 8 grid. A bicubic spline fitted to them is cut at zero into a shape, and the cost F is the shape's perimeter divided by the square root of its area. Each step adds 0.01 times the action to every value, and the declared action box is [-1, 1] for each of the 64 values.

- Label: `locally frozen`
- Evidence: `src/dfpo_upstream/envs/grid.py`; `GAP.md#Demonstrated`
- Display values: 64, 8, 8, 0.01, 1, 64
