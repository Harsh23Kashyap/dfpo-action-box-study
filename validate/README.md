# validate

- `validate_extension.py`: separate validator, standard library only, no imports from `src/` or `scripts/`. Recomputes the verdict, D, A, intervals and counts from the raw rows and plants 10 corruptions that must each be rejected. Run: `python3 validate/validate_extension.py --run results/extension/run-1 --out <new file>`.
- `compare_rerun.py`: compares a rerun with run-1 row by row (same-machine rule: 1e-9). Run: `python3 validate/compare_rerun.py --rerun <dir> --out <new file>`.
- `audit_recheck.py`: the auditor's recomputation (stage 17 re-check), standard library only, exact t quantiles. Recomputes every claim number that comes from the raw rows, the receipts and the case bench file. Run: `python3 validate/audit_recheck.py --out <new file>`; its output on run-1 is `results/audit-recheck.json`.
- `audit_independent.py`: the third audit pass's recomputation from the run-1 rows only, standard library, t quantiles from the incomplete beta function, written without reading `audit_recheck.py`. Run: `python3 validate/audit_independent.py <package_dir> <out.json>`; its output on run-1 is `results/audit-independent.json`.
- `clean_rerun.sh`: the clean rerun as it ran (absolute paths of the original machine; edit `PKG`, `TOOLKIT` and `PY311` before using it elsewhere). It differs from what ran only in its header comment lines.

Never point `--out` at an existing result.
