"""Adversarial Red-Team Torture Suite for `krohn-rhodes-sequence-decompiler` (@inquisitor).

Executes 34 brutal adversarial probes across 5 categories:
- Category 1 (P01-P06): Word-Order Semigroup Law, R/L Inversion & Holonomy Anti-Blowup
- Category 2 (P07-P12): Nilpotent mu(lambda)=lambda^3 Guard, Jordan Growth & Mortality Budgets
- Category 3 (P13-P22, P33): Hasse-Witt p-Adic, Dic_3 Two-Sector Audit, Cartan-Dieudonne, Tropical IVT & LLL
- Category 4 (P23-P28): Zero-Float Raw Decimal JSON Ingestion & Epistemic Regime Honesty
- Category 5 (P29-P32, P34): Live Repo AST Firewall, 10-SVG Audit, Ledger, Tournament, Eggbox & Hygiene

Constitutional self-hygiene:
- 100% Python 3.9+ stdlib + local repo imports only (`python3 -I` safe).
- ZERO float/complex literals, calls, or annotations; ZERO `isinstance` calls.
- `signal.alarm(20)` installed and cleared around every individual probe.
"""

import argparse
from collections import deque
import copy
from dataclasses import dataclass
from itertools import product
import json
import os
import signal
import sys
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from formalist.cert_kernel import (
    CertError,
    loads_ledger_json,
    verify_claim,
    verify_ledger_file,
)
from inquisitor.ast_scanner import SKIP_DIRS, scan_directory
from inquisitor.svg_auditor import audit_svg_directory
from krohn_rhodes_decompiler import (
    CANONICAL_MASTER_ORDER,
    RAT_ONE,
    RAT_ZERO,
    DFA,
    Rat,
    SequenceModelSpec,
    analyze_transformation_monoid,
    audit_checkpoint_against_spec,
    audit_ieee754_horizon_cliffs,
    check_hilbert_reciprocity,
    check_single_matrix_finiteness_gate,
    compute_holonomy_cascade,
    conjugate_semigroup_to_Z,
    decompile_sequence_model,
    derive_bf16_pentagonal_normal,
    diag_rat,
    enumerate_matrix_semigroup,
    eval_separable_prefix_max_u2,
    eye_int,
    eye_rat,
    factor_orthogonal_reflections,
    fl_bf16,
    fl_fp32,
    get_canonical_dfa,
    get_canonical_monoid,
    hasse_witt,
    hilbert_symbol,
    householder_reflection,
    invariant_gram_nullspace,
    is_zero_mat,
    load_sequence_model_json,
    mat_add,
    mat_det,
    mat_eq,
    mat_inv,
    mat_mul,
    mat_mul_int,
    mat_rank,
    mat_scale,
    mat_sub,
    mat_transpose,
    mat_vec_mul_int,
    metric_householder_reflection,
    parse_decimal_to_rat_pair,
    parse_sequence_model_raw_json,
    to_int_mat,
    to_rat_mat,
    tropical_prime_ivt_scores,
    verify_transducer_exec,
    word_order_mul_int,
    word_order_product,
    zeros_rat,
)

PROBE_ALARM_SECONDS = 20
LEDGER_PATH = os.path.join(_REPO_ROOT, "artifacts", "theorem_ledger.json")
TOURNAMENT_PATH = os.path.join(_REPO_ROOT, "artifacts", "grand_tournament_summary.json")
PLOTS_DIR = os.path.join(_REPO_ROOT, "plots")
EXAMPLES_DIR = os.path.join(_REPO_ROOT, "examples")


def _start_probe_alarm(seconds: int = PROBE_ALARM_SECONDS) -> None:
    if hasattr(signal, "SIGALRM"):
        signal.alarm(seconds)


def _clear_probe_alarm() -> None:
    if hasattr(signal, "SIGALRM"):
        signal.alarm(0)


def _load_ledger_copy() -> Dict[str, object]:
    with open(LEDGER_PATH, "r", encoding="utf-8") as handle:
        raw = handle.read()
    return loads_ledger_json(raw)


def _expect_cert_reject(claim_id: str, tampered_claim: Dict[str, object], desc: str) -> None:
    try:
        verify_claim(claim_id, tampered_claim)
    except CertError:
        return
    raise AssertionError(f"cert_kernel FAILED to reject tampered {claim_id} ({desc})")


@dataclass(frozen=True)
class ProbeSpec:
    probe_id: str
    category: str
    description: str
    fn: Callable[[], str]


@dataclass(frozen=True)
class ProbeOutcome:
    probe_id: str
    category: str
    passed: bool
    detail: str


# ===========================================================================
# Category 1: Word-Order Semigroup Law & R/L Inversion Probes (P01 - P06)
# ===========================================================================


def probe_p01_word_order_u2_matrix_product() -> str:
    ma = [[1, 1], [0, 0]]
    mb = [[0, 0], [1, 1]]
    wo_ab = word_order_mul_int(ma, mb)
    wo_ba = word_order_mul_int(mb, ma)
    naive_left_ab = mat_mul_int(ma, mb)
    if wo_ab != mb or wo_ba != ma:
        raise AssertionError(f"Word-order U_2 product inverted: got M_a<>M_b={wo_ab}")
    if naive_left_ab == wo_ab:
        raise AssertionError("Failed to distinguish word-order M_b*M_a from naive left M_a*M_b")

    h0 = [1, 0]
    seq_h = mat_vec_mul_int(mb, mat_vec_mul_int(ma, h0))
    wo_mat = to_int_mat(word_order_product([ma, mb]))
    if mat_vec_mul_int(wo_mat, h0) != seq_h or seq_h != [0, 1]:
        raise AssertionError("Column-vector recurrence h_2 = M_b(M_a h_0) disagrees with word_order_product")
    return "M_a <> M_b == M_b != M_a*M_b; column recurrence matches word-order product"


def probe_p02_u2_syntactic_greens_and_w1_empty_regression() -> str:
    u2 = get_canonical_monoid("U_2")
    if (
        u2["monoid_size"] != 3
        or u2["num_r_classes"] != 2
        or u2["num_l_classes"] != 3
        or u2["num_idempotents"] != 3
        or u2["is_r_trivial"] is not False
        or u2["is_r_omega"] is not False
        or u2["is_aperiodic"] is not True
        or u2["tier_name"] != "TIER_4_APERIODIC_STAR_FREE"
    ):
        raise AssertionError(f"U_2 Green's / tier classification corrupted: {u2}")

    # Regression guard for CATCH-W1-01: empty string "" in SeparablePrefixMax U_2 must return 0
    u2_empty = eval_separable_prefix_max_u2("")
    if u2_empty["pred_ends_a"] != 0 or u2_empty["last_a"] != 0 or u2_empty["last_b"] != 0:
        raise AssertionError(f"CATCH-W1-01 regression on empty word '': {u2_empty}")

    spm_spec = parse_sequence_model_raw_json(
        '{"model_type": "separable_prefix_max", "name": "u2_spm", "circuit": "U_2"}'
    )
    dec_spm = decompile_sequence_model(spm_spec)
    dfa_spm: DFA = dec_spm["dfa"]  # type: ignore[assignment]
    for L in range(0, 5):
        for tup in product(["a", "b"], repeat=L):
            if spm_spec.eval_word(tup) != dfa_spm.eval_output(tup):
                raise AssertionError(f"Decompiled U_2 SeparablePrefixMax mismatch on {tup}")
    return "U_2 has 2 R-classes, 3 L-classes, Tier 4 (not R^omega); CATCH-W1-01 '' -> 0 verified"


def probe_p03_cert_kernel_rejects_r_l_swapped_trap2() -> str:
    ledger = _load_ledger_copy()
    claims = ledger["claims"]  # type: ignore[index]

    t2_swap_rl = copy.deepcopy(claims["TRAP_2"])  # type: ignore[index]
    t2_swap_rl["witness"]["r_classes"] = [["I"], ["a"], ["b"]]
    t2_swap_rl["witness"]["l_classes"] = [["I"], ["a", "b"]]
    _expect_cert_reject("TRAP_2", t2_swap_rl, "R <-> L swapped Green's classes")

    t2_trans_table = copy.deepcopy(claims["TRAP_2"])  # type: ignore[index]
    orig_tbl = t2_trans_table["witness"]["cayley_table_word_order"]
    t2_trans_table["witness"]["cayley_table_word_order"] = [
        [orig_tbl[j][i] for j in range(3)] for i in range(3)
    ]
    _expect_cert_reject("TRAP_2", t2_trans_table, "left-multiplied transposed Cayley table")
    return "cert_kernel rejected both R<->L swapped partition and left-multiplied Cayley table"


def probe_p04_r_trivial_vs_l_trivial_separation() -> str:
    # Subsequence 'ab' acceptor is monotonic -> R-trivial (Tier 1)
    r_triv = analyze_transformation_monoid({"a": [1, 1, 2], "b": [0, 2, 2]}, name="subseq_ab")
    # Definite suffix 'ends with a' is L-trivial with 2 idempotents in one R-class -> Tier 4
    l_triv = analyze_transformation_monoid({"a": [1, 1, 1], "b": [2, 2, 2]}, name="suffix_a")

    if (
        r_triv["monoid_size"] != 5
        or r_triv["num_r_classes"] != 5
        or r_triv["is_r_trivial"] is not True
        or r_triv["tier_index"] != 1
        or r_triv["tier_name"] != "TIER_1_R_TRIVIAL"
    ):
        raise AssertionError(f"R-trivial monoid misclassified: {r_triv}")

    if (
        l_triv["monoid_size"] != 3
        or l_triv["num_l_classes"] != 3
        or l_triv["num_r_classes"] != 2
        or l_triv["is_r_trivial"] is not False
        or l_triv["is_r_omega"] is not False
        or l_triv["tier_index"] != 4
        or l_triv["tier_name"] != "TIER_4_APERIODIC_STAR_FREE"
    ):
        raise AssertionError(f"L-trivial monoid misclassified: {l_triv}")
    return "R-trivial (Tier 1, |R|=5) cleanly separated from L-trivial (Tier 4, |L|=3, |R|=2)"


