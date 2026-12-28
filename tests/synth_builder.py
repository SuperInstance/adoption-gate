"""Synthetic geometry-style target in the builders' surface convention.
Stands in for a Foundry builder in the must-fail suite: same PARAMS tuple
shape, same INVARIANT markers, a pure deterministic mint() instead of bpy."""
import hashlib
import json
import random

ASSET = "synth_fence"

PARAMS = {
    "rails":        (4, (3, 5), "VARIANT", "rails per panel"),
    "rail_length_m": (3.35, (3.0, 3.7), "VARIANT", "split rail length"),
    "fence_type":   ("worm", ["worm", "post_rail"], "PLACEMENT", "set from the layer record"),
    "sturdiness":   (0.85, (0.0, 1.0), "SMITH", "smith-set condition law"),
}

# >>> INVARIANT: synth law (hashed by the adoption gate; do not edit)
CROSS_MIN_MINUTES = 1
CROSS_MAX_MINUTES = 3
BREAKS_FORMATION = True
# <<< INVARIANT


def mint(seed, params):
    rng = random.Random(seed * 1000 + params["rails"])
    total = sum(rng.random() for _ in range(params["rails"]))
    payload = json.dumps({"params": params, "total": round(total, 9)}, sort_keys=True)
    return {"hash": hashlib.sha256(payload.encode()).hexdigest()[:16],
            "tris": params["rails"] * 24, "genre_ok": True, "clamped": []}
