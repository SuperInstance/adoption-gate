"""Must-fail / must-pass suite for the adoption gate.

One synthetic proposal per failure mode, each rejected at its NAMED step,
plus must-pass proposals that adopt.
"""
import json
import os
import sys
from pathlib import Path

import pytest

from adoption_gate import file_sha, run_gate

HERE = Path(__file__).resolve().parent
SYNTH = str(HERE / "synth_builder.py")
GOV = str(HERE.parent / "examples" / "constraint_governor_config.py")


@pytest.fixture
def workdir(tmp_path):
    return str(tmp_path)


@pytest.fixture
def paths(tmp_path):
    return str(tmp_path / "adopted.jsonl"), str(tmp_path / "rejected.jsonl")


def variant_of(src_path, transform, tmp_path, name):
    """Write a transformed copy of a target into tmp_path and return its path."""
    with open(src_path, encoding="utf-8") as fh:
        text = fh.read()
    dst = tmp_path / name
    dst.write_text(transform(text), encoding="utf-8")
    return str(dst)


def v1(overrides, base=SYNTH, **kw):
    m = {"kind": "V1", "base": base, "base_sha": file_sha(base),
         "changes": "test variant", "overrides": overrides, "author": "test-suite"}
    m.update(kw)
    return m


def gate(manifest, workdir, paths):
    registry, rejected = paths
    return run_gate(manifest, workdir=workdir, registry=registry, rejected=rejected)


def rejected_at(verdict, step, paths):
    assert not verdict["adopted"], verdict
    assert verdict["step"] == step, verdict
    with open(paths[1], encoding="utf-8") as fh:
        lines = fh.read().strip().splitlines()
    assert json.loads(lines[-1])["step"] == step


# --- must-pass ------------------------------------------------------
def test_must_pass_v1_adopts_and_registers(workdir, paths):
    v = gate(v1({"rails": 5, "rail_length_m": 3.5}), workdir, paths)
    assert v["adopted"], v
    assert v["step"] == "G5"
    with open(paths[0], encoding="utf-8") as fh:
        rec = json.loads(fh.read().strip().splitlines()[-1])
    assert rec["params"]["rails"] == 5
    assert "invariant_hash" in rec


# --- must-fail, one per mode, at the named step ---------------------
def test_invariant_edit_rejected_G1(workdir, paths, tmp_path):
    bad = variant_of(SYNTH, lambda t: t.replace("CROSS_MAX_MINUTES = 3",
                                                "CROSS_MAX_MINUTES = 9"), tmp_path, "edited.py")
    v = gate(v1({"rails": 5}, file=bad), workdir, paths)
    rejected_at(v, "G1", paths)
    assert "INVARIANT" in v["reason"]


def test_placement_key_rejected_G1(workdir, paths):
    v = gate(v1({"fence_type": "post_rail"}), workdir, paths)
    rejected_at(v, "G1", paths)
    assert "PLACEMENT" in v["reason"]


def test_smith_key_rejected_G1(workdir, paths):
    v = gate(v1({"sturdiness": 0.5}), workdir, paths)
    rejected_at(v, "G1", paths)
    assert "SMITH" in v["reason"]


def test_unknown_key_rejected_G1(workdir, paths):
    v = gate(v1({"barbed_wire": True}), workdir, paths)
    rejected_at(v, "G1", paths)
    assert "unknown key" in v["reason"]


def test_clamp_rejected_G2(workdir, paths):
    v = gate(v1({"rails": 40}), workdir, paths)
    rejected_at(v, "G2", paths)
    assert "clamp" in v["reason"]


def test_banned_import_rejected_G1(workdir, paths, tmp_path):
    bad = variant_of(SYNTH, lambda t: t.replace("import random",
                                                "import random\nimport subprocess"), tmp_path, "imp.py")
    m = {"kind": "V2", "base": SYNTH, "base_sha": file_sha(SYNTH), "file": bad,
         "same_asset": True, "changes": "adds subprocess", "author": "test-suite",
         "smith_review": {"approved": True, "reviewer": "test"}}
    rejected_at(gate(m, workdir, paths), "G1", paths)


def test_eval_rejected_G1(workdir, paths, tmp_path):
    bad = variant_of(SYNTH, lambda t: t + "\nX = eval('1+1')\n", tmp_path, "ev.py")
    m = {"kind": "V2", "base": SYNTH, "base_sha": file_sha(SYNTH), "file": bad,
         "same_asset": True, "changes": "adds eval", "author": "test-suite",
         "smith_review": {"approved": True, "reviewer": "test"}}
    v = gate(m, workdir, paths)
    rejected_at(v, "G1", paths)
    assert "eval" in v["reason"]


def test_nondeterministic_mint_rejected_G2(workdir, paths, tmp_path):
    bad = variant_of(SYNTH, lambda t: t.replace(
        "rng = random.Random(seed * 1000 + params[\"rails\"])",
        "rng = random.Random()"), tmp_path, "nondet.py")
    m = {"kind": "V2", "base": SYNTH, "base_sha": file_sha(SYNTH), "file": bad,
         "same_asset": True, "changes": "unseeded rng", "author": "test-suite",
         "smith_review": {"approved": True, "reviewer": "test"}}
    v = gate(m, workdir, paths)
    rejected_at(v, "G2", paths)
    assert "non-deterministic" in v["reason"]


def test_untagged_fact_rejected_G0(workdir, paths):
    v = gate(v1({"rails": 5}, facts=[{"text": "rails were 9 ft", "tag": "guess"}]), workdir, paths)
    rejected_at(v, "G0", paths)


# --- non-geometry target --------------------------------------------
def test_governor_config_v1_adopts(workdir, paths):
    v = gate(v1({"deadband_frac": 0.2, "cap_mbps": 18.0}, base=GOV), workdir, paths)
    assert v["adopted"], v


def test_governor_config_smith_key_rejected_G1(workdir, paths):
    v = gate(v1({"max_refusals": 9}, base=GOV), workdir, paths)
    rejected_at(v, "G1", paths)
    assert "SMITH" in v["reason"]