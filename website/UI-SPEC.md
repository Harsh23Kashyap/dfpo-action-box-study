# UI spec: dfPO held to its baselines' action box

Written before any site code. The research object decides the look: one grid-task test state, its cost F traced over 20 steps, and the [-1, 1] action box that the baselines respect and released dfPO does not.

## Audience and job

- Readers: Professor Bajaj and his co-author first, then RL researchers who read results closely. They know the paper; they do not know this study.
- Job of the page: in one screen, say what was asked, what was found with its interval and denominator, and what the control shows; then let a reader open any of the 2,000 test states, compare arms on it, and export a record that a script checks against the raw rows.
- Two halves, kept apart: the paper (what it set out to do, the method in plain terms, what we reproduced and how close we came) and our work (the clipping test, its result, the case bench).
- Rules from CLAIMS.md: headline numbers only from C5, C7, C8, C9 and C11; C7 and C9 sit on the same screen as C8 or C11; C24 on the page; C12 to C15 only in the methods and limits part. Deployment is on hold (sensitive finding), so the site is built and checked locally only.

## Direction (Unslop five lines)

- Product: an independent check of how much of dfPO's grid advantage over S-TRPO depends on actions outside the box the baselines are held to.
- Character: exact, patient, plotted.
- World: an engineer's plot sheet. Cool paper, graphite ink, one blue ink for the box and for the arm held to it.
- Moments: the cost-path plot of the saved test state (first screen) and the same plot in the case bench.
- Signature: the bracket gauge. The box is drawn as a pair of square brackets around a pale band on an |a| scale, and the carried action's peak is a tick past the right bracket. Arms held to the box carry the same small bracket mark in their labels. Nowhere else.

## Type pairing

- Archivo (variable, OFL-1.1, @fontsource-variable/archivo 5.3.0): headings, labels, controls and every figure, with tabular numerals.
- Literata (variable, OFL-1.1, @fontsource-variable/literata 5.3.0): paragraphs. The paper half reads like a paper; the bench reads like an instrument.
- Weights 400 and 500, 600 only for the h1. Sentence case everywhere. No uppercase tracked labels, no italic for emphasis, no mono data labels.
- Scale in rem (16 px root): 0.8125 caption, 0.875 small, 1 body (Literata 1.0625 for reading), 1.25 card title, 1.5625 section heading, 2.5 h1 desktop and 2 phone. Line height 1.6 body, 1.15 headings. Reading measure 68ch.

## Palette with contrast

Measured by `python3 -m prt contrast website/palette.json` (48 pairs, all pass).

| Role | Light | Dark | Lowest ratio measured |
|---|---|---|---|
| Paper (page) | #f4f5f6 | #14171b | |
| Surface (bench, figures) | #ffffff | #1b1f24 | |
| Primary text | #1c2127 | #e6e9ec | 13.59 |
| Secondary text | #454e58 | #bcc3ca | 7.75 |
| Muted text | #5b646e | #9ea7b0 | 5.51 |
| Accent: box, clipped dfPO, links, primary button | #1f5fa8 | #84b2ea | 5.9 |
| Text on accent | #ffffff | #14171b | 6.44 |
| S-TRPO line | #6b737c | #9ea7b0 | 4.4 |
| Optional arm lines | #7a828b | #7f8994 | 3.57 |
| Control border | #767f88 | #7d8792 | 3.73 |
| Error text | #9b2c1e | #f0a08f | 6.94 |

