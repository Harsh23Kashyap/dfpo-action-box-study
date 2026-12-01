# Substance

## What an expert learns

On the grid task, clipping dfPO's actions to the [-1, 1] box that bounds its Stable-Baselines3 baselines raises its terminal cost by 0.195 (95% interval 0.176 to 0.214, 5 training seeds), about a fifth of its 0.894 advantage over S-TRPO, while removing the released code's `rate * a` term, which Eq. (12) does not print, raises the cost by 0.903 to S-TRPO's level, so the trained policies depend on the action growth that term produces far more than on the part of it that leaves the box.

## Strongest objection

The "fifth" is measured against our own advantage, and our S-TRPO is weaker than the paper's. 5 of 10 retrained S-TRPO seed means lie above the 6.470 ± 0.40 band, so our A (0.894) is about 2.1 times the paper's 0.424. Against the paper's gap the same D is 0.459 of it (95% interval 0.414 to 0.505), and that interval includes the one half the hypothesis called "supported". The registered verdict uses our A, as PROTOCOL.md fixed before the run, and the paper-relative reading is reported beside it. Which setup difference raises S-TRPO's cost (training states disjoint from the test states, explicit seeds, CPU, pinned library versions) is not separated.

A second objection: clipping at evaluation a policy trained without the box measures how that policy copes with a limit it never saw. A dfPO trained under the box could recover part of the 0.195 or lose more. None was trained here, so D is the box's cost to these models, not to the method.

What would settle both: S-TRPO retrained on upstream's `default_rng(42)` training stream as a control for the level, and dfPO trained with the environment clipping its action. Neither has a command yet (FINDINGS.md, Unrun).

## Auditor verdict

Accept (stage 17, 2026-12-01 IST; third pass at 08:10 IST by an agent that did not build the package or write the earlier audits). Recomputed in this pass from the 80,000 raw rows with a new standard-library script and exact t quantiles (`validate/audit_independent.py`, `results/audit-independent.json`): D 0.195 (0.176 to 0.214), A 0.894 (0.805 to 0.983), 21.8% removed, verdict partial, and every other row-derived claim hold at the stated decimals; C3, C15 and C29 hold against the released code and the paper's Eq. (12) (AUDIT.md, Claims checked). The strongest objection above is real and sits next to the result: the share removed depends on an S-TRPO weaker than the paper's, and no dfPO was trained under the box. That limits what the package claims, not whether it is thin: the question was fixed before the test states existed, the verdict is a pre-registered "partial", and the extension measures something the paper does not report.
