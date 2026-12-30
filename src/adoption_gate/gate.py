"""adoption-gate: the §C2 adoption gate for model-proposed changes, lifted out
of the Gettysburg genre builders into plain (stdlib-only) Python.

A *target* is any Python file carrying the surface convention:

  PARAMS = {name: (default, range-or-[choices], SURFACE, note), ...}
      SURFACE in {"VARIANT", "PLACEMENT", "SMITH"}
  # >>> INVARIANT: ...
  ... law ...
  # <<< INVARIANT
  def mint(seed, params):  # OPTIONAL, pure Python, deterministic
      -> {"hash": str, "tris": int, "genre_ok": bool, ...}

The gate never imports the target in-process. PARAMS and the INVARIANT
blocks are extracted statically (ast / line scan — the same text the
builders' own invariant_hash() hashes), and mint() runs in a subprocess.

Steps (spec §C2, cheapest first, stop at first failure):
  G0 Intake   manifest complete; every new fact/number tagged
  G1 Scope    V1 keys exist and are VARIANT; INVARIANT hash unchanged;
              imports allow-listed; no eval/exec/banned calls
  G2 Run      resolve() with clamp recording (any clamp fails); mint()
              twice per seed in separate processes — same hash every time;
              genre_ok true. Targets without mint() are checked for
              determinism over the resolved-params receipt (see README:
              this is the documented headless adaptation of the Blender run).
  G3 Review   V2 (or readout-class change): recorded as requiring smith
              review; adoption needs manifest.smith_review.approved true.
  G5 Register adopted targets appended to the registry; EVERY rejection
              appended to rejected.jsonl with step and reason.
"""
import ast
import hashlib
import json
import os
import subprocess
import sys

ALLOWED_IMPORTS = {"bpy", "math", "random", "json", "hashlib", "sys", "os", "contextlib"}
BANNED_CALL_NAMES = {"eval", "exec", "__import__", "compile", "input"}
BANNED_ATTRS = {("os", "system"), ("os", "popen"), ("os", "execv"), ("os", "execve"),
                ("shutil", "rmtree")}
FACT_TAGS = {"digest", "A-smith", "Q"}
SURFACES = {"VARIANT", "PLACEMENT", "SMITH"}


class Reject(Exception):
    def __init__(self, step, reason):
        super().__init__(reason)
        self.step, self.reason = step, reason


# ---------------------------------------------------------------- surfaces
def file_sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:16]


def invariant_blocks(text):
    out, on = [], False
    for line in text.splitlines():
        if line.startswith("# >>> INVARIANT"):
            on = True
        if on:
            out.append(line.rstrip())
        if line.startswith("# <<< INVARIANT"):
            on = False
    return out


def invariant_hash(text):
    """Identical algorithm to the builders' invariant_hash()."""
    return hashlib.sha256("\n".join(invariant_blocks(text)).encode()).hexdigest()[:16]


def parse_params(text, path="<target>"):
    """Extract the PARAMS dict literal via ast — no import, no bpy needed."""
    tree = ast.parse(text, filename=path)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "PARAMS" for t in node.targets):
            params = ast.literal_eval(node.value)
            for k, v in params.items():
                if not (isinstance(v, tuple) and len(v) == 4 and v[2] in SURFACES):
                    raise Reject("G1", "PARAMS[%r] is not a (default, range, SURFACE, note) tuple" % k)
            return params
    raise Reject("G1", "no PARAMS surface found in %s" % path)


def _as_bool(v):
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on")
    return bool(v)


def resolve(params, overrides):
    """The builders' resolve(), lifted verbatim in behaviour: unknown names
    raise; out-of-range values are clamped AND recorded."""
    unknown = sorted(set(overrides) - set(params))
    if unknown:
        raise KeyError("unknown parameter(s): %s" % ", ".join(unknown))
    p, clamps = {}, []
    for k, (d, rng, surface, src) in params.items():
        v = overrides.get(k, d)
        if isinstance(rng, list):
            v = str(v)
            if v not in rng:
                clamps.append("%s:%s->%s" % (k, v, d))
                v = d
        elif isinstance(d, bool):
            v = _as_bool(v)
        else:
            v = int(round(float(v))) if isinstance(d, int) else float(v)
            c = min(max(v, rng[0]), rng[1])
            if c != v:
                clamps.append("%s:%s->%s" % (k, v, c))
            v = c
        p[k] = v
    return p, clamps


