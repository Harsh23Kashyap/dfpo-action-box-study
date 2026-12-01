# Paper selection: Chandrajit Bajaj, The University of Texas at Austin

Checked 2026-11-30 (UTC). Candidates are papers from 2023 on with Bajaj as an author. Sources: the CVC lab publication list (https://cvc-lab.github.io/publications/), arXiv metadata and PDFs, and the GitHub API for the CVC-Lab organization (49 repositories listed) and the first authors' repositories. The professor did not name a paper in the records checked, so the two papers already on the shortlist (candidates 1 and 2) were considered first.

Feasibility gate, six checks: authorship (Bajaj on the PDF with a UT Austin affiliation), access (open PDF), artifact (code exists and has a license file I read), data (public or generated), compute fit (CPU-only Apple laptop, free pip tools), scale (a reduced run where the effect can still show). Card preferences applied: primary experiment under about an hour on CPU, pip code, public data; no compile-from-source toolchains; no wall-clock timing studies.

Substance scores are my assessment: scientific value (30), centrality to Bajaj's current work (25), headroom for a useful follow-up check (20), scale invariance (15), application and fit (10).

## Summary

| # | Paper | Gate | Score /100 |
|---|---|---|---|
| 1 | A Differential and Pointwise Control Approach to Reinforcement Learning (NeurIPS 2025) | pass, with the molecular task excluded | 86 |
| 2 | Self-Balancing, Memory Efficient, Dynamic Metric Space Data Maintenance, for Rapid Multi-Kernel Estimation (ECML PKDD 2025) | fail: no code license; timing study | 66 |
| 3 | Motion Code (arXiv 2024) | fail: no code license; data link expires monthly | 76 |
| 4 | Learning Generalized Hamiltonian Dynamics with Stability from Noisy Trajectory Data (arXiv 2025) | fail: no code license | 71 |
| 5 | PHAST (arXiv 2026) | fail: code not released | 75 |
| 6 | Scalable Robust Bayesian Co-Clustering with Compositional ELBOs (arXiv 2025) | fail: no code found | 64 |
| 7 | When Descent Is Too Stable (arXiv 2026) | fail: no code found | 69 |
| 8 | GRL-SNAM (ICLR 2026) | fail: no code license; GPU training | 68 |
| 9 | Learning Material-Aware Hamiltonian Risk Fields for Safe Navigation (arXiv 2026) | fail: no code found; 4.8 GPU-hours | 60 |
| 10 | QC-PHAST Search (arXiv 2026) | fail: linked repository not found | 57 |

## 1. A Differential and Pointwise Control Approach to Reinforcement Learning (chosen)

- Venue and year: NeurIPS 2025 (page 1 footer of arXiv v4; NeurIPS 2025 poster page https://neurips.cc/virtual/2025/poster/115206). arXiv 2404.15617v4, 2026-02-05.
- Authors: Minh Nguyen (University of Texas at Austin), Chandrajit Bajaj (University of Texas at Austin; his email is printed on page 1). Bajaj is author 2 of 2, the senior author.
- Open access: https://arxiv.org/abs/2404.15617v4 (arXiv non-exclusive distribution license, so the PDF stays private).
- Code: https://github.com/mpnguyen2/dfPO, commit 9dc65e7d253bd99abe48f3bdff5268b50a40dbff. LICENSE.md read: MIT, "Copyright (c) 2024". The lab fork cvc-lab/dpo_latest is also MIT.
- Data: none to download. The surface and grid tasks are simulators in the repo (`envs/surface.py`, `envs/grid.py`). The molecular task needs PyRosetta 2023.12, which is not on PyPI (the PyPI JSON API returns 404 for `pyrosetta`; the separate `pyrosetta-installer` 0.1.2 declares the "Rosetta Software License" and downloads the wheel from PyRosetta.org), so that task is excluded. Trained models sit in a Dropbox folder with no license stated; they stay private if used.
- Gate: authorship pass; access pass; artifact pass (MIT, pip requirements); data pass for 2 of 3 tasks; compute fit plausible but not yet measured (the paper ran on one A100 and Table 7 lists 0.3 to 2.0 training hours per algorithm and task; models are 0.06 to 6.45 MB); scale: surface task first, dfPO against its closest baselines (CrossQ, TRPO, TQC in Table 4), before any wider run.
- Scores: value 26, centrality 23, headroom 17, scale invariance 12, fit 8. Total 86.

## 2. Self-Balancing, Memory Efficient, Dynamic Metric Space Data Maintenance, for Rapid Multi-Kernel Estimation

- Venue and year: ECML PKDD, Sep 2025 (lab publication list). arXiv 2504.18003v1, 2025-04-25.
- Authors: Aditya S Ellendula, Chandrajit Bajaj (University of Texas at Austin; his email is printed on page 1). Bajaj is author 2 of 2.
- Open access: https://arxiv.org/abs/2504.18003v1.
- Code: https://github.com/CVC-Lab/Dynamic-Octree has no LICENSE file (root: README.md, main.py, objects.py, output.txt; GitHub API license field null). Usable only in private.
- Data: the four applications are described in the paper; not checked further.
- Gate: fails the artifact check for public use, and the headline results are speed claims (for example "5.3x faster updates" in the introduction), which is the wall-clock timing study the card says to avoid.
- Scores: value 20, centrality 18, headroom 12, scale invariance 8, fit 8. Total 66.

## 3. Motion Code: Robust Time Series Classification and Forecasting via Sparse Variational Multi-Stochastic Processes Learning

- Venue and year: arXiv 2402.14081v3, 2024-11-25 (listed as arXiv on the lab page).
- Authors: Chandrajit Bajaj (University of Texas at Austin), Minh Nguyen (University of Texas at Austin). Bajaj is author 1 of 2.
- Code: https://github.com/mpnguyen2/motion_code, commit 2e1bc8e774a9ab716f71953758b0e515c59f98fb. No LICENSE file in the tree.
- Data: 12 UCR archive datasets plus audio and Parkinson data. The README hosts the data on a password-protected transfer link that "is expired every month". The paper says access to the original Parkinson data must be applied for.
- Gate: artifact fails for public use; data access is fragile. Compute: paper used an A100.
- Scores: value 20, centrality 22, headroom 15, scale invariance 12, fit 7. Total 76.

## 4. Learning Generalized Hamiltonian Dynamics with Stability from Noisy Trajectory Data

- Venue and year: arXiv 2509.07280v1, 2025-09-08.
- Authors: Luke McLennan, Yi Wang, Ryan Farell, Minh Nguyen, Chandrajit Bajaj (all University of Texas at Austin; Bajaj at the Oden Institute and Computer Science). Bajaj is author 5 of 5.
- Code: https://github.com/CVC-Lab/HamiltonianLearning (linked in the paper) has no LICENSE file.
- Data: synthetic trajectories generated by the code.
- Gate: artifact fails for public use. Compute: the paper reports an NVIDIA Grace CPU with an H200 GPU.
- Scores: value 19, centrality 21, headroom 14, scale invariance 11, fit 6. Total 71.

## 5. PHAST: Port-Hamiltonian Architecture for Structured Temporal Dynamics Forecasting

- Venue and year: arXiv 2602.17998v1, 2026-02-20, 50 pages.
- Authors: Shubham Bhardwaj (University of Texas at Austin and Mihawk.ai), Chandrajit Bajaj (University of Texas at Austin). Bajaj is author 2 of 2.
- Code: the paper says "Code to reproduce our experiments will be released." No repository found in the CVC-Lab list.
- Data: thirteen synthetic position-only benchmarks.
- Gate: artifact fails. Compute would fit (the paper runs on CPU), but a 50-page method would have to be rebuilt from the text.
- Scores: value 20, centrality 21, headroom 15, scale invariance 13, fit 6. Total 75.

## 6. Scalable Robust Bayesian Co-Clustering with Compositional ELBOs

- Venue and year: arXiv 2504.04079v2, 2025-04-08.
- Authors: Ashwin Vinod, Chandrajit Bajaj (The University of Texas at Austin). Bajaj is author 2 of 2.
- Code: none linked in the paper; none in the CVC-Lab repository list.
- Data: image and text datasets plus the PPMI clinical dataset, whose access terms I did not check in this stage.
- Gate: artifact fails.
- Scores: value 18, centrality 17, headroom 13, scale invariance 10, fit 6. Total 64.

## 7. When Descent Is Too Stable: Event-Triggered Hamiltonian Learning to Optimize

- Venue and year: arXiv 2605.06868v1, 2026-05-07.
- Authors: Yi Wang (Oden Institute), Chandrajit Bajaj (Oden Institute and Department of Computer Science, The University of Texas at Austin). Bajaj is author 2 of 2.
- Code: none linked; none in the CVC-Lab list.
- Gate: artifact fails. Compute: training on one NVIDIA A100.
- Scores: value 18, centrality 21, headroom 13, scale invariance 11, fit 6. Total 69.

## 8. GRL-SNAM: Geometric Reinforcement Learning with Path Differential Hamiltonians for Simultaneous Navigation and Mapping in Unknown Environments

- Venue and year: ICLR 2026 (lab publication list). arXiv 2601.00116v1, 2025-12-31.
- Authors: Aditya Sai Ellendula, Yi Wang, Minh Nguyen, Chandrajit Bajaj (University of Texas at Austin). Bajaj is author 4 of 4.
- Code: https://github.com/CVC-Lab/GRL-SNAM has no LICENSE file at the root (its pyproject.toml was not checked for a license field).
- Gate: artifact fails for public use. Compute: one NVIDIA A100 with 40 GB.
- Scores: value 22, centrality 20, headroom 12, scale invariance 8, fit 6. Total 68.

## 9. Learning Material-Aware Hamiltonian Risk Fields for Safe Navigation

- Venue and year: arXiv 2605.07038v1, 2026-05-07.
- Authors: Aditya Sai Ellendula, Yi Wang, Chandrajit Bajaj (University of Texas at Austin). Bajaj is author 3 of 3.
- Code: none linked; none in the CVC-Lab list.
- Gate: artifact fails; compute fails (the paper reports 4.8 total A100 GPU-hours for two policies).
- Scores: value 17, centrality 19, headroom 12, scale invariance 7, fit 5. Total 60.

## 10. QC-PHAST Search: Classical-Quantum Query Benchmarks for Finite-Pool Rare-Regime Discovery

- Venue and year: arXiv 2607.21995v1, 2026-07-24, 72 pages.
- Authors: Harsh Milind Tirhekar, Chandrajit Bajaj (The University of Texas at Austin). Bajaj is author 2 of 2.
- Code: the paper links https://github.com/CVC-Lab/QC-PHAST-ML; the GitHub API returned "Not Found" on 2026-11-30. A related repository, QC-PHAST-ML-Interactive, has no license.
- Gate: artifact fails.
- Scores: value 15, centrality 19, headroom 10, scale invariance 8, fit 5. Total 57.

## Why the winner won

Candidate 1 is the only paper of the ten that passes all six checks. It is peer reviewed at NeurIPS 2025, Bajaj is the senior author, and it matches the research focus his Oden page states (control of dynamical processes, reinforcement learning). Its code is MIT licensed and installs from pip, and two of its three tasks are self-contained simulators with no data download. The surface task has a 16-dimensional state, 20 steps per episode and a 100,000-step training budget per algorithm, which is small enough to try on a CPU before scaling down further.

The released code also leaves concrete, checkable questions about how the comparison was run (READ_COVERAGE.json lists them). That gives a follow-up study headroom without new data.

Limits on this choice: the CPU time is not measured yet (the FEASIBILITY stage measures it); the molecular-dynamics task, where the paper reports its largest margin (53.34 against 68.20 for DDPG), is out of scope because it needs PyRosetta; and the released trained models have no stated license.