def probe_p05_wpc_dyck_vs_r_omega_tier2_tier3_split() -> str:
    d21 = get_canonical_monoid("Dyck_2_1")
    d22 = get_canonical_monoid("Dyck_2_2")
    abbba = get_canonical_monoid("M_ab_bba")
    abaabb = get_canonical_monoid("M_ab_aabb")

    if d21["tier_index"] != 2 or d22["tier_index"] != 2:
        raise AssertionError("Dyck_{2,1} or Dyck_{2,2} failed Tier 2 wpc(Dy) classification")
    if abbba["is_r_omega"] is not True or abbba["tier_index"] != 3:
        raise AssertionError("M((ab+bba)*) failed Tier 3 R^omega \\ wpc(Dy) split")
    if (
        abaabb["is_r_omega"] is not False
        or abaabb["is_aperiodic"] is not True
        or abaabb["tier_index"] != 4
    ):
        raise AssertionError("M((ab+aabb)*) failed Tier 4 A \\ R^omega split")
    return "Dyck_{2,1}/Dyck_{2,2} -> Tier 2; M((ab+bba)*) -> Tier 3; M((ab+aabb)*) -> Tier 4"


def probe_p06_holonomy_anti_blowup_and_solvability() -> str:
    # 12-state monotonic saturating chain: 2^12 = 4096 power-set states, yet |M| = 12!
    n_st = 12
    shift_gens = {"a": [min(q + 1, n_st - 1) for q in range(n_st)]}
    mon_chain = analyze_transformation_monoid(shift_gens, name="chain_12")
    if mon_chain["monoid_size"] != 12:
        raise AssertionError(f"Expected |M|=12, got {mon_chain['monoid_size']}")
    if mon_chain["reachable_image_subsets_count"] != 12 or mon_chain["power_set_size_avoided"] != 4096:
        raise AssertionError(f"Holonomy anti-blowup bound failed on 12-state chain: {mon_chain}")

    t3 = get_canonical_monoid("T_3")
    a5 = get_canonical_monoid("A_5")
    t3_kinds = {lvl["kind"] for lvl in t3["cascade_levels"]}  # type: ignore[index]
    a5_kinds = {lvl["kind"] for lvl in a5["cascade_levels"]}  # type: ignore[index]
    if "non_solvable_group" in t3_kinds or "solvable_group" not in t3_kinds:
        raise AssertionError(f"T_3 holonomy cascade corrupted: {t3['cascade_levels']}")
    if "non_solvable_group" not in a5_kinds:
        raise AssertionError(f"A_5 holonomy cascade missed non_solvable_group: {a5['cascade_levels']}")
    return "12-state chain used 12 subsets (avoiding 4096); T_3 solvable vs A_5 non-solvable verified"


# ===========================================================================
# Category 2: Nilpotent Guard, Jordan Growth & Mortality Budgets (P07 - P12)
# ===========================================================================


def probe_p07_nilpotent_lambda_cubed_full_stripping() -> str:
    n3 = [[0, 1, 0], [0, 0, 1], [0, 0, 0]]
    n4 = [[0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1], [0, 0, 0, 0]]
    g3 = check_single_matrix_finiteness_gate(n3)
    g4 = check_single_matrix_finiteness_gate(n4)
    if (
        g3["zero_multiplicity"] != 3
        or g3["stripped_min_poly"] != [RAT_ONE]
        or g3["gcd_deg"] != 0
        or g3["passes_single_matrix_finiteness"] is not True
    ):
        raise AssertionError(f"Nilpotent N^3=0 failed full zero-root stripping: {g3}")
    if (
        g4["zero_multiplicity"] != 4
        or g4["stripped_min_poly"] != [RAT_ONE]
        or g4["passes_single_matrix_finiteness"] is not True
    ):
        raise AssertionError(f"Nilpotent N^4=0 failed full zero-root stripping: {g4}")

    c3 = conjugate_semigroup_to_Z({"N": n3})
    c4 = conjugate_semigroup_to_Z({"N": n4})
    if c3["semigroup_size"] != 3 or c4["semigroup_size"] != 4:
        raise AssertionError("Nilpotent semigroup sizes mismatch")

    ledger = _load_ledger_copy()
    t9_bad = copy.deepcopy(ledger["claims"]["TRAP_9"])  # type: ignore[index]
    t9_bad["witness"]["part_b"]["stripped_min_poly"] = [0, 0, 1]
    t9_bad["witness"]["part_b"]["gcd_deg"] = 1
    t9_bad["witness"]["part_b"]["is_finite"] = False
    _expect_cert_reject("TRAP_9", t9_bad, "buggy min(1, v0) false-infinite nilpotent spoof")
    return "Full v_0=3,4 nilpotent stripping passed; buggy min(1, v_0) spoof rejected by cert_kernel"


def probe_p08_mixed_cyclotomic_nilpotent_block_matrix() -> str:
    n3 = [[0, 1, 0], [0, 0, 1], [0, 0, 0]]
    c5 = [[0, 0, 0, -1], [1, 0, 0, -1], [0, 1, 0, -1], [0, 0, 1, -1]]
    m7 = [[0] * 7 for _ in range(7)]
    for i in range(3):
        for j in range(3):
            m7[i][j] = n3[i][j]
    for i in range(4):
        for j in range(4):
            m7[3 + i][3 + j] = c5[i][j]

    # Conjugate by non-unimodular rational matrix P in GL_7(Q)
    p_mat = to_rat_mat([[1 if i == j else 0 for j in range(7)] for i in range(7)])
    p_mat[0][0] = Rat(1, 3)
    p_mat[0][3] = Rat(2, 5)
    p_mat[4][4] = Rat(3, 2)
    p_inv = mat_inv(p_mat)
    m7_q = mat_mul(mat_mul(p_mat, to_rat_mat(m7)), p_inv)

    gate = check_single_matrix_finiteness_gate(m7_q)
    if (
        gate["zero_multiplicity"] != 3
        or gate["cyclotomic_factors"] != [5]
        or gate["passes_single_matrix_finiteness"] is not True
    ):
        raise AssertionError(f"Mixed nilpotent-cyclotomic rational matrix failed gate: {gate}")

    conj = conjugate_semigroup_to_Z({"g": m7_q}, max_size=64)
    if conj["status"] != "CERTIFIED_EXACT" or conj["added_bits_per_step"] != 0:
        raise AssertionError(f"Failed HNF Z-conjugation on mixed 7x7 semigroup: {conj}")
    # Order of C_5 is 5; N_3 stabilizes at power 3 -> distinct powers g^1 .. g^7 (size 7)
    if conj["semigroup_size"] != 7:
        raise AssertionError(f"Expected semigroup size 7, got {conj['semigroup_size']}")
    return "Rational-conjugated 7x7 diag(N_3, C_5) passed finiteness (v_0=3, Phi_5) & HNF Z-conjugation (|S|=7)"


def probe_p09_involutory_jordan_growth_rejection() -> str:
    ma = [[1, 1, 0], [0, -1, 0], [0, 0, 1]]
    mb = [[1, 0, 0], [0, -1, 0], [0, 0, 1]]
    if mat_mul_int(ma, ma) != [[1, 0, 0], [0, 1, 0], [0, 0, 1]]:
        raise AssertionError("M_a is not an involution")
    if mat_mul_int(mb, mb) != [[1, 0, 0], [0, 1, 0], [0, 0, 1]]:
        raise AssertionError("M_b is not an involution")

    prod_wo = word_order_mul_int(ma, mb)
    gate_prod = check_single_matrix_finiteness_gate(prod_wo)
    if gate_prod["gcd_deg"] != 1 or gate_prod["passes_single_matrix_finiteness"] is not False:
        raise AssertionError(f"Jordan product (lambda-1)^2 was not rejected: {gate_prod}")

    spec = SequenceModelSpec(
        model_type="linear_rnn",
        name="jordan_involutions",
        alphabet=["a", "b"],
        raw_dict={},
        dim=3,
        h0=[Rat(0), Rat(1), Rat(1)],
        generators_M={"a": to_rat_mat(ma), "b": to_rat_mat(mb)},
    )
    dec = decompile_sequence_model(spec, max_monoid_size=60)
    if dec["verdict"] != "OPEN_BUDGET_EXCEEDED" or dec["complexity_regime"] != "E3_BUDGET_GUARDED":
        raise AssertionError(f"Divergent involutory pair failed budget guard: {dec}")
    return "Involutory pair M_a^2=M_b^2=I_3 rejected via Jordan (lambda-1)^2 & E3 budget guard"


def probe_p10_length_9_mortal_matrix_pair_bfs() -> str:
    mat_x = [[0, -1, 0], [-1, 0, 1], [1, 0, 0]]
    mat_y = [[-1, -1, 0], [1, -1, -1], [-1, 1, 1]]
    gens = {"X": mat_x, "Y": mat_y}
    zero3 = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]

    checked = 0
    for L in range(1, 9):
        for tup in product(["X", "Y"], repeat=L):
            cur = gens[tup[0]]
            for sym in tup[1:]:
                cur = word_order_mul_int(cur, gens[sym])
            if cur == zero3:
                raise AssertionError(f"Found premature zero product at length {L}: {tup}")
            checked += 1

    mortal_word = "YXYXXXYXY"
    cur_m = gens[mortal_word[0]]
    for ch in mortal_word[1:]:
        cur_m = word_order_mul_int(cur_m, gens[ch])
    if cur_m != zero3 or checked != 510:
        raise AssertionError("Length-9 mortal word YXYXXXYXY failed to hit 0_{3x3}")

    ledger = _load_ledger_copy()
    t9_tamper = copy.deepcopy(ledger["claims"]["TRAP_9"])  # type: ignore[index]
    t9_tamper["witness"]["part_c"]["mortal_word"] = "YXYXXXYX"
    t9_tamper["witness"]["part_c"]["mortal_length"] = 8
    _expect_cert_reject("TRAP_9", t9_tamper, "premature length-8 non-zero mortal word")
    return "Verified 510/510 words of length <=8 non-zero and exact length-9 hit on YXYXXXYXY"


