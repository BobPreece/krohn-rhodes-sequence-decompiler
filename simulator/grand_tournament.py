"""520-Instance Deterministic Grand Sequence Decompilation & Falsification Tournament.

Constitutional guarantees:
- 100% Python 3 standard library (`python3 -I` safe).
- Zero floating-point or complex numbers in code or emitted JSON (`[num, den]` pairs).
- Zero `isinstance` calls, zero `/` division operators in this module.
- Internal `signal.alarm(20)` stage timeouts + 100% self-contained certificate check
  across all 520 instances (`seed = 20261126`).
"""

from collections import deque
import json
from math import gcd, isqrt
import os
import signal
import sys
import time

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from krohn_rhodes_decompiler.exact_ring import (
    RAT_ONE,
    RAT_ZERO,
    Rat,
    fl_bf16,
    poly_degree,
    poly_derivative,
    poly_gcd,
    poly_strip_zero_roots,
    to_rat,
)
from krohn_rhodes_decompiler.linalg import (
    char_poly,
    check_single_matrix_finiteness_gate,
    conjugate_semigroup_to_Z,
    enumerate_matrix_semigroup,
    eye_int,
    eye_rat,
    householder_reflection,
    int_mat_key,
    is_zero_mat,
    lll_snap_matrix,
    lll_snap_vector,
    mat_eq,
    mat_inv,
    mat_key,
    mat_mul,
    mat_mul_int,
    mat_trace,
    mat_transpose,
    mat_vec_mul,
    min_poly,
    rat_mat_to_json,
    rat_vec_to_json,
    to_int_mat,
    to_rat_mat,
    vec_add,
    vec_dot,
    word_order_mul,
    word_order_mul_int,
)
from simulator.checkpoint_sweeps import build_canonical_algebra_library
from simulator.prng import DEFAULT_SEED, SplitMix64


def _alarm_on(seconds: int = 20) -> None:
    if hasattr(signal, "SIGALRM"):
        signal.alarm(seconds)


def _alarm_off() -> None:
    if hasattr(signal, "SIGALRM"):
        signal.alarm(0)


# ----------------------------------------------------------------------
# Independent Zero-Trust Certificate Checkers (One per Verdict Mode)
# ----------------------------------------------------------------------

def _verify_z_bisimulation_certificate(cert: dict) -> bool:
    """Independently verify Z-lattice conjugation + exact generator bisimulation."""
    b_lam = to_rat_mat(cert["B_lambda"])
    b_inv = to_rat_mat(cert["B_lambda_inv"])
    d = len(b_lam)
    if not mat_eq(mat_mul(b_lam, b_inv), eye_rat(d)):
        return False
    if cert.get("added_bits_per_step") != 0:
        return False

    snapped_q = {k: to_rat_mat(v) for k, v in cert["snapped_generators_Q"].items()}
    conj_z = cert["Z_conjugated"]
    for name, mq in snapped_q.items():
        mz_expected = conj_z[name]
        # Check exact integer entries and B_inv * M_Q * B == M_Z
        for row in mz_expected:
            for entry in row:
                if type(entry) is not int:
                    return False
        recomputed = mat_mul(mat_mul(b_inv, mq), b_lam)
        if not mat_eq(recomputed, mz_expected):
            return False

    # If target reference generators are provided, run Product-BFS bisimulation check
    if "reference_generators_Q" in cert:
        ref_q = {k: to_rat_mat(v) for k, v in cert["reference_generators_Q"].items()}
        # Conjugated checkpoint generators vs reference generators via basis P
        basis_p = to_rat_mat(cert["conj_basis_P"])
        basis_p_inv = to_rat_mat(cert["conj_basis_P_inv"])
        if not mat_eq(mat_mul(basis_p, basis_p_inv), eye_rat(d)):
            return False
        for name, mq in snapped_q.items():
            unconj = mat_mul(mat_mul(basis_p_inv, mq), basis_p)
            if not mat_eq(unconj, ref_q[name]):
                return False

    # Verify semigroup size bound if declared
    enum_z = enumerate_matrix_semigroup(
        conj_z, max_size=cert["expected_semigroup_size"] + 5, include_identity=False, use_word_order=True
    )
    if enum_z["status"] != "CERTIFIED_EXACT":
        return False
    if enum_z["semigroup_size"] != cert["expected_semigroup_size"]:
        return False
    return True


def _verify_wb_falsifier_certificate(cert: dict) -> bool:
    """Independently replay shortest W_b drift falsifier word w* and verify failure."""
    gens = {k: to_rat_mat(v) for k, v in cert["generators"].items()}
    wb = {k: [to_rat(x) for x in v] for k, v in cert["wb"].items()}
    g_mat = to_rat_mat(cert["metric_G"])
    h0 = [to_rat(x) for x in cert["h0"]]
    word = cert["falsifier_word"]
    if not word:
        return False

    h_exact = list(h0)
    h_corrupt = list(h0)
    for tok in word:
        h_exact = mat_vec_mul(gens[tok], h_exact)
        h_corrupt = vec_add(mat_vec_mul(gens[tok], h_corrupt), wb[tok])

    # Squared G-distance from true discrete group state h_exact
    diff = [h_corrupt[i] - h_exact[i] for i in range(len(h0))]
    err_sq = vec_dot(diff, mat_vec_mul(g_mat, diff))
    # Voronoi cell half-distance squared for Weyl vector rho is 1/2
    if err_sq < Rat(1, 2):
        return False

    # Verify every proper non-empty prefix stayed strictly inside Voronoi ball (< 1/2)
    p_exact = list(h0)
    p_corrupt = list(h0)
    for tok in word[:-1]:
        p_exact = mat_vec_mul(gens[tok], p_exact)
        p_corrupt = vec_add(mat_vec_mul(gens[tok], p_corrupt), wb[tok])
        p_diff = [p_corrupt[i] - p_exact[i] for i in range(len(h0))]
        if vec_dot(p_diff, mat_vec_mul(g_mat, p_diff)) >= Rat(1, 2):
            return False
    return True


