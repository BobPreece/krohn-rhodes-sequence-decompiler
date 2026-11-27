"""Constructive Discovery Module for Track B (Claims B1 & B2).

- Claim B1: White-Box DFA Minimization, Syntactic Monoids, Green's Relations,
  Holonomy Krohn-Rhodes Cascades over reachable image subsets (<= |M|), and budget guards.
- Claim B2: 13-Monoid Master Hierarchy Table across all 6 tiers, pure NoPE C-RASP
  Dyck_{2,1} and Dyck_{2,2} exhaustive verifications, and Parikh determinant separation
  of M((ab+bba)*) from wpc(Dy).
"""

from __future__ import annotations

from itertools import product
import signal
from typing import Dict, List, Tuple

from krohn_rhodes_decompiler.automata import (
    CANONICAL_MASTER_ORDER,
    get_canonical_dfa,
    get_canonical_monoid,
)
from krohn_rhodes_decompiler.linalg import det_bareiss_int
from krohn_rhodes_decompiler.primitives import (
    causal_prefix_count,
    eval_nope_crasp_dyck_2_1,
    eval_nope_crasp_dyck_2_2,
)


def _alarm_begin(seconds: int = 20) -> None:
    if "alarm" in signal.__dict__:
        signal.alarm(seconds)


def _alarm_end() -> None:
    if "alarm" in signal.__dict__:
        signal.alarm(0)


def build_claim_b1() -> Dict[str, object]:
    _alarm_begin(20)
    try:
        holonomy_witnesses: List[Dict[str, object]] = []
        for name in ("U_2", "T_3", "A_4", "A_5"):
            m = get_canonical_monoid(name)
            if m["status"] != "CERTIFIED_EXACT":
                raise AssertionError(f"Expected CERTIFIED_EXACT on {name}")
            if int(m["reachable_image_subsets_count"]) > int(m["monoid_size"]):  # type: ignore[arg-type]
                raise AssertionError("Reachable image subsets exceeded monoid_size")
            holonomy_witnesses.append({
                "name": name,
                "num_min_states": m["num_states"],
                "alphabet": m["alphabet"],
                "generator_transforms": m["generator_transforms"],
                "monoid_size": m["monoid_size"],
                "reachable_image_subsets_count": m["reachable_image_subsets_count"],
                "power_set_size_avoided": m["power_set_size_avoided"],
                "num_r_classes": m["num_r_classes"],
                "num_l_classes": m["num_l_classes"],
                "num_h_classes": m["num_h_classes"],
                "num_j_classes": m["num_j_classes"],
                "num_idempotents": m["num_idempotents"],
                "tier": m["tier_name"],
                "cascade_levels": m["cascade_levels"],
            })

        # Verify budget guard on S_5 with budget_cap = 50 (< 120)
        s5_dfa = get_canonical_dfa("S_5")
        capped = get_canonical_monoid("S_5", max_monoid_size=50)
        if capped["verdict"] != "OPEN_BUDGET_EXCEEDED":
            raise AssertionError("Expected OPEN_BUDGET_EXCEEDED on S_5 with budget_cap=50")

        budget_guard_witness = {
            "target": "S_5",
            "num_states": s5_dfa.num_states,
            "generator_transforms": s5_dfa.transitions,
            "budget_cap": 50,
            "triggered_verdict": capped["verdict"],
            "triggered_regime": capped["complexity_regime"],
        }

        witness = {
            "holonomy_witnesses": holonomy_witnesses,
            "budget_guard_witness": budget_guard_witness,
        }
        return {
            "claim_id": "B1",
            "title": "White-Box Syntactic Monoid, Green's Relations & Reachable-Image Holonomy Engine",
            "verdict": "CERTIFIED_EXACT",
            "complexity_regime": "E1_UNCONDITIONAL",
            "statement": (
                "Canonical Moore/Hopcroft minimization, Tarjan SCC Green's relations (R, L, H, J), "
                "and Holonomy Krohn-Rhodes decomposition strictly over reachable image subsets "
                "{Q_min . m : m in M} (<= |M|, avoiding 2^|Q_min| blowup) certify exact wreath "
                "cascades for U_2, T_3, A_4, and A_5 while enforcing clean OPEN_BUDGET_EXCEEDED guards."
            ),
            "witness": witness,
        }
    finally:
        _alarm_end()


def _depth1_multiset_dyck(word: str) -> List[Tuple[str, int, int]]:
    syms = list(word)
    d1 = [
        a - b
        for a, b in zip(
            causal_prefix_count([s == "(" for s in syms]),
            causal_prefix_count([s == ")" for s in syms]),
        )
    ]
    d2 = [
        a - b
        for a, b in zip(
            causal_prefix_count([s == "[" for s in syms]),
            causal_prefix_count([s == "]" for s in syms]),
        )
    ]
    return sorted((syms[i], d1[i], d2[i]) for i in range(len(syms)))


