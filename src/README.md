# src

- `dfpo_upstream/`: 11 files of mpnguyen2/dfPO at commit 9dc65e7 (MIT, `LICENSE.md`), vendored unchanged except one removed commented-out block in `memory.py`. Hashes and the change are in `VENDORED.md`.
- `study/core.py`: the training and test loops of upstream `train.py` and `test.py`, restated so the runners can call them with explicit seeds and the four evaluation arms (`paper`, `env_clip`, `proj_clip`, `rate0`). `tests/test_core.py` checks the rollout against upstream `test_model_through_vals` to 1e-12.

Both are sealed in `results/freeze.json`; do not edit them. Use them through `scripts/` with the virtual environment from `environment/` (`uv sync --frozen --python python3.11`).