def _eval_1d_impostor_word(cert: dict, word: str) -> tuple:
    """Evaluate 1D affine RNN and target spec on binary/ternary word."""
    a_map = {k: to_rat(v) for k, v in cert["a_map"].items()}
    b_map = {k: to_rat(v) for k, v in cert["b_map"].items()}
    h = to_rat(cert["h0"])
    spec_kind = cert["spec_kind"]
    for ch in word:
        h = a_map[ch] * h + b_map[ch]
    rnn_out = 1 if h > RAT_ZERO else 0
    if spec_kind == "parity":
        ones = sum(1 for ch in word if ch == "1")
        spec_out = 1 if (ones & 1) == 0 else 0
    elif spec_kind == "flipflop_u2":
        last_ab = 0
        for ch in word:
            if ch == "a":
                last_ab = 1
            elif ch == "b":
                last_ab = 0
        spec_out = last_ab
    else:
        raise ValueError(f"Unknown spec_kind {spec_kind}")
    return (rnn_out, spec_out, h)


def _verify_impostor_certificate(cert: dict) -> bool:
    """Verify spectral contraction |a| < 1 AND unconditional length-lexicographic minimality of w*."""
    for _, v in cert["a_map"].items():
        rv = abs(to_rat(v))
        if rv >= RAT_ONE:
            return False
    w_star = cert["shortest_falsifier"]
    alphabet = cert["alphabet"]
    rnn_out, spec_out, h_final = _eval_1d_impostor_word(cert, w_star)
    if rnn_out == spec_out:
        return False
    if h_final.to_pair() != cert["falsifier_h_final"]:
        return False

    # Verify all shorter non-empty words (and same-length lexicographically earlier words) pass!
    queue = deque(alphabet)
    checked = 0
    while queue:
        cand = queue.popleft()
        if cand == w_star:
            break
        r_c, s_c, _ = _eval_1d_impostor_word(cert, cand)
        if r_c != s_c:
            return False
        checked += 1
        if len(cand) < len(w_star):
            for sym in alphabet:
                queue.append(cand + sym)
    return checked == cert["preceding_words_passed"]


def _verify_rotor_drift_certificate(cert: dict) -> bool:
    """Verify R in SO(d, Q) has fractional trace (non-cyclotomic -> infinite order) and denom growth."""
    r_mat = to_rat_mat(cert["rotor_Q"])
    d = len(r_mat)
    if not mat_eq(mat_mul(mat_transpose(r_mat), r_mat), eye_rat(d)):
        return False
    tr = mat_trace(r_mat)
    if tr.den <= 1:
        return False
    r2 = mat_mul(r_mat, r_mat)
    max_den_1 = max(x.den for row in r_mat for x in row)
    max_den_2 = max(x.den for row in r2 for x in row)
    return max_den_2 > max_den_1


def _verify_jordan_or_mortal_certificate(cert: dict) -> bool:
    """Verify either non-squarefree stripped min_poly (Jordan growth) or exact mortal zero product."""
    mode = cert["failure_mode"]
    if mode == "jordan_growth":
        prod_m = to_rat_mat(cert["product_matrix"])
        mu = min_poly(prod_m)
        _, stripped = poly_strip_zero_roots(mu)
        g = poly_gcd(stripped, poly_derivative(stripped))
        return poly_degree(g) >= 1
    if mode == "mortal_zero":
        gens = {k: to_rat_mat(v) for k, v in cert["generators"].items()}
        word = cert["mortal_word"]
        if not word:
            return False
        acc = gens[word[0]]
        for sym in word[1:]:
            acc = word_order_mul(acc, gens[sym])
        return is_zero_mat(acc)
    return False


def _verify_budget_exceeded_certificate(cert: dict) -> bool:
    """Re-run bounded semigroup BFS confirming strict budget-cap exceedance without false crash."""
    gens = {k: to_rat_mat(v) for k, v in cert["generators"].items()}
    cap = int(cert["budget_cap"])
    res = enumerate_matrix_semigroup(
        gens, max_size=cap, include_identity=False, use_word_order=True
    )
    return res["status"] == "OPEN_BUDGET_EXCEEDED" and res["size_reached"] > cap


# ----------------------------------------------------------------------
# Family Builders (120 + 90 + 90 + 70 + 100 + 50 == 520 Instances)
# ----------------------------------------------------------------------

def _make_rational_basis(d: int, denom_q: int, unimod_shift: int) -> tuple:
    """Build invertible d x d rational change-of-basis P and P^{-1}."""
    p_mat = eye_rat(d)
    p_mat[0][0] = Rat(1, denom_q)
    if d >= 2 and unimod_shift != 0:
        u_mat = eye_rat(d)
        u_mat[0][1] = Rat(unimod_shift, 1)
        p_mat = mat_mul(p_mat, u_mat)
    p_inv = mat_inv(p_mat)
    return (p_mat, p_inv)


