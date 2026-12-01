# tools

`check_case_export.py` (standard library) rereads every value in a case record exported by the site's case bench and compares it with the named source row. Run from the package root:

```
python3 tools/check_case_export.py qa/exports/case-seed105-state3-dfPO_paper-vs-dfPO_env_clip.json
python3 tools/check_case_export.py <file> --selftest   # also plants 4 corruptions; each must be rejected
```

Exit 0 means every value matched.

`capture_tall_page.mjs` screenshots the built site at phone width and 250% text in 5,000 px segments (`qa/screenshots/phone-text-250-part-*.png`, index in `qa/tall-capture.json`), because a single full-page capture repeats the top of the page past row 16,384. It needs the toolkit's Playwright, so run it from the toolkit's QA folder:

```
cd <toolkit>/qa && node <package>/tools/capture_tall_page.mjs <package>
```

Exit 0 means the segments reach the bottom of the page and the page height did not change while they were taken.
