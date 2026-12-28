"""constraint_governor_config.py -- a NON-GEOMETRY surface target.

A configuration surface for a constraint governor (caps / floors / deadband
allocation, in the shape of the fleet's constraint-governor crate), written
in the builders' surface convention to prove the adoption gate is about the
surfaces, not about geometry: PARAMS with VARIANT / PLACEMENT / SMITH edit
authority, an INVARIANT block, and a pure deterministic mint().

mint(seed, params) simulates `ticks` governor ticks over a seeded demand
stream and returns the receipt the gate checks: hash, tris (here: ticks
processed — the field name is the builders'; the count is the work done),
genre_ok (here: no allocation ever violated cap or floor).
"""
import hashlib
import json
import random

ASSET = "constraint_governor_config"

PARAMS = {
    "cap_mbps":        (21.0, (1.0, 100.0), "VARIANT", "courtesy throttle cap for the download governor"),
    "deadband_frac":   (0.10, (0.05, 0.50), "VARIANT", "reallocate only when demand moves past this fraction of cap"),
    "floor_mbps":      (1.0, (0.0, 5.0), "PLACEMENT", "set by the fleet plan; never invented by a proposer"),
    "max_refusals":    (3, (1, 10), "SMITH", "attempts per day before the queue stops; only the smith changes it"),
    "ticks":           (200, (10, 1000), "VARIANT", "simulation length for the receipt"),
}

# >>> INVARIANT: governor law (hashed by the adoption gate; do not edit)
# An allocation never exceeds its cap and never drops below its floor.
# Refusals (demand above cap) are counted, never silent.
# Reallocation happens only on a deadband crossing (snap timing).
CAP_NEVER_EXCEEDED = True
FLOOR_NEVER_DROPPED = True
REFUSALS_COUNTED = True
# <<< INVARIANT


def mint(seed, params):
    rng = random.Random(seed)
    cap, floor = params["cap_mbps"], params["floor_mbps"]
    alloc, refusals, reallocs = floor, 0, 0
    ok = True
    for _ in range(int(params["ticks"])):
        demand = rng.random() * cap * 2.0
        if abs(max(demand, floor) - alloc) > params["deadband_frac"] * cap:
            reallocs += 1
            if demand > cap:
                refusals += 1
            alloc = min(max(demand, floor), cap)
        ok &= floor <= alloc <= cap
    payload = json.dumps({"alloc": round(alloc, 6), "refusals": refusals,
                          "reallocs": reallocs, "params": params}, sort_keys=True)
    return {"hash": hashlib.sha256(payload.encode()).hexdigest()[:16],
            "tris": int(params["ticks"]), "genre_ok": ok, "clamped": [],
            "refusals": refusals, "reallocations": reallocs}
