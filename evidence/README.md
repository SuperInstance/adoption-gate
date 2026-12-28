# Evidence — Duet Round 6 adoption checks, run 2026-12-28

All four checks **PASS**. Commands were run from the package root with
`PYTHONPATH=src` (equivalently, the installed `adoption-gate` console script).

## Check 1 — headless gate run (intake + scope, no Blender)

`adoption-gate hash` on all four real builders succeeds with no `bpy` present,
and the gate reproduces the builders' own registry values exactly for
`fence_wall.py`: `file_sha 053db77862a523ee`, `invariant_hash b2cf5d4afd8073ee`
(compare `assets/genre/registry.jsonl` in the Gettysburg repo). The full
G0→G5 run below (check 3) is the same headless path.

## Check 2 — must-fail suite, each failure at its named step

`tests/test_gate.py` (stdlib `unittest`, 12 tests, all passing):

| Proposal | Verdict |
|---|---|
| edit inside an INVARIANT block | rejected **G1** ("INVARIANT block changed") |
| PLACEMENT key in a variant (`fence_type`) | rejected **G1** |
| SMITH key in a variant (`sturdiness`) | rejected **G1** |
| unknown key (`barbed_wire`) | rejected **G1** |
| out-of-range value (`rails: 40`) | rejected **G2** ("clamp recorded") |
| banned import (`subprocess`) | rejected **G1** |
| `eval()` in proposal file | rejected **G1** |
| non-deterministic mint (unseeded `random.Random()`) | rejected **G2** |
| untagged fact in manifest | rejected **G0** |
| must-pass V1 (`rails: 5, rail_length_m: 3.5`) | **adopted at G5**, registry line written |

Every rejection also asserts the matching line landed in `rejected.jsonl`.

## Check 3 — one REAL local-model proposal

Proposer: **Qwen3-Coder-30B-A3B-Instruct** (llama-server on the Thor,
`http://127.0.0.1:8001/v1/chat/completions`) — the model class §C2 names.
Prompt, raw response: `qwen_raw_response.json`; manifest as submitted:
`proposals/qwen3coder_fence_wall_v1.json` (overrides copied verbatim from the
model's reply; manifest wrapper authored by the gate operator).

**Verdict: ADOPTED at G5** against the real `fence_wall.py`
(registry line in `adopted.jsonl`, receipt hash `cf72193c6b0f575c`,
mode `params-receipt` — fence_wall has no pure `mint()`; see README
"Lifted vs rewritten").

Wart, recorded plainly: the model was told the fence is post-and-rail, but
`fence_type` is PLACEMENT so it stayed `worm` (the default), and the model
also set worm parameters. Its post-and-rail intent therefore did **not** take
effect; what was adopted is a worm-fence variant whose post_* values are
inert. The gate enforced authority correctly; the proposer's genre reading
was sloppy in exactly the way §C2 predicts for this model class. A smith
wanting the Codori post-and-rail variant must set `fence_type` from the
layer record (PLACEMENT) and resubmit.

Also in `rejected.jsonl`: a PLACEMENT probe against the real `fence_wall.py`
by the evidence suite (labelled as such in the manifest), rejected at G1.

## Check 4 — surface markers on a NON-GEOMETRY target

Target: `examples/constraint_governor_config.py` — a constraint-governor
configuration (caps/floors/deadband, after the fleet's constraint-governor
crate) written in the same surface convention, with a pure deterministic
`mint()` simulating governor ticks. Through the same gate, unchanged:

- V1 `deadband_frac 0.10→0.20, cap_mbps 21→18` — **adopted at G5**
  (`proposals/gov_v1_pass.json`; registry line in `adopted.jsonl`).
- V1 attempting the SMITH key `max_refusals` — **rejected at G1**
  (`proposals/gov_smith_probe.json`; line in `rejected.jsonl`).

The asset is the gate, not the builders.
