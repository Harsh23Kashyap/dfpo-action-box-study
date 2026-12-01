"""Compare every field in dist/data.json and dist/cases.json back to claims.json and the raw eval rows.

Reads the rows itself instead of importing project_data.py, so a mistake in the projection is not repeated here.
Exit 1 on any difference.
"""
import hashlib
import html
import json
import os
import re
import sys

PKG = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DIST = os.path.join(os.path.dirname(__file__), "..", "dist")
FOOTER = ["Built by Harsh Kashyap.", "not affiliated with or endorsed by its authors."]


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    problems = []
    data = json.load(open(os.path.join(DIST, "data.json")))
    claims = {c["id"]: c for c in json.load(open(os.path.join(PKG, "claims.json")))["claims"]}
    if {c["id"] for c in data["claims"]} != set(claims):
        problems.append("claim ids differ from claims.json")
    for c in data["claims"]:
        src = claims.get(c["id"])
        if not src or src["text"] != c["text"] or src["display_values"] != c["display_values"]:
            problems.append(f"claim {c['id']} differs from claims.json")
    body = json.dumps({k: v for k, v in data.items() if k != "data_sha256"}, sort_keys=True)
    if hashlib.sha256(body.encode()).hexdigest() != data["data_sha256"]:
        problems.append("data_sha256 does not match the data body")
    cases_path = os.path.join(DIST, data["cases_file"])
    if sha(cases_path) != data["cases_sha256"]:
        problems.append("cases_sha256 does not match dist/cases.json")
    manifest = {}
    for line in open(os.path.join(PKG, data["run"], "MANIFEST.sha256")):
        digest, rel = line.rstrip("\n").split("  ", 1)
        manifest[f"{data['run']}/{rel}"] = digest
    if sha(os.path.join(PKG, data["run"], "MANIFEST.sha256")) != data["manifest_sha256"]:
        problems.append("manifest_sha256 differs")
    for rel, digest in data["sources"].items():
        if sha(os.path.join(PKG, rel)) != digest or manifest.get(rel) != digest:
            problems.append(f"source {rel} hash differs from the file or the run manifest")
    for name, digest in data["validations"].items():
        rec = json.load(open(os.path.join(PKG, "results", name)))
        if sha(os.path.join(PKG, "results", name)) != digest or rec.get("passed") is not True:
            problems.append(f"validation {name} changed or did not pass")

    cases = json.load(open(cases_path))
    seeds, n = data["cohort_seeds"], data["states_per_seed"]
    scale, pscale = cases["scale"], cases["peak_scale"]
    checked = 0
    for arm in data["arms"]:
        for j, s in enumerate(arm["seeds"]):
            rel = f"{data['run']}/eval/{arm['method']}-s{s}.jsonl"
            with open(os.path.join(PKG, rel)) as f:
                lines = f.readlines()
            for i in range(len(seeds) * n):
                r = json.loads(lines[arm["variant_index"] * len(seeds) * n + i])
                if (r["method"], r["variant"], r["state_seed"], r["state_index"], r["train_seed"]) != (arm["method"], arm["variant"], seeds[i // n], i % n, s):
                    problems.append(f"{rel}: row for state {i} is not where the site points")
                    continue
                stored = cases["term"][i][arm["offset"] + j]
                if abs(stored / scale - r["terminal_cost"]) > 0.5 / scale + 1e-12:
                    problems.append(f"{arm['id']} seed {s} state {i}: terminal cost {stored} vs {r['terminal_cost']}")
                if abs(cases["init"][i] / scale - r["initial_cost"]) > 0.5 / scale + 1e-12:
                    problems.append(f"state {i}: starting cost differs in {rel}")
                if arm["id"] == "dfPO:paper":
                    if abs(cases["peak"][i][j] / pscale - r["max_abs_action"]) > 0.5 / pscale + 1e-12:
                        problems.append(f"peak |a| differs, seed {s} state {i}")
                    if cases["outside"][i][j] != round(r["exceed_frac"] * data["action_entries"]):
                        problems.append(f"outside count differs, seed {s} state {i}")
                if i == data["example"]["state"]:
                    path = data["example"]["paths"][arm["id"]][j]
                    if len(path) != len(r["costs"]) or max(abs(a - b) for a, b in zip(path, r["costs"])) > 5e-7:
                        problems.append(f"saved example path differs for {arm['id']} seed {s}")
                checked += 1
    page = open(os.path.join(DIST, "index.html"), encoding="utf-8").read()
    spans = re.findall(r'<span data-claim="(C\d+)">(.*?)</span>', page, re.S)
    if not spans:
        problems.append("no claim sentences in dist/index.html")
    for cid, text in spans:
        if cid not in claims or html.unescape(text) != claims[cid]["text"]:
            problems.append(f"index.html claim {cid} is not the claims.json sentence")
    for line in FOOTER:
        if line not in page:
            problems.append(f"footer line missing: {line}")
    for name in ("index.html", "404.html"):
        if '<meta name="robots" content="noindex">' not in open(os.path.join(DIST, name), encoding="utf-8").read():
            problems.append(f"{name} lacks the noindex meta")
    for p in problems[:40]:
        print("FAIL", p)
    print(f"checked {checked} rows, {len(spans)} claim sentences on the page, {len(data['sources'])} source hashes")
    print("projection check", "FAIL" if problems else "PASS")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