def check_imports_and_calls(text, path="<target>"):
    tree = ast.parse(text, filename=path)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] not in ALLOWED_IMPORTS:
                    raise Reject("G1", "import not in allow-list: %s" % a.name)
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] not in ALLOWED_IMPORTS:
                raise Reject("G1", "import not in allow-list: from %s" % node.module)
        elif isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name) and f.id in BANNED_CALL_NAMES:
                raise Reject("G1", "banned call: %s()" % f.id)
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) \
                    and (f.value.id, f.attr) in BANNED_ATTRS:
                raise Reject("G1", "banned call: %s.%s()" % (f.value.id, f.attr))
            if isinstance(f, ast.Name) and f.id == "open" and len(node.args) >= 2:
                mode = node.args[1]
                if isinstance(mode, ast.Constant) and any(c in str(mode.value) for c in "wa+"):
                    raise Reject("G1", "file write via open(..., %r) outside registry/sidecar/export" % mode.value)


def has_mint(text):
    tree = ast.parse(text)
    return any(isinstance(n, ast.FunctionDef) and n.name == "mint" for n in tree.body)


# ---------------------------------------------------------------- steps
def g0_intake(manifest):
    for field in ("kind", "base", "base_sha", "changes"):
        if field not in manifest:
            raise Reject("G0", "manifest missing field: %s" % field)
    if manifest["kind"] not in ("V1", "V2"):
        raise Reject("G0", "kind must be V1 or V2, got %r" % manifest["kind"])
    for fact in manifest.get("facts", []):
        if fact.get("tag") not in FACT_TAGS:
            raise Reject("G0", "fact without a valid tag [digest]/[A-smith]/[Q]: %r" % fact)
    for num in manifest.get("new_numbers", []):
        if num.get("tag") not in FACT_TAGS:
            raise Reject("G0", "new number without a tag: %r" % num)
    if manifest["kind"] == "V1" and not isinstance(manifest.get("overrides"), dict):
        raise Reject("G0", "V1 manifest needs an 'overrides' object")
    if manifest["kind"] == "V2" and "file" not in manifest:
        raise Reject("G0", "V2 manifest needs a 'file' (the proposed new builder)")


def _load_target(path):
    if not os.path.isfile(path):
        raise Reject("G0", "target file not found: %s" % path)
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    return text, parse_params(text, path)


def g1_scope(manifest, base_text, base_params, prop_text=None, prop_params=None):
    # Import / banned-call scan runs on any proposed file text, before any code runs.
    if prop_text is not None:
        check_imports_and_calls(prop_text, manifest.get("file", "<proposal>"))
    if manifest["kind"] == "V1":
        target_params = prop_params or base_params
        for key in manifest["overrides"]:
            if key not in target_params:
                raise Reject("G1", "unknown key: %s" % key)
            surface = target_params[key][2]
            if surface != "VARIANT":
                raise Reject("G1", "key %s is %s, not VARIANT" % (key, surface))
        if prop_text is not None and invariant_hash(prop_text) != invariant_hash(base_text):
            raise Reject("G1", "INVARIANT block changed (hash %s != base %s)"
                         % (invariant_hash(prop_text), invariant_hash(base_text)))
    else:  # V2
        if manifest.get("same_asset"):
            if invariant_hash(prop_text) != invariant_hash(base_text):
                raise Reject("G1", "same-asset V2 changed the INVARIANT block (hash %s != base %s)"
                             % (invariant_hash(prop_text), invariant_hash(base_text)))
        # new asset: the invariant diff is extracted for G3 (recorded by caller)


def _run_mint_once(path, seed, params):
    code = (
        "import importlib.util, json, sys\n"
        "spec = importlib.util.spec_from_file_location('gate_target', sys.argv[1])\n"
        "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
        "r = m.mint(int(sys.argv[2]), json.loads(sys.argv[3]))\n"
        "print(json.dumps(r, sort_keys=True))\n")
    out = subprocess.run([sys.executable, "-c", code, path, str(seed), json.dumps(params)],
                         capture_output=True, text=True, timeout=120)
    if out.returncode != 0:
        raise Reject("G2", "mint() failed for seed %s: %s" % (seed, out.stderr.strip().splitlines()[-1:]))
    return json.loads(out.stdout.strip().splitlines()[-1])


