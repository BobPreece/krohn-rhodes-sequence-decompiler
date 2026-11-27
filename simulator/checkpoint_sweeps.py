"""Pure-Integer Sequence Circuit, IEEE-754 Cliff & LLL Snapping Sweeps.

Constitutional guarantees:
- 100% Python 3 standard library (`python3 -I` safe).
- Zero floating-point or complex literals, calls, annotations, or `/` division.
- Zero `isinstance` calls; `signal.alarm(20)` per sweep stage.
"""

from collections import deque
from math import gcd, lcm
import os
import signal
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

if "set_int_max_str_digits" in sys.__dict__:
    sys.set_int_max_str_digits(0)

from krohn_rhodes_decompiler.exact_ring import (
    RAT_ONE,
    RAT_ZERO,
    Rat,
    derive_bf16_pentagonal_normal,
    fl_bf16,
    fl_fp32,
    fl_p_add,
    primes_up_to,
    to_rat,
)
from krohn_rhodes_decompiler.linalg import (
    conjugate_semigroup_to_Z,
    enumerate_matrix_semigroup,
    eye_int,
    eye_rat,
    hasse_witt,
    householder_reflection,
    lll_snap_matrix,
    lll_snap_vector,
    mat_add,
    mat_eq,
    mat_inv,
    mat_mul,
    mat_mul_int,
    mat_scale,
    mat_transpose,
    mat_vec_mul,
    mat_vec_mul_int,
    metric_householder_reflection,
    rat_mat_to_json,
    to_rat_mat,
    vec_add,
    vec_dot,
    word_order_mul,
    word_order_mul_int,
)
from simulator.prng import DEFAULT_SEED, SplitMix64


def _alarm_on(seconds: int = 20) -> None:
    if hasattr(signal, "SIGALRM"):
        signal.alarm(seconds)


def _alarm_off() -> None:
    if hasattr(signal, "SIGALRM"):
        signal.alarm(0)


def _rat_div(a: Rat, b: Rat) -> Rat:
    """Division-operator-free rational quotient `a / b`."""
    return Rat(a.num * b.den, a.den * b.num)


# ----------------------------------------------------------------------
# Canonical Exact Z / Q Group & Semigroup Benchmark Library
# ----------------------------------------------------------------------

