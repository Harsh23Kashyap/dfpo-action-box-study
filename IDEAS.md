# Ideas for a follow-up check of dfPO

Each candidate is a question the released code leaves open (READ_COVERAGE.json, open_questions) that a CPU can answer on the grid or surface task.

## Candidates

1. Action-box parity (chosen). Hold dfPO to the declared action box [-1, 1] at the environment, as `predict()` holds every SB3 baseline, and measure how much of its grid advantage over S-TRPO remains. Add the Eq. (12) form with no `rate * a` term as a second arm. Cost: evaluation only, on the same trained models. Pattern: assumption ablation.
2. Deterministic baseline evaluation. Score each SB3 baseline with `deterministic=True` against the upstream default `deterministic=False` on the same models and states. Cheap, but it can only move baselines, and on grid S-TRPO is a Gaussian policy whose mean action is what training optimised. Kept as a secondary measure.
3. Training-seed replication. Train K seeds per method and compare the between-seed spread with the evaluation-seed std of Table 4 (0.083 for dfPO on grid); recompute the t-test on real seed-level means. Costs K full trainings per method; it becomes the clustering unit of the chosen design instead of a separate study.
4. Equal sample budget. dfPO uses 29,440 simulator steps and the baselines 100,000. Retraining the baselines at 29,440 steps would make the comparison stricter for dfPO. It favours the paper either way, so it is less informative per CPU minute.
5. Clean test split. Measure whether scoring on the seed-42 states, which are also the first 200 training starts, changes any method's cost compared with fresh states. The state distribution is continuous and every method shares the overlap, so I expect a tie; low value.
6. Loss and shaping fidelity. Algorithm 1 says smooth L1 and Section 4.2 says beta^(-t); the code uses L1 and gamma^(-2k). Two retraining ablations with no prediction about direction.
7. Surface margin. On surface the reported gap is 1.1% and the notebook's p is 0.089. A replication with training seeds could settle "comparable", but CrossQ costs 10 to 15 CPU minutes per seed here.

## Novelty check

Search on 2026-11-30 between 19:08 and 19:27 UTC: OpenAlex works citing the paper (`cites:W4395482993`, 7 results), three arXiv keyword searches (action clipping with evaluation: 0 results; Pontryagin with policy optimization and benchmark: 4 results, 1 relevant; action bounds with fair comparison: 0 results), and arXiv records for the evaluation-methodology papers below.

| Work | What it does | Does it already test action-box parity for dfPO? |
|---|---|---|
| GRL-SNAM, Ellendula, Wang, Nguyen, Bajaj, ICLR 2026, https://arxiv.org/abs/2601.00116 | Uses a "DfPO-style objective" for navigation and mapping | No; different tasks, no box comparison found in the text |
| Nguyen and Bajaj, "Stochastic differential policy optimization", 2025 workshop, https://openreview.net/forum?id=W2TVe58Rp2 | Later work by the same authors, cited by GRL-SNAM | Unknown: OpenReview returned HTTP 403 (challenge) and the paper was not read |
| Gu, Pan, Xiong, Chen, Hamiltonian Actor-Critic, 2026, https://arxiv.org/abs/2603.28971 | PMP-based model-based RL that optimises a Hamiltonian instead of a value function | Not on dfPO's tasks (abstract read only) |
| Fujita and Maeda, Clipped Action Policy Gradient, 2018, https://arxiv.org/abs/1802.07564 | Bias of policy-gradient estimates when sampled actions are clipped to bounds | It studies clipping during training, not whether two compared methods face the same bound |
| Engstrom et al., Implementation Matters in Deep Policy Gradients, 2020, https://arxiv.org/abs/2005.12729 | Code-level details outside the stated algorithm drive PPO and TRPO results | Same pattern as the undocumented `rate * a` term; not about dfPO |
| Henderson et al., Deep Reinforcement Learning that Matters, 2018, https://arxiv.org/abs/1709.06560 | Seeds and implementations change rankings | Motivates candidate 3 |
| Colas, Sigaud and Oudeyer, How Many Random Seeds?, 2018, https://arxiv.org/abs/1806.08295 | Power analysis for seed-based comparisons | Informs the seed count in PROTOCOL.md |
| Agarwal et al., Deep RL at the Edge of the Statistical Precipice, 2021, https://arxiv.org/abs/2108.13264 | Interval estimates across runs | Informs the analysis plan |
| Patterson et al., Empirical Design in Reinforcement Learning, 2023, https://arxiv.org/abs/2304.01315 | Guidance on fair empirical comparisons | General guidance only |

Result: 6 of the 7 citing works have Bajaj as an author and none re-runs the dfPO benchmarks. I found no work that holds a learned Hamiltonian-flow policy to its baselines' action box. The idea is new as a check of this paper; holding compared methods to equal action limits is standard practice, so the contribution is the measurement, not the principle.

## Chosen hypothesis

Mechanism: on grid, dfPO's carried action grows by a factor 1.2 per step because of the `rate * a` term (rate 20, dt 0.01) and leaves the [-1, 1] box late in each trajectory, so dfPO moves the state in ways no SB3 baseline can.

- If that is the reason for its advantage, then dfPO held to the box at the environment (`env_clip`: the simulator receives clip(a, -1, 1), the policy keeps its own a) loses at least half of its advantage over S-TRPO on the same trained models and states.
- If it is not the reason, `env_clip` and unclipped dfPO tie within the equivalence margin fixed in PROTOCOL.md, and both still beat S-TRPO.
- A result between the two is reported as the retained fraction of the advantage with its interval.

The development run (`results/dev/run-001`) decides whether the question can be asked at all: our unclipped dfPO must beat S-TRPO on the development slice, and its actions must leave the box on a measurable share of trajectories. If either fails, the design changes before the seal and the reason goes into PROTOCOL.md.
