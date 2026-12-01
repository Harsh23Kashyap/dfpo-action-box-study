# dfPO held to its baselines' action box (grid task)

An independent study of "A Differential and Pointwise Control Approach to Reinforcement Learning" (Minh Nguyen and Chandrajit Bajaj, NeurIPS 2025, arXiv 2404.15617v4); not affiliated with or endorsed by its authors. Built by Harsh Kashyap.

## The question

The paper's Stable-Baselines3 baselines act inside the declared action box [-1, 1]. In the released dfPO code (mpnguyen2/dfPO, commit 9dc65e7, MIT) the grid policy step is a + dt * (rate * a minus grad g) with rate 20 and dt 0.01, and the carried action left the box on 9,860 of 10,000 test trajectories here. How much of dfPO's grid advantage over S-TRPO remains when the environment clips dfPO's action to the same box?

## The finding

- Clipping dfPO's action at the environment raised its mean terminal cost by 0.195 (95% interval 0.176 to 0.214, over 5 training seeds).
- Without clipping, dfPO's mean terminal cost was 0.894 below S-TRPO's (Welch 95% interval 0.805 to 0.983; 5 dfPO seeds against 10 S-TRPO seeds). Clipping therefore removed 21.8% of the advantage.
- Control: clipped, dfPO's mean terminal cost (6.172) was still 0.699 below S-TRPO's (6.872), Welch 95% interval 0.612 to 0.787.
- Verdict by the rule sealed before the run: partial. The hypothesis needed clipping to remove at least half of the advantage (0.447), and a tie needed the whole interval within 0.05 of zero.

Metric, as in the paper: the cost F after the last of 20 steps, averaged over the paper's 2,000 grid test states (10 evaluation seeds of 200). Lower is better.

## What was reproduced, extended and built

- Reproduced: dfPO and S-TRPO retrained from the released code with new seeds on a laptop CPU. dfPO's 5 seed means fall within 0.30 of the paper's 6.046; 5 of 10 S-TRPO seed means fall within 0.40 of the paper's 6.470 and the other 5 lie above that band.
- Extended and measured: four dfPO evaluation arms on the same trained models (as released, clipped at the environment, clipped in the policy too, `rate * a` removed), under a protocol sealed by sha256 before any test state was generated.
- Built: a static site with the paper's method and this study's result, and a case bench over all 2,000 test states whose exported records a checker compares with the raw rows.

## Run it

Needs Python 3.11, uv, Node.js and npm. No GPU.

```
cd environment && uv sync --frozen --python python3.11 && cd ..
environment/.venv/bin/python -m pytest -q tests                     # 23 passed
python3 validate/validate_extension.py --run results/extension/run-1 --out check-validation.json
python3 tools/check_case_export.py qa/exports/case-seed105-state3-dfPO_paper-vs-dfPO_env_clip.json --selftest
cd website && npm ci && npm run build && npm run check && npm run preview
```

The sealed cohort run and the clean rerun commands are in `PROTOCOL.md` (Unrun) and `validate/clean_rerun.sh`. A full run takes about 50 CPU minutes and 15 minutes of wall time with 4 workers.

## Evidence labels

The primary result is `separately implemented local validation` and `clean rerun` (same machine, same lockfile). It is not `fresh reproduced`. The site is `locally QA checked` and `awaiting deployment`.

## Limits

- The grid task only; dfPO was clipped at evaluation but never trained under the box; one S-TRPO configuration, the upstream one; both runs used one machine and one lockfile.
- The S-TRPO level differs from the paper's on half the seeds, so the size of the advantage here is larger than the paper's 0.424. The setups differ (training states disjoint from the test states, explicit seeds, CPU, pinned versions); which difference explains it is not separated.
- The validator was written by the same model family as the analysis code: a separate implementation, not an independent replication.
- Not run: the surface and molecular tasks, the other baselines of the paper's Table 1, and a dfPO trained under the box.

Full detail: `FINDINGS.md`, `CLAIMS.md`, `PROTOCOL.md`, `BASELINE_FIDELITY.md`.

## Licenses and credits

Code written for this study: MIT (`LICENSE`). Vendored dfPO: MIT, Copyright (c) 2024 (`src/dfpo_upstream/LICENSE.md`). Fonts, build tools and Python dependencies: `THIRD_PARTY_NOTICES.md`. Data and its sources: `DATA_AND_LICENSES.md`.
