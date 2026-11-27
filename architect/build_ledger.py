"""Build & Write Complete 18-Claim Epistemic Ledger (TRAP_1..9 + A1..D2).

Executes under /usr/bin/python3 -I with signal.alarm(20) per stage, emits all
examples/*.json models and artifacts/theorem_ledger.json with ZERO floats.
"""

from __future__ import annotations

import json
from pathlib import Path
import signal
import sys
from typing import Dict, Optional

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

if "set_int_max_str_digits" in sys.__dict__:
    sys.set_int_max_str_digits(0)

from architect.track_a_primitives import build_claim_a1, build_claim_a2
from architect.track_b_hierarchy import build_claim_b1, build_claim_b2
from architect.track_c_arithmetic import build_claim_c1, build_claim_c2, build_claim_c3
from architect.track_d_decompiler import (
    build_claim_d1,
    build_claim_d2,
    write_all_example_models,
)
from architect.traps import build_all_gate0_traps


def _alarm_begin(seconds: int = 20) -> None:
    if "alarm" in signal.__dict__:
        signal.alarm(seconds)


def _alarm_end() -> None:
    if "alarm" in signal.__dict__:
        signal.alarm(0)


def build_complete_ledger(output_path: Optional[Path] = None) -> Path:
    root = Path(_PROJECT_ROOT)
    target = output_path if output_path is not None else (root / "artifacts" / "theorem_ledger.json")
    target.parent.mkdir(parents=True, exist_ok=True)

    write_all_example_models(root / "examples")

    claims: Dict[str, Dict[str, object]] = {}
    trap_claims = build_all_gate0_traps()
    for idx in range(1, 10):
        cid = f"TRAP_{idx}"
        claims[cid] = trap_claims[cid]

    track_builders = [
        build_claim_a1,
        build_claim_a2,
        build_claim_b1,
        build_claim_b2,
        build_claim_c1,
        build_claim_c2,
        build_claim_c3,
        build_claim_d1,
        build_claim_d2,
    ]
    for fn in track_builders:
        entry = fn()
        claims[str(entry["claim_id"])] = entry

    _alarm_begin(20)
    try:
        ledger = {
            "schema_version": 1,
            "generator": "krohn_rhodes_decompiler",
            "claims": claims,
        }
        target.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
        return target
    finally:
        _alarm_end()


def main() -> int:
    out_path = build_complete_ledger()
    parsed = json.loads(out_path.read_text(encoding="utf-8"))
    claims = parsed["claims"]
    print(f"Wrote {len(claims)} claims to {out_path}")
    for cid, entry in claims.items():
        print(f"  {cid:6s}: {entry['verdict']} [{entry['complexity_regime']}] - {entry['title']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