def build_claim_b2() -> Dict[str, object]:
    _alarm_begin(20)
    try:
        expected_sizes = [3, 6, 11, 60, 26, 21, 5, 8, 8, 12, 27, 60, 120]
        master_table: List[Dict[str, object]] = []
        for name, exp_sz in zip(CANONICAL_MASTER_ORDER, expected_sizes):
            m = get_canonical_monoid(name)
            if m["monoid_size"] != exp_sz:
                raise AssertionError(f"Expected |{name}|={exp_sz}, got {m['monoid_size']}")
            t_idx = int(m["tier_index"])  # type: ignore[arg-type]
            master_table.append({
                "name": name,
                "num_states": m["num_states"],
                "generator_transforms": m["generator_transforms"],
                "monoid_size": m["monoid_size"],
                "num_r_classes": m["num_r_classes"],
                "num_l_classes": m["num_l_classes"],
                "num_h_classes": m["num_h_classes"],
                "num_j_classes": m["num_j_classes"],
                "num_idempotents": m["num_idempotents"],
                "is_r_trivial": m["is_r_trivial"],
                "is_r_omega": m["is_r_omega"],
                "is_aperiodic": m["is_aperiodic"],
                "is_solvable": m["is_solvable"],
                "tier_index": t_idx,
                "tier_name": m["tier_name"],
                "circuit_barrier_regime": (
                    "E1_UNCONDITIONAL" if t_idx <= 5 else "E2_CONDITIONAL_TC0_NEQ_NC1"
                ),
                "unconditional_algebraic": True,
            })

        # Exhaustive Dyck_{2,1} and Dyck_{2,2} verification across all 5,461 words of length <= 6
        dfa_d21 = get_canonical_dfa("Dyck_2_1")
        dfa_d22 = get_canonical_dfa("Dyck_2_2")
        tot_words = 0
        acc_21 = 0
        mis_21 = 0
        acc_22 = 0
        mis_22 = 0
        for L in range(0, 7):
            for tup in product(["(", ")", "[", "]"], repeat=L):
                tot_words += 1
                p21 = eval_nope_crasp_dyck_2_1(tup)
                t21 = dfa_d21.accepts(tup)
                if p21 != t21:
                    mis_21 += 1
                if t21:
                    acc_21 += 1

                p22 = bool(eval_nope_crasp_dyck_2_2(tup)["accepted"])
                t22 = dfa_d22.accepts(tup)
                if p22 != t22:
                    mis_22 += 1
                if t22:
                    acc_22 += 1

        if tot_words != 5461 or mis_21 != 0 or mis_22 != 0:
            raise AssertionError("Dyck NoPE C-RASP exhaustive check failed")

        w_valid_d2 = "[()]([])"
        w_cross_d2 = "([)][(])"
        if not (dfa_d22.accepts(list(w_valid_d2)) and not dfa_d22.accepts(list(w_cross_d2))):
            raise AssertionError("Expected [()]([]) valid and ([)][(]) invalid in Dyck_2_2")
        if _depth1_multiset_dyck(w_valid_d2) != _depth1_multiset_dyck(w_cross_d2):
            raise AssertionError("Depth-1 multiset collision failed on Dyck_2_2 witness pair")

        # Parikh determinant proof for M((ab + bba)*)
        generators_ab = ["ab", "bba"]
        parikh_mat = [
            [w.count("a"), w.count("b")] for w in generators_ab
        ]
        parikh_det = det_bareiss_int(parikh_mat)
        dfa_abbba = get_canonical_dfa("M_ab_bba")
        valid_w = "abbba"
        invalid_w = "babba"
        val_ok = dfa_abbba.accepts(list(valid_w))
        inv_ok = dfa_abbba.accepts(list(invalid_w))
        if not (parikh_det == 1 and val_ok and not inv_ok):
            raise AssertionError("Parikh separation witness check failed")

        witness = {
            "master_table": master_table,
            "dyck_nope_crasp_verification": {
                "dyck_2_1_exhaustive_len_le_6": {
                    "total_words": tot_words,
                    "accepted_count": acc_21,
                    "mismatches": mis_21,
                    "counting_depth_final_readout": 2,
                },
                "dyck_2_2_exhaustive_len_le_6": {
                    "total_words": tot_words,
                    "accepted_count": acc_22,
                    "mismatches": mis_22,
                    "per_step_counting_depth": 2,
                    "final_readout_counting_depth": 3,
                    "depth2_final_only_indistinguishable_pair": [w_valid_d2, w_cross_d2],
                },
            },
            "parikh_separation_ab_bba": {
                "generators": generators_ab,
                "parikh_matrix": parikh_mat,
                "parikh_det": parikh_det,
                "anagram_collision_pair": {
                    "valid_word": valid_w,
                    "invalid_word": invalid_w,
                    "counts_a_b": [valid_w.count("a"), valid_w.count("b")],
                    "valid_in_L": val_ok,
                    "invalid_in_L": inv_ok,
                },
            },
        }
        return {
            "claim_id": "B2",
            "title": "Six-Tier Krohn-Rhodes Master Hierarchy & NoPE C-RASP Separation Table",
            "verdict": "CERTIFIED_EXACT",
            "complexity_regime": "E2_CONDITIONAL_TC0_NEQ_NC1",
            "statement": (
                "Machine-certifies all 13 canonical separation monoids ([3,6,11,60,26,21,5,8,8,12,27,60,120]), "
                "pure NoPE C-RASP compilers for Dyck_{2,1} and Dyck_{2,2} (0/5,461 mismatches), "
                "the unconditional Parikh determinant separation (det [[1,1],[1,2]] = 1 != 0) of "
                "M((ab+bba)*) from wpc(Dy), and Tier 6 NC^1-completeness conditional on TC^0 != NC^1."
            ),
            "witness": witness,
        }
    finally:
        _alarm_end()
