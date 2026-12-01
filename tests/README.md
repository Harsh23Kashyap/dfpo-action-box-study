# tests

`test_core.py` and `test_runners.py`, 23 tests: the rollout matches upstream to 1e-12, the arms behave as specified, the runner refuses unsafe starts. Run from the package root after building the environment:

```
environment/.venv/bin/python -m pytest -q tests
```

Expected: 23 passed. Both files are sealed in `results/freeze.json`.