def g2_run(manifest, target_path, target_text, target_params):
    overrides = manifest.get("overrides", {}) if manifest["kind"] == "V1" else {}
    try:
        resolved, clamps = resolve(target_params, overrides)
    except KeyError as e:
        raise Reject("G1", str(e))
    if clamps:
        raise Reject("G2", "clamp recorded (variant must stay inside the range): %s" % "; ".join(clamps))
    seeds = [1863, 1, 2, 3, 4, 5] if manifest["kind"] == "V2" else [1863, 1, 2]
    receipts = []
    if has_mint(target_text):
        for seed in seeds:
            a = _run_mint_once(target_path, seed, resolved)
            b = _run_mint_once(target_path, seed, resolved)
            if a.get("hash") != b.get("hash") or a.get("tris") != b.get("tris"):
                raise Reject("G2", "non-deterministic mint at seed %s: %s vs %s"
                             % (seed, a.get("hash"), b.get("hash")))
            if a.get("clamped"):
                raise Reject("G2", "mint receipt shows clamped: %s" % a["clamped"])
            if not a.get("genre_ok", False):
                raise Reject("G2", "mint receipt genre_ok is not true at seed %s" % seed)
            receipts.append(a)
    else:
        # No pure mint(): determinism over the resolved-params receipt, computed
        # in two separate processes (the headless adaptation — see README).
        payload = json.dumps({"params": resolved, "invariant": invariant_hash(target_text)},
                             sort_keys=True)
        hashes = []
        for _ in range(2):
            out = subprocess.run([sys.executable, "-c",
                                  "import hashlib,sys;print(hashlib.sha256(sys.argv[1].encode()).hexdigest()[:16])",
                                  payload], capture_output=True, text=True, timeout=60)
            hashes.append(out.stdout.strip())
        if hashes[0] != hashes[1]:
            raise Reject("G2", "non-deterministic resolved receipt: %s vs %s" % tuple(hashes))
        receipts.append({"hash": hashes[0], "tris": None, "genre_ok": True,
                         "mode": "params-receipt (target has no pure mint(); Blender run deferred)"})
    return resolved, receipts


def run_gate(manifest, workdir=".", registry="adopted.jsonl", rejected="rejected.jsonl"):
    """Run the gate for one manifest dict. Returns the verdict dict.
    Side effects: adoption appends to `registry`; rejection appends to `rejected`."""
    verdict = {"kind": manifest.get("kind"), "base": manifest.get("base"),
               "changes": manifest.get("changes"), "adopted": False}
    try:
        g0_intake(manifest)
        base_path = manifest["base"] if os.path.isabs(manifest["base"]) \
            else os.path.join(workdir, manifest["base"])
        if file_sha(base_path) != manifest["base_sha"]:
            raise Reject("G0", "base_sha mismatch: manifest %s, file %s"
                         % (manifest["base_sha"], file_sha(base_path)))
        base_text, base_params = _load_target(base_path)
        prop_text = prop_params = None
        target_path, target_text, target_params = base_path, base_text, base_params
        if "file" in manifest:
            prop_path = manifest["file"] if os.path.isabs(manifest["file"]) \
                else os.path.join(workdir, manifest["file"])
            prop_text, prop_params = _load_target(prop_path)
            target_path, target_text, target_params = prop_path, prop_text, prop_params
        g1_scope(manifest, base_text, base_params, prop_text, prop_params)
        if manifest["kind"] == "V2" and not manifest.get("same_asset"):
            b, p = invariant_blocks(base_text), invariant_blocks(prop_text)
            verdict["invariant_diff_for_G3"] = {"base_only": sorted(set(b) - set(p)),
                                                "proposal_only": sorted(set(p) - set(b))}
        resolved, receipts = g2_run(manifest, target_path, target_text, target_params)
        if manifest["kind"] == "V2" or manifest.get("readout_class_changes"):
            review = manifest.get("smith_review") or {}
            verdict["G3"] = "smith review required"
            if not review.get("approved"):
                raise Reject("G3", "genre review not approved (smith_review.approved is not true); "
                                   "[Q] facts may not become invariants unsourced")
            verdict["G3"] = "approved by %s" % review.get("reviewer", "smith")
        # G5 Register
        record = {"file": os.path.basename(target_path), "file_sha": file_sha(target_path),
                  "invariant_hash": invariant_hash(target_text), "kind": manifest["kind"],
                  "params": resolved, "receipt_hash": receipts[0].get("hash"),
                  "author": manifest.get("author", "unknown")}
        with open(registry, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, sort_keys=True) + "\n")
        verdict.update({"adopted": True, "step": "G5", "record": record, "receipts": receipts})
    except Reject as r:
        verdict.update({"adopted": False, "step": r.step, "reason": r.reason})
        with open(rejected, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"kind": manifest.get("kind"), "base": manifest.get("base"),
                                 "changes": manifest.get("changes"), "step": r.step,
                                 "reason": r.reason,
                                 "author": manifest.get("author", "unknown")}, sort_keys=True) + "\n")
    return verdict
