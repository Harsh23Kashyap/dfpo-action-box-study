# Extension runs

One entry per run directory. A run directory is write-once: `scripts/run_extension.py` refuses an existing one and refuses to start unless `prt check-seal` is clean, each worker creates its output exclusively, and each worker call leaves a gzip receipt (`prt.integrity.run_with_receipt`). Progress is appended to `progress.jsonl` in the run directory.

## run-1

- Command: PROTOCOL.md, Unrun, run as written through `prt heavy`. Queue and exit log: `results/logs/extension-run-1.log`.
- Seal: `python3 -m prt check-seal` printed PASS at 02:21:50 IST before queueing and again at 02:45:58 IST after the run. `freeze.json` sealed_at 2026-12-01T02:20:03+0530.
- Times, 2026-12-01 IST: queued 02:23:03; first job started 02:27:27; runner exited 0 at 02:42:34. Queue wait about 4.4 minutes, wall time 15.1 minutes.
- Jobs: 30 of 30 exited 0 (5 dfPO and 10 S-TRPO trainings, 15 scoring jobs), 0 timed out, 0 with stderr output. 30 receipts in `receipts/`, 60 progress events (30 start, 30 end). Failures list in `summary.json`: empty.
- Rows: 80,000 in `eval/` (5 dfPO files x 4 arms x 2,000 states, 10 S-TRPO files x 2 arms x 2,000 states); every file has one row per arm and state.
- Output hashes: `MANIFEST.sha256` (68 files, written after the run with `python3 -m prt manifest`, checked with `python3 -m prt verify`: PASS) has sha256 b62bd808a616aaeaafb1cdd8df812ce93c17437364e019c835e330ce1c09eef7; `summary.json` has sha256 1473cb127c2437e1c377ac54d67967ec2bcfd0bf555a038c927747c080d50dd4.
- Cost: receipts sum to 3,152 s (52.5 CPU minutes) against the 40 CPU minutes estimated in PROTOCOL.md, Costs. dfPO training took 373.5 to 456.6 s per seed (310 and 311 s in the development run), S-TRPO training 33.7 to 49.3 s, scoring 33.2 to 42.4 s per dfPO model and 22.3 to 33.6 s per S-TRPO model. Another package's heavy job held the second `prt heavy` slot when checked at 02:31 IST, so the machine was shared during training.
- Amendments: none. No job failed, so nothing was rerun.

Primary result, by the rule in PROTOCOL.md, Primary endpoint (`summary.json`, key `primary`): verdict **partial**.
- D, the cost of holding dfPO to the box at the environment (`env_clip` minus `paper`, mean over 5 dfPO seeds of the mean over 2,000 states): 0.195, 95% t-interval 0.176 to 0.214.
- A, dfPO's advantage over S-TRPO as released (10 S-TRPO seed means minus 5 dfPO `paper` seed means): 0.894, Welch 95% interval 0.805 to 0.983.
- Rule 1: the lower bound of A is above 0, so the question can be asked. Rule 2 ("supported") needs D >= 0.5 x A = 0.447; D is 0.195, so the hypothesis's target is missed. Rule 3 ("refuted") needs the D interval inside [-0.05, 0.05]; it is not. Rule 4 applies: the lower bound of D is above 0 and D < 0.5 x A.
- D is 21.8% of A; the retained share (A - D) / A is 0.782. Held to the box, dfPO still beats S-TRPO by 0.699 (Welch 95% interval 0.612 to 0.787).
- Discordant states (box changes the terminal cost): 1,948, 1,928, 1,952, 1,935 and 1,945 of 2,000 for dfPO seeds 10 to 14, above the floor of 100.
- Precision against the registered projections: D half-width 0.019 (projected 0.028, needed under 0.05); A half-width 0.089 (projected 0.186, needed under A / 2).

These are `actual local execution` numbers from one run. They are not yet validated (stage 10) or rerun (stage 11).
