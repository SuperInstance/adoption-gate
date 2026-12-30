"""CLI-level tests for the adoption-gate console script."""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SYNTH = HERE / "synth_builder.py"
SRC = str(HERE.parent / "src")


def _run(args, cwd=None):
    env = {"PYTHONPATH": SRC, "PATH": "/usr/bin:/bin"}
    return subprocess.run([sys.executable, "-m", "adoption_gate.cli", *args],
                          capture_output=True, text=True, env=env, cwd=cwd)


def test_hash_command_prints_file_sha_and_invariant_hash():
    proc = _run(["hash", str(SYNTH)])
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert len(out["file_sha"]) == 16
    assert len(out["invariant_hash"]) == 16


def test_hash_command_on_missing_file_is_an_error():
    proc = _run(["hash", "/nonexistent/definitely-missing.py"])
    assert proc.returncode != 0


def test_check_command_adopts_and_exits_zero(tmp_path):
    from adoption_gate import file_sha
    manifest = tmp_path / "proposal.json"
    manifest.write_text(json.dumps({
        "kind": "V1", "base": str(SYNTH), "base_sha": file_sha(str(SYNTH)),
        "changes": "five rails", "overrides": {"rails": 5},
        "author": "cli-suite"}), encoding="utf-8")
    proc = _run(["check", str(manifest), "--workdir", str(tmp_path),
                 "--registry", str(tmp_path / "adopted.jsonl"),
                 "--rejected", str(tmp_path / "rejected.jsonl")])
    assert proc.returncode == 0, proc.stderr
    verdict = json.loads(proc.stdout)
    assert verdict["adopted"] is True
    assert verdict["step"] == "G5"


def test_check_command_rejects_and_exits_one(tmp_path):
    from adoption_gate import file_sha
    manifest = tmp_path / "proposal.json"
    manifest.write_text(json.dumps({
        "kind": "V1", "base": str(SYNTH), "base_sha": file_sha(str(SYNTH)),
        "changes": "unknown key", "overrides": {"nope": 1},
        "author": "cli-suite"}), encoding="utf-8")
    proc = _run(["check", str(manifest), "--workdir", str(tmp_path),
                 "--registry", str(tmp_path / "adopted.jsonl"),
                 "--rejected", str(tmp_path / "rejected.jsonl")])
    assert proc.returncode == 1, proc.stdout
    verdict = json.loads(proc.stdout)
    assert verdict["adopted"] is False
    assert verdict["step"] == "G1"


def test_no_arguments_prints_usage_and_exits_two():
    proc = _run([])
    assert proc.returncode == 2
    assert "adoption-gate" in proc.stdout