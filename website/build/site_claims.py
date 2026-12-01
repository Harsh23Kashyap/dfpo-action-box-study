"""Add the site's three claims (C27 to C29) to claims.json from the raw rows, then regenerate CLAIMS.md.

C27 is the saved example: the first test state (evaluation seed 42, state 0), picked by position, not by outcome.
Running it again rewrites the same three claims, so it is safe to repeat.
"""
import json
import os
import re
import statistics

PKG = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EVAL = os.path.join(PKG, "results", "extension", "run-1", "eval")
# Same pattern as the toolkit's claims scanner, so display values match what the site gate reads.
NUMBER = re.compile(r"(?<![\w.#-])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(%)?(?![\w-])")
SAVED_SEED, SAVED_INDEX = 42, 0
SITE_IDS = ("C27", "C28", "C29")
RULE_LINE = ("- C27, C28 and C29 were added by the site stage from the raw rows and the code "
             "(`website/build/site_claims.py`): C27 is the saved example, C28 describes the case bench data, "
             "C29 describes the grid task. They are not headline claims.\n")


def rows_for(method, seeds, variant):
    out = []
    for s in seeds:
        with open(os.path.join(EVAL, f"{method}-s{s}.jsonl")) as f:
            for line in f:
                r = json.loads(line)
                if r["variant"] == variant and r["state_seed"] == SAVED_SEED and r["state_index"] == SAVED_INDEX:
                    out.append(r)
    assert len(out) == len(seeds), (method, variant, len(out))
    return out


def display_values(text):
    return [m.group(0) for m in NUMBER.finditer(text)]


def site_claims():
    cfg = json.load(open(os.path.join(PKG, "results", "extension", "run-1", "config.json")))
    paper = rows_for("dfPO", cfg["dfpo_seeds"], "paper")
    clip = rows_for("dfPO", cfg["dfpo_seeds"], "env_clip")
    strpo = rows_for("S-TRPO", cfg["strpo_seeds"], "default")
    inits = {r["initial_cost"] for r in paper + clip + strpo}
    assert len(inits) == 1
    mean = lambda rs: statistics.fmean(r["terminal_cost"] for r in rs)
    peaks = [r["max_abs_action"] for r in paper]
    c27 = (f"Saved example, picked by position and not by outcome: the first test state (evaluation seed {SAVED_SEED}, "
           f"state {SAVED_INDEX}) starts at cost {inits.pop():.3f}. Averaged over training seeds, it ends at {mean(paper):.3f} "
           f"for dfPO as released, {mean(clip):.3f} for dfPO clipped to the box and {mean(strpo):.3f} for S-TRPO. "
           f"Across the {len(paper)} dfPO seeds, the carried action peaked at {min(peaks):.2f} to {max(peaks):.2f}, "
           f"against the box bound of 1.")
    c28 = ("The case bench holds all 2,000 test states: for each, the starting cost and the terminal cost of every arm and "
           "training seed (40 values), rounded to 4 decimals from the 80,000 validated rows. Its export names the source "
           "row of every value, and tools/check_case_export.py compares each one with those rows.")
    c29 = ("On the grid task a state is 64 values on an 8 by 8 grid. A bicubic spline fitted to them is cut at zero into a "
           "shape, and the cost F is the shape's perimeter divided by the square root of its area. Each step adds 0.01 "
           "times the action to every value, and the declared action box is [-1, 1] for each of the 64 values.")
    lines = {"paper": 1, "env_clip": 2001, "strpo": 1}
    return [
        {"id": "C27", "text": c27, "label": "clean rerun",
         "evidence": [f"results/extension/run-1/eval/dfPO-s10.jsonl#L{lines['paper']}",
                      f"results/extension/run-1/eval/dfPO-s10.jsonl#L{lines['env_clip']}",
                      f"results/extension/run-1/eval/S-TRPO-s10.jsonl#L{lines['strpo']}",
                      "results/extension-validation.json#/passed", "results/rerun.json#/matched",
                      "website/build/site_claims.py"],
         "display_values": display_values(c27)},
        {"id": "C28", "text": c28, "label": "locally QA checked",
         "evidence": ["website/build/project_data.py", "website/build/check_projection.py", "tools/check_case_export.py",
                      "results/extension-validation.json#/passed", "results/rerun.json#/details/rows/rows_bitwise_equal"],
         "display_values": display_values(c28)},
        {"id": "C29", "text": c29, "label": "locally frozen",
         "evidence": ["src/dfpo_upstream/envs/grid.py", "GAP.md#Demonstrated"],
         "display_values": display_values(c29)},
    ]


def claims_md(claims, head):
    def fmt(c):
        ev = "; ".join(f"`{e}`" for e in c["evidence"])
        dv = ", ".join(c["display_values"]) if c["display_values"] else "none"
        return f"\n### {c['id']}\n\n{c['text']}\n\n- Label: `{c['label']}`\n- Evidence: {ev}\n- Display values: {dv}\n"
    return head + "".join(fmt(c) for c in claims)


def main():
    path = os.path.join(PKG, "claims.json")
    doc = json.load(open(path))
    doc["claims"] = [c for c in doc["claims"] if c["id"] not in SITE_IDS] + site_claims()
    with open(path, "w") as f:
        f.write(json.dumps(doc, indent=1) + "\n")
    md_path = os.path.join(PKG, "CLAIMS.md")
    head = open(md_path).read().split("## Claims\n", 1)[0]
    if RULE_LINE not in head:
        head = head.rstrip("\n") + "\n" + RULE_LINE + "\n"
    with open(md_path, "w") as f:
        f.write(claims_md(doc["claims"], head + "## Claims\n"))
    for c in doc["claims"][-3:]:
        print(c["id"], c["display_values"])


if __name__ == "__main__":
    main()
