# PREREG — adoption-gate 0.1.0 (written before the publish run, 2026-12-28)

Promised, and how each is checked:

1. The gate reproduces the builders' `fence_wall` hashes exactly
   (`053db77862a523ee` / `b2cf5d4afd8073ee`) without importing `bpy`.
   → `adoption-gate hash` output, evidence/README check 1.
2. Each named failure mode rejects at its named step; one must-pass adopts.
   → `tests/test_gate.py`, 12 tests.
3. A real local-model proposal (Qwen3-Coder-30B, Thor) gets a verdict with a
   record. → evidence check 3 (adopted at G5; wart recorded).
4. A non-geometry target (constraint-governor config) adopts and rejects
   through the same gate. → evidence check 4.
5. Kill condition (Duet): if the surface convention cannot be lifted without a
   wholesale rewrite, stop and file the break point. → Did not trigger:
   PARAMS is a literal in all four builders, so `ast.literal_eval` lifts it;
   `resolve()` and `invariant_hash()` lift verbatim. The one adaptation is
   G2 for bpy builders (params-receipt determinism), documented in README.