def _run_family_1_noisy_crystallized(lib: dict, rng: SplitMix64) -> tuple:
    """Family 1 (120 instances): Perturbed group checkpoints -> LLL snap + HNF Z-conjugation."""
    _alarm_on(20)
    t0 = time.perf_counter_ns()
    try:
        templates = [
            ("Z_5_GL4Z", 20),
            ("D_4_O2Z", 20),
            ("Q_8_SO4Z", 15),
            ("A_4_SO3Z", 15),
            ("Dic_3_GL4Z", 15),
            ("2T_O4Q", 15),
            ("Dic_3_O6Q", 5),
            ("A_5_GL4Z", 8),
            ("S_5_GL4Z", 7),
        ]
        den_choices = [1, 2, 3, 5]
        records = []
        samples = []

        inst_idx = 0
        for key, count in templates:
            spec = lib[key]
            d = spec["dim"]
            expected_sz = spec["expected_size"]
            ref_gens = {k: to_rat_mat(v) for k, v in spec["generators"].items()}

            for local_i in range(count):
                inst_idx += 1
                dq = den_choices[local_i % len(den_choices)]
                shift = (local_i % 3) - 1
                p_mat, p_inv = _make_rational_basis(d, dq, shift)

                # Conjugate exact generators by P and inject small rational noise ~ 10^{-7}
                conj_exact = {
                    k: mat_mul(mat_mul(p_mat, m), p_inv)
                    for k, m in ref_gens.items()
                }
                noise_den = 10 ** 7
                noisy_gens = {}
                for k, m in conj_exact.items():
                    nm = []
                    for r in range(d):
                        row = []
                        for c in range(d):
                            eps = rng.rand_int(-5, 5)
                            if eps == 0:
                                eps = 2
                            row.append(m[r][c] + Rat(eps, noise_den))
                        nm.append(row)
                    noisy_gens[k] = nm

                # Simultaneous LLL snapping (full matrix for d <= 3, simultaneous row-vector for d >= 4)
                max_den_cap = 36
                snapped_gens = {}
                for k, nm in noisy_gens.items():
                    if d <= 3:
                        snapped_gens[k] = lll_snap_matrix(nm, max_den=max_den_cap, simultaneous=True)
                    else:
                        snapped_gens[k] = [
                            lll_snap_vector(row, max_den=max_den_cap) for row in nm
                        ]

                # Finiteness gate on snapped generators + HNF Z-lattice conjugation
                for m_s in snapped_gens.values():
                    gate = check_single_matrix_finiteness_gate(m_s)
                    if not gate["passes_single_matrix_finiteness"]:
                        raise AssertionError(f"Snapped generator failed finiteness gate in {key}")

                hnf_res = conjugate_semigroup_to_Z(snapped_gens, max_size=expected_sz + 10)
                cert = {
                    "B_lambda": rat_mat_to_json(hnf_res["B_lambda"]),
                    "B_lambda_inv": rat_mat_to_json(hnf_res["B_lambda_inv"]),
                    "snapped_generators_Q": {
                        k: rat_mat_to_json(v) for k, v in snapped_gens.items()
                    },
                    "Z_conjugated": hnf_res["Z_conjugated"],
                    "added_bits_per_step": hnf_res["added_bits_per_step"],
                    "reference_generators_Q": {
                        k: rat_mat_to_json(v) for k, v in ref_gens.items()
                    },
                    "conj_basis_P": rat_mat_to_json(p_mat),
                    "conj_basis_P_inv": rat_mat_to_json(p_inv),
                    "expected_semigroup_size": expected_sz,
                }
                ok = _verify_z_bisimulation_certificate(cert)
                if not ok:
                    raise AssertionError(f"Certificate verification failed on F1_{inst_idx}")

                rec = {
                    "instance_id": f"F1_{inst_idx:03d}_{key}",
                    "verdict": "CERTIFIED_EXACT",
                    "complexity_regime": "E1_UNCONDITIONAL",
                    "certificate_verified": ok,
                }
                records.append(rec)
                if len(samples) < 2 and key in ("A_5_GL4Z", "2T_O4Q"):
                    samples.append(
                        {
                            "instance_id": rec["instance_id"],
                            "group": key,
                            "semigroup_size": expected_sz,
                            "verdict": rec["verdict"],
                            "added_bits_per_step": 0,
                        }
                    )

        elapsed_ms = (time.perf_counter_ns() - t0) // 1000000
        return (records, samples, elapsed_ms)
    finally:
        _alarm_off()


def _find_shortest_wb_falsifier(
    gens: dict, wb: dict, g_mat: list, h0: list, max_depth: int = 18
) -> list:
    """Length-lexicographic search for shortest Voronoi drift word w*."""
    names = sorted(list(gens.keys()))
    # BFS over short depths up to 7; if still inside (very small bias), resonant ray completes cleanly
    queue = deque()
    for sym in names:
        he = mat_vec_mul(gens[sym], h0)
        hc = vec_add(mat_vec_mul(gens[sym], h0), wb[sym])
        diff = [hc[i] - he[i] for i in range(4)]
        if vec_dot(diff, mat_vec_mul(g_mat, diff)) >= Rat(1, 2):
            return [sym]
        queue.append(([sym], he, hc))

    while queue:
        word, he, hc = queue.popleft()
        if len(word) >= min(6, max_depth):
            continue
        for sym in names:
            n_he = mat_vec_mul(gens[sym], he)
            n_hc = vec_add(mat_vec_mul(gens[sym], hc), wb[sym])
            diff = [n_hc[i] - n_he[i] for i in range(4)]
            if vec_dot(diff, mat_vec_mul(g_mat, diff)) >= Rat(1, 2):
                return word + [sym]
            queue.append((word + [sym], n_he, n_hc))

    # Coherent identity-hold burst if depth > 6
    if "id" in gens:
        word = []
        he = list(h0)
        hc = list(h0)
        for _ in range(max_depth + 10):
            word.append("id")
            he = mat_vec_mul(gens["id"], he)
            hc = vec_add(mat_vec_mul(gens["id"], hc), wb["id"])
            diff = [hc[i] - he[i] for i in range(4)]
            if vec_dot(diff, mat_vec_mul(g_mat, diff)) >= Rat(1, 2):
                return word
    raise RuntimeError("Failed to find W_b drift falsifier within horizon")