def build_canonical_algebra_library() -> dict:
    """Construct exact rational/integer generator dictionaries for benchmark monoids."""
    lib = {}

    # 1. Z_5 in GL_4(Z) (companion of Phi_5) and O(5, Q) (5x5 cyclic permutation)
    c5 = [
        [0, 0, 0, -1],
        [1, 0, 0, -1],
        [0, 1, 0, -1],
        [0, 0, 1, -1],
    ]
    p5 = [
        [0, 0, 0, 0, 1],
        [1, 0, 0, 0, 0],
        [0, 1, 0, 0, 0],
        [0, 0, 1, 0, 0],
        [0, 0, 0, 1, 0],
    ]
    lib["Z_5_GL4Z"] = {"generators": {"g": c5}, "expected_size": 5, "dim": 4}
    lib["Z_5_O5Q"] = {"generators": {"g": p5}, "expected_size": 5, "dim": 5}

    # 2. D_4 in O(2, Z)
    lib["D_4_O2Z"] = {
        "generators": {
            "s1": [[0, 1], [1, 0]],
            "s2": [[1, 0], [0, -1]],
        },
        "expected_size": 8,
        "dim": 2,
    }

    # 3. Q_8 in SO(4, Z) (left quaternion multiplication in basis 1, i, j, k)
    m_i = [
        [0, -1, 0, 0],
        [1, 0, 0, 0],
        [0, 0, 0, -1],
        [0, 0, 1, 0],
    ]
    m_j = [
        [0, 0, -1, 0],
        [0, 0, 0, 1],
        [1, 0, 0, 0],
        [0, -1, 0, 0],
    ]
    lib["Q_8_SO4Z"] = {
        "generators": {"i": m_i, "j": m_j},
        "expected_size": 8,
        "dim": 4,
    }

    # 4. Binary Tetrahedral 2T = SL_2(F_3) in O(4, Q) (Hurwitz rotor) and GL_4(Z)
    m_k = mat_mul_int(m_i, m_j)
    id4 = eye_int(4)
    m_omega = [
        [
            Rat(-id4[r][c] + m_i[r][c] + m_j[r][c] + m_k[r][c], 2)
            for c in range(4)
        ]
        for r in range(4)
    ]
    lib["2T_O4Q"] = {
        "generators": {"i": to_rat_mat(m_i), "omega": m_omega},
        "expected_size": 24,
        "dim": 4,
    }

    # 5. A_4 in SO(3, Z)
    lib["A_4_SO3Z"] = {
        "generators": {
            "r3": [[0, 0, 1], [1, 0, 0], [0, 1, 0]],
            "v2": [[-1, 0, 0], [0, -1, 0], [0, 0, 1]],
        },
        "expected_size": 12,
        "dim": 3,
    }

    # 6. A_5 and S_5 in GL_4(Z) via A_4 Cartan metric reflections
    g_a4 = [
        [2, -1, 0, 0],
        [-1, 2, -1, 0],
        [0, -1, 2, -1],
        [0, 0, -1, 2],
    ]
    h_refs = [
        metric_householder_reflection([1 if j == i else 0 for j in range(4)], g_a4)
        for i in range(4)
    ]
    h_int = [[[x.num for x in row] for row in hr] for hr in h_refs]
    s5_s1 = h_int[0]
    s5_cyc = mat_mul_int(
        mat_mul_int(h_int[0], h_int[1]),
        mat_mul_int(h_int[2], h_int[3]),
    )
    a5_g3 = mat_mul_int(h_int[0], h_int[1])
    a5_g5 = s5_cyc
    lib["S_5_GL4Z"] = {
        "generators": {"s": s5_s1, "c": s5_cyc},
        "metric_G": g_a4,
        "expected_size": 120,
        "dim": 4,
    }
    lib["A_5_GL4Z"] = {
        "generators": {"g3": a5_g3, "g5": a5_g5},
        "metric_G": g_a4,
        "expected_size": 60,
        "dim": 4,
    }

    # 7. Dic_3 (order 12) in SL_4(Z) and lifted to O(6, Q) via L^T L = 3 I_4
    dic_a_z = [
        [0, -1, 0, 0],
        [1, 1, 0, 0],
        [0, 0, 1, 1],
        [0, 0, -1, 0],
    ]
    dic_x_z = [
        [0, 0, -1, 0],
        [0, 0, 0, -1],
        [1, 0, 0, 0],
        [0, 1, 0, 0],
    ]
    lib["Dic_3_GL4Z"] = {
        "generators": {"a": dic_a_z, "x": dic_x_z},
        "expected_size": 12,
        "dim": 4,
    }

    # Explicit O(6, Q) Dic_3 lift from G_diag = diag(1, 1, 3, 3)
    # Coordinates (x1, x2, y1, y2): a acts on (x1,y1) by [[1/2,-3/2],[1/2,1/2]] and on (x2,y2) by inverse
    half = Rat(1, 2)
    three_half = Rat(3, 2)
    r_a = [
        [half, RAT_ZERO, -three_half, RAT_ZERO],
        [RAT_ZERO, half, RAT_ZERO, three_half],
        [half, RAT_ZERO, half, RAT_ZERO],
        [RAT_ZERO, -half, RAT_ZERO, half],
    ]
    r_x = [
        [RAT_ZERO, Rat(-1, 1), RAT_ZERO, RAT_ZERO],
        [RAT_ONE, RAT_ZERO, RAT_ZERO, RAT_ZERO],
        [RAT_ZERO, RAT_ZERO, RAT_ZERO, Rat(-1, 1)],
        [RAT_ZERO, RAT_ZERO, RAT_ONE, RAT_ZERO],
    ]
    # J in M_{6x4}(Z) with J^T J = diag(1, 1, 3, 3), W in M_{6x2}(Z) orthogonal complement
    j_mat = [
        [1, 0, 0, 0],
        [0, 1, 0, 0],
        [0, 0, 1, 1],
        [0, 0, 1, -1],
        [0, 0, 1, 0],
        [0, 0, 0, -1],
    ]
    w_mat = [
        [0, 0],
        [0, 0],
        [1, 0],
        [0, 1],
        [-1, -1],
        [1, -1],
    ]
    g_inv = [
        [RAT_ONE, RAT_ZERO, RAT_ZERO, RAT_ZERO],
        [RAT_ZERO, RAT_ONE, RAT_ZERO, RAT_ZERO],
        [RAT_ZERO, RAT_ZERO, Rat(1, 3), RAT_ZERO],
        [RAT_ZERO, RAT_ZERO, RAT_ZERO, Rat(1, 3)],
    ]
    p_perp = mat_scale(Rat(1, 3), mat_mul(w_mat, mat_transpose(w_mat)))

    def _lift_dic3(r4):
        return mat_add(
            mat_mul(mat_mul(j_mat, r4), mat_mul(g_inv, mat_transpose(j_mat))),
            p_perp,
        )

    lib["Dic_3_O6Q"] = {
        "generators": {"a": _lift_dic3(r_a), "x": _lift_dic3(r_x)},
        "expected_size": 12,
        "dim": 6,
    }

    # Global unconstrained Dic_3 -> Z_4 x S_3 -> O(2, Z) (+) O(3, Z) <= O(5, Z) (Remak subdirect product)
    dic_a_o5z = [
        [-1, 0, 0, 0, 0],
        [0, -1, 0, 0, 0],
        [0, 0, 0, 0, 1],
        [0, 0, 1, 0, 0],
        [0, 0, 0, 1, 0],
    ]
    dic_x_o5z = [
        [0, -1, 0, 0, 0],
        [1, 0, 0, 0, 0],
        [0, 0, 0, 1, 0],
        [0, 0, 1, 0, 0],
        [0, 0, 0, 0, 1],
    ]
    lib["Dic_3_O5Z"] = {
        "generators": {"a": dic_a_o5z, "x": dic_x_o5z},
        "expected_size": 12,
        "dim": 5,
    }

    # 8. Singular & Aperiodic Semigroups / Monoids
    lib["U_2"] = {
        "generators": {
            "a": [[1, 1], [0, 0]],
            "b": [[0, 0], [1, 1]],
        },
        "expected_size": 2,  # semigroup {a, b}; monoid {I, a, b} has size 3
        "expected_monoid_size": 3,
        "dim": 2,
    }
    lib["D_1"] = {
        "generators": {
            "a": [[0, 0], [1, 0]],
            "b": [[0, 1], [0, 0]],
        },
        "expected_size": 5,
        "expected_monoid_size": 6,
        "dim": 2,
    }
    lib["Dyck_2_1"] = {
        "generators": {
            "lp": [[0, 0, 0], [1, 0, 0], [0, 0, 0]],
            "rp": [[0, 1, 0], [0, 0, 0], [0, 0, 0]],
            "lb": [[0, 0, 0], [0, 0, 0], [1, 0, 0]],
            "rb": [[0, 0, 1], [0, 0, 0], [0, 0, 0]],
        },
        "expected_size": 10,
        "expected_monoid_size": 11,
        "dim": 3,
    }

    # Dyck_{2,2} on 7 non-sink stack states:
    # 0:"", 1:"(", 2:"[", 3:"((", 4:"([", 5:"[(", 6:"[["
    def _partial_map_mat(dim_n: int, transitions: dict) -> list:
        m = [[0 for _ in range(dim_n)] for _ in range(dim_n)]
        for src, dst in transitions.items():
            m[dst][src] = 1
        return m

    lib["Dyck_2_2"] = {
        "generators": {
            "lp": _partial_map_mat(7, {0: 1, 1: 3, 2: 5}),
            "rp": _partial_map_mat(7, {1: 0, 3: 1, 5: 2}),
            "lb": _partial_map_mat(7, {0: 2, 1: 4, 2: 6}),
            "rb": _partial_map_mat(7, {2: 0, 4: 1, 6: 2}),
        },
        "expected_size": 59,
        "expected_monoid_size": 60,
        "dim": 7,
    }

    # T_3 full transformation monoid on {0, 1, 2} (generated by 3-cycle, swap, and contraction 0,1->0, 2->2)
    lib["T_3"] = {
        "generators": {
            "cyc": _partial_map_mat(3, {0: 1, 1: 2, 2: 0}),
            "swp": _partial_map_mat(3, {0: 1, 1: 0, 2: 2}),
            "col": _partial_map_mat(3, {0: 0, 1: 0, 2: 2}),
        },
        "expected_size": 27,
        "expected_monoid_size": 27,
        "dim": 3,
    }

    return lib


