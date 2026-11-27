"""Architect constructive discovery modules for krohn-rhodes-sequence-decompiler.

Epistemic boundary: @architect emits constructive machine-checkable witnesses to
artifacts/theorem_ledger.json and NEVER imports formalist/ or self-certifies claims.
"""

from __future__ import annotations

from .track_a_primitives import build_claim_a1, build_claim_a2
from .track_b_hierarchy import build_claim_b1, build_claim_b2
from .track_c_arithmetic import build_claim_c1, build_claim_c2, build_claim_c3
from .track_d_decompiler import build_claim_d1, build_claim_d2, write_all_example_models
from .traps import build_all_gate0_traps, write_gate0_ledger

__all__ = [
    "build_all_gate0_traps",
    "build_claim_a1",
    "build_claim_a2",
    "build_claim_b1",
    "build_claim_b2",
    "build_claim_c1",
    "build_claim_c2",
    "build_claim_c3",
    "build_claim_d1",
    "build_claim_d2",
    "write_all_example_models",
    "write_gate0_ledger",
]