The accent is used for: the clipped-dfPO line, the box brackets and band, links, the primary button and the focus ring. Nothing else. Hairline rules (#dfe2e5 light, #2c323a dark) are decorative and carry no information.

## Spacing

4 px grid. Tokens 4, 8, 12, 16, 24, 32, 48, 64. Page edges 24 (phone 16), card padding 24, gaps inside a group 8 to 12, between groups 24 to 32, between sections 48 to 64. Controls 40 px tall; radius 8 on controls, 12 on panels, nested radius = outer minus padding.

## Layout archetype

Headline and finding over a full-width plotted saved case, then a case bench. Desktop first screen: a site line, the h1 and the question on the left 7 columns; the finding (C7, C8, C9) and the control (C11) on the right 5; under both, the saved example plot across the full width, starting low enough that it runs past the fold. One primary action (Open the case bench) and one secondary (Play the 20 steps) sit with the plot. Phone: everything stacks in reading order; the plot keeps its labels at 11 px or more.

Below the first screen: three short statements (replicated, extended and measured, what the application does), then disclosures: case bench (open by default), what the paper did, what we reproduced and how close we came, the clipping test as registered, methods and limits, evidence and checks, sources and licenses.

## Signature visualisation

Cost-path plot: x is the step (0 to 20), y is the paper's cost F (lower is better). One line per arm, averaged over its training seeds, with each training seed as a thin line behind it. dfPO as released in graphite (solid), dfPO clipped to the box in the accent (solid, bracket mark), S-TRPO in grey (long dash); the two optional arms (rate term removed, S-TRPO deterministic) are off by default and dotted. Lines are labelled at their right end, so colour is never the only cue. Next to it, the bracket gauge for the same state. The bench reuses both for whatever state is selected and adds a dot strip of per-seed terminal costs for the two arms being compared.

## Control states

- Buttons and selects: rest, hover (surface step, inside `@media (hover: hover)`), focus-visible (3 px accent ring, 2 px offset), active (tiny scale-down), disabled (muted text, no pointer).
- Arm chips are toggle buttons with `aria-pressed`.
- Data: loading (`aria-busy` status line), error with an explanation and a Retry button, ready (`data-ready` on `#app`). Storage denied or corrupt: preferences fall back to defaults.
- Export: a status line confirms the file name after download.

## Motion

No entrance motion. One user-started playback: Play moves a step cursor from 0 to 20 across the saved plot in 20 ticks of 250 ms, then stops. Pause and Reset are always available. Hidden tab pauses it. Under `prefers-reduced-motion` the play controls are hidden and the plot shows all 20 steps at once. Transitions name their properties (color, background-color, border-color, transform), 120 ms, one ease-out curve.

## Copy tone

Plain and specific. Claim sentences appear verbatim from claims.json; no number appears that is not in a claim, except axis ticks and the per-state values in the bench, which come from the 80,000 validated rows (C28) and are compared back by `build/check_projection.py`. Headlines and labels have no trailing periods. No hype, no exclamation marks, no em or en dashes.

## References used

1. Unslop by Damir Sokolovsky (CC BY 4.0, commit 620163e), SKILL.md and references/signs.md: one bright element (the plot) over quiet chrome, one accent per chart, sentence case, no stat-card decoration, and the screenshot audit in UNSLOP_REVIEW.md.
2. The /ui skill's design-lead method, banned palette and five default looks: the token plan above, and the choice of cool paper with blue ink instead of cream, serif and terracotta, or near-black with one acid accent.
3. Figure 1(b) of the paper (grid cost over time): the main plot uses the same axes, cost against time step, so a reader can hold it next to the paper's figure.
4. `envs/grid.py` in the released code (action box `Box(-1, 1)` per value, step `state += 0.01 * action`): the gauge's bracket band at exactly |a| = 1.
5. The WCAG 2.2 contrast thresholds as implemented by `prt contrast` (4.5 for text, 3 for large text and lines): every colour pair above is measured, not judged from a screenshot.

The /ui skill's floating toolbar and in-page editor are for self-contained HTML drafts; they are left out because this is a static site under the package standard, and they would add controls a reader does not need.

## As built (added after the build; the sections above are unchanged)

- The case bench does not reuse the cost-path plot. Per-step costs for every state would be about 1.7 million values (2,000 states, 40 seed-arm cells, 21 steps), so the bench shows a dot strip of the 2 compared arms' terminal costs per training seed, the bracket gauge and a source-row table; the path plot stays with the saved example.
- Playback controls sit in their own row under the plot, not with the primary action (UNSLOP_REVIEW.md, sign 2).
- Fonts are the Latin subsets only, self-hosted, preloaded and set to `font-display: optional`, after the first QA run measured a layout shift of 0.0999 from late fonts.
- Data loads after the page's load event, so the reading text never waits on the 577 KB case file.
- Claim ids (C1 to C29) appear in small muted text after each claim sentence, so a reader can find the evidence pointers in claims.json.
