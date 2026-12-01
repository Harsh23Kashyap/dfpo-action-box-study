"""Check a case record exported from the case bench against the raw eval rows.

Usage: python3 tools/check_case_export.py <export.json> [--data website/dist/data.json]
       python3 tools/check_case_export.py <export.json> --selftest   (also plants 4 corruptions; each must be rejected)

Standard library only. It does not import the site or the analysis code; it reads the rows the record points at.
Exit 0 when every value, hash and claim id checks out, 1 otherwise.
"""
import copy
import hashlib
import json
import os
import sys

PKG = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# The bench stores costs rounded to 4 decimals, so half a unit of the last digit is the allowed gap.
VALUE_TOL = 0.5e-4 + 1e-12
MEAN_TOL = 1e-4


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def find_data(arg):
    for rel in ([arg] if arg else []) + ["website/dist/data.json", "website/public/data.json"]:
        path = rel if os.path.isabs(rel) else os.path.join(PKG, rel)
        if os.path.exists(path):
            return path
    raise SystemExit("FAIL no data.json found; build the site first (cd website && npm ci && npm run build)")


def read_line(rel, line, cache):
    if rel not in cache:
        with open(os.path.join(PKG, rel)) as f:
            cache[rel] = f.readlines()
    lines = cache[rel]
    return json.loads(lines[line - 1]) if 1 <= line <= len(lines) else None


def check(rec, data_path, cache):
    problems = []
    data = json.load(open(data_path))
    claims = {c["id"] for c in json.load(open(os.path.join(PKG, "claims.json")))["claims"]}
    for key in ("schema", "kind", "package_version", "data_sha256", "cases_sha256", "claim_ids", "case", "arms", "comparison", "sources"):
        if key not in rec:
            problems.append(f"missing field {key}")
    if problems:
        return problems
    if rec["schema"] != 1 or rec["kind"] != "case-record":
        problems.append("not a case record of schema 1")
    if rec["package_version"] != data["package_version"]:
        problems.append("package version differs from data.json")
    body = json.dumps({k: v for k, v in data.items() if k != "data_sha256"}, sort_keys=True)
    if rec["data_sha256"] != data["data_sha256"] or hashlib.sha256(body.encode()).hexdigest() != data["data_sha256"]:
        problems.append("data_sha256 does not match data.json")
    if rec["cases_sha256"] != data["cases_sha256"]:
        problems.append("cases_sha256 does not match data.json")
    missing = [c for c in rec["claim_ids"] if c not in claims]
    if missing or not rec["claim_ids"]:
        problems.append(f"claim ids not in claims.json: {missing}")
    manifest = {}
    for line in open(os.path.join(PKG, data["run"], "MANIFEST.sha256")):
        digest, rel = line.rstrip("\n").split("  ", 1)
        manifest[f"{data['run']}/{rel}"] = digest
    case = rec["case"]
    arms = {a["id"]: a for a in data["arms"]}
    means = {}
    for arm in rec["arms"]:
        meta = arms.get(arm["id"])
        if not meta:
            problems.append(f"unknown arm {arm['id']}")
            continue
        if [v["train_seed"] for v in arm["values"]] != meta["seeds"]:
            problems.append(f"{arm['id']}: training seeds differ from the run")
        for v in arm["values"]:
            rel = v["file"]
            if rec["sources"].get(rel) != manifest.get(rel) or sha(os.path.join(PKG, rel)) != manifest.get(rel):
                problems.append(f"{rel}: hash differs from the run manifest")
                continue
            r = read_line(rel, v["line"], cache)
            ident = (meta["method"], meta["variant"], case["state_seed"], case["state_index"], v["train_seed"])
            if r is None or (r["method"], r["variant"], r["state_seed"], r["state_index"], r["train_seed"]) != ident:
                problems.append(f"{rel} line {v['line']} is not {ident}")
                continue
            if abs(v["terminal_cost"] - r["terminal_cost"]) > VALUE_TOL:
                problems.append(f"{arm['id']} seed {v['train_seed']}: {v['terminal_cost']} but the row says {r['terminal_cost']}")
            if abs(case["initial_cost"] - r["initial_cost"]) > VALUE_TOL:
                problems.append(f"starting cost {case['initial_cost']} but the row says {r['initial_cost']}")
        raw = [read_line(v["file"], v["line"], cache)["terminal_cost"] for v in arm["values"] if read_line(v["file"], v["line"], cache)]
        if raw:
            means[arm["id"]] = sum(raw) / len(raw)
            if abs(arm["mean"] - means[arm["id"]]) > MEAN_TOL:
                problems.append(f"{arm['id']}: mean {arm['mean']} but the rows give {means[arm['id']]:.6f}")
    comp = rec["comparison"]
    if comp["a"] in means and comp["b"] in means:
        if abs(comp["mean_difference"] - (means[comp["b"]] - means[comp["a"]])) > 2 * MEAN_TOL:
            problems.append("comparison mean difference does not follow from the rows")
        by_id = {a["id"]: a for a in rec["arms"]}
        if comp["paired"]:
            for d in comp["per_seed"]:
                va = next(v for v in by_id[comp["a"]]["values"] if v["train_seed"] == d["train_seed"])
                vb = next(v for v in by_id[comp["b"]]["values"] if v["train_seed"] == d["train_seed"])
                ra, rb = read_line(va["file"], va["line"], cache), read_line(vb["file"], vb["line"], cache)
                if abs(d["difference"] - (rb["terminal_cost"] - ra["terminal_cost"])) > 2 * VALUE_TOL:
                    problems.append(f"per-seed difference for seed {d['train_seed']} does not follow from the rows")
    else:
        problems.append("comparison names an arm that is not in the record")
    return problems


def selftest(rec, data_path, cache):
    """Plant four corruptions; the checker must reject every one."""
    plants = []
    a = copy.deepcopy(rec); a["arms"][0]["values"][0]["terminal_cost"] += 0.01; plants.append(("changed value", a))
    b = copy.deepcopy(rec); b["arms"][0]["values"][0]["line"] += 1; plants.append(("wrong source row", b))
    c = copy.deepcopy(rec); c["data_sha256"] = "0" * 64; plants.append(("foreign data hash", c))
    d = copy.deepcopy(rec); d["comparison"]["mean_difference"] += 0.05; plants.append(("edited comparison", d))
    ok = True
    for name, bad in plants:
        rejected = bool(check(bad, data_path, cache))
        print(f"selftest {name}: {'rejected' if rejected else 'NOT rejected'}")
        ok &= rejected
    return ok


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    rec = json.load(open(argv[0]))
    data_path = find_data(argv[argv.index("--data") + 1] if "--data" in argv else None)
    cache = {}
    problems = check(rec, data_path, cache)
    for p in problems:
        print("FAIL", p)
    n = sum(len(a["values"]) for a in rec.get("arms", []))
    if problems:
        print(f"export FAIL: {len(problems)} problem(s)")
        return 1
    print(f"export ok: state {rec['case']['state_seed']}/{rec['case']['state_index']}, {n} values matched their source rows, "
          f"claims {', '.join(rec['claim_ids'])}")
    if "--selftest" in argv and not selftest(rec, data_path, cache):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
