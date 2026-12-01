import json
import os
import sys

import pytest

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PKG, "scripts"))
sys.path.insert(0, os.path.join(PKG, "src"))

import analyze  # noqa: E402
import run_extension  # noqa: E402
import runlib  # noqa: E402
import worker  # noqa: E402


def _fake_pkg(tmp_path, sealed=True, dev=None):
    pkg = tmp_path / "pkg"
    (pkg / "results" / "dev").mkdir(parents=True)
    (pkg / "PROTOCOL.md").write_text("protocol\n")
    (pkg / "code.py").write_text("x = 1\n")
    dev = {"ordering_dfpo_below_strpo_all_pairs": True, "discordant_states_per_seed": [150, 170]} if dev is None else dev
    if dev is not False:
        (pkg / run_extension.DEV_POWER).write_text(json.dumps(dev))
    if sealed:
        runlib.integrity.seal(str(pkg), ["PROTOCOL.md", "code.py"])
    return pkg


def test_refuses_without_seal(tmp_path):
    pkg = _fake_pkg(tmp_path, sealed=False)
    assert run_extension.readiness(str(pkg), str(pkg / "results" / "extension" / "run-1")) == ["no seal: results/freeze.json is missing"]


def test_refuses_when_sealed_file_changed(tmp_path):
    pkg = _fake_pkg(tmp_path)
    (pkg / "code.py").write_text("x = 2\n")
    problems = run_extension.readiness(str(pkg), str(pkg / "results" / "extension" / "run-1"))
    assert problems == ["changed: code.py"]


def test_refuses_existing_output(tmp_path):
    pkg = _fake_pkg(tmp_path)
    out = pkg / "results" / "extension" / "run-1"
    out.mkdir(parents=True)
    assert run_extension.readiness(str(pkg), str(out)) == [f"output exists, refusing to overwrite: {out}"]


def test_ready_when_sealed_and_fresh(tmp_path):
    pkg = _fake_pkg(tmp_path)
    assert run_extension.readiness(str(pkg), str(pkg / "results" / "extension" / "run-1")) == []


def test_refuses_without_development_check(tmp_path):
    pkg = _fake_pkg(tmp_path, dev=False)
    assert run_extension.readiness(str(pkg), str(pkg / "results" / "extension" / "run-1")) == [
        f"no development check: {run_extension.DEV_POWER} is missing"]


@pytest.mark.parametrize("dev, flagged", [
    ({"ordering_dfpo_below_strpo_all_pairs": False, "discordant_states_per_seed": [150, 170]}, "(a)"),
    ({"ordering_dfpo_below_strpo_all_pairs": True, "discordant_states_per_seed": [150, 9]}, "(b)"),
    ({"ordering_dfpo_below_strpo_all_pairs": True, "discordant_states_per_seed": [150]}, "(b)"),
])
def test_refuses_when_development_check_fails(tmp_path, dev, flagged):
    pkg = _fake_pkg(tmp_path, dev=dev)
    problems = run_extension.readiness(str(pkg), str(pkg / "results" / "extension" / "run-1"))
    assert len(problems) == 1 and flagged in problems[0]


def test_main_refuses_on_this_package_if_seal_breaks(tmp_path, monkeypatch):
    pkg = _fake_pkg(tmp_path)
    (pkg / "PROTOCOL.md").write_text("edited\n")
    monkeypatch.setattr(runlib, "PKG", str(pkg))
    assert run_extension.main(["--out", str(pkg / "results" / "extension" / "run-1")]) == 2
    assert not (pkg / "results" / "extension").exists()


def test_run_dir_and_outputs_are_write_once(tmp_path):
    run = runlib.new_run_dir(str(tmp_path / "run-1"))
    with pytest.raises(FileExistsError):
        runlib.new_run_dir(run)
    path = os.path.join(run, "eval", "x.jsonl")
    with worker._claim(path) as f:
        f.write(b"{}\n")
    with pytest.raises(FileExistsError):
        worker._claim(path)


def _rows(method, variant, seed, costs):
    return [{"method": method, "variant": variant, "train_seed": seed, "state_seed": 42, "state_index": i,
             "terminal_cost": c, "initial_cost": 7.0, "exceed_frac": 0.1, "max_abs_action": 2.0,
             "disp_linf": 0.1, "disp_l2": 0.3} for i, c in enumerate(costs)]