# ----------------------------------------------------------------------
# Sweep 1: 2-Layer AHAT LCM Denominator Swell vs Coupled Tropical-RASP
# ----------------------------------------------------------------------

def tropical_hilbert_mod_indicator(prefix_counts: list, p: int, r: int) -> list:
    """Exact division-free Coupled Tropical Hilbert Attention score trace.

    Evaluates c_i^(r) = max_{0 <= j <= i} -d_H((C_i - r, 0), (p*C_j, 0))
    where C_0 = 0 and d_H((a, 0), (b, 0)) = max(a - b, 0) - min(a - b, 0) = |a - b|.
    By Discrete IVT on {0, +1}-step walks, c_i^(r) == 0 iff C_i % p == r (else <= -1).
    """
    full_c = [0] + list(prefix_counts)
    scores = []
    for i in range(1, len(full_c)):
        ci = full_c[i]
        best = None
        for j in range(i + 1):
            diff = (ci - r) - p * full_c[j]
            d_hilb = max(diff, 0) - min(diff, 0)
            cand = -d_hilb
            if best is None or cand > best:
                best = cand
                if best == 0:
                    break
        scores.append(best if best is not None else -1)
    return scores


def sweep_ahat_vs_tropical_bits(max_T: int = 80) -> dict:
    """Compare exact reduced denominator bits of 2-layer AHAT vs Tropical-RASP across T=1..max_T."""
    _alarm_on(20)
    try:
        harmonic = RAT_ZERO
        ahat_denom_bits = []
        crasp_counter_bits = []
        tropical_denom_bits = []
        milestones = {}

        for t in range(1, max_T + 1):
            harmonic = harmonic + Rat(1, t)
            y2_t = Rat(harmonic.num, harmonic.den * t)
            d_bits = y2_t.den.bit_length() if y2_t.den > 1 else 0
            ahat_denom_bits.append(d_bits)
            crasp_counter_bits.append(t.bit_length())
            tropical_denom_bits.append(0)
            if t in (1, 6, 12, 20, 30, 40, 50, 60, 70, 80):
                milestones[str(t)] = {
                    "T": t,
                    "y2": y2_t.to_pair(),
                    "ahat_denom_bits": y2_t.den.bit_length(),
                    "crasp_bits": t.bit_length(),
                    "tropical_denom_bits": 0,
                }

        # Verify Coupled Tropical Hilbert IVT modulo gates across T = 1..max_T for p in (2, 3, 5, 7)
        rng = SplitMix64(DEFAULT_SEED + 101)
        tropical_mismatches = 0
        for p in (2, 3, 5, 7):
            walk = []
            acc = 0
            for _ in range(max_T):
                acc += rng.rand_int(0, 1)
                walk.append(acc)
            for r in range(p):
                scores = tropical_hilbert_mod_indicator(walk, p, r)
                for idx, sc in enumerate(scores):
                    is_match = (sc == 0)
                    expected = (walk[idx] % p == r)
                    if is_match != expected:
                        tropical_mismatches += 1

        if tropical_mismatches != 0:
            raise AssertionError("Tropical Hilbert IVT mismatch detected")

        return {
            "max_T": max_T,
            "T_values": list(range(1, max_T + 1)),
            "ahat_denom_bits": ahat_denom_bits,
            "crasp_counter_bits": crasp_counter_bits,
            "tropical_denom_bits": tropical_denom_bits,
            "tropical_max_denominator": 1,
            "tropical_ivt_mismatches": tropical_mismatches,
            "milestones": milestones,
        }
    finally:
        _alarm_off()


