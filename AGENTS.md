# AGENTS.md — using `adoption-gate` without a tutor

Written for an AI agent (or a human's agent) picking up this package cold.
Everything here is backed by a test in `tests/test_gate.py` or a record in
`evidence/`; if this file and the code disagree, the code and its tests win —
file the disagreement as a documentation bug.

## What this package is for

Use it when a proposer (local model, agent, human) suggests changes to a file
that carries law — invariants that must not move silently — and you need the
proposal checked mechanically, cheapest first, with every rejection recorded.

Do not use it as a sandbox (the G1 scan is a scope check, not a security
boundary), as a reviewer (G3 records a human/domain-owner approval; the gate
never adjudicates genre, taste, or truth), or for files without the surface
convention (no `PARAMS`, no INVARIANT markers — the gate rejects them at G1
with "no PARAMS surface found", which is the correct answer, not a bug).

## Decision tree

**What are you proposing?**

| Your proposal | Kind | Needs smith review? |
|---|---|---|
| Override values on an adopted target | `V1` | No — unless `readout_class_changes` is true. The ranges are the review: a VARIANT value inside its range was judged when the range was set |
| A new file derived from an adopted one, same asset | `V2` + `same_asset: true` | Yes (G3), and the INVARIANT hash must equal the base's |
| A new file for a new asset | `V2` | Yes (G3); the gate extracts the INVARIANT diff into the verdict for the reviewer |

**Which step will kill it?** Read the failure table before submitting; the
gate stops at the first failure and the rejection names the step.

## Failure modes and remedies

| Step | Symptom (reason text starts) | Cause | Remedy |
|---|---|---|---|
| G0 | `manifest missing field` / `base_sha mismatch` | Manifest incomplete, or the base file moved since the manifest was written | Complete the manifest; re-run `adoption-gate hash <base>` and use the fresh `file_sha` |
| G0 | `fact without a valid tag` / `new number without a tag` | A new fact/number lacks `[digest]` / `[A-smith]` / `[Q]` provenance | Tag it. A `[Q]` (your own claim) is allowed in a proposal but can never become an invariant until the smith sources it |
| G1 | `key X is PLACEMENT, not VARIANT` (or SMITH) | V1 tried to set a key outside proposer authority | PLACEMENT values come from the external record — cite it and have it set by the record's owner; SMITH values are the domain owner's alone |
| G1 | `unknown key: X` | Key not in the target's `PARAMS` | Adding a parameter is a V2 (new file through the gate), never a V1 |
| G1 | `INVARIANT block changed` | The proposal file's hashed law differs from the base | Same-asset proposals never edit INVARIANT text — including whitespace inside the markers; the hash is over the exact lines |
| G1 | `import not in allow-list` / `banned call` | Proposal code imports outside `bpy, math, random, json, hashlib, sys, os, contextlib`, or calls `eval`/`exec`/etc. | Stay inside the allow-list; there is no appeal at this step |
| G2 | `clamp recorded` | A value fell outside its range and `resolve()` clamped it | Submit the value inside the range. The clamp is recorded precisely so a variant cannot lean on it |
| G2 | `non-deterministic mint` | `mint()` drew from an unseeded/global stream, wall clock, or dict-order luck | Draw all randomness from a stream seeded by `(seed, part-name)` — the builders' `_stream()` pattern |
| G2 | `mint receipt genre_ok is not true` | The target's own checks failed on the resolved params | Read the target's checks; the combination, not the gate, is wrong |
| G3 | `genre review not approved` | V2 (or readout change) without `smith_review.approved: true` | Route the invariant diff (in the verdict) to the smith; record who approved |

## Recipes (copyable)

### 1. Propose a variant

```console
$ adoption-gate hash fence_wall.py
{"file": "fence_wall.py", "file_sha": "053db77862a523ee", "invariant_hash": "b2cf5d4afd8073ee"}
$ cat > proposal.json <<'EOF'
{"kind": "V1", "base": "fence_wall.py", "base_sha": "053db77862a523ee",
 "changes": "5 rails for the Codori lane", "overrides": {"post_rails": 5},
 "facts": [], "author": "my-agent"}
EOF
$ adoption-gate check proposal.json --registry adopted.jsonl --rejected rejected.jsonl
```

Exit 0 and one appended registry line = adopted. Exit 1 = read `step` and
`reason` in the output (and in `rejected.jsonl`); fix exactly that and resubmit.

### 2. Make a file gateable (the surface convention)

```python
PARAMS = {
    "size":  (10, (1, 100), "VARIANT", "why this range"),
    "origin": ("layer", ["layer", "survey"], "PLACEMENT", "set from the record"),
    "law":   (3, (1, 10), "SMITH", "owner-only"),
}
# >>> INVARIANT: the law (hashed by the adoption gate; do not edit)
NEVER_EXCEEDS = True
# <<< INVARIANT

def mint(seed, params):  # optional; pure + deterministic if present
    ...
    return {"hash": ..., "tris": ..., "genre_ok": True, "clamped": []}
```

`PARAMS` must be a literal dict of 4-tuples — the gate reads it with
`ast.literal_eval` and never imports your file in-process.

### 3. Read the failure pattern

`rejected.jsonl` is the point: group it by `step`/`reason` to see which part
of the surface a proposer keeps misreading (the spec's reason for keeping it).

## Invariants you can rely on

- The gate never imports a target in-process; `mint()` runs in a subprocess.
- `invariant_hash()` here is byte-identical to the genre builders' own
  (same lines, same truncation) — hashes are comparable across both worlds.
- Every rejection is appended to `rejected.jsonl`; every adoption to the
  registry. A verdict with no line in either file did not happen.
- Steps run cheapest-first and stop at the first failure; a proposal rejected
  at G1 was never executed.

## Where the bodies are buried

`README.md` §"Lifted vs rewritten" — read it before trusting G2 on a Blender
builder: without a pure `mint()`, G2 checks determinism over the
resolved-params receipt and labels it `params-receipt`; the Blender mint is
the builders' own `--selftest`, deliberately not re-implemented.
`evidence/README.md` — what the four adoption checks actually showed,
including the warts.