def probe_p11_budget_capped_infinite_semigroup_and_large_monoid() -> str:
    parabolic = {
        "U": [[1, 1], [0, 1]],
        "L": [[1, 0], [1, 1]],
    }
    enum_inf = enumerate_matrix_semigroup(parabolic, max_size=40)
    if enum_inf["status"] != "OPEN_BUDGET_EXCEEDED":
        raise AssertionError(f"Infinite SL_2(Z) shear pair did not trigger budget cap: {enum_inf}")

    s5_dfa = get_canonical_dfa("S_5")
    mon_cap = analyze_transformation_monoid(s5_dfa.transitions, name="S_5_capped", max_monoid_size=50)
    if (
        mon_cap["status"] != "OPEN_BUDGET_EXCEEDED"
        or mon_cap["verdict"] != "OPEN_BUDGET_EXCEEDED"
        or mon_cap["complexity_regime"] != "E3_BUDGET_GUARDED"
    ):
        raise AssertionError(f"S_5 capped at 50 failed OPEN_BUDGET_EXCEEDED + E3: {mon_cap}")

    a5_spec = load_sequence_model_json(os.path.join(EXAMPLES_DIR, "a5_cartan_model.json"))
    dec_cap = decompile_sequence_model(a5_spec, max_monoid_size=30)
    if dec_cap["verdict"] != "OPEN_BUDGET_EXCEEDED" or dec_cap["complexity_regime"] != "E3_BUDGET_GUARDED":
        raise AssertionError(f"Decompile A_5 capped at 30 failed E3 guard: {dec_cap}")
    return "SL_2(Z) parabolic, S_5 (cap=50), and A_5 (cap=30) all cleanly emitted OPEN_BUDGET_EXCEEDED + E3"


def probe_p12_singular_rational_semigroup_hnf_zero_bits() -> str:
    # 3x3 singular rank-1 rational idempotents with denominators 5 and 7 forming U_3-like reset semigroup
    m_u = [
        [Rat(1, 1), Rat(1, 5), Rat(2, 35)],
        [RAT_ZERO, RAT_ZERO, RAT_ZERO],
        [RAT_ZERO, RAT_ZERO, RAT_ZERO],
    ]
    m_v = [
        [RAT_ZERO, RAT_ZERO, RAT_ZERO],
        [Rat(5, 1), Rat(1, 1), Rat(2, 7)],
        [RAT_ZERO, RAT_ZERO, RAT_ZERO],
    ]
    m_w = [
        [RAT_ZERO, RAT_ZERO, RAT_ZERO],
        [RAT_ZERO, RAT_ZERO, RAT_ZERO],
        [Rat(35, 2), Rat(7, 2), Rat(1, 1)],
    ]
    res = conjugate_semigroup_to_Z({"u": m_u, "v": m_v, "w": m_w}, max_size=32)
    if res["status"] != "CERTIFIED_EXACT" or res["semigroup_size"] != 3 or res["added_bits_per_step"] != 0:
        raise AssertionError(f"3x3 singular rational reset semigroup HNF failed: {res}")

    b_lam = res["B_lambda"]  # type: ignore[assignment]
    b_inv = res["B_lambda_inv"]  # type: ignore[assignment]
    for sym, mq in (("u", m_u), ("v", m_v), ("w", m_w)):
        mz = res["Z_conjugated"][sym]  # type: ignore[index]
        recomp = mat_mul(mat_mul(b_inv, mq), b_lam)  # type: ignore[arg-type]
        if not mat_eq(recomp, mz):
            raise AssertionError(f"HNF Z-conjugation identity failed for {sym}")
    return "3x3 singular rational semigroup (denoms 2,5,7,35) conjugated to M_3(Z) at 0 bits/step"


# ===========================================================================
# Category 3: Hasse-Witt, Cartan-Dieudonne, Tropical IVT & LLL (P13 - P22)
# ===========================================================================


def probe_p13_hilbert_reciprocity_prime_grid() -> str:
    vals = [-1, 2, -2, 3, -3, 5, -5, 7, 11, -13, Rat(3, 7), Rat(-5, 11)]
    places: List[object] = ["inf", 2, 3, 5, 7, 11, 13]
    pairs_checked = 0
    for a in vals:
        for b in vals:
            if not check_hilbert_reciprocity(a, b):
                raise AssertionError(f"Hilbert reciprocity failed on ({a}, {b})")
            for p in places:
                sab = hilbert_symbol(a, b, p)  # type: ignore[arg-type]
                sba = hilbert_symbol(b, a, p)  # type: ignore[arg-type]
                # Square invariance: multiplying by (5/3)^2 = 25/9 cannot change Hilbert symbol
                sq_a = to_rat_mat([[a]])[0][0] * Rat(25, 9)
                sq_b = to_rat_mat([[b]])[0][0] * Rat(49, 16)
                ssq = hilbert_symbol(sq_a, sq_b, p)  # type: ignore[arg-type]
                if sab != sba or sab != ssq or sab not in (-1, 1):
                    raise AssertionError(f"Hilbert symbol symmetry/square-class failed at p={p}")
                for c in (-1, 2, 3):
                    sbc = hilbert_symbol(a, to_rat_mat([[b]])[0][0] * c, p)  # type: ignore[arg-type]
                    if sbc != sab * hilbert_symbol(a, c, p):  # type: ignore[arg-type]
                        raise AssertionError(f"Hilbert symbol bilinearity failed at p={p}")
            pairs_checked += 1
    return f"Hilbert reciprocity, symmetry, bilinearity & square invariance verified on {pairs_checked} pairs"


def probe_p14_dic3_hasse_witt_scale_invariance() -> str:
    scalars = [Rat(1, 1), Rat(2, 1), Rat(5, 1), Rat(1, 7), Rat(3, 11)]
    i4_hw2 = hasse_witt([1, 1, 1, 1], 2)
    i4_hw3 = hasse_witt([1, 1, 1, 1], 3)
    if i4_hw2 != 1 or i4_hw3 != 1:
        raise AssertionError("Hasse-Witt of I_4 must be +1 at all primes")

    for c in scalars:
        diag_c = [c, c, 3 * c, 3 * c]
        det_c = diag_c[0] * diag_c[1] * diag_c[2] * diag_c[3]
        sqrt_det = 3 * c * c
        if det_c != sqrt_det * sqrt_det:
            raise AssertionError(f"Dic_3 det not square for c={c}")
        hw2 = hasse_witt(diag_c, 2)
        hw3 = hasse_witt(diag_c, 3)
        if hw2 != -1 or hw3 != -1:
            raise AssertionError(f"Dic_3 Hasse-Witt sign changed at c={c}: c_2={hw2}, c_3={hw3}")
    return "Dic_3 diag(c,c,3c,3c) maintains square det and c_2 = c_3 = -1 across all 5 rational scalars"


def probe_p15_cert_kernel_rejects_forged_hasse_witt_and_o6() -> str:
    ledger = _load_ledger_copy()
    c3_orig = ledger["claims"]["C3"]  # type: ignore[index]

    c3_hw2 = copy.deepcopy(c3_orig)
    c3_hw2["witness"]["dic3_hasse_witt_jump"]["hasse_witt_d4"]["p2"] = 1
    _expect_cert_reject("C3", c3_hw2, "forged d=4 Hasse-Witt p2=+1")

    c3_hw5 = copy.deepcopy(c3_orig)
    c3_hw5["witness"]["dic3_hasse_witt_jump"]["hasse_witt_d5_augmented"]["p3"] = 1
    _expect_cert_reject("C3", c3_hw5, "forged d=5 Hasse-Witt p3=+1")

    c3_nonsq = copy.deepcopy(c3_orig)
    c3_nonsq["witness"]["dic3_hasse_witt_jump"]["diag_d4"] = [1, 1, 1, 3]
    c3_nonsq["witness"]["dic3_hasse_witt_jump"]["det_diag_d4"] = 3
    _expect_cert_reject("C3", c3_nonsq, "non-square determinant diag_d4=[1,1,1,3]")

    c3_bad_o6 = copy.deepcopy(c3_orig)
    c3_bad_o6["witness"]["dic3_hasse_witt_jump"]["o6_q_generators"]["a"][0][0] = [2, 1]
    _expect_cert_reject("C3", c3_bad_o6, "non-orthogonal O(6, Q) lift")
    return "cert_kernel rejected forged c_2, forged d=5 c_3, non-square det, and non-orthogonal O(6, Q)"


def probe_p16_cert_kernel_rejects_q8_3refl_and_b4_trace_spoof() -> str:
    ledger = _load_ledger_copy()

    t5_3refl = copy.deepcopy(ledger["claims"]["TRAP_5"])  # type: ignore[index]
    for entry in t5_3refl["witness"]["elements"]:
        if len(entry["householder_normals"]) == 4:
            entry["householder_normals"] = entry["householder_normals"][:3]
            break
    t5_3refl["witness"]["k_gen"] = 3
    _expect_cert_reject("TRAP_5", t5_3refl, "3-reflection Q_8 under-allocation")

    c3_b4 = copy.deepcopy(ledger["claims"]["C3"])  # type: ignore[index]
    c3_b4["witness"]["binary_tetrahedral_2T"]["b4_order3_trace_set"] = [1, -2]
    _expect_cert_reject("C3", c3_b4, "B_4 order-3 trace -2 spoof")
    return "cert_kernel rejected 3-reflection Q_8 factorization and B_4 trace -2 spoof"