# ----------------------------------------------------------------------
# Sweep 2: bfloat16 Horizon Cliffs & d=3 A_5 Voronoi Sector Exit (T*=252)
# ----------------------------------------------------------------------

def _chebyshev_s5(x: int, y: int) -> int:
    """Exact degree-5 De Moivre bisector polynomial 5 x^4 y - 10 x^2 y^3 + y^5."""
    x2 = x * x
    y2 = y * y
    return y * (5 * x2 * x2 - 10 * x2 * y2 + y2 * y2)


def sweep_bf16_voronoi_trajectory(max_T: int = 260) -> dict:
    """Compute exact integer S_5(X_T, Y_T) trajectory and IEEE-754 cliff curves."""
    _alarm_on(20)
    try:
        deriv = derive_bf16_pentagonal_normal()
        norm_sq = deriv["u2_norm_sq"]  # 7261

        # R_bf16_scaled = 7261 * H(u2) * H(u1) = [[2261, -6900, 0], [6900, 2261, 0], [0, 0, 7261]]
        cur_x = 1
        cur_y = 0
        denom_pow = 1
        scale_5 = norm_sq ** 5

        t_star = None
        scaled_permille = []
        signs = []
        sampled_steps = [1, 25, 50, 75, 100, 126, 150, 175, 200, 225, 240, 250, 251, 252, 255, 260]
        sampled_points = []

        for t in range(1, max_T + 1):
            nx = 2261 * cur_x - 6900 * cur_y
            ny = 6900 * cur_x + 2261 * cur_y
            cur_x, cur_y = nx, ny
            denom_pow *= scale_5
            s5 = _chebyshev_s5(cur_x, cur_y)
            sgn = 1 if s5 > 0 else (-1 if s5 < 0 else 0)
            signs.append(sgn)
            if t_star is None and s5 > 0:
                t_star = t

            # Signed permille scaled value in [-1000, 1000] preserving strict sign at zero-crossing
            mag_scaled = (abs(s5) * 1000) // denom_pow
            if mag_scaled == 0 and s5 != 0:
                mag_scaled = 1
            val_permille = mag_scaled if s5 >= 0 else -mag_scaled
            scaled_permille.append(val_permille)

            if t in sampled_steps:
                sampled_points.append({"T": t, "scaled_s5_permille": val_permille, "sign": sgn})

        if t_star != 252:
            raise AssertionError(f"Expected exact Voronoi exit T*=252, got {t_star}")

        # Prefix counter stall curve under fl_bf16 (stalls at N = 257 -> 256)
        bf16_acc = RAT_ZERO
        bf16_counter_trace = []
        prefix_stall_n = None
        for n in range(1, 301):
            bf16_acc = fl_p_add(bf16_acc, 1, p=8, emin=-126)
            int_val = bf16_acc.num // bf16_acc.den
            bf16_counter_trace.append(int_val)
            if prefix_stall_n is None and int_val != n:
                prefix_stall_n = n

        # Balanced Dyck / MAJ offset midpoint collision at T = 512 (base offset 256 + 1 -> 256)
        dyck_collision_t = None
        for t_even in range(2, 540, 2):
            half_bias = t_even // 2
            plus_one = fl_p_add(half_bias, 1, p=8, emin=-126)
            if plus_one == half_bias:
                dyck_collision_t = t_even
                break

        # float32 stall direct verification around 2^24 = 16,777,216
        fp32_at_24 = fl_fp32(16777216)
        fp32_at_24_plus_1 = fl_p_add(fp32_at_24, 1, p=24, emin=-126)
        fp32_stall_n = 16777217 if fp32_at_24_plus_1 == 16777216 else -1

        return {
            "max_T": max_T,
            "T_star_a5_voronoi": t_star,
            "bf16_prefix_stall_N": prefix_stall_n,
            "bf16_dyck_midpoint_T": dyck_collision_t,
            "fp32_prefix_stall_N": fp32_stall_n,
            "sampled_voronoi_points": sampled_points,
            "bf16_counter_sampled": [
                {"N": n, "bf16_val": bf16_counter_trace[n - 1], "exact_val": n}
                for n in (1, 64, 128, 192, 255, 256, 257, 270, 300)
            ],
        }
    finally:
        _alarm_off()


