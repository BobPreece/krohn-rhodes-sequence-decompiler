"""Comprehensive Wave 0 unit tests for exact_ring, linalg, and Gate 0 traps.

Zero floats, zero isinstance, zero third-party packages, zero formalist imports.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
import signal
import sys
import unittest

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from architect.traps import build_all_gate0_traps, write_gate0_ledger
from krohn_rhodes_decompiler.exact_ring import (
    Rat,
    all_n_with_totient_le,
    cyclotomic_poly,
    derive_bf16_pentagonal_normal,
    fl_bf16,
    fl_fp32,
    is_squarefree_and_cyclotomic,
    parse_decimal_to_rat_pair,
    poly_degree,
    poly_div_exact,
    poly_eval,
    poly_gcd,
    poly_mul,
    poly_strip_zero_roots,
    zpoly_mul,
)
from krohn_rhodes_decompiler.linalg import (
    char_poly,
    check_hilbert_reciprocity,
    conjugate_semigroup_to_Z,
    det_bareiss_int,
    diag_rat,
    enumerate_matrix_semigroup,
    eye_int,
    eye_rat,
    factor_orthogonal_reflections,
    hasse_witt,
    hilbert_symbol,
    hnf_columns,
    hnf_rows,
    householder_reflection,
    invariant_gram_nullspace,
    lagrange_diagonalize,
    lll_reduce,
    lll_snap_matrix,
    mat_add,
    mat_det,
    mat_eq,
    mat_inv,
    mat_mul,
    mat_mul_int,
    mat_pow,
    mat_rank,
    mat_scale,
    mat_transpose,
    metric_householder_reflection,
    min_poly,
    min_poly_int,
    snf,
    word_order_mul_int,
)


class TestWave0ExactRing(unittest.TestCase):
    def setUp(self) -> None:
        if "alarm" in signal.__dict__:
            signal.alarm(20)

    def tearDown(self) -> None:
        if "alarm" in signal.__dict__:
            signal.alarm(0)

    def test_rat_arithmetic_and_rounding(self) -> None:
        a = Rat(6, -8)
        self.assertEqual(a.as_tuple(), (-3, 4))
        b = Rat(5, 6)
        self.assertEqual((a + b).as_tuple(), (1, 12))
        self.assertEqual((a * b).as_tuple(), (-5, 8))
        self.assertEqual((a / b).as_tuple(), (-9, 10))
        self.assertEqual((Rat(-2, 3) ** -3).as_tuple(), (-27, 8))
        self.assertEqual(hash(Rat(7, 1)), hash(7))
        self.assertEqual(Rat(7, 1), 7)

        # Round-to-nearest-even ties (positive and negative)
        self.assertEqual(Rat(1, 2).round_nearest_even_int(), 0)
        self.assertEqual(Rat(3, 2).round_nearest_even_int(), 2)
        self.assertEqual(Rat(-1, 2).round_nearest_even_int(), 0)
        self.assertEqual(Rat(-3, 2).round_nearest_even_int(), -2)

    def test_decimal_parser_zero_float(self) -> None:
        raw = '{"a": -0.125, "b": 1.5e-3, "c": -2.5E+2, "d": 0.0, "e": -0.0}'
        parsed = json.loads(raw, parse_float=parse_decimal_to_rat_pair)
        self.assertEqual(parsed["a"], (-1, 8))
        self.assertEqual(parsed["b"], (3, 2000))
        self.assertEqual(parsed["c"], (-250, 1))
        self.assertEqual(parsed["d"], (0, 1))
        self.assertEqual(parsed["e"], (0, 1))

    def test_ieee754_integer_mantissa_cliffs_and_bf16_normal(self) -> None:
        # bfloat16 (p=8) prefix stall at 257 and midpoint tie at 513/2
        self.assertEqual(fl_bf16(256), 256)
        self.assertEqual(fl_bf16(257), 256)
        self.assertEqual(fl_bf16(258), 258)
        self.assertEqual(fl_bf16(259), 260)
        self.assertEqual(fl_bf16(Rat(513, 2)), 256)
        # float32 (p=24) prefix stall at 16,777,217
        self.assertEqual(fl_fp32(16777216), 16777216)
        self.assertEqual(fl_fp32(16777217), 16777216)
        self.assertEqual(fl_fp32(16777218), 16777218)

        info = derive_bf16_pentagonal_normal()
        self.assertEqual(info["primitive_u2"], [-50, 69, 0])
        self.assertEqual(info["u2_norm_sq"], 7261)

    def test_polynomials_zero_stripping_and_cyclotomic(self) -> None:
        v0, stripped = poly_strip_zero_roots([0, 0, 0, 1])
        self.assertEqual(v0, 3)
        self.assertEqual(stripped, [Rat(1, 1)])

        # Verify prod_{d | n} Phi_d(lambda) == lambda^n - 1 for n = 1..18
        for n in range(1, 19):
            acc = [1]
            for d in range(1, n + 1):
                if n % d == 0:
                    acc = zpoly_mul(acc, cyclotomic_poly(d))
            expected = [-1] + ([0] * (n - 1)) + [1]
            self.assertEqual(acc, expected)

        self.assertEqual(all_n_with_totient_le(2), [1, 2, 3, 4, 6])
        self.assertEqual(all_n_with_totient_le(4), [1, 2, 3, 4, 5, 6, 8, 10, 12])

        # Product of Phi_5 and lambda^2 must pass finiteness gate
        mu = poly_mul([0, 0, 1], cyclotomic_poly(5))
        res = is_squarefree_and_cyclotomic(mu)
        self.assertEqual(res["zero_multiplicity"], 2)
        self.assertTrue(res["passes_single_matrix_finiteness"])


class TestWave0Linalg(unittest.TestCase):
    def setUp(self) -> None:
        if "alarm" in signal.__dict__:
            signal.alarm(20)

    def tearDown(self) -> None:
        if "alarm" in signal.__dict__:
            signal.alarm(0)

    def test_cayley_hamilton_and_min_poly(self) -> None:
        M = [
            [Rat(1, 2), Rat(1, 3), Rat(0, 1)],
            [Rat(-1, 1), Rat(2, 1), Rat(1, 5)],
            [Rat(0, 1), Rat(3, 4), Rat(-1, 2)],
        ]
        cp = char_poly(M)
        mp = min_poly(M)
        self.assertEqual(poly_degree(cp), 3)
        self.assertEqual(poly_degree(mp), 3)
        # Evaluate cp(M) == 0
        acc = [[Rat(0, 1)] * 3 for _ in range(3)]
        for deg, coeff in enumerate(cp):
            acc = mat_add(acc, mat_scale(coeff, mat_pow(M, deg)))
        self.assertTrue(mat_eq(acc, [[0] * 3 for _ in range(3)]))

        # Scalar matrix 3 * I_3 has min_poly lambda - 3, char_poly (lambda - 3)^3
        S3 = [[3 if i == j else 0 for j in range(3)] for i in range(3)]
        self.assertEqual(min_poly_int(S3), [-3, 1])

    def test_hnf_and_snf_identities(self) -> None:
        A = [
            [6, 10, 15, 4],
            [4, 12, 18, 8],
            [10, 14, 21, 6],
        ]
        Hr, Ur = hnf_rows(A, compute_transform=True)
        self.assertEqual(mat_mul_int(Ur, A), Hr)
        self.assertIn(det_bareiss_int(Ur), (-1, 1))

        Hc, Vc = hnf_columns(A, compute_transform=True)
        self.assertEqual(mat_mul_int(A, Vc), Hc)
        self.assertIn(det_bareiss_int(Vc), (-1, 1))

        S, U, V = snf(A)
        self.assertEqual(mat_mul_int(mat_mul_int(U, A), V), S)
        self.assertIn(det_bareiss_int(U), (-1, 1))
        self.assertIn(det_bareiss_int(V), (-1, 1))
        self.assertEqual(S[1][1] % S[0][0], 0)
        self.assertEqual(S[2][2] % S[1][1], 0)

    def test_lll_simultaneous_matrix_snapping(self) -> None:
        R_exact = [[Rat(3, 5), Rat(4, 5)], [Rat(-4, 5), Rat(3, 5)]]
        noisy = [
            [R_exact[0][0] + Rat(1, 10 ** 8), R_exact[0][1] - Rat(3, 10 ** 8)],
            [R_exact[1][0] + Rat(2, 10 ** 8), R_exact[1][1] + Rat(1, 10 ** 8)],
        ]
        snapped = lll_snap_matrix(noisy, max_den=100, weight=10 ** 9, simultaneous=True)
        self.assertTrue(mat_eq(snapped, R_exact))

    def test_hilbert_symbols_reciprocity_and_dic3_hasse_witt(self) -> None:
        self.assertEqual(hilbert_symbol(-1, -1, 2), -1)
        self.assertEqual(hilbert_symbol(2, 2, 2), 1)
        self.assertEqual(hilbert_symbol(-1, -3, 2), 1)
        self.assertEqual(hilbert_symbol(-1, -3, 3), -1)
        self.assertEqual(hilbert_symbol(3, 3, 2), -1)
        self.assertEqual(hilbert_symbol(3, 3, 3), -1)

        vals = [-12, -7, -6, -5, -3, -2, -1, 1, 2, 3, 5, 6, 7, 10, 12, 15]
        for a in vals:
            for b in vals:
                self.assertTrue(check_hilbert_reciprocity(a, b), f"Reciprocity failed on ({a}, {b})")

        # Dic_3 (order 12) in GL_4(Z): a of order 6 (C_6, C_6^{-1}), x of order 4 with x^2 = -I_4
        C6 = [[0, -1], [1, 1]]
        C6_inv = [[1, 1], [-1, 0]]
        M_a = [
            [C6[0][0], C6[0][1], 0, 0],
            [C6[1][0], C6[1][1], 0, 0],
            [0, 0, C6_inv[0][0], C6_inv[0][1]],
            [0, 0, C6_inv[1][0], C6_inv[1][1]],
        ]
        M_x = [
            [0, 0, -1, 0],
            [0, 0, 0, -1],
            [1, 0, 0, 0],
            [0, 1, 0, 0],
        ]
        sem_dic3 = enumerate_matrix_semigroup({"a": M_a, "x": M_x}, max_size=32)
        self.assertEqual(sem_dic3["semigroup_size"], 12)

        gram_space = invariant_gram_nullspace([M_a, M_x])
        self.assertEqual(len(gram_space), 1)
        G = gram_space[0]
        if G[0][0] < 0:
            G = mat_scale(-1, G)
        diag_entries, P = lagrange_diagonalize(G)
        lhs = mat_mul(mat_mul(mat_transpose(P), G), P)
        self.assertTrue(mat_eq(lhs, diag_rat(diag_entries)))
        # Determinant must be a positive rational square, yet c_2 = c_3 = -1!
        det_g = mat_det(G)
        self.assertTrue(det_g > 0)
        self.assertEqual(hasse_witt(diag_entries, 2), -1)
        self.assertEqual(hasse_witt(diag_entries, 3), -1)

        # Metric Cartan-Dieudonne factorization of M_a and M_x in O(4, G)
        for gen_m in (M_a, M_x):
            norms = factor_orthogonal_reflections(gen_m, G=G)
            self.assertEqual(len(norms), 4)
            prod = eye_rat(4)
            for u in norms:
                prod = mat_mul(prod, metric_householder_reflection(u, G))
            self.assertTrue(mat_eq(prod, gen_m))


class TestWave0TrapsAndZeroFloat(unittest.TestCase):
    def test_gate0_ledger_schema_and_zero_float_firewall(self) -> None:
        ledger_path = write_gate0_ledger()
        raw = ledger_path.read_text(encoding="utf-8")

        # Verify ZERO float tokens in theorem_ledger.json
        float_tokens = []

        def catch_float(tok: str) -> object:
            float_tokens.append(tok)
            return tok

        loaded = json.loads(raw, parse_float=catch_float)
        self.assertEqual(float_tokens, [], f"Found float tokens in JSON: {float_tokens}")
        self.assertEqual(loaded["schema_version"], 1)
        claims = loaded["claims"]
        for idx in range(1, 10):
            self.assertIn(f"TRAP_{idx}", claims)

        # Verify key numerical assertions across TRAP_1..9
        self.assertEqual(claims["TRAP_1"]["witness"]["y2_T6"], [49, 120])
        self.assertEqual(claims["TRAP_1"]["witness"]["y2_T12"], [86021, 332640])
        self.assertEqual(claims["TRAP_1"]["witness"]["y2_T60"][1], 193814243295544634018256000)
        self.assertEqual(claims["TRAP_1"]["witness"]["T60_denom_bits"], 88)

        self.assertEqual(claims["TRAP_2"]["witness"]["r_classes"], [["I"], ["a", "b"]])
        self.assertEqual(claims["TRAP_2"]["witness"]["l_classes"], [["I"], ["a"], ["b"]])
        self.assertEqual(claims["TRAP_2"]["witness"]["r_omega_violation"]["lhs"], "a")
        self.assertEqual(claims["TRAP_2"]["witness"]["r_omega_violation"]["rhs"], "b")

        self.assertEqual(
            claims["TRAP_3"]["witness"]["R5"],
            [[[-237, 3125], [-3116, 3125]], [[3116, 3125], [-237, 3125]]],
        )

        self.assertEqual(claims["TRAP_4"]["witness"]["k_gen"], 1)
        self.assertEqual(claims["TRAP_4"]["witness"]["k_cayley"], 2)

        self.assertEqual(claims["TRAP_5"]["witness"]["k_gen"], 4)
        self.assertEqual(claims["TRAP_5"]["witness"]["k_cayley"], 4)

        self.assertEqual(claims["TRAP_6"]["witness"]["semigroup_size"], 2)
        self.assertEqual(claims["TRAP_6"]["witness"]["B_lambda"], [[[1, 3], [0, 1]], [[0, 1], [1, 1]]])

        self.assertEqual(claims["TRAP_7"]["witness"]["passed_strings_len_1_to_9"], 1022)
        self.assertEqual(claims["TRAP_7"]["witness"]["shortest_falsifier"], "1000000001")
        self.assertEqual(claims["TRAP_7"]["witness"]["falsifier_h_final"], [-66297, 78125000])

        self.assertEqual(claims["TRAP_8"]["witness"]["T_star"], 252)
        self.assertTrue(claims["TRAP_8"]["witness"]["S5_251"] < 0)
        self.assertTrue(claims["TRAP_8"]["witness"]["S5_252"] > 0)
        self.assertEqual(claims["TRAP_8"]["witness"]["reversed_order_T_star"], 1)
        self.assertTrue(claims["TRAP_8"]["witness"]["reversed_S5_1"] > 0)

        self.assertFalse(claims["TRAP_9"]["witness"]["part_a"]["is_finite"])
        self.assertTrue(claims["TRAP_9"]["witness"]["part_b"]["is_finite"])
        self.assertEqual(claims["TRAP_9"]["witness"]["part_b"]["zero_multiplicity"], 3)
        self.assertEqual(claims["TRAP_9"]["witness"]["part_c"]["mortal_word"], "YXYXXXYXY")
        self.assertEqual(claims["TRAP_9"]["witness"]["part_c"]["mortal_length"], 9)

        # AST zero-float / zero-isinstance check across our Wave 0 .py files
        root = Path(_PROJECT_ROOT)
        our_files = [
            root / "krohn_rhodes_decompiler" / "__init__.py",
            root / "krohn_rhodes_decompiler" / "exact_ring.py",
            root / "krohn_rhodes_decompiler" / "linalg.py",
            root / "architect" / "__init__.py",
            root / "architect" / "traps.py",
        ]
        for py_path in our_files:
            tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
            for node in ast.walk(tree):
                if type(node) is ast.Constant:
                    val_type_name = type(node.value).__name__
                    self.assertNotIn(val_type_name, ("float", "complex"), f"Float literal in {py_path}")
                if type(node) is ast.Name:
                    self.assertNotIn(
                        node.id,
                        ("float", "complex", "isinstance"),
                        f"Banned identifier {node.id} in {py_path}",
                    )
                if type(node) is ast.Attribute:
                    self.assertNotEqual(
                        node.attr,
                        "limit_denominator",
                        f"Banned limit_denominator in {py_path}",
                    )


if __name__ == "__main__":
    unittest.main()
