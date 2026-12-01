# scripts

Run with `environment/.venv/bin/python` from the package root. Heavy runs go through `prt heavy` (see PROTOCOL.md, Unrun).

- `run_extension.py`: the sealed cohort run (5 dfPO and 10 S-TRPO seeds, 2,000 test states). Refuses to start without an intact seal, a passing development power file or with an existing `--out`.
- `run_dev.py`: the development run on seed 2001 (`results/dev/run-001`).
- `worker.py`, `runlib.py`: one training or scoring job per process, with receipts.
- `analyze.py`: the pre-specified verdict rule; writes `summary.json`. `dev_power.py`: the discriminating-power check.
- `preflight.py`: timing probes (`results/preflight.json`). `arm_means.py`: plain per-arm means of the summary cells (`results/arm-means.json`; not checked by the validator).

All but `arm_means.py` and `preflight.py` are sealed in `results/freeze.json`.
