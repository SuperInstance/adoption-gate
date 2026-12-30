"""ResourceWarning discipline: the gate must not leak file handles.

Every code path that opens a file must close it. Under CPython an unclosed
file emits a ResourceWarning when the object is finalised, so these tests
run the gate with ResourceWarning promoted to an error.
"""
import json
import subprocess
import sys
import warnings
from pathlib import Path

from adoption_gate import file_sha, run_gate

HERE = Path(__file__).resolve().parent
SYNTH = HERE / "synth_builder.py"


def _v1(overrides, **kw):
    m = {"kind": "V1", "base": str(SYNTH), "base_sha": file_sha(str(SYNTH)),
         "changes": "resource-warning probe", "overrides": overrides,
         "author": "resource-warning-suite"}
    m.update(kw)
    return m


def test_run_gate_emits_no_resource_warning(tmp_path):
    """An adopted run must not leave a file handle open."""
    registry = tmp_path / "adopted.jsonl"
    rejected = tmp_path / "rejected.jsonl"
    with warnings.catch_warnings():
        warnings.simplefilter("error", ResourceWarning)
        v = run_gate(_v1({"rails": 5}), workdir=str(tmp_path),
                     registry=str(registry), rejected=str(rejected))
    assert v["adopted"], v


def test_rejected_run_emits_no_resource_warning(tmp_path):
    """A rejected run must not leave the rejected.jsonl handle open."""
    registry = tmp_path / "adopted.jsonl"
    rejected = tmp_path / "rejected.jsonl"
    with warnings.catch_warnings():
        warnings.simplefilter("error", ResourceWarning)
        v = run_gate(_v1({"rails": 99}), workdir=str(tmp_path),
                     registry=str(registry), rejected=str(rejected))
    assert not v["adopted"], v


def test_file_sha_emits_no_resource_warning(tmp_path):
    target = tmp_path / "t.py"
    target.write_text('PARAMS = {"x": (1, (1, 2), "VARIANT", "n")}\n', encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("error", ResourceWarning)
        assert file_sha(str(target))


def test_cli_subprocess_runs_clean_under_error_resourcewarning(tmp_path):
    """The console entry point must run clean with -W error::ResourceWarning."""
    manifest = tmp_path / "proposal.json"
    manifest.write_text(json.dumps(_v1({"rails": 5})), encoding="utf-8")
    env = {"PYTHONPATH": str(HERE.parent / "src"), "PATH": "/usr/bin:/bin",
           "PYTHONWARNINGS": "error::ResourceWarning"}
    proc = subprocess.run(
        [sys.executable, "-W", "error::ResourceWarning", "-m", "adoption_gate.cli",
         "hash", str(SYNTH)],
        capture_output=True, text=True, env=env, cwd=str(tmp_path))
    assert proc.returncode == 0, proc.stderr
    assert "invariant_hash" in proc.stdout
    assert "ResourceWarning" not in proc.stderr