def probe_p17_cartan_dieudonne_s5_cartan_metric_exact_rank() -> str:
    ga4 = [[2, -1, 0, 0], [-1, 2, -1, 0], [0, -1, 2, -1], [0, 0, -1, 2]]
    simple_refs = {
        f"s{i+1}": metric_householder_reflection([1 if j == i else 0 for j in range(4)], ga4)
        for i in range(4)
    }
    s5_enum = enumerate_matrix_semigroup(simple_refs, max_size=130, include_identity=True)
    if s5_enum["status"] != "CERTIFIED_EXACT" or s5_enum["semigroup_size"] != 120:
        raise AssertionError(f"A_4 Cartan reflections failed to generate S_5 (120): {s5_enum}")

    id4 = to_rat_mat([[1 if i == j else 0 for j in range(4)] for i in range(4)])
    seen_ranks: Set[int] = set()
    for _, mat in s5_enum["elements"]:  # type: ignore[index]
        rk = mat_rank(mat_sub(id4, mat))
        if rk not in seen_ranks or rk == 4:
            normals = factor_orthogonal_reflections(mat, G=ga4)
            if len(normals) != rk:
                raise AssertionError(f"Cartan-Dieudonne length {len(normals)} != rank(I-M)={rk}")
            seen_ranks.add(rk)
    if seen_ranks != {0, 1, 2, 3, 4}:
        raise AssertionError(f"Expected reflection ranks 0..4 across S_5, got {seen_ranks}")
    return "All reflection ranks {0,1,2,3,4} in S_5 <= O(4, G_{A_4}) factored with k == rank(I_4 - M)"


def probe_p18_tropical_ivt_unit_step_vs_jump2_failure() -> str:
    # Verify exact Discrete IVT on {0, +1}-step walks for primes p in {2, 3, 5, 7, 11}
    walk = [0]
    cur = 0
    pattern = [1, 0, 1, 1, 0, 1, 0, 0, 1, 1] * 5  # length 50
    for step in pattern:
        cur += step
        walk.append(cur)

    for p in (2, 3, 5, 7, 11):
        for r in range(p):
            scores = tropical_prime_ivt_scores(walk, p=p, r=r)
            for idx, sc in enumerate(scores):
                c_val = walk[idx + 1]
                if c_val % p == r:
                    if sc != 0:
                        raise AssertionError(f"IVT missed 0 at p={p}, r={r}, C={c_val}: got {sc}")
                else:
                    if sc >= 0:
                        raise AssertionError(f"IVT false positive >=0 at p={p}, r={r}, C={c_val}: got {sc}")

    # Adversarial +2 jump walk: 0 -> 2 -> 3 skips quotient q = 1, so C_2 = 3 == 0 (mod 3) FAILS!
    jump2_scores = tropical_prime_ivt_scores([0, 2, 3], p=3, r=0)
    jump3_scores = tropical_prime_ivt_scores([0, 3, 5], p=5, r=0)
    if jump2_scores[-1] != -3 or jump3_scores[-1] != -5:
        raise AssertionError(
            f"Expected IVT failure (-3, -5) on +2/+3 jump walks, got {jump2_scores[-1]}, {jump3_scores[-1]}"
        )
    return "Unit-step IVT exact across p in {2,3,5,7,11}; +2/+3 step jumps provably fail (-3, -5 < 0)"


def probe_p19_lll_low_noise_recovery_vs_high_noise_falsifier() -> str:
    clean_d4 = load_sequence_model_json(os.path.join(EXAMPLES_DIR, "d4_householder.json"))
    target_d4 = get_canonical_dfa("D_4")

    # 1. Tiny perturbation +/- 1 / 10^12 inside LLL simultaneous Diophantine basin
    eps_tiny = Rat(1, 10 ** 12)
    noisy_ok_M = {
        sym: [
            [
                clean_d4.generators_M[sym][i][j] + (eps_tiny if (i + j) % 2 == 0 else -eps_tiny)
                for j in range(clean_d4.dim)
            ]
            for i in range(clean_d4.dim)
        ]
        for sym in clean_d4.alphabet
    }
    low_noise_spec = SequenceModelSpec(
        model_type="linear_rnn",
        name="d4_low_noise",
        alphabet=clean_d4.alphabet,
        raw_dict=clean_d4.raw_dict,
        dim=clean_d4.dim,
        h0=list(clean_d4.h0),
        generators_M=noisy_ok_M,
        biases_b=clean_d4.biases_b,
        readout=clean_d4.readout,
    )
    res_low = audit_checkpoint_against_spec(low_noise_spec, target_d4, snap_lll=True)
    if res_low["verdict"] != "CERTIFIED_EXACT" or res_low["monoid_size"] != 8:
        raise AssertionError(f"Low-noise D_4 checkpoint failed LLL recovery: {res_low}")

    # 2. High-noise adversarial corruption (flip sign on generator 'r') outside basin
    corrupt_M = {k: [list(r) for r in m] for k, m in clean_d4.generators_M.items()}
    corrupt_M[clean_d4.alphabet[0]] = mat_scale(Rat(-1, 1), corrupt_M[clean_d4.alphabet[0]])
    high_noise_spec = SequenceModelSpec(
        model_type="linear_rnn",
        name="d4_corrupted",
        alphabet=clean_d4.alphabet,
        raw_dict=clean_d4.raw_dict,
        dim=clean_d4.dim,
        h0=list(clean_d4.h0),
        generators_M=corrupt_M,
        biases_b=clean_d4.biases_b,
        readout=clean_d4.readout,
    )
    res_high = audit_checkpoint_against_spec(high_noise_spec, target_d4, snap_lll=True)
    if res_high["verdict"] != "FALSIFIED_COUNTEREXAMPLE":
        raise AssertionError(f"Corrupted D_4 checkpoint was not falsified: {res_high}")
    w_toks = res_high["shortest_falsifier_tokens"]  # type: ignore[assignment]
    if high_noise_spec.eval_word(w_toks) == target_d4.eval_output(w_toks):  # type: ignore[arg-type]
        raise AssertionError("Reported falsifier word did not disagree on corrupted D_4 model")
    return f"10^-12 noise snapped to CERTIFIED_EXACT D_4; corrupted checkpoint falsified at len={len(w_toks)}"


def probe_p20_parasitic_wb_drift_vs_strip_wb_restoration() -> str:
    s5_model = load_sequence_model_json(os.path.join(EXAMPLES_DIR, "noisy_s5_wb_parasitic.json"))
    s5_dfa = get_canonical_dfa("S_5")

    res_with_wb = audit_checkpoint_against_spec(s5_model, s5_dfa, strip_wb=False, snap_lll=True)
    if res_with_wb["verdict"] != "FALSIFIED_COUNTEREXAMPLE":
        raise AssertionError(f"Expected W_b != 0 checkpoint to fail extrapolation: {res_with_wb}")
    f_toks: List[str] = res_with_wb["shortest_falsifier_tokens"]  # type: ignore[assignment]
    if len(f_toks) == 0:
        raise AssertionError("Empty falsifier on W_b checkpoint")

    res_stripped = audit_checkpoint_against_spec(s5_model, s5_dfa, strip_wb=True, snap_lll=True)
    if (
        res_stripped["verdict"] != "CERTIFIED_EXACT"
        or res_stripped["monoid_size"] != 120
        or res_stripped["tier_name"] != "TIER_6_NON_SOLVABLE_NC1_COMPLETE"
    ):
        raise AssertionError(f"Stripped W_b:=0 failed S_5 exact restoration: {res_stripped}")
    exec_ok = verify_transducer_exec(str(res_stripped["python_transducer"]), s5_dfa, max_exhaustive_len=3)
    if exec_ok < 15:
        raise AssertionError("Standalone S_5 transducer exec check too small")
    return f"Parasitic W_b falsified at len={len(f_toks)}; W_b:=0 restored exact S_5 (|M|=120, {exec_ok} words exec-checked)"


def probe_p21_contractive_recency_impostor_trap7_bfs() -> str:
    imp_model = load_sequence_model_json(os.path.join(EXAMPLES_DIR, "parity_recency_impostor.json"))
    z2_dfa = get_canonical_dfa("Z_2")

    # Verify all 1,022 strings of length 1..9 pass!
    passed = 0
    for L in range(1, 10):
        for tup in product(["0", "1"], repeat=L):
            if imp_model.eval_word(tup) != z2_dfa.eval_output(tup):
                raise AssertionError(f"Impostor failed prematurely at length {L}: {tup}")
            passed += 1
    if passed != 1022:
        raise AssertionError(f"Expected 1022 strings, checked {passed}")

    audit_res = audit_checkpoint_against_spec(imp_model, z2_dfa, strip_wb=False, snap_lll=False)
    if (
        audit_res["verdict"] != "FALSIFIED_COUNTEREXAMPLE"
        or audit_res["shortest_falsifier"] != "1000000001"
        or audit_res["falsifier_length"] != 10
        or audit_res["final_hidden"] != [[-66297, 78125000]]
    ):
        raise AssertionError(f"Product-BFS failed on TRAP_7 recency impostor: {audit_res}")
    return "1,022/1,022 len<=9 strings fooled bounded oracle; Product-BFS caught w*='1000000001' (-66297/78125000)"