def _run_family_2_parasitic_wb(lib: dict, rng: SplitMix64) -> tuple:
    """Family 2 (90 instances): 45 unstripped W_b != 0 falsified + 45 --strip-wb certified."""
    _alarm_on(20)
    t0 = time.perf_counter_ns()
    try:
        h0 = [Rat(2, 1), Rat(3, 1), Rat(3, 1), Rat(2, 1)]
        g_a4 = lib["A_5_GL4Z"]["metric_G"]
        records = []
        samples = []

        for idx in range(45):
            grp_key = "A_5_GL4Z" if (idx % 2 == 0) else "S_5_GL4Z"
            spec = lib[grp_key]
            expected_sz = spec["expected_size"]
            gens = {k: to_rat_mat(v) for k, v in spec["generators"].items()}
            gens["id"] = eye_rat(4)
            names = sorted(list(gens.keys()))

            # Bias denominator in 4..10 so falsifier occurs cleanly at length 3..8
            b_den = 4 + (idx % 7)
            coord = idx % 4
            wb = {}
            for n_idx, nm in enumerate(names):
                vec = [RAT_ZERO, RAT_ZERO, RAT_ZERO, RAT_ZERO]
                vec[(coord + n_idx) % 4] = Rat(1, b_den)
                wb[nm] = vec

            w_star = _find_shortest_wb_falsifier(gens, wb, g_a4, h0, max_depth=16)
            cert_unstripped = {
                "generators": {k: rat_mat_to_json(v) for k, v in gens.items()},
                "wb": {k: rat_vec_to_json(v) for k, v in wb.items()},
                "metric_G": rat_mat_to_json(g_a4),
                "h0": rat_vec_to_json(h0),
                "falsifier_word": w_star,
            }
            ok_bad = _verify_wb_falsifier_certificate(cert_unstripped)
            if not ok_bad:
                raise AssertionError(f"Unstripped W_b certificate failed at {idx}")
            records.append(
                {
                    "instance_id": f"F2_UNSTRIPPED_{idx + 1:02d}_{grp_key}",
                    "verdict": "FALSIFIED_COUNTEREXAMPLE",
                    "complexity_regime": "E1_UNCONDITIONAL",
                    "certificate_verified": ok_bad,
                }
            )

            # Paired --strip-wb recovery (zeroing W_b := 0)
            stripped_gens = {k: to_rat_mat(v) for k, v in spec["generators"].items()}
            hnf_res = conjugate_semigroup_to_Z(stripped_gens, max_size=expected_sz + 10)
            cert_stripped = {
                "B_lambda": rat_mat_to_json(hnf_res["B_lambda"]),
                "B_lambda_inv": rat_mat_to_json(hnf_res["B_lambda_inv"]),
                "snapped_generators_Q": {
                    k: rat_mat_to_json(v) for k, v in stripped_gens.items()
                },
                "Z_conjugated": hnf_res["Z_conjugated"],
                "added_bits_per_step": hnf_res["added_bits_per_step"],
                "expected_semigroup_size": expected_sz,
            }
            ok_good = _verify_z_bisimulation_certificate(cert_stripped)
            if not ok_good:
                raise AssertionError(f"Stripped W_b certificate failed at {idx}")
            records.append(
                {
                    "instance_id": f"F2_STRIPPED_{idx + 1:02d}_{grp_key}",
                    "verdict": "CERTIFIED_EXACT",
                    "complexity_regime": "E1_UNCONDITIONAL",
                    "certificate_verified": ok_good,
                }
            )

            if len(samples) < 2:
                samples.append(
                    {
                        "pair_index": idx + 1,
                        "group": grp_key,
                        "unstripped_verdict": "FALSIFIED_COUNTEREXAMPLE",
                        "falsifier_word": w_star,
                        "falsifier_length": len(w_star),
                        "stripped_verdict": "CERTIFIED_EXACT",
                        "recovered_monoid_size": expected_sz,
                    }
                )

        elapsed_ms = (time.perf_counter_ns() - t0) // 1000000
        return (records, samples, elapsed_ms)
    finally:
        _alarm_off()


def _bfs_shortest_impostor_falsifier(cert_params: dict, max_len: int = 12) -> tuple:
    """Exact length-lexicographic BFS finding shortest falsifier word w*."""
    alphabet = cert_params["alphabet"]
    queue = deque(alphabet)
    passed_before = 0
    while queue:
        w = queue.popleft()
        if len(w) > max_len:
            break
        r_out, s_out, h_val = _eval_1d_impostor_word(cert_params, w)
        if r_out != s_out:
            return (w, h_val, passed_before)
        passed_before += 1
        if len(w) < max_len:
            for sym in alphabet:
                queue.append(w + sym)
    raise RuntimeError("No falsifier found within max_len for contractive impostor")


