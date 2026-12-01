# Unslop review

Method: Unslop by Damir Sokolovsky (CC BY 4.0, commit 620163e), SKILL.md and references/signs.md, applied to the QA screenshots in `../qa/screenshots/` (crops used for this review are in `../qa/review/`). The direction is the five lines in UI-SPEC.md. The site was built from that spec, so this was a polish pass on a designed screen, not a rescue of a template.

## QA runs and review rounds

QA runs (`node qa.mjs`), oldest first; the first six reports are in `../qa/history/`:

| Run | Passed | Failed | What failed |
|---|---|---|---|
| 1 | 39 | 2 | phone at 250% text: a long unbroken string made the three statements wider than the screen; desktop Lighthouse: layout shift 0.0999 against 0.05, from the two web fonts arriving late |
| 2 | 40 | 1 | phone at 250% text: the arm selects were wider than the screen |
| 3 | 39 | 2 | phone at 250% text: chart labels ran past the figure edge; mobile Lighthouse performance 82, because the largest text block was timed after the 577 KB case file had started loading |
| 4 | 41 | 0 | |
| 5 | 41 | 0 | |
| 6 (after VERIFICATION.md, Website quality) | 41 | 2 | tablet at 200% and phone at 250% text: the runner's new narrow-column check (not in runs 1 to 5) flagged the visually hidden status line "Saved results loaded", which is 1 px wide by design |
| 7 (final, `../qa/qa-report.json`) | 43 | 0 | |

Fixes for those failures: grid columns may shrink below their longest word and long words wrap; selects fill their field instead of their longest option; chart labels follow the reader's text size but are capped at 1/24 of the figure width; the two fonts are self-hosted, preloaded and use `font-display: optional`; the plot's height is reserved before the data arrives; the data fetch starts after the page's load event. Layout shift is 0 and performance 100 on both Lighthouse presets in runs 4 and 5.

Screenshot review rounds: round 1 on the screenshots of run 2, round 2 on those of run 4, round 3 on those of run 5 (crops in `../qa/review/`, files ending in `-2` and `-3` for rounds 2 and 3).

## Signs found and what changed

Round 1 (screenshots of run 2):

1. Layout, dead band: on desktop the left column ended under the verdict while the finding ran about 170 px lower. The C24 limits sentence moved into that column, so the limit also sits on the same screen as C7, as CLAIMS.md asks.
2. Layout, too many actions in one place: the primary action shared a row with Play, Pause, Reset and a status word. Playback moved to its own quiet row under the plot; Pause is disabled unless playing; the side column keeps one primary action and one secondary toggle.
3. Components, chart noise: the ten thin S-TRPO seed lines inherited the dashed style of the S-TRPO mean, so the plot read as hatching. Seed lines are now solid at low opacity; only the mean lines carry the dash pattern.
4. Components, crowded strip: row labels in the bench's dot strip sat on top of the first dots. Rows are taller and the dots sit lower.
5. Copy, a statement that did not say what it was about: "Extended and measured" showed only the sealing sentence (C6). A plain sentence now says what was measured before C6.
6. Charts, axis label collision: "Cost F" sat on the first data point. The label moved into a top margin and now reads "Cost F, lower is better".
7. Type, number alignment: the terminal cost column was right-aligned under a left-aligned header. The header now aligns right too.

Round 2 (screenshots of run 4):

8. Copy, unexplained term: a first-time reader met "the box" without a definition. One sentence under the question now says what the box is and that the baselines are held to it while released dfPO is not.
9. Copy, insider shorthand: "carried action" appeared in the gauge captions without a gloss. The caption now says that dfPO carries its action from one step to the next.
10. Spacing: two paragraphs in "Extended and measured" had no gap between them. They now have the 8 px paragraph gap used elsewhere in that block.
11. Type at 250% text: the phone h1 broke "baselines'" at the apostrophe. It now hyphenates.

Round 4 (screenshots of run 7, after VERIFICATION.md, Website quality; crops `../qa/review/fix-*.png`):

12. Charts, clipped label: with all five arms shown at 1440 px, the end label "S-TRPO, deterministic scoring" was cut to "S-TRPO, deterministic scori", because the right margin was a fixed 13 times the label size. `pathPlot` now measures the end labels in the page's font and sizes the margin to the longest one; if that would leave the lines under a quarter of the figure, it drops the end labels and the key under the chart names the arms. The label reads in full in `step-show-the-other-arms.png` and `step-play-and-pause-the-steps.png`; the three-arm charts at desktop, tablet and 200% text look as before (`fix-check-*-before.png` and `-after.png`).
13. Copy: C21 now says the new environment was built without the uv cache and that only the run had the network off (AUDIT.md, finding 1); checked in `desktop-expanded.png` (`fix-check-desktop-expanded-c21.png`).
14. Status line: after a successful load the hidden status line now empties instead of keeping "Saved results loaded"; the readout under the chart, a polite live region, announces the loaded values. This cleared the two run 6 failures.
15. Phone at 250% text, the lower 5,366 px that `phone-text-250.png` repeats from row 16,384 on: seen in the five segments `phone-text-250-part-1.png` to `-part-5.png` (`../tools/capture_tall_page.mjs`, `../qa/tall-capture.json`) and in `fix-p250-lower-1.png` to `-5.png`. Below the bench gauge there is a band of about 170 px with nothing in it at this text size, because `.gauge` reserves 6.5em of height and the gauge drawing is far shorter; not changed in this pass, which fixed only the verification items. A one-line fix is `#bench-gauge { min-height: 0; }`: the bench controls stay hidden until the data arrives, so this reserve prevents no layout shift.

## Checklist (Unslop, end of SKILL.md)

- Direction written and followed: yes (UI-SPEC.md, Direction).
- 4 px spacing scale, equal things equal: yes; controls 40 px, panel padding 24 (16 on phones).
- Icons, labels and numbers aligned: yes; numbers use tabular figures; the only marks are the bracket glyph, at one size, and the disclosure chevron.
- One tinted neutral ramp, three text roles, one accent: yes; 48 of 48 declared pairs pass `prt contrast`.
- No hue gradients, gradient text, glows, coloured shadows or blobs: none used.
- No emoji: none.
- Type: Archivo and Literata, weights 400, 500 and 600 (h1 only), sentence case, no italic, no negative tracking on small text.
- Right to left: not applicable (English only).
- No exclamation marks, no trailing periods on labels and buttons, no greeting headline, no unverified claims: yes; every sentence with a number is a claim from claims.json.
- Numbers in one format: costs to 3 decimals in prose and summaries, 4 decimals only in the source-row table and the export, where the column header says so.
- Nested radii: panels 16 (12 on phones), controls and chips 8, the error box 12. No element sits in a panel's corner, so no inner radius has to follow an outer one.
- Table row states: header, value and keyboard focus are distinct; rows are not selectable, so there is no selection state.
- Buttons share the control radius: yes.
- First screen has a real visual: yes, the saved example plot, which starts on the first screen and runs past the fold.
- No looping or bouncy motion; one easing curve; no animated layout properties: yes; playback is user-started and finite.
- Template check: the screen names its own nouns (dfPO, S-TRPO, the [-1, 1] box, cost F, the 20 steps) and its signature, the bracket gauge, only makes sense for this study.

## Not changed, as suggestions

- A per-step cost path for every state in the bench would need about 1.7 million values (2,000 states, 40 seed-arm cells, 21 steps); the bench shows a dot strip of terminal costs instead, and the path plot is kept for the saved example. A lazily loaded file per evaluation seed would make the path view possible.
- The strip chart could label each dot with its training seed on hover; the source-row table carries that information today.