def probe_p22_ieee754_integer_cliffs_and_bf16_voronoi_252() -> str:
    # Ties-to-even boundary checks in bfloat16 (p=8): in [256, 512), quantum is 2!
    # 257 = 256 + 1 (halfway between 256=even*2 and 258=odd*2) -> rounds to even 256!
    # 259 = 258 + 1 (halfway between 258=odd*2 and 260=even*2) -> rounds to even 260!
    if fl_bf16(257) != Rat(256, 1) or fl_bf16(259) != Rat(260, 1):
        raise AssertionError(f"bfloat16 ties-to-even failed: fl(257)={fl_bf16(257)}, fl(259)={fl_bf16(259)}")
    if fl_fp32(16777217) != Rat(16777216, 1) or fl_fp32(16777219) != Rat(16777220, 1):
        raise AssertionError("float32 ties-to-even failed at 2^24 + 1 / 2^24 + 3")

    cliffs = audit_ieee754_horizon_cliffs()
    if (
        cliffs["bf16_prefix_stall_N"] != 257
        or cliffs["bf16_ahat_tie_N"] != 257
        or cliffs["bf16_dyck_midpoint_T"] != 512
        or cliffs["bf16_a5_householder_T_star"] != 252
        or cliffs["fp32_prefix_stall_N"] != 16777217
    ):
        raise AssertionError(f"IEEE-754 cliff table mismatch: {cliffs}")

    # Verify reversed reflection order H(u_1)H(u_2) exits Voronoi sector at T* = 1
    info = derive_bf16_pentagonal_normal()
    u1 = [0, 1, 0]
    u2 = info["primitive_u2"]  # type: ignore[assignment]
    rev_scaled = to_int_mat(
        mat_scale(7261, mat_mul(householder_reflection(u1), householder_reflection(u2)))  # type: ignore[arg-type]
    )
    st1 = mat_vec_mul_int(rev_scaled, [1, 0, 0])
    x1, y1 = st1[0], st1[1]
    s5_rev1 = y1 * (5 * (x1 ** 4) - 10 * (x1 ** 2) * (y1 ** 2) + (y1 ** 4))
    if s5_rev1 <= 0:
        raise AssertionError("Reversed reflection order H(u_1)H(u_2) failed T*=1 Voronoi exit")
    return "bfloat16/float32 ties-to-even, cliffs (257, 257, 512, 252, 16777217) & reversed T*=1 verified"


# ===========================================================================
# Category 4: Zero-Float Decimal Ingestion & Epistemic Honesty (P23 - P28)
# ===========================================================================


def probe_p23_zero_float_decimal_and_scientific_parsing() -> str:
    cases: List[Tuple[str, Tuple[int, int]]] = [
        ("-0.125", (-1, 8)),
        ("1.5e-3", (3, 2000)),
        ("0.6", (3, 5)),
        ("-0.8", (-4, 5)),
        ("0.0", (0, 1)),
        ("-0.000e-9", (0, 1)),
        ("+2.5E+2", (250, 1)),
        (".25", (1, 4)),
        ("4.", (4, 1)),
        ("-7/16", (-7, 16)),
    ]
    for raw_tok, expected in cases:
        got = parse_decimal_to_rat_pair(raw_tok)
        if type(got) is not tuple or type(got[0]) is not int or type(got[1]) is not int:
            raise AssertionError(f"Non-int pair returned for {raw_tok!r}: {got!r}")
        if got != expected:
            raise AssertionError(f"Decimal parse mismatch on {raw_tok!r}: got {got}, expected {expected}")

    # Verify immutable Rat supports Python stdlib copy.copy and copy.deepcopy without AttributeError
    sample_r = Rat(-7, 16)
    if copy.copy(sample_r) != sample_r or copy.deepcopy([sample_r])[0] != sample_r:
        raise AssertionError("Rat copy / deepcopy value mismatch")
    return f"All {len(cases)} decimal/scientific/slash tokens & Rat copy/deepcopy verified"


def probe_p24_io_schema_raw_decimal_rnn_and_householder_ingestion() -> str:
    raw_affine = (
        '{"model_type": "affine_rnn", "name": "dec_impostor", "alphabet": ["0", "1"], '
        '"h0": [1.0], '
        '"generators_M": {"0": [[0.8]], "1": [[-0.8]]}, '
        '"biases_b": {"0": [0.0], "1": [-0.125]}, '
        '"readout": {"mode": "threshold", "w": [1.0], "bias": 0.0, "strict_gt": true}}'
    )
    spec_aff = parse_sequence_model_raw_json(raw_affine)
    if spec_aff.generators_M["0"][0][0] != Rat(4, 5) or spec_aff.biases_b["1"][0] != Rat(-1, 8):
        raise AssertionError("Raw decimal affine_rnn weights were not parsed to exact Rat(4,5) / Rat(-1,8)")
    audit_aff = audit_checkpoint_against_spec(spec_aff, get_canonical_dfa("Z_2"), snap_lll=False)
    if audit_aff["shortest_falsifier"] != "1000000001":
        raise AssertionError(f"Decimal-ingested TRAP_7 model failed BFS check: {audit_aff}")

    raw_hh = (
        '{"model_type": "householder_rnn", "name": "dec_d4", "alphabet": ["s1", "s2"], '
        '"dim": 2, "h0": [0.6, -0.8], '
        '"generator_normals": {"s1": [[0.5, -0.5]], "s2": [[0.0, 1.5e-3]]}, '
        '"readout": {"mode": "state_id"}}'
    )
    spec_hh = parse_sequence_model_raw_json(raw_hh)
    dec_hh = decompile_sequence_model(spec_hh)
    if dec_hh["verdict"] != "CERTIFIED_EXACT" or dec_hh["monoid"]["monoid_size"] != 8:  # type: ignore[index]
        raise AssertionError(f"Decimal-ingested Householder D_4 failed decompile: {dec_hh}")
    return "Raw decimal/scientific JSON for affine_rnn & householder_rnn parsed and decompiled with 0 floats"


def probe_p25_io_schema_raw_decimal_uhat_and_ahat_decompile() -> str:
    raw_ahat = (
        '{"model_type": "ahat", "name": "dec_ahat", "alphabet": ["a", "b"], '
        '"token_scores": {"a": 0.0, "b": 0.0}, '
        '"token_values": {"a": 1.0, "b": -0.125}}'
    )
    spec_ahat = parse_sequence_model_raw_json(raw_ahat)
    if spec_ahat.eval_word(["a", "b"]) != Rat(7, 16):
        raise AssertionError(f"Expected AHAT(['a','b']) = 7/16, got {spec_ahat.eval_word(['a', 'b'])}")
    dec_ahat = decompile_sequence_model(spec_ahat)
    if dec_ahat["verdict"] != "OPEN_BUDGET_EXCEEDED" or dec_ahat["complexity_regime"] != "E3_BUDGET_GUARDED":
        raise AssertionError(f"AHAT decompilation failed E3 guard: {dec_ahat}")

    raw_uhat = (
        '{"model_type": "uhat", "name": "dec_uhat", "alphabet": ["a", "b"], '
        '"tie_break": "rightmost", "empty_output": 0.0, '
        '"token_scores": {"a": 1.5e-3, "b": 0.6}, '
        '"token_values": {"a": 1.0, "b": 2.0}}'
    )
    spec_uhat = parse_sequence_model_raw_json(raw_uhat)
    if spec_uhat.eval_word([]) != 0 or spec_uhat.eval_word(["a", "b", "a"]) != 2:
        raise AssertionError("UHAT raw decimal evaluation mismatch")
    dec_uhat = decompile_sequence_model(spec_uhat)
    if dec_uhat["verdict"] != "CERTIFIED_EXACT":
        raise AssertionError(f"UHAT raw decimal decompilation failed: {dec_uhat}")
    uhat_dfa: DFA = dec_uhat["dfa"]  # type: ignore[assignment]
    for L in range(0, 4):
        for tup in product(["a", "b"], repeat=L):
            if spec_uhat.eval_word(tup) != uhat_dfa.eval_output(tup):
                raise AssertionError(f"Decompiled decimal UHAT DFA mismatch on {tup}")
    return "Raw decimal AHAT -> OPEN_BUDGET_EXCEEDED (E3); raw decimal UHAT -> CERTIFIED_EXACT DFA"


def probe_p26_epistemic_barrier_rejects_e1_on_tier6_nc1() -> str:
    ledger = _load_ledger_copy()
    b2_orig = ledger["claims"]["B2"]  # type: ignore[index]

    b2_top_overclaim = copy.deepcopy(b2_orig)
    b2_top_overclaim["complexity_regime"] = "E1_UNCONDITIONAL"
    _expect_cert_reject("B2", b2_top_overclaim, "top-level E1_UNCONDITIONAL overclaim on Tier-6 barrier")

    b2_row_overclaim = copy.deepcopy(b2_orig)
    for row in b2_row_overclaim["witness"]["master_table"]:
        if row["name"] == "A_5":
            row["circuit_barrier_regime"] = "E1_UNCONDITIONAL"
            break
    _expect_cert_reject("B2", b2_row_overclaim, "row-level E1_UNCONDITIONAL overclaim on A_5 NC^1 barrier")
    return "cert_kernel rejected both top-level and row-level E1_UNCONDITIONAL overclaims on Tier 6 (A_5/S_5)"