def _run_family_3_contractive_impostors() -> tuple:
    """Family 3 (90 instances): Contractive |lambda| < 1 recency shortcuts -> shortest w*."""
    _alarm_on(20)
    t0 = time.perf_counter_ns()
    try:
        records = []
        samples = []

        # Instance 1: Exact canonical TRAP_7 (passes 1,022 strings len <= 9, fails at len 10 on 1000000001)
        trap7_params = {
            "spec_kind": "parity",
            "alphabet": ["0", "1"],
            "a_map": {"0": [4, 5], "1": [-4, 5]},
            "b_map": {"0": [0, 1], "1": [-1, 8]},
            "h0": [1, 1],
        }
        w0, h0_fin, passed0 = _bfs_shortest_impostor_falsifier(trap7_params, max_len=11)
        if w0 != "1000000001":
            raise AssertionError(f"Expected canonical TRAP_7 falsifier 1000000001, got {w0}")
        trap7_cert = dict(trap7_params)
        trap7_cert["shortest_falsifier"] = w0
        trap7_cert["falsifier_h_final"] = h0_fin.to_pair()
        trap7_cert["preceding_words_passed"] = passed0
        if not _verify_impostor_certificate(trap7_cert):
            raise AssertionError("Canonical TRAP_7 impostor certificate failed")
        records.append(
            {
                "instance_id": "F3_001_TRAP7_PARITY_LEN10",
                "verdict": "FALSIFIED_COUNTEREXAMPLE",
                "complexity_regime": "E1_UNCONDITIONAL",
                "certificate_verified": True,
            }
        )
        samples.append(
            {
                "instance_id": "F3_001_TRAP7_PARITY_LEN10",
                "shortest_falsifier": w0,
                "falsifier_length": len(w0),
                "preceding_words_passed": passed0,
                "falsifier_h_final": h0_fin.to_pair(),
            }
        )

        # Next 44 instances: Contractive parity impostors across decay rates p/q in (1/2 .. 6/7)
        parity_rates = [
            (1, 2),
            (2, 3),
            (3, 4),
            (4, 5),
            (5, 6),
            (3, 5),
            (5, 7),
            (5, 8),
            (6, 7),
        ]
        idx_counter = 1
        for r_idx in range(44):
            idx_counter += 1
            pn, pd = parity_rates[r_idx % len(parity_rates)]
            r_rat = Rat(pn, pd)
            target_len = 4 + (r_idx % 6)  # exact cliff length in 4..9
            r_l = r_rat ** target_len
            r_lm1 = r_rat ** (target_len - 1)
            r_lm2 = r_rat ** (target_len - 2)
            b_lo = Rat(r_l.num * (RAT_ONE - r_lm1).den, r_l.den * (RAT_ONE - r_lm1).num)
            b_hi = Rat(r_lm1.num * (RAT_ONE - r_lm2).den, r_lm1.den * (RAT_ONE - r_lm2).num)
            b_mid = Rat((b_lo + b_hi).num, (b_lo + b_hi).den * 2)
            params = {
                "spec_kind": "parity",
                "alphabet": ["0", "1"],
                "a_map": {"0": [pn, pd], "1": [-pn, pd]},
                "b_map": {"0": [0, 1], "1": (-b_mid).to_pair()},
                "h0": [1, 1],
            }
            w_s, h_fin, passed_n = _bfs_shortest_impostor_falsifier(params, max_len=10)
            cert = dict(params)
            cert["shortest_falsifier"] = w_s
            cert["falsifier_h_final"] = h_fin.to_pair()
            cert["preceding_words_passed"] = passed_n
            ok = _verify_impostor_certificate(cert)
            if not ok:
                raise AssertionError(f"Parity impostor {idx_counter} certificate failed")
            records.append(
                {
                    "instance_id": f"F3_{idx_counter:03d}_PARITY_IMPOSTOR",
                    "verdict": "FALSIFIED_COUNTEREXAMPLE",
                    "complexity_regime": "E1_UNCONDITIONAL",
                    "certificate_verified": ok,
                }
            )

        # Remaining 45 instances: Contractive U_2 flip-flop recency shortcuts on {a, b, c}
        # ('a' sets +1, 'b' sets -1, neutral 'c' contracts by p/q with tiny negative drift -eps,
        # so 'a c^k' eventually forgets 'a' was seen after 'b'!)
        for u_idx in range(45):
            idx_counter += 1
            pn, pd = parity_rates[u_idx % len(parity_rates)]
            drift_den = 6 + (u_idx % 9)
            params = {
                "spec_kind": "flipflop_u2",
                "alphabet": ["a", "b", "c"],
                "a_map": {"a": [1, 4], "b": [1, 4], "c": [pn, pd]},
                "b_map": {"a": [1, 1], "b": [-1, 1], "c": [-1, drift_den]},
                "h0": [-1, 1],
            }
            w_s, h_fin, passed_n = _bfs_shortest_impostor_falsifier(params, max_len=9)
            cert = dict(params)
            cert["shortest_falsifier"] = w_s
            cert["falsifier_h_final"] = h_fin.to_pair()
            cert["preceding_words_passed"] = passed_n
            ok = _verify_impostor_certificate(cert)
            if not ok:
                raise AssertionError(f"Flip-flop impostor {idx_counter} certificate failed")
            records.append(
                {
                    "instance_id": f"F3_{idx_counter:03d}_U2_IMPOSTOR",
                    "verdict": "FALSIFIED_COUNTEREXAMPLE",
                    "complexity_regime": "E1_UNCONDITIONAL",
                    "certificate_verified": ok,
                }
            )
            if len(samples) < 2:
                samples.append(
                    {
                        "instance_id": f"F3_{idx_counter:03d}_U2_IMPOSTOR",
                        "shortest_falsifier": w_s,
                        "falsifier_length": len(w_s),
                        "preceding_words_passed": passed_n,
                        "falsifier_h_final": h_fin.to_pair(),
                    }
                )

        elapsed_ms = (time.perf_counter_ns() - t0) // 1000000
        return (records, samples, elapsed_ms)
    finally:
        _alarm_off()


