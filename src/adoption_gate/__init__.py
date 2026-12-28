"""adoption-gate — the §C2 adoption gate for model-proposed changes.

Stdlib only. See gate.py for the step definitions and AGENTS.md for use.
"""
from .gate import (ALLOWED_IMPORTS, Reject, file_sha, invariant_blocks,
                   invariant_hash, parse_params, resolve, run_gate)

__version__ = "0.1.0"
__all__ = ["ALLOWED_IMPORTS", "Reject", "file_sha", "invariant_blocks",
           "invariant_hash", "parse_params", "resolve", "run_gate", "__version__"]
