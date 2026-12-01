# Website: dfPO held to its baselines' action box

A static site with two halves: the paper (what it set out to do, its method, what was reproduced and how close it came) and this study (the clipping test, its result and a case bench). Built locally; not deployed. Deployment is on hold until Harsh decides about a private note to Professor Bajaj (`sensitive_finding` in `../LOCAL_STATUS.json`).

## Build and check

```
npm ci                 # exact versions from package-lock.json
npm run build          # build/project_data.py, then tsc, then vite build into dist/
npm run check          # build/check_projection.py: every projected value against the raw rows
npm run preview        # serves dist/ on 127.0.0.1
```

`npm run claims` reruns `build/site_claims.py`, which writes claims C27 to C29 into `../claims.json` from the raw rows and regenerates `../CLAIMS.md`. Run it only if those rows or the saved example change.

QA, from the toolkit: `cd <toolkit>/qa && node qa.mjs <package>`. The last report is `../qa/qa-report.json`; earlier ones are in `../qa/history/`.

## Where the numbers come from

- Sentences on the page are the claims in `../claims.json`, written into the HTML at build time by the plugin in `vite.config.ts`; `build/check_projection.py` compares each one again after the build.
- `public/data.json` (claims, arm list, source hashes, the saved example's cost paths) and `public/cases.json` (2,000 states, 40 terminal costs each, rounded to 4 decimals) are written by `build/project_data.py`. It refuses to run unless `../results/extension-validation.json` passed, every input hash in it still matches, and `../results/rerun.json` matched.
- Axis ticks and the per-state values in the case bench are not claims; they come from those files.

## Export and its checker

The case bench downloads a JSON case record with the package version, `data_sha256`, `cases_sha256`, claim ids, every value with its source file and line, and the comparison. Check one from the package root:

```
python3 tools/check_case_export.py <file>              # exit 0 when every value matches its source row
python3 tools/check_case_export.py <file> --selftest   # also plants 4 corruptions; each must be rejected
```

## Base path

`vite.config.ts` reads `SITE_BASE` (default `./`, relative paths). Set it to the path the host serves the site under, for example `SITE_BASE=/dfpo-box/ npm run build`. The 404 page links back with the same base.

## Design

`UI-SPEC.md` (written before the code), `palette.json` (48 colour pairs, checked by `prt contrast`), `design-entry.json` (registry entry) and `UNSLOP_REVIEW.md` (screenshot review).
