"""Write public/data.json and public/cases.json from validated results only.

Fails if a validation did not pass, if any input changed after it, or if the eval rows are not in the
order the site uses to point at a source row (variant, then evaluation seed, then state index).
"""
import hashlib
import json
import os

PKG = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PUBLIC = os.path.join(os.path.dirname(__file__), "..", "public")
RUN = "results/extension/run-1"
SCALE = 10000  # terminal and starting costs are stored as integers of 1e-4
PEAK_SCALE = 100  # peak |a| as integers of 0.01
SAVED_SEED, SAVED_INDEX = 42, 0
ARMS = [
    # id, method, variant, label, held to the box
    ("dfPO:paper", "dfPO", "paper", "dfPO as released", False),
    ("dfPO:env_clip", "dfPO", "env_clip", "dfPO clipped to the box", True),
    ("dfPO:proj_clip", "dfPO", "proj_clip", "dfPO clipped, carried action clipped too", True),
    ("dfPO:rate0", "dfPO", "rate0", "dfPO without the rate term", False),
    ("S-TRPO:default", "S-TRPO", "default", "S-TRPO, upstream scoring", True),
    ("S-TRPO:deterministic", "S-TRPO", "deterministic", "S-TRPO, deterministic scoring", True),
]
VARIANTS = {"dfPO": ["paper", "env_clip", "proj_clip", "rate0"], "S-TRPO": ["default", "deterministic"]}


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def check_validations():
    names = sorted(f for f in os.listdir(os.path.join(PKG, "results")) if f.endswith("-validation.json"))
    assert names, "no validation results"
    for name in names:
        rec = json.load(open(os.path.join(PKG, "results", name)))
        assert rec["passed"] is True, f"{name} did not pass"
        for rel, digest in rec["inputs"].items():
            assert sha256(os.path.join(PKG, rel)) == digest, f"{rel} changed after {name}"
    rerun = json.load(open(os.path.join(PKG, "results", "rerun.json")))
    assert rerun["matched"] is True, "clean rerun did not match"
    return names


def load_rows(cfg):
    """rows[(method, variant)][train_seed] is the list of rows in file order."""
    rows, sources = {}, {}
    seeds = {"dfPO": cfg["dfpo_seeds"], "S-TRPO": cfg["strpo_seeds"]}
    n = cfg["states_per_seed"]
    for method, variants in VARIANTS.items():
        for s in seeds[method]:
            rel = f"{RUN}/eval/{method}-s{s}.jsonl"
            sources[rel] = sha256(os.path.join(PKG, rel))
            with open(os.path.join(PKG, rel)) as f:
                lines = [json.loads(line) for line in f]
            assert len(lines) == len(variants) * len(cfg["cohort_seeds"]) * n, rel
            for i, r in enumerate(lines):
                v, rest = divmod(i, len(cfg["cohort_seeds"]) * n)
                k, idx = divmod(rest, n)
                expect = (method, variants[v], cfg["cohort_seeds"][k], idx, s)
                got = (r["method"], r["variant"], r["state_seed"], r["state_index"], r["train_seed"])
                assert got == expect, f"{rel} line {i + 1}: {got} != {expect}"
                rows.setdefault((method, variants[v]), {}).setdefault(s, []).append(r)
    return rows, sources, seeds


def build():
    validations = check_validations()
    cfg = json.load(open(os.path.join(PKG, RUN, "config.json")))
    rows, sources, seeds = load_rows(cfg)
    n_states = len(cfg["cohort_seeds"]) * cfg["states_per_seed"]
    arms, offset = [], 0
    for arm_id, method, variant, label, boxed in ARMS:
        arms.append({"id": arm_id, "method": method, "variant": variant, "label": label, "boxed": boxed,
                     "seeds": seeds[method], "offset": offset, "variant_index": VARIANTS[method].index(variant)})
        offset += len(seeds[method])
    init, term, peak, outside = [], [], [], []
    paper = rows[("dfPO", "paper")]
    for i in range(n_states):
        starts = {rows[(a["method"], a["variant"])][s][i]["initial_cost"] for a in arms for s in a["seeds"]}
        assert len(starts) == 1, f"state {i} has {len(starts)} starting costs"
        init.append(round(starts.pop() * SCALE))
        term.append([round(rows[(a["method"], a["variant"])][s][i]["terminal_cost"] * SCALE) for a in arms for s in a["seeds"]])
        peak.append([round(paper[s][i]["max_abs_action"] * PEAK_SCALE) for s in seeds["dfPO"]])
        counts = [paper[s][i]["exceed_frac"] * 1280 for s in seeds["dfPO"]]
        assert all(abs(c - round(c)) < 1e-9 for c in counts)
        outside.append([round(c) for c in counts])
    cases = {"schema": 1, "scale": SCALE, "peak_scale": PEAK_SCALE, "init": init, "term": term, "peak": peak, "outside": outside}
    k = cfg["cohort_seeds"].index(SAVED_SEED) * cfg["states_per_seed"] + SAVED_INDEX
    example = {
        "seed": SAVED_SEED, "index": SAVED_INDEX, "state": k,
        "paths": {a["id"]: [[round(c, 6) for c in rows[(a["method"], a["variant"])][s][k]["costs"]] for s in a["seeds"]] for a in arms},
        "peaks": [round(paper[s][k]["max_abs_action"], 4) for s in seeds["dfPO"]],
    }
    os.makedirs(PUBLIC, exist_ok=True)
    cases_body = json.dumps(cases, separators=(",", ":"))
    with open(os.path.join(PUBLIC, "cases.json"), "w") as f:
        f.write(cases_body)
    claims = json.load(open(os.path.join(PKG, "claims.json")))["claims"]
    data = {
        "schema": 1, "package_version": "1.0.0",
        "claims": [{k2: c[k2] for k2 in ("id", "text", "display_values")} for c in claims],
        "arms": arms, "cohort_seeds": cfg["cohort_seeds"], "states_per_seed": cfg["states_per_seed"],
        "steps": len(example["paths"]["dfPO:paper"][0]) - 1, "action_entries": 1280,
        "cases_file": "cases.json", "cases_sha256": hashlib.sha256(cases_body.encode()).hexdigest(),
        "sources": sources, "run": RUN,
        "validations": {name: sha256(os.path.join(PKG, "results", name)) for name in validations},
        "manifest_sha256": sha256(os.path.join(PKG, RUN, "MANIFEST.sha256")),
        "example": example,
    }
    body = json.dumps(data, sort_keys=True)
    data["data_sha256"] = hashlib.sha256(body.encode()).hexdigest()
    with open(os.path.join(PUBLIC, "data.json"), "w") as f:
        json.dump(data, f, indent=1)
    return data, cases


def main():
    data, cases = build()
    print("wrote public/data.json", data["data_sha256"][:12], "and public/cases.json,", len(cases["term"]), "states")


if __name__ == "__main__":
    main()
