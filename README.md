# adoption-gate

An adoption gate for model-proposed changes, lifted out of the Gettysburg
genre-smith builders (§C2 of `round4-genre-smith.md`) into plain,
stdlib-only Python. No Blender, no third-party dependencies.

A competent-but-careless proposer (a local model, an agent, a human) suggests
changes to a file that carries **law** — numbers and rules that must not move
silently. The file declares its own edit authority, and the gate enforces it:

- **`PARAMS`** — every tunable is a `(default, range-or-choices, SURFACE, note)`
  tuple. `SURFACE` is the edit authority: `VARIANT` (a proposer may set it,
  inside the range), `PLACEMENT` (set from an external record; never invented),
  `SMITH` (only the domain owner changes it).
- **`INVARIANT` blocks** — text between `# >>> INVARIANT` and `# <<< INVARIANT`
  markers is hashed (sha256, first 16 hex). Any edit to the law changes the hash.
- **`resolve()`** — applies overrides; unknown names raise; out-of-range values
  are clamped **and recorded**. A recorded clamp is a rejection, never a
  silent fix.
- **`mint(seed, params)`** (optional, pure Python) — the target's deterministic
  builder. The gate runs it twice per seed in separate processes; differing
  hashes, a `clamped` receipt, or `genre_ok != true` all reject.

## The gate (spec §C2, cheapest first, stop at first failure)

| Step | Check |
|---|---|
| G0 Intake | Manifest present and complete; base file hash matches; every new fact/number carries a tag (`digest` / `A-smith` / `Q`); a `[Q]` fact can never become an invariant unsourced |
| G1 Scope | V1: every key exists in `PARAMS` and is `VARIANT` (PLACEMENT and SMITH keys refused); unknown keys refused; INVARIANT hash unchanged; imports limited to `bpy, math, random, json, hashlib, sys, os, contextlib`; no `eval`/`exec`/`__import__`, no banned calls, no file writes via `open(..., 'w')` |
| G2 Run | `resolve()` with clamp recording (any clamp fails); deterministic mint (twice per seed, separate processes, same hash and triangle/work count); `genre_ok: true` |
| G3 Review | V2 proposals (and V1s that change the readout class) require recorded smith approval (`manifest.smith_review.approved`); for a new asset the INVARIANT diff against the base is extracted into the verdict for the reviewer |
| G5 Register | Adopted: file hash + invariant hash + resolved params appended to the registry. Rejected: **every** rejection is appended to `rejected.jsonl` with the step and the exact reason, so failure patterns stay visible |

G4 (texture smoke in the original spec) is a Blender/texture step and is out
of scope for the headless gate; see "Lifted vs rewritten" below.

## Install

```console
$ pip install adoption-gate         # installs the `adoption-gate` console script
```

or run from a source checkout without installing:

```console
$ PYTHONPATH=src python3 -m adoption_gate.cli hash examples/constraint_governor_config.py
```

Tests (pytest):

```console
$ python -m pytest -q tests
```

## Use

```console
$ adoption-gate hash path/to/target.py        # file_sha + invariant_hash for a manifest
$ adoption-gate check proposal.json --registry adopted.jsonl --rejected rejected.jsonl
```

A V1 proposal manifest:

```json
{
  "kind": "V1",
  "base": "fence_wall.py",
  "base_sha": "053db77862a523ee",
  "changes": "post-and-rail with 5 rails for the Codori lane",
  "overrides": {"post_rails": 5},
  "facts": [{"text": "Codori lane fences were post-and-rail", "tag": "digest"}],
  "author": "qwen3-coder-30b"
}
```

Exit code 0 = adopted (and registered), 1 = rejected (and appended to
`rejected.jsonl`). Programmatic use: `from adoption_gate import run_gate`.

A target needs no geometry and no Blender: `examples/constraint_governor_config.py`
is a constraint-governor configuration written in the same surface convention,
and the gate adopts/rejects proposals against it unchanged — the asset is the
gate, not the builders.

## Lifted vs rewritten

**Lifted faithfully** from the four genre builders (`fence_wall`, `farmstead`,
`napoleon`, `orchard` — identical kernel in all four):

- the `PARAMS` tuple shape and the VARIANT/PLACEMENT/SMITH surfaces;
- `invariant_hash()` — the same line-scan over the INVARIANT markers, the same
  sha256/16-hex truncation (verified: the gate reproduces `fence_wall`'s
  registry values `file_sha 053db77862a523ee`, `invariant_hash b2cf5d4afd8073ee`
  exactly, without importing the builder or `bpy`);
- `resolve()` — same clamp-and-record semantics, same unknown-key error;
- the receipt discipline (`clamped`, `genre_ok`, determinism by re-mint).

**Rewritten / adapted:**

- The builders extract `PARAMS` by executing the module (which imports `bpy`).
  The gate extracts it statically with `ast.literal_eval` — that is the whole
  lift-out, and it works because the builders keep `PARAMS` a literal.
- G2's run in the spec is headless Blender on the Thor. The gate's headless
  form: if the target defines a pure `mint(seed, params)`, it is run twice per
  seed in subprocesses. If it does not (the four Blender builders), determinism
  is checked over the resolved-params receipt in two separate processes and the
  receipt is labelled `params-receipt (… Blender run deferred)` — the Blender
  mint remains the builders' own `--selftest`, not re-implemented here.
- G1's import allow-list and banned-call scan are new code implementing the
  spec's scope row (the builders only state the rule in prose).
- G3 is recorded, not adjudicated: the gate extracts the invariant diff and
  requires a recorded smith approval; it does not pretend to be the smith.
- G4 (texture smoke) is not implemented — it needs the texture pipeline, not
  the gate.

## Evidence

The source repository carries the four Duet Round 6 checks as run on
2026-12-28: the headless CLI run, the must-fail/must-pass suite
(`tests/test_gate.py`), a real Qwen3-Coder-30B proposal against the
real `fence_wall.py` (adopted at G5; raw model response preserved), the
constraint-governor non-geometry target, and the resulting `adopted.jsonl` /
`rejected.jsonl`.

## Development

```console
$ python -m pytest -q tests
```

The gate is stdlib-only and holds no open file handles: the suite passes
under `python -W error::ResourceWarning -m pytest -q tests`.