# ----------------------------------------------------------------------
# Sweep 3: Parasitic W_b != 0 Attractor Drift vs W_b := 0 Recovery
# ----------------------------------------------------------------------

def _build_orbit_landmarks(generators: dict, g_metric: list, h0: list) -> tuple:
    """Enumerate exact group orbit {M_g h_0 : g in G} and G-metric dual vectors."""
    enum = enumerate_matrix_semigroup(
        generators, max_size=256, include_identity=True, use_word_order=True
    )
    elements = enum["elements"]
    orbit_vecs = []
    dual_vecs = []
    words = []
    for w_str, mat in elements:
        v = mat_vec_mul(mat, h0)
        gv = mat_vec_mul(g_metric, v)
        orbit_vecs.append(v)
        dual_vecs.append(gv)
        words.append(w_str)
    return (words, elements, orbit_vecs, dual_vecs)


def _predict_orbit_index(h_vec: list, dual_vecs: list, g_metric: list) -> tuple:
    """Exact G-Voronoi nearest-neighbor readout & squared drift distance `||h - v_k||_G^2`."""
    gh = mat_vec_mul(g_metric, h_vec)
    h_norm_sq = vec_dot(h_vec, gh)
    v_norm_sq = vec_dot(dual_vecs[0], [2, 3, 3, 2])  # overwritten below per call
    best_idx = 0
    best_dot = vec_dot(h_vec, dual_vecs[0])
    for idx in range(1, len(dual_vecs)):
        d = vec_dot(h_vec, dual_vecs[idx])
        if d > best_dot:
            best_dot = d
            best_idx = idx
    return (best_idx, h_norm_sq, best_dot)


