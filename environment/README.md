# Environment setup on a fresh machine

Needs: macOS or Linux, Python 3.11, uv (https://docs.astral.sh/uv/), about 1 GB of disk. No GPU, no Docker, no accounts.

```
cd environment
uv sync --frozen --python python3.11
.venv/bin/python -c "import torch, stable_baselines3, sb3_contrib, gymnasium, shapely, cv2; print(torch.__version__)"
```

`uv sync --frozen` installs exactly the versions in `uv.lock` (torch 2.15.0, stable-baselines3 2.9.2, sb3-contrib 2.9.2, gymnasium 1.4.0 and their dependencies, 51 packages) and fails rather than re-resolving if `pyproject.toml` and the lock disagree. On Linux, uv picks the Linux wheels recorded in the lock; the results in this package were produced on macOS arm64.

Run the tests from the package root:

```
environment/.venv/bin/python -m pytest -q tests
```

Run experiments without credentials or network, through the toolkit's heavy-job gate when it is available:

```
cd <root>/toolkit && python3 -m prt heavy -- /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
  /usr/bin/env -i HOME=/tmp PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
  <pkg>/environment/.venv/bin/python <pkg>/scripts/<runner>.py ...
```

`sandbox-exec` is macOS only; on Linux drop it and keep `env -i`. The runners import `prt.integrity` from `../../toolkit` relative to the package, or from the path in `PRT_TOOLKIT`.