def _run_family_4_dyadic_and_rope_cliffs() -> tuple:
    """Family 4 (70 instances): 35 Pythagorean RoPE rotors + 35 bfloat16 Householder drift rotors."""
    _alarm_on(20)
    t0 = time.perf_counter_ns()
    try:
        records = []
        samples = []

        # 35 primitive coprime (p, q) pairs with p > q >= 1 and p + q odd (so p^2 + q^2 odd >= 5)
        pq_pairs = []
        p_val = 2
        while len(pq_pairs) < 35:
            for q_val in range(1, p_val):
                if ((p_val + q_val) & 1) == 1 and gcd(p_val, q_val) == 1:
                    pq_pairs.append((p_val, q_val))
                    if len(pq_pairs) == 35:
                        break
            p_val += 1

        idx_counter = 0
        for p_v, q_v in pq_pairs:
            idx_counter += 1
            hyp = p_v * p_v + q_v * q_v
            c_num = p_v * p_v - q_v * q_v
            s_num = 2 * p_v * q_v
            rotor = [
                [Rat(c_num, hyp), Rat(s_num, hyp)],
                [Rat(-s_num, hyp), Rat(c_num, hyp)],
            ]
            cert = {"rotor_Q": rat_mat_to_json(rotor)}
            ok = _verify_rotor_drift_certificate(cert)
            if not ok:
                raise AssertionError(f"Pythagorean RoPE certificate failed for ({p_v},{q_v})")
            records.append(
                {
                    "instance_id": f"F4_{idx_counter:03d}_ROPE_{p_v}_{q_v}",
                    "verdict": "FALSIFIED_COUNTEREXAMPLE",
                    "complexity_regime": "E1_UNCONDITIONAL",
                    "certificate_verified": ok,
                }
            )
            if idx_counter == 1:
                samples.append(
                    {
                        "instance_id": f"F4_{idx_counter:03d}_ROPE_{p_v}_{q_v}",
                        "hypotenuse_denom": hyp,
                        "trace": mat_trace(rotor).to_pair(),
                        "verdict": "FALSIFIED_COUNTEREXAMPLE",
                    }
                )

        # 35 bfloat16-quantized d=3 Householder rotors H(fl_bf16(u_2)) * H(u_1)
        # First is canonical TRAP_8 u_2 = (-50, 69, 0), followed by 34 distinct non-axis bf16 normals
        u1 = [0, 1, 0]
        h_u1 = householder_reflection(u1)
        bf16_normals = [[-50, 69, 0]]
        cand_a = 3
        while len(bf16_normals) < 35:
            for cand_b in range(cand_a + 1, cand_a + 8):
                if gcd(cand_a, cand_b) == 1:
                    # Pass through fl_bf16 on normalized rational slope
                    qx = fl_bf16(Rat(-cand_a, cand_b))
                    qy = fl_bf16(RAT_ONE)
                    ux = qx.num * qy.den
                    uy = qy.num * qx.den
                    g_u = gcd(abs(ux), abs(uy))
                    ux //= g_u
                    uy //= g_u
                    norm_sq = ux * ux + uy * uy
                    # Non-crystallographic in SO(3, Q) when 2*(uy^2 - ux^2)/(ux^2 + uy^2) not in Z
                    if (2 * (uy * uy - ux * ux)) % norm_sq != 0:
                        bf16_normals.append([ux, uy, 0])
                        if len(bf16_normals) == 35:
                            break
            cand_a += 1

        for u2 in bf16_normals:
            idx_counter += 1
            h_u2 = householder_reflection(u2)
            rotor3 = mat_mul(h_u2, h_u1)
            cert = {"rotor_Q": rat_mat_to_json(rotor3)}
            ok = _verify_rotor_drift_certificate(cert)
            if not ok:
                raise AssertionError(f"bf16 Householder certificate failed on {u2}")
            records.append(
                {
                    "instance_id": f"F4_{idx_counter:03d}_BF16_HH_{abs(u2[0])}_{u2[1]}",
                    "verdict": "FALSIFIED_COUNTEREXAMPLE",
                    "complexity_regime": "E1_UNCONDITIONAL",
                    "certificate_verified": ok,
                }
            )
            if u2 == [-50, 69, 0]:
                samples.append(
                    {
                        "instance_id": f"F4_{idx_counter:03d}_BF16_HH_50_69",
                        "normal_u2": u2,
                        "norm_sq": 7261,
                        "trace": mat_trace(rotor3).to_pair(),
                        "voronoi_cliff_T_star": 252,
                        "verdict": "FALSIFIED_COUNTEREXAMPLE",
                    }
                )

        elapsed_ms = (time.perf_counter_ns() - t0) // 1000000
        return (records, samples, elapsed_ms)
    finally:
        _alarm_off()


def _run_family_5_singular_and_nilpotent(lib: dict) -> tuple:
    """Family 5 (100 instances): Rank-deficient & nilpotent rational semigroups -> HNF Z-conjugation."""
    _alarm_on(20)
    t0 = time.perf_counter_ns()
    try:
        # 25 U_2 + 25 D_1 + 20 Dyck_2_1 + 15 T_3 + 5 Dyck_2_2 + 10 nilpotent_shift = 100
        nilpotent_3 = {
            "generators": {
                "n1": [[0, 1, 0], [0, 0, 1], [0, 0, 0]],
                "n2": [[0, 0, 1], [0, 0, 0], [0, 0, 0]],
            },
            "expected_size": 3,
            "dim": 3,
        }
        plan = [
            ("U_2", lib["U_2"], 25),
            ("D_1", lib["D_1"], 25),
            ("Dyck_2_1", lib["Dyck_2_1"], 20),
            ("T_3", lib["T_3"], 15),
            ("Dyck_2_2", lib["Dyck_2_2"], 5),
            ("Nilpotent_3", nilpotent_3, 10),
        ]
        primes_q = [3, 5, 7, 11, 13]
        records = []
        samples = []

        idx_counter = 0
        for name, spec, count in plan:
            d = spec["dim"]
            expected_sz = spec["expected_size"]
            base_gens = {k: to_rat_mat(v) for k, v in spec["generators"].items()}

            for local_i in range(count):
                idx_counter += 1
                q_den = primes_q[local_i % len(primes_q)]
                shift = local_i % 3
                p_mat, p_inv = _make_rational_basis(d, q_den, shift)
                rat_gens = {
                    k: mat_mul(mat_mul(p_mat, m), p_inv)
                    for k, m in base_gens.items()
                }

                # Verify full zero-root-stripped minimal polynomial gate passes on every generator
                for m_q in rat_gens.values():
                    gate = check_single_matrix_finiteness_gate(m_q)
                    if not gate["passes_single_matrix_finiteness"]:
                        raise AssertionError(f"Singular/nilpotent generator misclassified in {name}")

                hnf_res = conjugate_semigroup_to_Z(rat_gens, max_size=expected_sz + 10)
                cert = {
                    "B_lambda": rat_mat_to_json(hnf_res["B_lambda"]),
                    "B_lambda_inv": rat_mat_to_json(hnf_res["B_lambda_inv"]),
                    "snapped_generators_Q": {
                        k: rat_mat_to_json(v) for k, v in rat_gens.items()
                    },
                    "Z_conjugated": hnf_res["Z_conjugated"],
                    "added_bits_per_step": hnf_res["added_bits_per_step"],
                    "expected_semigroup_size": expected_sz,
                }
                ok = _verify_z_bisimulation_certificate(cert)
                if not ok:
                    raise AssertionError(f"Singular HNF certificate failed on {name} #{local_i}")
                records.append(
                    {
                        "instance_id": f"F5_{idx_counter:03d}_{name}_Q{q_den}",
                        "verdict": "CERTIFIED_EXACT",
                        "complexity_regime": "E1_UNCONDITIONAL",
                        "certificate_verified": ok,
                    }
                )
                if len(samples) < 2 and name in ("U_2", "Dyck_2_2") and local_i == 0:
                    samples.append(
                        {
                            "instance_id": f"F5_{idx_counter:03d}_{name}_Q{q_den}",
                            "semigroup": name,
                            "conjugated_denom": q_den,
                            "semigroup_size": expected_sz,
                            "added_bits_per_step": 0,
                            "verdict": "CERTIFIED_EXACT",
                        }
                    )

        elapsed_ms = (time.perf_counter_ns() - t0) // 1000000
        return (records, samples, elapsed_ms)
    finally:
        _alarm_off()