def sweep_parasitic_wb_extrapolation() -> dict:
    """Evaluate Howe (2026) parasitic additive input drift across T=4..256 vs W_b:=0."""
    _alarm_on(20)
    try:
        lib = build_canonical_algebra_library()
        rng = SplitMix64(DEFAULT_SEED + 303)
        horizons = [4, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256]
        trials_per_len = 40
        # Exact Weyl vector rho of A_4: G_{A_4} rho = (1, 1, 1, 1)^T => trivial stabilizer (|orbit| == |G|)
        h0 = [Rat(2, 1), Rat(3, 1), Rat(3, 1), Rat(2, 1)]

        results = {}
        for grp_key, label, bias_den in (
            ("A_5_GL4Z", "A_5", 9),
            ("S_5_GL4Z", "S_5", 9),
        ):
            spec = lib[grp_key]
            gens = dict(spec["generators"])
            # Include identity/hold token 'id' common in state-tracking benchmarks so W_b accumulates coherently
            gens["id"] = eye_int(4)
            g_mat = spec["metric_G"]
            gen_names = sorted(list(gens.keys()))
            _, _, orbit_vecs, dual_vecs = _build_orbit_landmarks(gens, g_mat, h0)
            if len(set(tuple(x.as_tuple() for x in v) for v in orbit_vecs)) != spec["expected_size"]:
                raise AssertionError(f"Orbit of Weyl vector not free for {label}")
            orbit_key_to_idx = {
                tuple(x.as_tuple() for x in v): idx for idx, v in enumerate(orbit_vecs)
            }

            # Each simple root e_i has ||e_i||_G^2 = 2; scaling by 1/26 keeps ||delta_T||_G^2 < 1/2
            # across T <= 16 while collapsing across T = 32..256.
            wb = {
                gen_names[0]: [Rat(1, 33), Rat(0, 1), Rat(0, 1), Rat(0, 1)],
                gen_names[1]: [Rat(0, 1), Rat(1, 33), Rat(0, 1), Rat(0, 1)],
                gen_names[2]: [Rat(0, 1), Rat(0, 1), Rat(1, 33), Rat(0, 1)],
            }

            unstripped_acc_pct = []
            stripped_acc_pct = []

            for T in horizons:
                pass_wb = 0
                pass_clean = 0
                for trial in range(trials_per_len):
                    # Structured + random evaluation words (including hold bursts exposing coherent drift)
                    if trial < trials_per_len // 2:
                        word = [
                            "id" if (step % 3 != 0) else rng.choice(gen_names)
                            for step in range(T)
                        ]
                    else:
                        word = [rng.choice(gen_names) for _ in range(T)]
                    h_exact = list(h0)
                    h_noisy = list(h0)
                    for tok in word:
                        m_tok = gens[tok]
                        h_exact = mat_vec_mul(m_tok, h_exact)
                        h_noisy = vec_add(mat_vec_mul(m_tok, h_noisy), wb[tok])
                    true_idx = orbit_key_to_idx[tuple(x.as_tuple() for x in h_exact)]
                    pred_wb, _, _ = _predict_orbit_index(h_noisy, dual_vecs, g_mat)
                    pred_clean, _, _ = _predict_orbit_index(h_exact, dual_vecs, g_mat)
                    # Also check norm ball consistency ||h_noisy - v_pred||_G^2 < 1/2 (Voronoi radius^2 = 1/2)
                    diff_vec = [h_noisy[i] - orbit_vecs[pred_wb][i] for i in range(4)]
                    err_sq = vec_dot(diff_vec, mat_vec_mul(g_mat, diff_vec))
                    if pred_wb == true_idx and err_sq < Rat(1, 2):
                        pass_wb += 1
                    if pred_clean == true_idx:
                        pass_clean += 1
                unstripped_acc_pct.append((pass_wb * 100) // trials_per_len)
                stripped_acc_pct.append((pass_clean * 100) // trials_per_len)

            results[label] = {
                "horizons": horizons,
                "unstripped_wb_acc_pct": unstripped_acc_pct,
                "stripped_wb_acc_pct": stripped_acc_pct,
                "bias_denominator": 33,
                "orbit_size": len(orbit_vecs),
            }

        return results
    finally:
        _alarm_off()


# ----------------------------------------------------------------------
# Sweep 4: Exact LLL Simultaneous Snapping Basin Across Noise 10^{-k}
# ----------------------------------------------------------------------

def sweep_lll_snapping_basin() -> dict:
    """Measure exact LLL matrix recovery across noise exponents k = 2..10."""
    _alarm_on(20)
    try:
        lib = build_canonical_algebra_library()
        rng = SplitMix64(DEFAULT_SEED + 404)
        exponents = [2, 3, 4, 5, 6, 7, 8, 9, 10]

        # 3 representative rational denominator tiers:
        # Tier 1 (q <= 2): GL_4(Z) A_5 & Hurwitz 2T O(4, Q)
        # Tier 2 (q <= 6): Dic_3 O(6, Q) & conjugated U_2 (q = 5)
        # Tier 3 (q <= 24): Rational basis-conjugated D_4 (q = 24)
        b_24 = [[Rat(1, 24), RAT_ZERO], [RAT_ZERO, RAT_ONE]]
        b_24_inv = mat_inv(b_24)
        d4_q24 = mat_mul(mat_mul(b_24, lib["D_4_O2Z"]["generators"]["s1"]), b_24_inv)

        b_5 = [[Rat(1, 5), RAT_ZERO], [RAT_ZERO, RAT_ONE]]
        b_5_inv = mat_inv(b_5)
        u2_q5 = mat_mul(mat_mul(b_5, lib["U_2"]["generators"]["a"]), b_5_inv)

        targets = [
            ("Low-Denom (q<=2: A_5, 2T)", to_rat_mat(lib["2T_O4Q"]["generators"]["omega"]), 16),
            ("Mid-Denom (q<=6: Dic_3, U_2)", u2_q5, 32),
            ("High-Denom (q=24: Conj D_4)", d4_q24, 64),
        ]

        trials_per_point = 8
        curves = []
        for name, exact_mat, max_den in targets:
            rates = []
            rows = len(exact_mat)
            cols = len(exact_mat[0])
            for k in exponents:
                noise_scale = 10 ** k
                weight = max(max_den * max_den * 128, 10 ** max(6, k - 1))
                recovered = 0
                for _ in range(trials_per_point):
                    noisy = []
                    for r in range(rows):
                        row = []
                        for c in range(cols):
                            eps_num = rng.rand_int(-4, 4)
                            if eps_num == 0:
                                eps_num = 1
                            row.append(exact_mat[r][c] + Rat(eps_num, noise_scale))
                        noisy.append(row)
                    snapped = [
                        lll_snap_vector(row, max_den=max_den, weight=weight)
                        for row in noisy
                    ]
                    if mat_eq(snapped, exact_mat):
                        recovered += 1
                rates.append((recovered * 100) // trials_per_point)
            curves.append(
                {
                    "name": name,
                    "max_den": max_den,
                    "noise_exponents_k": exponents,
                    "recovery_pct": rates,
                }
            )

        return {
            "noise_exponents_k": exponents,
            "curves": curves,
        }
    finally:
        _alarm_off()


def run_all_sweeps() -> dict:
    """Execute all 4 deterministic sweeps for Track D & SVG Atlas rendering."""
    return {
        "ahat_vs_tropical": sweep_ahat_vs_tropical_bits(max_T=80),
        "bf16_voronoi": sweep_bf16_voronoi_trajectory(max_T=260),
        "parasitic_wb": sweep_parasitic_wb_extrapolation(),
        "lll_basin": sweep_lll_snapping_basin(),
    }


def main() -> int:
    data = run_all_sweeps()
    ahat_80 = data["ahat_vs_tropical"]["milestones"]["80"]["ahat_denom_bits"]
    t_star = data["bf16_voronoi"]["T_star_a5_voronoi"]
    a5_wb = data["parasitic_wb"]["A_5"]["unstripped_wb_acc_pct"]
    print(
        f"CHECKPOINT SWEEPS PASS | AHAT_T80_bits={ahat_80} | "
        f"bf16_T_star={t_star} | A5_wb_acc={a5_wb[0]}%->{a5_wb[-1]}%"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