def probe_p27_epistemic_honesty_rejects_e1_e2_on_open_budget() -> str:
    ledger = _load_ledger_copy()

    fake_open_e1 = copy.deepcopy(ledger["claims"]["TRAP_1"])  # type: ignore[index]
    fake_open_e1["verdict"] = "OPEN_BUDGET_EXCEEDED"
    fake_open_e1["complexity_regime"] = "E1_UNCONDITIONAL"
    _expect_cert_reject("TRAP_1", fake_open_e1, "OPEN_BUDGET_EXCEEDED with E1_UNCONDITIONAL")

    fake_open_e2 = copy.deepcopy(ledger["claims"]["TRAP_1"])  # type: ignore[index]
    fake_open_e2["verdict"] = "OPEN_BUDGET_EXCEEDED"
    fake_open_e2["complexity_regime"] = "E2_CONDITIONAL_TC0_NEQ_NC1"
    _expect_cert_reject("TRAP_1", fake_open_e2, "OPEN_BUDGET_EXCEEDED with E2_CONDITIONAL_TC0_NEQ_NC1")

    b1_bg = copy.deepcopy(ledger["claims"]["B1"])  # type: ignore[index]
    b1_bg["witness"]["budget_guard_witness"]["triggered_regime"] = "E1_UNCONDITIONAL"
    _expect_cert_reject("B1", b1_bg, "B1 budget_guard_witness E1 overclaim")

    t9_bg = copy.deepcopy(ledger["claims"]["TRAP_9"])  # type: ignore[index]
    t9_bg["witness"]["part_c"]["budget_capped_regime"] = "E1_UNCONDITIONAL"
    _expect_cert_reject("TRAP_9", t9_bg, "TRAP_9 part_c budget_capped_regime E1 overclaim")
    return "cert_kernel rejected all 4 OPEN_BUDGET_EXCEEDED -> E1/E2 epistemic overclaims"


def probe_p28_cert_kernel_rejects_json_float_and_bool_spoof() -> str:
    for bad_json in ('{"schema_version": 1.0}', '{"a": 0.5}', '{"a": 1e-4}', '{"a": NaN}'):
        rejected = False
        try:
            loads_ledger_json(bad_json)
        except CertError:
            rejected = True
        if not rejected:
            raise AssertionError(f"loads_ledger_json failed to reject {bad_json!r}")

    ledger = _load_ledger_copy()
    t4_bool_spoof = copy.deepcopy(ledger["claims"]["TRAP_4"])  # type: ignore[index]
    # In Python isinstance(True, int) is True, whereas type(True) is int is False!
    t4_bool_spoof["witness"]["k_gen"] = True
    _expect_cert_reject("TRAP_4", t4_bool_spoof, "bool True masquerading as int 1 in k_gen")

    t2_mat_bool = copy.deepcopy(ledger["claims"]["TRAP_2"])  # type: ignore[index]
    t2_mat_bool["witness"]["M_a"] = [[True, 1], [False, 0]]
    _expect_cert_reject("TRAP_2", t2_mat_bool, "bool True/False masquerading as 1/0 in M_a")
    return "cert_kernel rejected JSON float/NaN tokens and Python bool-as-int spoofing"


# ===========================================================================
# Category 5: Live Repo AST Firewall, 10-SVG Audit, Ledger & Tournament (P29 - P32)
# ===========================================================================


def probe_p29_live_repo_ast_json_svg_zero_float_firewall() -> str:
    rep = scan_directory(_REPO_ROOT)
    if not rep.ok:
        first_msg = rep.violations[0].format_line()
        raise AssertionError(
            f"ast_scanner caught {len(rep.violations)} violation(s); first: {first_msg}"
        )
    return (
        f"0 violations across {rep.scanned_py} .py (incl. torture_suite.py), "
        f"{rep.scanned_json} .json, {rep.scanned_svg} .svg files"
    )


def probe_p30_live_10_svg_atlas_zero_oob_zero_overlap_audit() -> str:
    ok, results, errors = audit_svg_directory(PLOTS_DIR, require_count=10)
    if not ok:
        raise AssertionError(f"svg_auditor failed ({len(errors)} errors); first: {errors[0]}")
    tot_txt = sum(r.text_count for r in results)
    tot_geo = sum(r.geom_count for r in results)
    return f"10/10 1400x900 SVGs passed (texts={tot_txt}, geoms={tot_geo}, OOB=0, text_text=0, text_geom=0)"


def probe_p31_live_18_claim_ledger_independent_certification() -> str:
    verified = verify_ledger_file(LEDGER_PATH)
    if len(verified) != 18:
        raise AssertionError(f"Expected 18 certified claims in theorem_ledger.json, got {len(verified)}")
    return f"18/18 claims independently certified by formalist/cert_kernel.py"


def probe_p32_live_grand_tournament_summary_integrity() -> str:
    with open(TOURNAMENT_PATH, "r", encoding="utf-8") as handle:
        raw = handle.read()
    tsum = loads_ledger_json(raw)
    tot = int(tsum["total_instances"])  # type: ignore[arg-type]
    ce = int(tsum["certified_exact_count"])  # type: ignore[arg-type]
    fc = int(tsum["falsified_counterexample_count"])  # type: ignore[arg-type]
    ob = int(tsum["open_budget_exceeded_count"])  # type: ignore[arg-type]
    fams = tsum["family_breakdown"]  # type: ignore[assignment]
    if (
        tsum["seed"] != 20261126
        or tot < 500
        or (ce + fc + ob) != tot
        or tsum["all_certificates_verified"] is not True
        or len(fams) != 6  # type: ignore[arg-type]
    ):
        raise AssertionError(f"Grand tournament summary integrity check failed: {tsum}")
    return f"{tot} instances (CE={ce}, FC={fc}, OB={ob}), 6 families, 100% certificates verified"


