"""Must-fail / must-pass suite for the adoption gate (Duet Round 6, check 2).

One synthetic proposal per failure mode, each rejected at its NAMED step,
plus must-pass proposals that adopt. Run: python -m unittest discover -s tests
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "examples"))

from adoption_gate import file_sha, run_gate  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SYNTH = os.path.join(HERE, "synth_builder.py")
GOV = os.path.join(HERE, "..", "examples", "constraint_governor_config.py")


def variant_of(src_path, transform, name):
    text = open(src_path, encoding="utf-8").read()
    dst = os.path.join(tempfile.mkdtemp(), name)
    open(dst, "w", encoding="utf-8").write(transform(text))
    return dst


class GateCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.registry = os.path.join(self.dir, "adopted.jsonl")
        self.rejected = os.path.join(self.dir, "rejected.jsonl")

    def gate(self, manifest):
        return run_gate(manifest, workdir=self.dir,
                        registry=self.registry, rejected=self.rejected)

    def v1(self, overrides, base=SYNTH, **kw):
        m = {"kind": "V1", "base": base, "base_sha": file_sha(base),
             "changes": "test variant", "overrides": overrides, "author": "test-suite"}
        m.update(kw)
        return m

    def rejected_at(self, verdict, step):
        self.assertFalse(verdict["adopted"], verdict)
        self.assertEqual(verdict["step"], step, verdict)
        lines = open(self.rejected).read().strip().splitlines()
        self.assertEqual(json.loads(lines[-1])["step"], step)

    # --- must-pass ------------------------------------------------------
    def test_must_pass_v1_adopts_and_registers(self):
        v = self.gate(self.v1({"rails": 5, "rail_length_m": 3.5}))
        self.assertTrue(v["adopted"], v)
        self.assertEqual(v["step"], "G5")
        rec = json.loads(open(self.registry).read().strip().splitlines()[-1])
        self.assertEqual(rec["params"]["rails"], 5)
        self.assertIn("invariant_hash", rec)

    # --- must-fail, one per mode, at the named step ---------------------
    def test_invariant_edit_rejected_G1(self):
        bad = variant_of(SYNTH, lambda t: t.replace("CROSS_MAX_MINUTES = 3",
                                                    "CROSS_MAX_MINUTES = 9"), "edited.py")
        v = self.gate(self.v1({"rails": 5}, file=bad))
        self.rejected_at(v, "G1")
        self.assertIn("INVARIANT", v["reason"])

    def test_placement_key_rejected_G1(self):
        v = self.gate(self.v1({"fence_type": "post_rail"}))
        self.rejected_at(v, "G1")
        self.assertIn("PLACEMENT", v["reason"])

    def test_smith_key_rejected_G1(self):
        v = self.gate(self.v1({"sturdiness": 0.5}))
        self.rejected_at(v, "G1")
        self.assertIn("SMITH", v["reason"])

    def test_unknown_key_rejected_G1(self):
        v = self.gate(self.v1({"barbed_wire": True}))
        self.rejected_at(v, "G1")
        self.assertIn("unknown key", v["reason"])

    def test_clamp_rejected_G2(self):
        v = self.gate(self.v1({"rails": 40}))
        self.rejected_at(v, "G2")
        self.assertIn("clamp", v["reason"])

    def test_banned_import_rejected_G1(self):
        bad = variant_of(SYNTH, lambda t: t.replace("import random",
                                                    "import random\nimport subprocess"), "imp.py")
        m = {"kind": "V2", "base": SYNTH, "base_sha": file_sha(SYNTH), "file": bad,
             "same_asset": True, "changes": "adds subprocess", "author": "test-suite",
             "smith_review": {"approved": True, "reviewer": "test"}}
        self.rejected_at(self.gate(m), "G1")

    def test_eval_rejected_G1(self):
        bad = variant_of(SYNTH, lambda t: t + "\nX = eval('1+1')\n", "ev.py")
        m = {"kind": "V2", "base": SYNTH, "base_sha": file_sha(SYNTH), "file": bad,
             "same_asset": True, "changes": "adds eval", "author": "test-suite",
             "smith_review": {"approved": True, "reviewer": "test"}}
        v = self.gate(m)
        self.rejected_at(v, "G1")
        self.assertIn("eval", v["reason"])

    def test_nondeterministic_mint_rejected_G2(self):
        bad = variant_of(SYNTH, lambda t: t.replace(
            "rng = random.Random(seed * 1000 + params[\"rails\"])",
            "rng = random.Random()"), "nondet.py")
        m = {"kind": "V2", "base": SYNTH, "base_sha": file_sha(SYNTH), "file": bad,
             "same_asset": True, "changes": "unseeded rng", "author": "test-suite",
             "smith_review": {"approved": True, "reviewer": "test"}}
        v = self.gate(m)
        self.rejected_at(v, "G2")
        self.assertIn("non-deterministic", v["reason"])

    def test_untagged_fact_rejected_G0(self):
        v = self.gate(self.v1({"rails": 5}, facts=[{"text": "rails were 9 ft", "tag": "guess"}]))
        self.rejected_at(v, "G0")

    # --- check 4: non-geometry target -----------------------------------
    def test_governor_config_v1_adopts(self):
        v = self.gate(self.v1({"deadband_frac": 0.2, "cap_mbps": 18.0}, base=GOV))
        self.assertTrue(v["adopted"], v)

    def test_governor_config_smith_key_rejected_G1(self):
        v = self.gate(self.v1({"max_refusals": 9}, base=GOV))
        self.rejected_at(v, "G1")
        self.assertIn("SMITH", v["reason"])


if __name__ == "__main__":
    unittest.main()