def _write_run(tmp_path, spec):
    run = tmp_path / "run"
    (run / "eval").mkdir(parents=True)
    for name, rows in spec.items():
        with open(run / "eval" / f"{name}.jsonl", "w") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows))
    return str(run)


def test_primary_rule_supported_and_refuted(tmp_path):
    n = 200
    spec = {}
    for s, shift in ((10, 0.0), (11, 0.01), (12, -0.01), (13, 0.0)):
        spec[f"dfPO-s{s}"] = _rows("dfPO", "paper", s, [6.0 + shift] * n) + _rows("dfPO", "env_clip", s, [6.35 + shift] * n)
        spec[f"S-TRPO-s{s}"] = _rows("S-TRPO", "default", s, [6.5] * n)
    res = analyze.summarize(_write_run(tmp_path / "a", spec))
    assert analyze.primary_endpoint(res)["verdict"] == "supported"
    for s in (10, 11, 12, 13):
        spec[f"dfPO-s{s}"] = _rows("dfPO", "paper", s, [6.0] * n) + _rows("dfPO", "env_clip", s, [6.0 + 0.001 * (s - 11.5)] * n)
    res = analyze.summarize(_write_run(tmp_path / "b", spec))
    assert analyze.primary_endpoint(res)["verdict"] == "refuted"


def test_primary_rule_inconclusive_when_ordering_fails(tmp_path):
    n = 200
    spec = {}
    for s in (10, 11, 12, 13):
        spec[f"dfPO-s{s}"] = _rows("dfPO", "paper", s, [6.6] * n) + _rows("dfPO", "env_clip", s, [6.9] * n)
        spec[f"S-TRPO-s{s}"] = _rows("S-TRPO", "default", s, [6.5 + 0.01 * (s - 11)] * n)
    res = analyze.summarize(_write_run(tmp_path, spec))
    assert analyze.primary_endpoint(res)["verdict"] == "inconclusive"


def test_worker_refuses_extension_output_without_valid_seal(monkeypatch, tmp_path):
    pkg = _fake_pkg(tmp_path)
    (pkg / "code.py").write_text("x = 3\n")
    monkeypatch.setattr(worker, "PKG", str(pkg))
    with pytest.raises(SystemExit):
        worker._claim(str(pkg / "results" / "extension" / "run-1" / "eval" / "a.jsonl"))
    assert not (pkg / "results" / "extension").exists()


def test_primary_rule_needs_four_seeds(tmp_path):
    n = 200
    spec = {}
    for s in (10, 11, 12):
        spec[f"dfPO-s{s}"] = _rows("dfPO", "paper", s, [6.0] * n) + _rows("dfPO", "env_clip", s, [6.4] * n)
        spec[f"S-TRPO-s{s}"] = _rows("S-TRPO", "default", s, [6.5 + 0.01 * (s - 11)] * n)
    res = analyze.summarize(_write_run(tmp_path, spec))
    assert analyze.primary_endpoint(res)["verdict"] == "inconclusive"


def test_secondary_reports_paper_reference_readings(tmp_path):
    n = 200
    spec = {}
    for s in (10, 11, 12, 13):
        spec[f"dfPO-s{s}"] = _rows("dfPO", "paper", s, [6.0] * n) + _rows("dfPO", "env_clip", s, [6.2 + 0.01 * (s - 11.5)] * n)
        spec[f"S-TRPO-s{s}"] = _rows("S-TRPO", "default", s, [6.5 + 0.15 * (s - 10)] * n)
    run = _write_run(tmp_path, spec)
    res = analyze.summarize(run)
    sec = analyze.secondary(res, analyze.load_rows(run))
    assert abs(sec["D_over_paper_A"]["mean"] - 0.2 / 0.424) < 1e-9
    assert sec["D_over_paper_A"]["ci95"][0] < sec["D_over_paper_A"]["mean"] < sec["D_over_paper_A"]["ci95"][1]
    assert sec["strpo_fidelity"]["within_band"] == 3 and sec["strpo_fidelity"]["k"] == 4