def probe_p33_dic3_two_sector_spinor_vs_remak_subdirect() -> str:
    # (a) Central-involution-faithful Spinor sector in d=4 (z = a^3 = -I_4) -> O(6, Q)
    c6 = [[0, -1], [1, 1]]
    c6_inv = [[1, 1], [-1, 0]]
    ma_spin = [
        [c6[0][0], c6[0][1], 0, 0],
        [c6[1][0], c6[1][1], 0, 0],
        [0, 0, c6_inv[0][0], c6_inv[0][1]],
        [0, 0, c6_inv[1][0], c6_inv[1][1]],
    ]
    mx_spin = [
        [0, 0, -1, 0],
        [0, 0, 0, -1],
        [1, 0, 0, 0],
        [0, 1, 0, 0],
    ]
    neg_i4 = [[-1 if i == j else 0 for j in range(4)] for i in range(4)]
    a3_spin = mat_mul_int(mat_mul_int(ma_spin, ma_spin), ma_spin)
    x2_spin = mat_mul_int(mx_spin, mx_spin)
    if a3_spin != neg_i4 or x2_spin != neg_i4:
        raise AssertionError("Spinor Dic_3 central involution z != -I_4")
    sem_spin = enumerate_matrix_semigroup({"a": ma_spin, "x": mx_spin}, max_size=32)
    if sem_spin["semigroup_size"] != 12 or len(invariant_gram_nullspace([ma_spin, mx_spin])) != 1:
        raise AssertionError("Spinor Dic_3 order or 1D Gram uniqueness check failed")
    if (
        hasse_witt([1, 1, 3, 3], 2) != -1
        or hasse_witt([1, 1, 3, 3], 3) != -1
        or hasse_witt([1, 1, 3, 3, 1], 2) != -1
        or hasse_witt([1, 1, 3, 3, 1], 3) != -1
    ):
        raise AssertionError("Spinor Dic_3 d=4/d=5 Hasse-Witt obstruction check failed")

    l_four = [[1, 1, 1, 0], [1, -1, 0, 1], [1, 0, -1, -1], [0, -1, 1, -1]]
    if not mat_eq(mat_mul(mat_transpose(l_four), l_four), mat_scale(3, eye_rat(4))):
        raise AssertionError("Lagrange L^T L != 3 I_4")

    p4 = [
        [Rat(1, 1), RAT_ZERO, Rat(-1, 1), RAT_ZERO],
        [RAT_ZERO, RAT_ZERO, Rat(2, 1), RAT_ZERO],
        [RAT_ZERO, Rat(1, 1), RAT_ZERO, Rat(-1, 1)],
        [RAT_ZERO, RAT_ZERO, RAT_ZERO, Rat(2, 1)],
    ]
    p4_inv = mat_inv(p4)
    ta = mat_mul(mat_mul(p4_inv, ma_spin), p4)
    tx = mat_mul(mat_mul(p4_inv, mx_spin), p4)
    hat_a = zeros_rat(6, 6)
    hat_x = zeros_rat(6, 6)
    for i in range(4):
        for j in range(4):
            hat_a[i][j] = ta[i][j]
            hat_x[i][j] = tx[i][j]
    hat_a[4][4] = Rat(-1, 1)
    hat_a[5][5] = Rat(-1, 1)
    hat_x[4][5] = Rat(-1, 1)
    hat_x[5][4] = Rat(1, 1)
    s6 = eye_rat(6)
    for i in range(4):
        for j in range(4):
            s6[2 + i][2 + j] = Rat(l_four[i][j], 1)
    s6_inv = mat_inv(s6)
    q6_a = mat_mul(mat_mul(s6, hat_a), s6_inv)
    q6_x = mat_mul(mat_mul(s6, hat_x), s6_inv)
    neg_i6 = mat_scale(-1, eye_rat(6))
    if (
        not mat_eq(mat_mul(mat_transpose(q6_a), q6_a), eye_rat(6))
        or not mat_eq(mat_mul(mat_transpose(q6_x), q6_x), eye_rat(6))
        or not mat_eq(mat_mul(mat_mul(q6_a, q6_a), q6_a), neg_i6)
        or enumerate_matrix_semigroup({"a": q6_a, "x": q6_x}, max_size=32)["semigroup_size"] != 12
    ):
        raise AssertionError("Spinor Dic_3 O(6, Q) lift check failed")

    # (b) Reducible 2 (+) 2 sector in GL_4(Z) (Z_4 (+) S_3): dim Sym_4^G == 2 and v_3(det) == 1 odd!
    a_red = [
        [-1, 0, 0, 0],
        [0, -1, 0, 0],
        [0, 0, 0, -1],
        [0, 0, 1, -1],
    ]
    x_red = [
        [0, -1, 0, 0],
        [1, 0, 0, 0],
        [0, 0, 0, 1],
        [0, 0, 1, 0],
    ]
    if enumerate_matrix_semigroup({"a": a_red, "x": x_red}, max_size=32)["semigroup_size"] != 12:
        raise AssertionError("Reducible 2(+)2 Dic_3 in GL_4(Z) failed order-12 check")
    if len(invariant_gram_nullspace([a_red, x_red])) != 2:
        raise AssertionError("Reducible 2(+)2 Dic_3 Sym_4 invariant Gram space must have dim 2")

    g1_red = diag_rat([1, 1, 0, 0])
    g2_red = [
        [RAT_ZERO, RAT_ZERO, RAT_ZERO, RAT_ZERO],
        [RAT_ZERO, RAT_ZERO, RAT_ZERO, RAT_ZERO],
        [RAT_ZERO, RAT_ZERO, Rat(2, 1), Rat(-1, 1)],
        [RAT_ZERO, RAT_ZERO, Rat(-1, 1), Rat(2, 1)],
    ]
    for gm in (a_red, x_red):
        for g_b in (g1_red, g2_red):
            if not mat_eq(mat_mul(mat_mul(mat_transpose(gm), g_b), gm), g_b):
                raise AssertionError("Reducible 2(+)2 Gram basis invariance failed")

    for c1, c2 in ((Rat(1, 1), Rat(1, 1)), (Rat(2, 1), Rat(5, 1)), (Rat(2, 7), Rat(5, 11))):
        g_comb = mat_add(mat_scale(c1, g1_red), mat_scale(c2, g2_red))
        det_val = mat_det(g_comb)
        if det_val != Rat(3, 1) * (c1 ** 2) * (c2 ** 2):
            raise AssertionError("Reducible Dic_3 det != 3 * c1^2 * c2^2")
        n_abs, d_abs, v3 = abs(det_val.num), det_val.den, 0
        while n_abs % 3 == 0:
            n_abs //= 3
            v3 += 1
        while d_abs % 3 == 0:
            d_abs //= 3
            v3 -= 1
        if v3 % 2 != 1:
            raise AssertionError(f"Expected odd v_3(det) on reducible 2(+)2 Dic_3, got {v3}")

    # (c) Remak subdirect O(5, Z) embedding: A_5 = diag(-I_2, P_(123)), X_5 = diag(J_2, P_(12))
    a_o5 = [
        [-1, 0, 0, 0, 0],
        [0, -1, 0, 0, 0],
        [0, 0, 0, 0, 1],
        [0, 0, 1, 0, 0],
        [0, 0, 0, 1, 0],
    ]
    x_o5 = [
        [0, -1, 0, 0, 0],
        [1, 0, 0, 0, 0],
        [0, 0, 0, 1, 0],
        [0, 0, 1, 0, 0],
        [0, 0, 0, 0, 1],
    ]
    i5 = eye_int(5)
    if (
        mat_mul_int(to_int_mat(mat_transpose(a_o5)), a_o5) != i5
        or mat_mul_int(to_int_mat(mat_transpose(x_o5)), x_o5) != i5
        or enumerate_matrix_semigroup({"a": a_o5, "x": x_o5}, max_size=32)["semigroup_size"] != 12
    ):
        raise AssertionError("Remak subdirect Dic_3 O(5, Z) check failed")

    ledger = _load_ledger_copy()
    c3_orig = ledger["claims"]["C3"]  # type: ignore[index]
    dic = c3_orig["witness"]["dic3_hasse_witt_jump"]  # type: ignore[index]
    if "reducible_subdirect_escape" not in dic:
        raise AssertionError("C3.dic3_hasse_witt_jump missing Wave 4 reducible_subdirect_escape")
    dims_d = dic["dims_glz_vs_oq"]
    if dims_d.get("d_O_Q_global") != 5 or dims_d.get("d_O_Q_spin") != 6:
        raise AssertionError(f"Unexpected Dic_3 two-sector dimensions: {dims_d}")

    # Tamper 1: Non-faithful order-6 S_3 spoof in O(5, Z) (collapse top-left Z_4 block to I_2)
    c3_s3_spoof = copy.deepcopy(c3_orig)
    a_s3_spoof = [list(row) for row in a_o5]
    a_s3_spoof[0][0], a_s3_spoof[1][1] = 1, 1
    x_s3_spoof = [list(row) for row in x_o5]
    x_s3_spoof[0] = [1, 0, 0, 0, 0]
    x_s3_spoof[1] = [0, 1, 0, 0, 0]
    c3_s3_spoof["witness"]["dic3_hasse_witt_jump"]["reducible_subdirect_escape"][
        "subdirect_o5_z_generators"
    ] = {"a": a_s3_spoof, "x": x_s3_spoof}
    _expect_cert_reject("C3", c3_s3_spoof, "non-faithful order-6 S_3 spoof in subdirect O(5, Z)")

    # Tamper 2: Wrong global orthogonal dimension d_O_Q_global = 6 overclaim
    c3_bad_dim = copy.deepcopy(c3_orig)
    c3_bad_dim["witness"]["dic3_hasse_witt_jump"]["dims_glz_vs_oq"]["d_O_Q_global"] = 6
    _expect_cert_reject("C3", c3_bad_dim, "wrong d_O_Q_global=6 overclaim")

    return "Dic_3 d=4 blocked in both sectors (c_2=c_3=-1 & v_3=1); Remak O(5,Z) vs Spinor O(6,Q) verified"


def probe_p34_t3_eggbox_invariant_and_repo_hygiene() -> str:
    # 1. Verify T_3 Green's eggbox (|R|, |L|, |H|, |D|) == (5, 7, 13, 3) and sum_D (r_D * l_D) == |H|
    for m_name in CANONICAL_MASTER_ORDER:
        mon = get_canonical_monoid(m_name)
        r_classes: List[List[int]] = mon["r_classes"]  # type: ignore[assignment]
        l_classes: List[List[int]] = mon["l_classes"]  # type: ignore[assignment]
        j_classes: List[List[int]] = mon["j_classes"]  # type: ignore[assignment]
        r_of = {x: idx for idx, cls in enumerate(r_classes) for x in cls}
        l_of = {x: idx for idx, cls in enumerate(l_classes) for x in cls}
        eggbox_sum = 0
        d_dims: List[Tuple[int, int]] = []
        for d_cls in j_classes:
            r_d = len({r_of[x] for x in d_cls})
            l_d = len({l_of[x] for x in d_cls})
            eggbox_sum += r_d * l_d
            d_dims.append((r_d, l_d))
        if eggbox_sum != mon["num_h_classes"]:
            raise AssertionError(
                f"Eggbox identity sum_D (r_D * l_D) == |H| failed on {m_name}: {eggbox_sum} != {mon['num_h_classes']}"
            )
        if m_name == "T_3":
            if (
                mon["monoid_size"] != 27
                or mon["num_r_classes"] != 5
                or mon["num_l_classes"] != 7
                or mon["num_h_classes"] != 13
                or mon["num_j_classes"] != 3
                or sorted(d_dims) != [(1, 1), (1, 3), (3, 3)]
            ):
                raise AssertionError(f"T_3 Green's eggbox dimensions corrupted: {d_dims}, {mon}")

    # Verify cert_kernel rejects forged num_r_classes = 7 on T_3 in both B1 and B2
    ledger = _load_ledger_copy()
    b1_forged = copy.deepcopy(ledger["claims"]["B1"])  # type: ignore[index]
    for hw in b1_forged["witness"]["holonomy_witnesses"]:
        if hw["name"] == "T_3":
            hw["num_r_classes"] = 7
            break
    _expect_cert_reject("B1", b1_forged, "forged T_3 num_r_classes=7 in B1")

    b2_forged = copy.deepcopy(ledger["claims"]["B2"])  # type: ignore[index]
    for row in b2_forged["witness"]["master_table"]:
        if row["name"] == "T_3":
            row["num_r_classes"] = 7
            break
    _expect_cert_reject("B2", b2_forged, "forged T_3 num_r_classes=7 in B2")

    # 2. Repo-wide hygiene scan: zero local /Us+ers/ paths and zero scratchpad leaks in docs
    if ".git" not in SKIP_DIRS:
        raise AssertionError(".git must be ignored in SKIP_DIRS")
    banned_local_prefix = "/Us" + "ers/"
    banned_scratch_marker = "Wa" + "it: "
    checked_text_files = 0
    for dirpath, dirnames, filenames in os.walk(_REPO_ROOT):
        dirnames[:] = sorted(
            d for d in dirnames if d not in SKIP_DIRS and not d.startswith("tmp_")
        )
        for fname in sorted(filenames):
            if not fname.endswith((".py", ".json", ".md", ".svg")):
                continue
            fpath = os.path.join(dirpath, fname)
            with open(fpath, "r", encoding="utf-8") as handle:
                text = handle.read()
            checked_text_files += 1
            if banned_local_prefix in text:
                rel_p = os.path.relpath(fpath, _REPO_ROOT)
                raise AssertionError(f"Local absolute path leak found in {rel_p}")

    for doc_name in ("SCHEMA_CONTRACT.md", "PROOF_DOSSIER.md", "README.md", "FAILURE_LOG.md"):
        doc_path = os.path.join(_REPO_ROOT, doc_name)
        if os.path.isfile(doc_path):
            with open(doc_path, "r", encoding="utf-8") as handle:
                doc_txt = handle.read()
            if banned_scratch_marker in doc_txt:
                raise AssertionError(f"Scratchpad marker leak found in {doc_name}")

    return (
        f"T_3 eggbox (5,7,13) & sum_D r_D*l_D==|H| across 13 monoids OK; "
        f"0 path/scratch leaks in {checked_text_files} files"
    )


