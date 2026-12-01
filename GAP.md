# Gap: what the dfPO paper shows and what is left to test

Paper: Minh Nguyen and Chandrajit Bajaj, "A Differential and Pointwise Control Approach to Reinforcement Learning", NeurIPS 2025, arXiv 2404.15617v4. Code: mpnguyen2/dfPO at 9dc65e7 (MIT).

## Demonstrated

- Method. dfPO learns a score function g by regression on simulator scores, stage by stage, and acts with the operator G = Id + dt * S * grad g (Eq. 12), a discretized Hamiltonian flow in x = (s, p). For the regularized reward used in the experiments the adjoint p equals the action.
- Theory. Pointwise convergence of the learned operator (Theorem 3.2) under Lipschitz assumptions and a continuous initial-state density; O(eps^-6) episodes per stage when h - g is weakly convex and linearly bounded (Corollary 3.4); regret O(K^(5/6)) in that case (Corollary 3.6).
- Experiments. Three simulators: surface modeling, grid-based modeling, molecular dynamics. Twelve Stable-Baselines3 baselines (six algorithms, standard and reshaped reward), 100,000 training steps each on surface and grid. Metric: terminal cost F after 20 steps, mean over 200 test initial states. Grid results (Table 1, page 8): dfPO 6.06 against 6.48 for the best baseline, S-TRPO. Table 4 (page 21), 10 evaluation seeds: dfPO 6.046 ± 0.083 against S-TRPO 6.470 ± 0.098, a gap of 0.424 (6.6%). Surface: 6.296 ± 0.048 against CrossQ 6.365 ± 0.030 (1.1%), called "comparable" in Appendix C.2.
- Assumptions in the setup: one trained model per method; the 10 seeds of Table 4 change only the test initial states; the declared action space of both tasks is the box [-1, 1] per coordinate (`envs/grid.py` line 22, `envs/surface.py` line 27).

## Reproducible here

- Grid and surface simulators run on this CPU at 0.08 and 0.16 ms per step (`results/preflight.json`). The released dfPO schedule (357,184 gradient steps, 29,440 simulator steps) is estimated at about 5 minutes per training seed on grid; S-TRPO at about 40 seconds and DDPG at about 4 to 5 minutes per 100,000-step run. CrossQ and TQC extrapolate to 10 to 15 minutes each.
- The training and evaluation loops are restated line for line from train.py and test.py; the simulators, policy, memory and network code run unchanged.
- Not reproducible: the molecular task (PyRosetta is not on PyPI and carries the Rosetta Software License) and the released trained models (Dropbox, no license, pickle files).

## Weakness

The main one is an action-box asymmetry in the comparison.

- Every SB3 baseline is held to the declared box: `predict()` clips or squashes actions into [-1, 1], so the state moves at most dt = 0.01 per coordinate per step.
- dfPO is not. `policy.py` line 24 returns a + dt * (rate * a - grad g(s)) and `test.py` line 29 passes it to `env.step` unclipped. The `rate * a` term is not in Eq. (12). With rate 20 on grid (params.csv), the carried action is multiplied by 1.2 every step before the gradient term, so a component can grow up to 1.2^19, about 32-fold, within one 20-step trajectory.
- Figure 1(b) fits this reading: the dfPO grid curve stays flat until about t = 0.6 and then drops, as growing late actions would make it.
- A pipeline check with a dfPO model trained for 0.2% of its gradient steps (development states only) left the box on 200 of 200 trajectories; removing the rate term raised its terminal cost from 5.67 to 6.78. This is a smoke check, not a result.

If the reported grid advantage depends on steps the baselines are not allowed to take, the comparison measures action authority as well as the learned score function.

Other gaps, smaller or already favourable to the paper:
- Training-seed variance is not measured: one model per method (benchmarks_run.py line 66).
- The significance test draws 10 normal samples from the reported mean and std (analysis.ipynb cell 4), not from stored per-seed values.
- Baselines are scored with sampled actions: `predict(obs)` with the SB3 default `deterministic=False` (confirmed in the pinned stable-baselines3 2.9.2 signature).
- Train-test overlap: the environment's generator is `default_rng(42)` at construction, so the first 200 training initial states are the 200 seed-42 test states of Table 1.
- dfPO trains on 29,440 simulator steps (counted in `results/dev/smoke-001`), against 100,000 for each baseline. This favours the baselines.

## Prior work

- The paper ablates baseline hyperparameters (Tables 2 and 5) but not dfPO's own components, and it does not discuss action bounds for dfPO.
- Later work by the authors: GRL-SNAM (arXiv 2601.00116) uses a "DfPO-style objective" for navigation; "Stochastic differential policy optimization" (OpenReview W2TVe58Rp2, a 2025 workshop paper cited by GRL-SNAM) could not be read here because OpenReview returned an HTTP 403 challenge.
- OpenAlex lists 7 works citing the paper (checked 2026-11-30); 6 of the 7 have Bajaj as an author and none re-runs the dfPO benchmarks.
- The RL evaluation literature (IDEAS.md, Novelty check) covers seeds, statistics and action clipping during training. I found no study that holds a Hamiltonian-flow policy to the same action box as its baselines.

## Outcomes

Measured on the sealed cohort with the closest baseline, S-TRPO, as the control (thresholds fixed in PROTOCOL.md):
- Useful, mechanism supported: holding dfPO to the box at the environment removes at least half of its advantage over S-TRPO. The reported grid margin then depends on action authority.
- Useful, mechanism refuted: clipped and unclipped dfPO tie within the equivalence margin and both beat S-TRPO. That strengthens the paper's claim, because dfPO then wins inside the same box.
- Partial: the clipped advantage lands between those two bands; reported as a fraction with its interval.
- Inconclusive: the interval is wider than the margin, or our unclipped dfPO does not beat S-TRPO, in which case the mechanism question cannot be asked at this scale.