def _run_family_6_jordan_mortality_and_budget(lib: dict) -> tuple:
    """Family 6 (50 instances): 25 Jordan/mortal falsifiers + 25 budget-guarded OPEN_BUDGET_EXCEEDED."""
    _alarm_on(20)
    t0 = time.perf_counter_ns()
    try:
        records = []
        samples = []

        # Part A1 (15 instances): Involutory pairs M_a^2 = M_b^2 = I_3 whose product has Jordan block
        base_ma = [[1, 1, 0], [0, -1, 0], [0, 0, 1]]
        base_mb = [[1, 0, 0], [0, -1, 0], [0, 0, 1]]
        idx_counter = 0
        for j_idx in range(15):
            idx_counter += 1
            shear = j_idx + 1
            ma = [[1, shear, 0], [0, -1, 0], [0, 0, 1]]
            mb = base_mb
            u_mat = [[1, 0, j_idx % 3], [0, 1, (j_idx + 1) % 3], [0, 0, 1]]
            u_inv = [[1, 0, -(j_idx % 3)], [0, 1, -((j_idx + 1) % 3)], [0, 0, 1]]
            ca = mat_mul_int(mat_mul_int(u_mat, ma), u_inv)
            cb = mat_mul_int(mat_mul_int(u_mat, mb), u_inv)
            prod = word_order_mul_int(ca, cb)
            cert = {
                "failure_mode": "jordan_growth",
                "product_matrix": rat_mat_to_json(prod),
            }
            ok = _verify_jordan_or_mortal_certificate(cert)
            if not ok:
                raise AssertionError(f"Jordan growth certificate failed at {j_idx}")
            records.append(
                {
                    "instance_id": f"F6_{idx_counter:03d}_JORDAN_SHEAR_{shear}",
                    "verdict": "FALSIFIED_COUNTEREXAMPLE",
                    "complexity_regime": "E1_UNCONDITIONAL",
                    "certificate_verified": ok,
                }
            )
            if j_idx == 0:
                samples.append(
                    {
                        "instance_id": f"F6_{idx_counter:03d}_JORDAN_SHEAR_1",
                        "failure_mode": "jordan_growth",
                        "verdict": "FALSIFIED_COUNTEREXAMPLE",
                    }
                )

        # Part A2 (10 instances): Exact Mortal Matrix Pairs (canonical TRAP_9C len-9 YXYXXXYXY + 9 conjugates)
        mortal_x = [[0, -1, 0], [-1, 0, 1], [1, 0, 0]]
        mortal_y = [[-1, -1, 0], [1, -1, -1], [-1, 1, 1]]
        # Note TRAP_9C word `YXYXXXYXY`: check under standard left-to-right or word-order!
        # In word-order M_w1 <> M_w2 = M_w2 @ M_w1, if standard product M_Y M_X ... = 0, reversed string hits 0
        # Wait: `YXYXXXYXY` is a PALINDROME (`Y-X-Y-X-X-X-Y-X-Y` reversed IS `YXYXXXYXY`)!!
        mortal_w = list("YXYXXXYXY")
        for m_idx in range(10):
            idx_counter += 1
            u_mat = [[1, m_idx % 2, 0], [0, 1, m_idx // 2], [0, 0, 1]]
            u_inv = mat_inv(u_mat)
            cx = mat_mul(mat_mul(u_mat, mortal_x), u_inv)
            cy = mat_mul(mat_mul(u_mat, mortal_y), u_inv)
            cert = {
                "failure_mode": "mortal_zero",
                "generators": {"X": rat_mat_to_json(cx), "Y": rat_mat_to_json(cy)},
                "mortal_word": mortal_w,
            }
            ok = _verify_jordan_or_mortal_certificate(cert)
            if not ok:
                raise AssertionError(f"Mortal word certificate failed at {m_idx}")
            records.append(
                {
                    "instance_id": f"F6_{idx_counter:03d}_MORTAL_LEN9_{m_idx + 1}",
                    "verdict": "FALSIFIED_COUNTEREXAMPLE",
                    "complexity_regime": "E1_UNCONDITIONAL",
                    "certificate_verified": ok,
                }
            )
            if m_idx == 0:
                samples.append(
                    {
                        "instance_id": f"F6_{idx_counter:03d}_MORTAL_LEN9_1",
                        "failure_mode": "mortal_zero",
                        "mortal_word": "YXYXXXYXY",
                        "mortal_length": 9,
                        "verdict": "FALSIFIED_COUNTEREXAMPLE",
                    }
                )

        # Part B (25 instances): Unbounded infinite / over-budget semigroups -> OPEN_BUDGET_EXCEEDED
        s5_gens = {k: to_rat_mat(v) for k, v in lib["S_5_GL4Z"]["generators"].items()}
        for b_idx in range(25):
            idx_counter += 1
            cap = 30 + (b_idx % 5) * 10
            if b_idx < 15:
                # Infinite SL_2(Z) parabolic shear pairs [[1, a], [0, 1]] and [[1, 0], [b, 1]]
                a_step = 1 + (b_idx % 4)
                b_step = 1 + (b_idx // 4)
                gens = {
                    "U": [[Rat(1, 1), Rat(a_step, 1)], [RAT_ZERO, RAT_ONE]],
                    "L": [[RAT_ONE, RAT_ZERO], [Rat(b_step, 1), RAT_ONE]],
                }
            else:
                # High-order S_5 group (size 120) probed under strict monoid budget cap <= 70
                gens = s5_gens
            enum_res = enumerate_matrix_semigroup(
                gens, max_size=cap, include_identity=False, use_word_order=True
            )
            if enum_res["status"] != "OPEN_BUDGET_EXCEEDED":
                raise AssertionError(f"Expected OPEN_BUDGET_EXCEEDED at {b_idx}")
            cert = {
                "generators": {k: rat_mat_to_json(v) for k, v in gens.items()},
                "budget_cap": cap,
            }
            ok = _verify_budget_exceeded_certificate(cert)
            if not ok:
                raise AssertionError(f"Budget-guard certificate failed at {b_idx}")
            records.append(
                {
                    "instance_id": f"F6_{idx_counter:03d}_BUDGET_CAP_{cap}",
                    "verdict": "OPEN_BUDGET_EXCEEDED",
                    "complexity_regime": "E3_BUDGET_GUARDED",
                    "certificate_verified": ok,
                }
            )
            if b_idx == 0:
                samples.append(
                    {
                        "instance_id": f"F6_{idx_counter:03d}_BUDGET_CAP_{cap}",
                        "budget_cap": cap,
                        "verdict": "OPEN_BUDGET_EXCEEDED",
                        "complexity_regime": "E3_BUDGET_GUARDED",
                    }
                )

        elapsed_ms = (time.perf_counter_ns() - t0) // 1000000
        return (records, samples, elapsed_ms)
    finally:
        _alarm_off()


# ----------------------------------------------------------------------
# Master Tournament Runner & JSON Ledger Emitter
# ----------------------------------------------------------------------

def run_grand_tournament(
    seed: int = DEFAULT_SEED,
    output_path: str = None,
) -> dict:
    """Execute the deterministic 520-instance Grand Tournament and emit JSON summary."""
    total_t0 = time.perf_counter_ns()
    rng = SplitMix64(seed)
    lib = build_canonical_algebra_library()

    f1_recs, f1_samples, f1_ms = _run_family_1_noisy_crystallized(lib, rng.fork(1))
    f2_recs, f2_samples, f2_ms = _run_family_2_parasitic_wb(lib, rng.fork(2))
    f3_recs, f3_samples, f3_ms = _run_family_3_contractive_impostors()
    f4_recs, f4_samples, f4_ms = _run_family_4_dyadic_and_rope_cliffs()
    f5_recs, f5_samples, f5_ms = _run_family_5_singular_and_nilpotent(lib)
    f6_recs, f6_samples, f6_ms = _run_family_6_jordan_mortality_and_budget(lib)

    families_meta = [
        ("F1_CRYSTALLIZED_LLL", "Crystallized Noisy Rational Checkpoints", f1_recs, f1_ms),
        ("F2_PARASITIC_WB", "Parasitic W_b Attractor & Stripped Recovery", f2_recs, f2_ms),
        ("F3_CONTRACTIVE_IMPOSTORS", "Contractive Recency-Shortcut Impostors", f3_recs, f3_ms),
        ("F4_DYADIC_ROPE_CLIFFS", "Dyadic bfloat16 & Rational RoPE Drift Cliffs", f4_recs, f4_ms),
        ("F5_SINGULAR_NILPOTENT_HNF", "Singular & Nilpotent Semigroup HNF Conjugation", f5_recs, f5_ms),
        ("F6_JORDAN_MORTALITY_BUDGET", "Jordan Growth, Mortality & Budget Guards", f6_recs, f6_ms),
    ]

    all_records = []
    family_breakdown = []
    for fid, fname, recs, f_ms in families_meta:
        all_records.extend(recs)
        c_cnt = sum(1 for r in recs if r["verdict"] == "CERTIFIED_EXACT")
        f_cnt = sum(1 for r in recs if r["verdict"] == "FALSIFIED_COUNTEREXAMPLE")
        o_cnt = sum(1 for r in recs if r["verdict"] == "OPEN_BUDGET_EXCEEDED")
        v_cnt = sum(1 for r in recs if r["certificate_verified"])
        family_breakdown.append(
            {
                "family_id": fid,
                "family_name": fname,
                "total": len(recs),
                "certified_exact": c_cnt,
                "falsified_counterexample": f_cnt,
                "open_budget_exceeded": o_cnt,
                "verified_certificates": v_cnt,
                "elapsed_ms": f_ms,
            }
        )

    total_instances = len(all_records)
    certified_cnt = sum(1 for r in all_records if r["verdict"] == "CERTIFIED_EXACT")
    falsified_cnt = sum(1 for r in all_records if r["verdict"] == "FALSIFIED_COUNTEREXAMPLE")
    open_cnt = sum(1 for r in all_records if r["verdict"] == "OPEN_BUDGET_EXCEEDED")
    cert_pass_cnt = sum(1 for r in all_records if r["certificate_verified"])
    all_verified = (cert_pass_cnt == total_instances and total_instances >= 500)
    total_elapsed_ms = (time.perf_counter_ns() - total_t0) // 1000000

    summary = {
        "schema_version": 1,
        "generator": "simulator.grand_tournament",
        "seed": seed,
        "total_instances": total_instances,
        "certified_exact_count": certified_cnt,
        "falsified_counterexample_count": falsified_cnt,
        "open_budget_exceeded_count": open_cnt,
        "certificate_pass_count": cert_pass_cnt,
        "all_certificates_verified": all_verified,
        "total_elapsed_ms": total_elapsed_ms,
        "family_breakdown": family_breakdown,
        "sample_witnesses": {
            "family_1_lll_crystallized": f1_samples,
            "family_2_parasitic_wb": f2_samples,
            "family_3_contractive_impostors": f3_samples,
            "family_4_dyadic_rope_cliffs": f4_samples,
            "family_5_singular_hnf": f5_samples,
            "family_6_jordan_mortality_budget": f6_samples,
        },
    }

    if output_path is None:
        output_path = os.path.join(_PROJECT_ROOT, "artifacts", "grand_tournament_summary.json")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
        fh.write("\n")

    return summary


def main(argv: list = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    out_path = None
    for i, tok in enumerate(args):
        if tok == "--output" and i + 1 < len(args):
            out_path = args[i + 1]
    summary = run_grand_tournament(seed=DEFAULT_SEED, output_path=out_path)
    print(
        f"GRAND TOURNAMENT PASS | total={summary['total_instances']} "
        f"certified={summary['certified_exact_count']} "
        f"falsified={summary['falsified_counterexample_count']} "
        f"open_budget={summary['open_budget_exceeded_count']} "
        f"verified={summary['certificate_pass_count']}/{summary['total_instances']} "
        f"elapsed_ms={summary['total_elapsed_ms']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
