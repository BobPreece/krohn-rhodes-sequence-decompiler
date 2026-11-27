"""7-Subcommand CLI for krohn-rhodes-sequence-decompiler.

Subcommands:
1. decompile        -- decompile JSON model into minimal DFA, monoid, KR cascade & .py transducer
2. audit-checkpoint -- run LLL snapping + optional W_b stripping + HNF bisimulation / BFS falsifier
3. classify-monoid  -- print |M|, Green's eggbox summary, 6-tier placement & Holonomy cascade
4. audit-float-cliffs -- verify exact integer IEEE-754 bfloat16/float32 horizon cliffs
5. audit-traps      -- construct & write Gate 0 sanity traps TRAP_1..TRAP_9
6. tournament       -- run >=500-instance Grand Sequence Verification Tournament
7. render-atlas     -- render all 10 deterministic zero-float 1400x900 SVGs
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import signal
import sys
from typing import Dict, List, Optional, Sequence

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from .automata import get_canonical_dfa, get_canonical_monoid
from .decompiler import (
    audit_checkpoint_against_spec,
    audit_ieee754_horizon_cliffs,
    decompile_sequence_model,
)
from .io_schema import load_sequence_model_json


def _alarm_begin(seconds: int = 20) -> None:
    if "alarm" in signal.__dict__:
        signal.alarm(seconds)


def _alarm_end() -> None:
    if "alarm" in signal.__dict__:
        signal.alarm(0)


def _cmd_decompile(args: argparse.Namespace) -> int:
    _alarm_begin(20)
    try:
        spec = load_sequence_model_json(args.input)
        res = decompile_sequence_model(
            spec,
            strip_wb=bool(args.strip_wb),
            snap_lll=bool(args.snap_lll),
            max_states=int(args.max_states),
            max_monoid_size=int(args.max_monoid_size),
        )
        if res["verdict"] == "CERTIFIED_EXACT" and args.output_py:
            out_py = Path(args.output_py)
            out_py.parent.mkdir(parents=True, exist_ok=True)
            out_py.write_text(str(res["python_transducer"]), encoding="utf-8")

        summary: Dict[str, object] = {
            "verdict": res["verdict"],
            "complexity_regime": res["complexity_regime"],
            "model_name": spec.name,
        }
        if res["verdict"] == "CERTIFIED_EXACT":
            mon = res["monoid"]  # type: ignore[assignment]
            dfa_d = res["dfa_dict"]  # type: ignore[assignment]
            summary["num_min_states"] = dfa_d["num_states"]  # type: ignore[index]
            summary["monoid_size"] = mon["monoid_size"]  # type: ignore[index]
            summary["tier_index"] = mon["tier_index"]  # type: ignore[index]
            summary["tier_name"] = mon["tier_name"]  # type: ignore[index]
            summary["cascade_levels"] = mon["cascade_levels"]  # type: ignore[index]
            summary["transducer_exec_verified_words"] = res["transducer_exec_verified_words"]
            if args.output_py:
                summary["output_py"] = str(args.output_py)
        else:
            summary["reason"] = res.get("reason", "Budget exceeded")

        if args.output_json:
            out_j = Path(args.output_json)
            out_j.parent.mkdir(parents=True, exist_ok=True)
            out_j.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

        print(json.dumps(summary, indent=2))
        return 0
    finally:
        _alarm_end()


def _cmd_audit_checkpoint(args: argparse.Namespace) -> int:
    _alarm_begin(20)
    try:
        model = load_sequence_model_json(args.input)
        target_dfa = get_canonical_dfa(args.spec)
        res = audit_checkpoint_against_spec(
            model,
            target_dfa,
            strip_wb=bool(args.strip_wb),
            snap_lll=not bool(args.no_lll),
            max_states=int(args.max_states),
            max_monoid_size=int(args.max_monoid_size),
        )
        printable = {k: v for k, v in res.items() if k != "python_transducer"}
        if args.output_py and "python_transducer" in res:
            out_py = Path(args.output_py)
            out_py.parent.mkdir(parents=True, exist_ok=True)
            out_py.write_text(str(res["python_transducer"]), encoding="utf-8")
            printable["output_py"] = str(args.output_py)
        print(json.dumps(printable, indent=2))
        return 0
    finally:
        _alarm_end()


def _cmd_classify_monoid(args: argparse.Namespace) -> int:
    _alarm_begin(20)
    try:
        res = get_canonical_monoid(args.monoid, max_monoid_size=int(args.max_size))
        if res["status"] != "CERTIFIED_EXACT":
            print(json.dumps(res, indent=2))
            return 0
        out = {
            "name": res["name"],
            "verdict": res["verdict"],
            "complexity_regime": res["complexity_regime"],
            "num_states": res["num_states"],
            "monoid_size": res["monoid_size"],
            "greens_eggbox_summary": {
                "J_classes": res["num_j_classes"],
                "D_classes": res["num_j_classes"],
                "R_classes": res["num_r_classes"],
                "L_classes": res["num_l_classes"],
                "H_classes": res["num_h_classes"],
                "idempotents": res["num_idempotents"],
                "max_subgroup_size": res["max_subgroup_size"],
            },
            "varieties": {
                "is_r_trivial": res["is_r_trivial"],
                "is_r_omega": res["is_r_omega"],
                "is_aperiodic": res["is_aperiodic"],
                "is_solvable": res["is_solvable"],
            },
            "tier_index": res["tier_index"],
            "tier_name": res["tier_name"],
            "reachable_image_subsets_count": res["reachable_image_subsets_count"],
            "power_set_size_avoided": res["power_set_size_avoided"],
            "cascade_levels": res["cascade_levels"],
        }
        print(json.dumps(out, indent=2))
        return 0
    finally:
        _alarm_end()


def _cmd_audit_float_cliffs(_args: argparse.Namespace) -> int:
    _alarm_begin(20)
    try:
        cliffs = audit_ieee754_horizon_cliffs()
        print(json.dumps({"verdict": "CERTIFIED_EXACT", "cliff_table": cliffs}, indent=2))
        return 0
    finally:
        _alarm_end()


def _cmd_audit_traps(args: argparse.Namespace) -> int:
    _alarm_begin(20)
    try:
        from architect.traps import write_gate0_ledger

        out_path = Path(args.output) if args.output else None
        written = write_gate0_ledger(out_path)
        data = json.loads(written.read_text(encoding="utf-8"))
        trap_ids = [f"TRAP_{i}" for i in range(1, 10) if f"TRAP_{i}" in data["claims"]]
        print(
            json.dumps(
                {
                    "ledger_path": str(written),
                    "traps_emitted": len(trap_ids),
                    "trap_ids": trap_ids,
                },
                indent=2,
            )
        )
        return 0
    finally:
        _alarm_end()


def _cmd_tournament(args: argparse.Namespace) -> int:
    _alarm_begin(20)
    try:
        from simulator.grand_tournament import run_grand_tournament

        out_path = str(args.output) if args.output else str(
            Path(_PROJECT_ROOT) / "artifacts" / "grand_tournament_summary.json"
        )
        summary = run_grand_tournament(seed=int(args.seed), output_path=out_path)
        print(
            json.dumps(
                {
                    "output_path": out_path,
                    "seed": summary["seed"],
                    "total_instances": summary["total_instances"],
                    "certified_exact_count": summary["certified_exact_count"],
                    "falsified_counterexample_count": summary["falsified_counterexample_count"],
                    "open_budget_exceeded_count": summary["open_budget_exceeded_count"],
                    "all_certificates_verified": summary["all_certificates_verified"],
                },
                indent=2,
            )
        )
        return 0
    finally:
        _alarm_end()


def _cmd_render_atlas(args: argparse.Namespace) -> int:
    _alarm_begin(20)
    try:
        from simulator.svg_atlas import render_all_atlas

        out_dir = str(args.output_dir) if args.output_dir else str(Path(_PROJECT_ROOT) / "plots")
        rendered = render_all_atlas(output_dir=out_dir)
        print(
            json.dumps(
                {
                    "output_dir": out_dir,
                    "figures_rendered": len(rendered),
                },
                indent=2,
            )
        )
        return 0
    finally:
        _alarm_end()


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="krohn_rhodes_decompiler",
        description="Exact-Z/Q Mechanistic Sequence Decompiler & Krohn-Rhodes Classifier",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_dec = sub.add_parser("decompile", help="Decompile external JSON sequence model")
    p_dec.add_argument("--input", required=True, help="Path to input JSON model")
    p_dec.add_argument("--output-py", default=None, help="Output path for standalone .py transducer")
    p_dec.add_argument("--output-json", default=None, help="Optional output JSON summary path")
    p_dec.add_argument("--strip-wb", action="store_true", help="Zero out additive bias W_b := 0")
    p_dec.add_argument("--snap-lll", action="store_true", help="Apply simultaneous LLL snapping")
    p_dec.add_argument("--max-states", type=int, default=250)
    p_dec.add_argument("--max-monoid-size", type=int, default=250)
    p_dec.set_defaults(func=_cmd_decompile)

    p_aud = sub.add_parser("audit-checkpoint", help="Audit noisy/parasitic checkpoint vs spec")
    p_aud.add_argument("--input", required=True, help="Path to checkpoint JSON")
    p_aud.add_argument("--spec", required=True, help="Canonical target spec name (e.g. S_5, A_5, Z_2)")
    p_aud.add_argument("--strip-wb", action="store_true", help="Strip parasitic additive W_b := 0")
    p_aud.add_argument("--no-lll", action="store_true", help="Disable LLL rational snapping")
    p_aud.add_argument("--output-py", default=None, help="Optional path for certified .py transducer")
    p_aud.add_argument("--max-states", type=int, default=250)
    p_aud.add_argument("--max-monoid-size", type=int, default=250)
    p_aud.set_defaults(func=_cmd_audit_checkpoint)

    p_cls = sub.add_parser("classify-monoid", help="Classify canonical monoid & KR cascade")
    p_cls.add_argument("--monoid", required=True, help="Monoid name (e.g. U_2, T_3, A_4, A_5, S_5)")
    p_cls.add_argument("--max-size", type=int, default=250)
    p_cls.set_defaults(func=_cmd_classify_monoid)

    p_flt = sub.add_parser("audit-float-cliffs", help="Verify exact integer IEEE-754 horizon cliffs")
    p_flt.set_defaults(func=_cmd_audit_float_cliffs)

    p_trp = sub.add_parser("audit-traps", help="Run & write Gate 0 traps TRAP_1..TRAP_9")
    p_trp.add_argument("--output", default=None, help="Output theorem ledger path")
    p_trp.set_defaults(func=_cmd_audit_traps)

    p_trn = sub.add_parser("tournament", help="Run >=500-instance Grand Verification Tournament")
    p_trn.add_argument("--output", default=None, help="Output tournament summary JSON path")
    p_trn.add_argument("--seed", type=int, default=20261126)
    p_trn.set_defaults(func=_cmd_tournament)

    p_atl = sub.add_parser("render-atlas", help="Render all 10 deterministic zero-float SVGs")
    p_atl.add_argument("--output-dir", default=None, help="Output SVG directory")
    p_atl.set_defaults(func=_cmd_render_atlas)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