ALL_PROBES: Sequence[ProbeSpec] = (
    ProbeSpec("P01", "CAT1_WORD_ORDER_RL", "Word-order U_2 matrix product vs naive left mul", probe_p01_word_order_u2_matrix_product),
    ProbeSpec("P02", "CAT1_WORD_ORDER_RL", "U_2 Green's classes, Tier 4 & CATCH-W1-01 '' guard", probe_p02_u2_syntactic_greens_and_w1_empty_regression),
    ProbeSpec("P03", "CAT1_WORD_ORDER_RL", "cert_kernel rejects R<->L swapped & transposed TRAP_2", probe_p03_cert_kernel_rejects_r_l_swapped_trap2),
    ProbeSpec("P04", "CAT1_WORD_ORDER_RL", "Genuine R-trivial (Tier 1) vs L-trivial (Tier 4)", probe_p04_r_trivial_vs_l_trivial_separation),
    ProbeSpec("P05", "CAT1_WORD_ORDER_RL", "Dyck wpc(Dy) Tier 2 vs R^omega Tier 3 separation", probe_p05_wpc_dyck_vs_r_omega_tier2_tier3_split),
    ProbeSpec("P06", "CAT1_WORD_ORDER_RL", "Holonomy reachable-subset anti-blowup & solvability", probe_p06_holonomy_anti_blowup_and_solvability),
    ProbeSpec("P07", "CAT2_NILPOTENT_BUDGET", "Nilpotent mu=lambda^3, lambda^4 full zero-stripping", probe_p07_nilpotent_lambda_cubed_full_stripping),
    ProbeSpec("P08", "CAT2_NILPOTENT_BUDGET", "Mixed 7x7 rational-conjugated diag(N_3, C_5) + HNF", probe_p08_mixed_cyclotomic_nilpotent_block_matrix),
    ProbeSpec("P09", "CAT2_NILPOTENT_BUDGET", "Involutory Jordan growth (lambda-1)^2 & E3 guard", probe_p09_involutory_jordan_growth_rejection),
    ProbeSpec("P10", "CAT2_NILPOTENT_BUDGET", "Length-9 M_3(Z) mortality exhaustive len<=8 non-zero", probe_p10_length_9_mortal_matrix_pair_bfs),
    ProbeSpec("P11", "CAT2_NILPOTENT_BUDGET", "Budget-capped SL_2(Z), S_5 (cap=50) & A_5 (cap=30)", probe_p11_budget_capped_infinite_semigroup_and_large_monoid),
    ProbeSpec("P12", "CAT2_NILPOTENT_BUDGET", "3x3 singular rational semigroup HNF 0-bit conjugation", probe_p12_singular_rational_semigroup_hnf_zero_bits),
    ProbeSpec("P13", "CAT3_ARITH_TROP_LLL", "Hilbert symbol reciprocity, bilinearity & square classes", probe_p13_hilbert_reciprocity_prime_grid),
    ProbeSpec("P14", "CAT3_ARITH_TROP_LLL", "Dic_3 Hasse-Witt c_2=c_3=-1 scale invariance over Q*", probe_p14_dic3_hasse_witt_scale_invariance),
    ProbeSpec("P15", "CAT3_ARITH_TROP_LLL", "cert_kernel rejects forged Hasse-Witt, non-sq det & O(6,Q)", probe_p15_cert_kernel_rejects_forged_hasse_witt_and_o6),
    ProbeSpec("P16", "CAT3_ARITH_TROP_LLL", "cert_kernel rejects 3-refl Q_8 & B_4 trace -2 spoof", probe_p16_cert_kernel_rejects_q8_3refl_and_b4_trace_spoof),
    ProbeSpec("P17", "CAT3_ARITH_TROP_LLL", "Cartan-Dieudonne k == rank(I_4 - M) across S_5 <= O(4, G_A4)", probe_p17_cartan_dieudonne_s5_cartan_metric_exact_rank),
    ProbeSpec("P18", "CAT3_ARITH_TROP_LLL", "Coupled Tropical Hilbert IVT {0,+1} vs +2/+3 step failure", probe_p18_tropical_ivt_unit_step_vs_jump2_failure),
    ProbeSpec("P19", "CAT3_ARITH_TROP_LLL", "LLL 10^-12 noise recovery vs corrupted BFS falsifier", probe_p19_lll_low_noise_recovery_vs_high_noise_falsifier),
    ProbeSpec("P20", "CAT3_ARITH_TROP_LLL", "Parasitic W_b!=0 collapse vs W_b:=0 exact S_5 recovery", probe_p20_parasitic_wb_drift_vs_strip_wb_restoration),
    ProbeSpec("P21", "CAT3_ARITH_TROP_LLL", "Contractive recency impostor 1,022 len<=9 vs w*=1000000001", probe_p21_contractive_recency_impostor_trap7_bfs),
    ProbeSpec("P22", "CAT3_ARITH_TROP_LLL", "IEEE-754 integer ties-to-even cliffs & Voronoi T*=252/1", probe_p22_ieee754_integer_cliffs_and_bf16_voronoi_252),
    ProbeSpec("P33", "CAT3_ARITH_TROP_LLL", "Dic_3 two-sector audit: Spinor O(6,Q) vs Remak O(5,Z) & d=4 block", probe_p33_dic3_two_sector_spinor_vs_remak_subdirect),
    ProbeSpec("P23", "CAT4_IO_EPISTEMIC", "Zero-float decimal/scientific/slash string -> Rat pair", probe_p23_zero_float_decimal_and_scientific_parsing),
    ProbeSpec("P24", "CAT4_IO_EPISTEMIC", "io_schema raw decimal affine_rnn & householder_rnn", probe_p24_io_schema_raw_decimal_rnn_and_householder_ingestion),
    ProbeSpec("P25", "CAT4_IO_EPISTEMIC", "io_schema + decompiler raw decimal AHAT & UHAT", probe_p25_io_schema_raw_decimal_uhat_and_ahat_decompile),
    ProbeSpec("P26", "CAT4_IO_EPISTEMIC", "cert_kernel rejects E1 overclaim on Tier-6 NC^1 barrier", probe_p26_epistemic_barrier_rejects_e1_on_tier6_nc1),
    ProbeSpec("P27", "CAT4_IO_EPISTEMIC", "cert_kernel rejects E1/E2 overclaim on OPEN_BUDGET_EXCEEDED", probe_p27_epistemic_honesty_rejects_e1_e2_on_open_budget),
    ProbeSpec("P28", "CAT4_IO_EPISTEMIC", "cert_kernel rejects JSON float/NaN & bool-as-int spoofing", probe_p28_cert_kernel_rejects_json_float_and_bool_spoof),
    ProbeSpec("P29", "CAT5_LIVE_GATES", "Live repo-wide AST + JSON + SVG zero-float firewall", probe_p29_live_repo_ast_json_svg_zero_float_firewall),
    ProbeSpec("P30", "CAT5_LIVE_GATES", "Live 10-SVG 1400x900 OOB=0 & overlap=0 geometric audit", probe_p30_live_10_svg_atlas_zero_oob_zero_overlap_audit),
    ProbeSpec("P31", "CAT5_LIVE_GATES", "Live 18-claim theorem_ledger.json independent audit", probe_p31_live_18_claim_ledger_independent_certification),
    ProbeSpec("P32", "CAT5_LIVE_GATES", "Live 520-instance Grand Tournament summary audit", probe_p32_live_grand_tournament_summary_integrity),
    ProbeSpec("P34", "CAT5_LIVE_GATES", "T_3 eggbox (5,7,13), sum_D r_D*l_D==|H| & repo path/doc hygiene", probe_p34_t3_eggbox_invariant_and_repo_hygiene),
)


def run_torture_suite() -> Tuple[bool, List[ProbeOutcome]]:
    outcomes: List[ProbeOutcome] = []
    for spec in ALL_PROBES:
        _start_probe_alarm(PROBE_ALARM_SECONDS)
        try:
            detail = spec.fn()
            outcomes.append(
                ProbeOutcome(
                    probe_id=spec.probe_id,
                    category=spec.category,
                    passed=True,
                    detail=detail,
                )
            )
        except Exception as exc:
            outcomes.append(
                ProbeOutcome(
                    probe_id=spec.probe_id,
                    category=spec.category,
                    passed=False,
                    detail=f"{type(exc).__name__}: {exc}",
                )
            )
        finally:
            _clear_probe_alarm()
    all_ok = all(o.passed for o in outcomes)
    return all_ok, outcomes


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Adversarial Red-Team Torture Suite (@inquisitor)"
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Print only summary and failures",
    )
    args = parser.parse_args(argv)

    all_ok, outcomes = run_torture_suite()
    passed_cnt = sum(1 for o in outcomes if o.passed)
    failed = [o for o in outcomes if not o.passed]

    for out in outcomes:
        status = "PASS" if out.passed else "FAIL"
        if not args.quiet or not out.passed:
            stream = sys.stdout if out.passed else sys.stderr
            print(f"[{status}] {out.probe_id} ({out.category}): {out.detail}", file=stream)

    if not all_ok:
        print(
            f"TORTURE_SUITE FAILED: {passed_cnt}/{len(outcomes)} probes passed, "
            f"{len(failed)} failed ({', '.join(f.probe_id for f in failed)}).",
            file=sys.stderr,
        )
        return 1

    print(f"TORTURE_SUITE PASSED: {passed_cnt}/{len(outcomes)} adversarial probes passed (0 defects).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
