"""Exact Zero-Float Linear Algebra, Lattice Normal Forms, LLL & Quadratic Forms.

Implements:
- Exact Z and Q matrix arithmetic + canonical word-order product M_x <> M_y := M_y M_x
- Fraction-free Bareiss determinant and characteristic polynomial over Z[lambda] / Q[lambda]
- Exact Krylov/RREF minimal polynomial (invertible, singular, and nilpotent matrices)
- Rational RREF, rank, inverse, linear solver, nullspace, and symmetric M^T G M = G solver
- Hermite Normal Form (row/column), Smith Normal Form, and semigroup Z-lattice conjugation
- Exact rational Gram-Schmidt LLL reduction (delta = 3/4) and Diophantine matrix snapping
- Lagrange quadratic-form diagonalization, p-adic Hilbert symbols (p = inf, 2, odd p),
  Hilbert reciprocity verification, and Hasse-Witt invariants
- Euclidean & G-metric Householder reflections, singular projections, and constructive
  rational Cartan-Dieudonne factorization into k = rank(I_d - M) reflections.
"""

from __future__ import annotations

from collections import deque
from math import gcd, lcm
from typing import Dict, List, Optional, Sequence, Tuple, Union

from .exact_ring import (
    RAT_HALF,
    RAT_ONE,
    RAT_ZERO,
    Rat,
    is_squarefree_and_cyclotomic,
    poly_to_int_list,
    primitive_int_direction,
    to_rat,
    zpoly_divmod_monic,
    zpoly_mul,
    zpoly_sub,
)

Scalar = Union[Rat, int]


# ---------------------------------------------------------------------------
# Vector & Matrix Coercion and Basic Operations
# ---------------------------------------------------------------------------


def to_rat_vec(v: Sequence[object]) -> List[Rat]:
    return [to_rat(x) for x in v]


def to_int_vec(v: Sequence[object]) -> List[int]:
    out: List[int] = []
    for x in v:
        if type(x) is int:
            out.append(x)
        else:
            r = to_rat(x)
            if r.den != 1:
                raise ValueError(f"Non-integer vector entry: {r}")
            out.append(r.num)
    return out


def to_rat_mat(M: Sequence[Sequence[object]]) -> List[List[Rat]]:
    return [[to_rat(x) for x in row] for row in M]


def to_int_mat(M: Sequence[Sequence[object]]) -> List[List[int]]:
    out: List[List[int]] = []
    for row in M:
        irow: List[int] = []
        for x in row:
            if type(x) is int:
                irow.append(x)
            else:
                r = to_rat(x)
                if r.den != 1:
                    raise ValueError(f"Non-integer matrix entry: {r}")
                irow.append(r.num)
        out.append(irow)
    return out


def rat_vec_to_json(v: Sequence[object]) -> List[List[int]]:
    return [to_rat(x).to_pair() for x in v]


def rat_mat_to_json(M: Sequence[Sequence[object]]) -> List[List[List[int]]]:
    return [[to_rat(x).to_pair() for x in row] for row in M]


def mat_key(M: Sequence[Sequence[object]]) -> Tuple[Tuple[Tuple[int, int], ...], ...]:
    """Canonical hashable key for a rational or integer matrix."""
    return tuple(tuple(to_rat(x).as_tuple() for x in row) for row in M)


def int_mat_key(M: Sequence[Sequence[int]]) -> Tuple[Tuple[int, ...], ...]:
    return tuple(tuple(int(x) for x in row) for row in M)


def eye_int(d: int) -> List[List[int]]:
    return [[1 if i == j else 0 for j in range(d)] for i in range(d)]


def eye_rat(d: int) -> List[List[Rat]]:
    return [[RAT_ONE if i == j else RAT_ZERO for j in range(d)] for i in range(d)]


def zeros_int(rows: int, cols: int) -> List[List[int]]:
    return [[0 for _ in range(cols)] for _ in range(rows)]


def zeros_rat(rows: int, cols: int) -> List[List[Rat]]:
    return [[RAT_ZERO for _ in range(cols)] for _ in range(rows)]


def diag_int(entries: Sequence[int]) -> List[List[int]]:
    d = len(entries)
    return [[entries[i] if i == j else 0 for j in range(d)] for i in range(d)]


def diag_rat(entries: Sequence[object]) -> List[List[Rat]]:
    rats = to_rat_vec(entries)
    d = len(rats)
    return [[rats[i] if i == j else RAT_ZERO for j in range(d)] for i in range(d)]


def vec_add(a: Sequence[Scalar], b: Sequence[Scalar]) -> List[Rat]:
    return [to_rat(x) + to_rat(y) for x, y in zip(a, b)]


def vec_sub(a: Sequence[Scalar], b: Sequence[Scalar]) -> List[Rat]:
    return [to_rat(x) - to_rat(y) for x, y in zip(a, b)]


def vec_scale(c: Scalar, v: Sequence[Scalar]) -> List[Rat]:
    rc = to_rat(c)
    return [rc * to_rat(x) for x in v]


def vec_dot(a: Sequence[Scalar], b: Sequence[Scalar]) -> Rat:
    acc = RAT_ZERO
    for x, y in zip(a, b):
        acc = acc + to_rat(x) * to_rat(y)
    return acc


def vec_metric_dot(u: Sequence[Scalar], G: Sequence[Sequence[object]], v: Sequence[Scalar]) -> Rat:
    gv = mat_vec_mul(G, v)
    return vec_dot(u, gv)


def mat_add(A: Sequence[Sequence[object]], B: Sequence[Sequence[object]]) -> List[List[Rat]]:
    return [[to_rat(x) + to_rat(y) for x, y in zip(ra, rb)] for ra, rb in zip(A, B)]


def mat_sub(A: Sequence[Sequence[object]], B: Sequence[Sequence[object]]) -> List[List[Rat]]:
    return [[to_rat(x) - to_rat(y) for x, y in zip(ra, rb)] for ra, rb in zip(A, B)]


def mat_scale(c: Scalar, A: Sequence[Sequence[object]]) -> List[List[Rat]]:
    rc = to_rat(c)
    return [[rc * to_rat(x) for x in row] for row in A]


def mat_transpose(A: Sequence[Sequence[object]]) -> List[List[Rat]]:
    if not A:
        return []
    rows = len(A)
    cols = len(A[0])
    return [[to_rat(A[r][c]) for r in range(rows)] for c in range(cols)]


def mat_transpose_int(A: Sequence[Sequence[int]]) -> List[List[int]]:
    if not A:
        return []
    rows = len(A)
    cols = len(A[0])
    return [[A[r][c] for r in range(rows)] for c in range(cols)]


def mat_mul(A: Sequence[Sequence[object]], B: Sequence[Sequence[object]]) -> List[List[Rat]]:
    ra = to_rat_mat(A)
    rb = to_rat_mat(B)
    if not ra or not rb:
        return []
    m = len(ra)
    k_len = len(ra[0])
    if len(rb) != k_len:
        raise ValueError(f"Incompatible shapes for mat_mul: {m}x{k_len} and {len(rb)}x{len(rb[0])}")
    n = len(rb[0])
    out = zeros_rat(m, n)
    for i in range(m):
        row_i = ra[i]
        out_i = out[i]
        for t in range(k_len):
            a_it = row_i[t]
            if a_it.num == 0:
                continue
            rb_t = rb[t]
            for j in range(n):
                b_tj = rb_t[j]
                if b_tj.num != 0:
                    out_i[j] = out_i[j] + a_it * b_tj
    return out


def mat_mul_int(A: Sequence[Sequence[int]], B: Sequence[Sequence[int]]) -> List[List[int]]:
    if not A or not B:
        return []
    m = len(A)
    k_len = len(A[0])
    if len(B) != k_len:
        raise ValueError(f"Incompatible shapes for mat_mul_int: {m}x{k_len} and {len(B)}x{len(B[0])}")
    n = len(B[0])
    out = zeros_int(m, n)
    for i in range(m):
        row_i = A[i]
        out_i = out[i]
        for t in range(k_len):
            a_it = row_i[t]
            if a_it == 0:
                continue
            b_t = B[t]
            for j in range(n):
                out_i[j] += a_it * b_t[j]
    return out


def word_order_mul(Mx: Sequence[Sequence[object]], My: Sequence[Sequence[object]]) -> List[List[Rat]]:
    """Canonical word-order semigroup product: M_x <> M_y := M_y @ M_x.

    For column-vector recurrence h_t = M_{sigma_t} h_{t-1}, reading x then y yields
    h_2 = M_y (M_x h_0) = (M_y M_x) h_0.
    """
    return mat_mul(My, Mx)


def word_order_mul_int(Mx: Sequence[Sequence[int]], My: Sequence[Sequence[int]]) -> List[List[int]]:
    """Integer version of canonical word-order product M_x <> M_y := M_y @ M_x."""
    return mat_mul_int(My, Mx)


def word_order_product(
    mats: Sequence[Sequence[Sequence[object]]], d: Optional[int] = None
) -> List[List[Rat]]:
    """Evaluate M_1 <> M_2 <> ... <> M_T = M_T @ ... @ M_2 @ M_1."""
    if not mats:
        if d is None:
            raise ValueError("Empty word_order_product requires dimension d")
        return eye_rat(d)
    acc = to_rat_mat(mats[0])
    for m in mats[1:]:
        acc = word_order_mul(acc, m)
    return acc


def mat_vec_mul(M: Sequence[Sequence[object]], v: Sequence[object]) -> List[Rat]:
    rm = to_rat_mat(M)
    rv = to_rat_vec(v)
    if not rm:
        return []
    if len(rm[0]) != len(rv):
        raise ValueError("Incompatible matrix-vector dimensions")
    out: List[Rat] = []
    for row in rm:
        acc = RAT_ZERO
        for a, x in zip(row, rv):
            if a.num != 0 and x.num != 0:
                acc = acc + a * x
        out.append(acc)
    return out


def mat_vec_mul_int(M: Sequence[Sequence[int]], v: Sequence[int]) -> List[int]:
    return [sum(a * x for a, x in zip(row, v)) for row in M]


def mat_pow(M: Sequence[Sequence[object]], exp: int) -> List[List[Rat]]:
    rm = to_rat_mat(M)
    d = len(rm)
    if exp < 0:
        return mat_pow(mat_inv(rm), -exp)
    res = eye_rat(d)
    base = rm
    e = exp
    while e > 0:
        if e & 1:
            res = mat_mul(res, base)
        e >>= 1
        if e > 0:
            base = mat_mul(base, base)
    return res


def mat_pow_int(M: Sequence[Sequence[int]], exp: int) -> List[List[int]]:
    if exp < 0:
        raise ValueError("mat_pow_int requires exp >= 0")
    d = len(M)
    res = eye_int(d)
    base = [list(r) for r in M]
    e = exp
    while e > 0:
        if e & 1:
            res = mat_mul_int(res, base)
        e >>= 1
        if e > 0:
            base = mat_mul_int(base, base)
    return res


def mat_eq(A: Sequence[Sequence[object]], B: Sequence[Sequence[object]]) -> bool:
    if len(A) != len(B):
        return False
    for ra, rb in zip(A, B):
        if len(ra) != len(rb):
            return False
        for x, y in zip(ra, rb):
            if to_rat(x) != to_rat(y):
                return False
    return True


def is_zero_mat(M: Sequence[Sequence[object]]) -> bool:
    for row in M:
        for x in row:
            if to_rat(x).num != 0:
                return False
    return True


def mat_trace(M: Sequence[Sequence[object]]) -> Rat:
    acc = RAT_ZERO
    for i in range(len(M)):
        acc = acc + to_rat(M[i][i])
    return acc


# ---------------------------------------------------------------------------
# Bareiss Fraction-Free Determinant & Characteristic Polynomial
# ---------------------------------------------------------------------------


def det_bareiss_int(M: Sequence[Sequence[int]]) -> int:
    """Exact fraction-free Bareiss determinant for an n x n integer matrix."""
    n = len(M)
    if n == 0:
        return 1
    A = [[int(x) for x in row] for row in M]
    if any(len(row) != n for row in A):
        raise ValueError("det_bareiss_int requires a square matrix")

    sign = 1
    prev_pivot = 1
    for k in range(n - 1):
        if A[k][k] == 0:
            swap_r = -1
            for r in range(k + 1, n):
                if A[r][k] != 0:
                    swap_r = r
                    break
            if swap_r < 0:
                return 0
            A[k], A[swap_r] = A[swap_r], A[k]
            sign = -sign
        piv = A[k][k]
        for i in range(k + 1, n):
            aik = A[i][k]
            for j in range(k + 1, n):
                A[i][j] = (piv * A[i][j] - aik * A[k][j]) // prev_pivot
            A[i][k] = 0
        prev_pivot = piv
    return sign * A[n - 1][n - 1]


def mat_det(M: Sequence[Sequence[object]]) -> Rat:
    """Exact rational determinant reduced to integer Bareiss via row denominator clearing."""
    rm = to_rat_mat(M)
    n = len(rm)
    if n == 0:
        return RAT_ONE
    if any(len(row) != n for row in rm):
        raise ValueError("mat_det requires a square matrix")
    int_rows: List[List[int]] = []
    denom_prod = 1
    for row in rm:
        row_lcm = 1
        for x in row:
            row_lcm = lcm(row_lcm, x.den)
        denom_prod *= row_lcm
        int_rows.append([x.num * (row_lcm // x.den) for x in row])
    det_num = det_bareiss_int(int_rows)
    return Rat(det_num, denom_prod)


def char_poly_bareiss_int(M: Sequence[Sequence[int]]) -> List[int]:
    """Monic characteristic polynomial det(lambda*I_d - M) in Z[lambda] via polynomial Bareiss.

    Every leading principal minor det(lambda*I_{k+1} - M_{0..k, 0..k}) is monic of
    degree k + 1, so pivots are guaranteed non-zero and monic at every step.
    """
    d = len(M)
    if d == 0:
        return [1]
    if any(len(row) != d for row in M):
        raise ValueError("char_poly_bareiss_int requires a square matrix")

    P: List[List[List[int]]] = [
        [[-int(M[i][j]), 1] if i == j else [-int(M[i][j])] for j in range(d)]
        for i in range(d)
    ]
    prev_pivot = [1]
    for k in range(d - 1):
        piv = P[k][k]
        for i in range(k + 1, d):
            pik = P[i][k]
            for j in range(k + 1, d):
                numer = zpoly_sub(zpoly_mul(piv, P[i][j]), zpoly_mul(pik, P[k][j]))
                P[i][j] = zpoly_divmod_monic(numer, prev_pivot)[0]
            P[i][k] = [0]
        prev_pivot = piv
    return P[d - 1][d - 1]


def char_poly(M: Sequence[Sequence[object]]) -> List[Rat]:
    """Exact monic characteristic polynomial chi_M(lambda) = det(lambda*I_d - M) in Q[lambda]."""
    rm = to_rat_mat(M)
    d = len(rm)
    if d == 0:
        return [RAT_ONE]
    common_den = 1
    for row in rm:
        for x in row:
            common_den = lcm(common_den, x.den)
    scaled_int = [[x.num * (common_den // x.den) for x in row] for row in rm]
    cp_scaled = char_poly_bareiss_int(scaled_int)
    # det(lambda*I - M) = D^{-d} det((D*lambda)*I - D*M) = sum_j (cp_scaled[j] / D^{d - j}) lambda^j
    return [Rat(cp_scaled[j], common_den ** (d - j)) for j in range(d + 1)]


# ---------------------------------------------------------------------------
# Rational RREF, Rank, Inverse, Nullspace & Exact Minimal Polynomial
# ---------------------------------------------------------------------------


def rref_rat(M: Sequence[Sequence[object]]) -> Tuple[List[List[Rat]], List[int]]:
    """Exact Reduced Row Echelon Form over Q. Returns (R, pivot_cols)."""
    if not M:
        return ([], [])
    A = to_rat_mat(M)
    rows = len(A)
    cols = len(A[0]) if rows > 0 else 0
    pivot_cols: List[int] = []
    r = 0
    for c in range(cols):
        if r >= rows:
            break
        piv_r = -1
        for i in range(r, rows):
            if A[i][c].num != 0:
                piv_r = i
                break
        if piv_r < 0:
            continue
        if piv_r != r:
            A[r], A[piv_r] = A[piv_r], A[r]
        piv_val = A[r][c]
        if piv_val != RAT_ONE:
            A[r] = [x / piv_val for x in A[r]]
        for i in range(rows):
            if i != r and A[i][c].num != 0:
                factor = A[i][c]
                row_r = A[r]
                row_i = A[i]
                A[i] = [row_i[j] - factor * row_r[j] for j in range(cols)]
        pivot_cols.append(c)
        r += 1
    return (A, pivot_cols)


def mat_rank(M: Sequence[Sequence[object]]) -> int:
    _, pivs = rref_rat(M)
    return len(pivs)


def mat_inv(M: Sequence[Sequence[object]]) -> List[List[Rat]]:
    rm = to_rat_mat(M)
    d = len(rm)
    if d == 0:
        return []
    if any(len(row) != d for row in rm):
        raise ValueError("mat_inv requires a square matrix")
    aug = [rm[i] + [RAT_ONE if i == j else RAT_ZERO for j in range(d)] for i in range(d)]
    R, pivs = rref_rat(aug)
    if pivs[:d] != list(range(d)):
        raise ValueError("Matrix is singular in mat_inv")
    return [row[d:] for row in R]


def solve_linear_rat(A: Sequence[Sequence[object]], b: Sequence[object]) -> Optional[List[Rat]]:
    """Return one exact solution x to A x = b over Q, or None if inconsistent."""
    ra = to_rat_mat(A)
    rb = to_rat_vec(b)
    rows = len(ra)
    if rows != len(rb):
        raise ValueError("Dimension mismatch in solve_linear_rat")
    cols = len(ra[0]) if rows > 0 else 0
    aug = [ra[i] + [rb[i]] for i in range(rows)]
    R, pivs = rref_rat(aug)
    if cols in pivs:
        return None
    x = [RAT_ZERO for _ in range(cols)]
    for row_idx, col_idx in enumerate(pivs):
        x[col_idx] = R[row_idx][cols]
    return x


def nullspace_rat(M: Sequence[Sequence[object]]) -> List[List[Rat]]:
    """Basis of right nullspace {x in Q^cols : M x = 0}."""
    if not M:
        return []
    cols = len(M[0])
    R, pivs = rref_rat(M)
    piv_set = set(pivs)
    basis: List[List[Rat]] = []
    for free_c in range(cols):
        if free_c in piv_set:
            continue
        vec = [RAT_ZERO for _ in range(cols)]
        vec[free_c] = RAT_ONE
        for row_idx, piv_c in enumerate(pivs):
            vec[piv_c] = -R[row_idx][free_c]
        basis.append(vec)
    return basis


def invariant_gram_nullspace(
    generators: Sequence[Sequence[Sequence[object]]],
    primitive_int: bool = True,
) -> List[List[List[Rat]]]:
    """Solve M^T G M - G = 0 over symmetric matrices G = G^T in M_d(Q)."""
    if not generators:
        raise ValueError("invariant_gram_nullspace requires at least one generator")
    mats = [to_rat_mat(g) for g in generators]
    d = len(mats[0])
    # Map upper-triangular (i <= j) pairs to variable index 0 .. m-1
    pairs: List[Tuple[int, int]] = []
    pair_idx: Dict[Tuple[int, int], int] = {}
    for i in range(d):
        for j in range(i, d):
            pair_idx[(i, j)] = len(pairs)
            pairs.append((i, j))
    m = len(pairs)

    equations: List[List[Rat]] = []
    for M in mats:
        # Entry (p, q) of M^T G M - G for p <= q:
        # sum_{a, b} M[a][p] * G[a, b] * M[b][q] - G[p, q] = 0
        for p in range(d):
            for q in range(p, d):
                row = [RAT_ZERO for _ in range(m)]
                for a in range(d):
                    map_val = M[a][p]
                    if map_val.num == 0:
                        continue
                    for b in range(d):
                        mbq_val = M[b][q]
                        if mbq_val.num == 0:
                            continue
                        key = (a, b) if a <= b else (b, a)
                        idx = pair_idx[key]
                        row[idx] = row[idx] + map_val * mbq_val
                diag_key = (p, q)
                row[pair_idx[diag_key]] = row[pair_idx[diag_key]] - RAT_ONE
                equations.append(row)

    ns = nullspace_rat(equations)
    gram_basis: List[List[List[Rat]]] = []
    for vec in ns:
        use_vec = [Rat(c, 1) for c in primitive_int_direction(vec)] if primitive_int else vec
        G = zeros_rat(d, d)
        for idx, (i, j) in enumerate(pairs):
            G[i][j] = use_vec[idx]
            G[j][i] = use_vec[idx]
        gram_basis.append(G)
    return gram_basis


def min_poly(M: Sequence[Sequence[object]]) -> List[Rat]:
    """Exact monic minimal polynomial mu_M(lambda) in Q[lambda] via Krylov RREF."""
    rm = to_rat_mat(M)
    d = len(rm)
    if d == 0:
        return [RAT_ONE]
    if any(len(row) != d for row in rm):
        raise ValueError("min_poly requires a square matrix")

    powers: List[List[Rat]] = []
    cur = eye_rat(d)
    for k in range(d + 1):
        flat = [cur[i][j] for i in range(d) for j in range(d)]
        powers.append(flat)
        if k >= 1:
            # Build d^2 x (k + 1) matrix whose columns are powers[0..k]
            ncols = k + 1
            nrows = d * d
            kmat = [[powers[col][row] for col in range(ncols)] for row in range(nrows)]
            R, pivs = rref_rat(kmat)
            if len(pivs) < ncols:
                # Column k is dependent on columns 0 .. k-1 (which are all pivots)
                coeffs = [-R[j][k] for j in range(k)] + [RAT_ONE]
                return coeffs
        if k < d:
            cur = mat_mul(cur, rm)
    raise RuntimeError("Unreachable: minimal polynomial degree cannot exceed d")


def min_poly_int(M: Sequence[Sequence[int]]) -> List[int]:
    """Exact monic minimal polynomial in Z[lambda] for M in M_d(Z)."""
    return poly_to_int_list(min_poly(M))


# ---------------------------------------------------------------------------
# Hermite Normal Form, Smith Normal Form & Semigroup Z-Lattice Conjugation
# ---------------------------------------------------------------------------


def xgcd(a: int, b: int) -> Tuple[int, int, int]:
    """Iterative extended GCD returning (g, x, y) with g >= 0 and a*x + b*y == g."""
    old_r, r = a, b
    old_s, s = 1, 0
    old_t, t = 0, 1
    while r != 0:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_s, s = s, old_s - q * s
        old_t, t = t, old_t - q * t
    if old_r < 0:
        return (-old_r, -old_s, -old_t)
    return (old_r, old_s, old_t)


def hnf_rows(
    A: Sequence[Sequence[int]], compute_transform: bool = True
) -> Tuple[List[List[int]], List[List[int]]]:
    """Row Hermite Normal Form H = U @ A over Z (U unimodular when compute_transform=True)."""
    if not A:
        return ([], [])
    H = [[int(x) for x in row] for row in A]
    m = len(H)
    n = len(H[0])
    U = eye_int(m) if compute_transform else []
    r = 0
    for c in range(n):
        if r >= m:
            break
        piv_r = -1
        for i in range(r, m):
            if H[i][c] != 0:
                if piv_r < 0 or abs(H[i][c]) < abs(H[piv_r][c]):
                    piv_r = i
        if piv_r < 0:
            continue
        if piv_r != r:
            H[r], H[piv_r] = H[piv_r], H[r]
            if compute_transform:
                U[r], U[piv_r] = U[piv_r], U[r]
        if H[r][c] < 0:
            H[r] = [-x for x in H[r]]
            if compute_transform:
                U[r] = [-x for x in U[r]]
        # Eliminate below row r in column c via unimodular 2x2 steps
        for i in range(r + 1, m):
            if H[i][c] == 0:
                continue
            a = H[r][c]
            b = H[i][c]
            if b % a == 0:
                q = b // a
                H[i] = [H[i][j] - q * H[r][j] for j in range(n)]
                if compute_transform:
                    U[i] = [U[i][j] - q * U[r][j] for j in range(m)]
            else:
                g, x, y = xgcd(a, b)
                u = -b // g
                v = a // g
                new_hr = [x * H[r][j] + y * H[i][j] for j in range(n)]
                new_hi = [u * H[r][j] + v * H[i][j] for j in range(n)]
                H[r], H[i] = new_hr, new_hi
                if compute_transform:
                    new_ur = [x * U[r][j] + y * U[i][j] for j in range(m)]
                    new_ui = [u * U[r][j] + v * U[i][j] for j in range(m)]
                    U[r], U[i] = new_ur, new_ui
        # Reduce above row r so 0 <= H[i][c] < H[r][c]
        piv = H[r][c]
        for i in range(r):
            if H[i][c] != 0:
                q = H[i][c] // piv
                if q != 0:
                    H[i] = [H[i][j] - q * H[r][j] for j in range(n)]
                    if compute_transform:
                        U[i] = [U[i][j] - q * U[r][j] for j in range(m)]
        r += 1
    return (H, U)


def hnf_columns(
    A: Sequence[Sequence[int]], compute_transform: bool = True
) -> Tuple[List[List[int]], List[List[int]]]:
    """Column Hermite Normal Form H = A @ V over Z (V unimodular when compute_transform=True)."""
    if not A:
        return ([], [])
    AT = mat_transpose_int(A)
    HT, UT = hnf_rows(AT, compute_transform=compute_transform)
    H = mat_transpose_int(HT)
    V = mat_transpose_int(UT) if compute_transform else []
    return (H, V)


def snf(A: Sequence[Sequence[int]]) -> Tuple[List[List[int]], List[List[int]], List[List[int]]]:
    """Smith Normal Form S = U @ A @ V over Z with S[0][0] | S[1][1] | ... > 0."""
    if not A:
        return ([], [], [])
    S = [[int(x) for x in row] for row in A]
    m = len(S)
    n = len(S[0])
    U = eye_int(m)
    V = eye_int(n)

    k = 0
    limit = min(m, n)
    while k < limit:
        # Find non-zero entry of minimal absolute value in S[k:, k:]
        best_i = -1
        best_j = -1
        best_abs = 0
        for i in range(k, m):
            for j in range(k, n):
                val = abs(S[i][j])
                if val > 0 and (best_i < 0 or val < best_abs):
                    best_i = i
                    best_j = j
                    best_abs = val
        if best_i < 0:
            break
        if best_i != k:
            S[k], S[best_i] = S[best_i], S[k]
            U[k], U[best_i] = U[best_i], U[k]
        if best_j != k:
            for i in range(m):
                S[i][k], S[i][best_j] = S[i][best_j], S[i][k]
            for i in range(n):
                V[i][k], V[i][best_j] = V[i][best_j], V[i][k]

        while True:
            # Zero out column k (i > k) and row k (j > k)
            changed = False
            for i in range(k + 1, m):
                if S[i][k] != 0:
                    g, x, y = xgcd(S[k][k], S[i][k])
                    u = -S[i][k] // g
                    v = S[k][k] // g
                    new_sk = [x * S[k][j] + y * S[i][j] for j in range(n)]
                    new_si = [u * S[k][j] + v * S[i][j] for j in range(n)]
                    S[k], S[i] = new_sk, new_si
                    new_uk = [x * U[k][j] + y * U[i][j] for j in range(m)]
                    new_ui = [u * U[k][j] + v * U[i][j] for j in range(m)]
                    U[k], U[i] = new_uk, new_ui
                    changed = True
            for j in range(k + 1, n):
                if S[k][j] != 0:
                    g, x, y = xgcd(S[k][k], S[k][j])
                    u = -S[k][j] // g
                    v = S[k][k] // g
                    for i in range(m):
                        sk, sj = S[i][k], S[i][j]
                        S[i][k] = x * sk + y * sj
                        S[i][j] = u * sk + v * sj
                    for i in range(n):
                        vk, vj = V[i][k], V[i][j]
                        V[i][k] = x * vk + y * vj
                        V[i][j] = u * vk + v * vj
                    changed = True
            if changed:
                continue

            # Check divisibility of entire remaining block S[k+1:, k+1:] by S[k][k]
            piv = S[k][k]
            bad_row = -1
            for i in range(k + 1, m):
                for j in range(k + 1, n):
                    if S[i][j] % piv != 0:
                        bad_row = i
                        break
                if bad_row >= 0:
                    break
            if bad_row >= 0:
                S[k] = [S[k][j] + S[bad_row][j] for j in range(n)]
                U[k] = [U[k][j] + U[bad_row][j] for j in range(m)]
                continue
            break

        if S[k][k] < 0:
            S[k] = [-x for x in S[k]]
            U[k] = [-x for x in U[k]]
        k += 1

    return (S, U, V)


def check_single_matrix_finiteness_gate(M: Sequence[Sequence[object]]) -> Dict[str, object]:
    """Run exact single-matrix finiteness gate via full zero-stripped min_poly."""
    mu = min_poly(M)
    info = is_squarefree_and_cyclotomic(mu)
    info["min_poly"] = mu
    return info


def enumerate_matrix_semigroup(
    generators: Dict[str, Sequence[Sequence[object]]],
    max_size: int = 512,
    include_identity: bool = False,
    use_word_order: bool = True,
) -> Dict[str, object]:
    """Bounded BFS enumeration of a matrix semigroup (or monoid) over Q."""
    if not generators:
        raise ValueError("enumerate_matrix_semigroup requires non-empty generators")
    gen_names = list(generators.keys())
    gen_mats = {name: to_rat_mat(generators[name]) for name in gen_names}
    d = len(gen_mats[gen_names[0]])

    seen: Dict[Tuple[Tuple[Tuple[int, int], ...], ...], Tuple[str, List[List[Rat]]]] = {}
    queue: deque[Tuple[str, List[List[Rat]]]] = deque()

    if include_identity:
        id_mat = eye_rat(d)
        k_id = mat_key(id_mat)
        seen[k_id] = ("", id_mat)
        queue.append(("", id_mat))

    for name in gen_names:
        m = gen_mats[name]
        k = mat_key(m)
        if k not in seen:
            seen[k] = (name, m)
            queue.append((name, m))

    while queue:
        if len(seen) > max_size:
            return {
                "status": "OPEN_BUDGET_EXCEEDED",
                "size_reached": len(seen),
                "max_size": max_size,
            }
        word, cur_m = queue.popleft()
        for name in gen_names:
            gm = gen_mats[name]
            nxt = word_order_mul(cur_m, gm) if use_word_order else mat_mul(cur_m, gm)
            k = mat_key(nxt)
            if k not in seen:
                nxt_word = f"{word}{name}" if len(name) == 1 else (f"{word}.{name}" if word else name)
                seen[k] = (nxt_word, nxt)
                if len(seen) > max_size:
                    return {
                        "status": "OPEN_BUDGET_EXCEEDED",
                        "size_reached": len(seen),
                        "max_size": max_size,
                    }
                queue.append((nxt_word, nxt))

    return {
        "status": "CERTIFIED_EXACT",
        "semigroup_size": len(seen),
        "elements": list(seen.values()),
    }


def conjugate_semigroup_to_Z(
    generators: Dict[str, Sequence[Sequence[object]]],
    max_size: int = 512,
) -> Dict[str, object]:
    """Construct invariant Z-lattice Lambda = sum_{M in S union {I_d}} M(Z^d) via HNF.

    Returns invertible rational basis B_lambda such that B_lambda^{-1} M_sigma B_lambda
    lies in M_d(Z) for every generator sigma (0 added bits/step).
    """
    enum_res = enumerate_matrix_semigroup(
        generators, max_size=max_size, include_identity=False, use_word_order=True
    )
    if enum_res["status"] != "CERTIFIED_EXACT":
        return enum_res

    gen_names = list(generators.keys())
    gen_mats = {name: to_rat_mat(generators[name]) for name in gen_names}
    d = len(gen_mats[gen_names[0]])
    elements: List[Tuple[str, List[List[Rat]]]] = enum_res["elements"]  # type: ignore[assignment]

    mats_for_lattice = [eye_rat(d)] + [m for _, m in elements]
    common_den = 1
    for m in mats_for_lattice:
        for row in m:
            for x in row:
                common_den = lcm(common_den, x.den)

    # Assemble d x (d * |S union {I_d}|) integer column generator matrix
    total_cols = d * len(mats_for_lattice)
    col_gen = zeros_int(d, total_cols)
    col_offset = 0
    for m in mats_for_lattice:
        for j in range(d):
            for i in range(d):
                x = m[i][j]
                col_gen[i][col_offset + j] = x.num * (common_den // x.den)
        col_offset += d

    H_col, _ = hnf_columns(col_gen, compute_transform=False)
    # Extract the d non-zero pivot columns of H_col
    piv_cols: List[List[int]] = []
    for j in range(total_cols):
        if any(H_col[i][j] != 0 for i in range(d)):
            piv_cols.append([H_col[i][j] for i in range(d)])
        if len(piv_cols) == d:
            break
    if len(piv_cols) != d:
        raise RuntimeError(f"Expected full-rank lattice of rank {d}, got {len(piv_cols)}")

    B_lambda = [[Rat(piv_cols[j][i], common_den) for j in range(d)] for i in range(d)]
    B_lambda_inv = mat_inv(B_lambda)

    z_conjugated: Dict[str, List[List[int]]] = {}
    for name in gen_names:
        conj_rat = mat_mul(mat_mul(B_lambda_inv, gen_mats[name]), B_lambda)
        z_conjugated[name] = to_int_mat(conj_rat)

    return {
        "status": "CERTIFIED_EXACT",
        "semigroup_size": len(elements),
        "common_den": common_den,
        "B_lambda": B_lambda,
        "B_lambda_inv": B_lambda_inv,
        "Z_conjugated": z_conjugated,
        "added_bits_per_step": 0,
    }


# ---------------------------------------------------------------------------
# Exact Rational Gram-Schmidt LLL Reduction & Simultaneous Diophantine Snapping
# ---------------------------------------------------------------------------


def gram_schmidt_rat(
    basis: Sequence[Sequence[Scalar]],
) -> Tuple[List[List[Rat]], List[List[Rat]], List[Rat]]:
    """Exact Gram-Schmidt orthogonalization over Q for linearly independent rows."""
    m = len(basis)
    if m == 0:
        return ([], [], [])
    b = [to_rat_vec(row) for row in basis]
    ortho: List[List[Rat]] = []
    mu = zeros_rat(m, m)
    B_sq: List[Rat] = []
    for i in range(m):
        vi = list(b[i])
        mu[i][i] = RAT_ONE
        for j in range(i):
            if B_sq[j].num == 0:
                raise ValueError("Linearly dependent basis in gram_schmidt_rat")
            mij = vec_dot(b[i], ortho[j]) / B_sq[j]
            mu[i][j] = mij
            if mij.num != 0:
                vi = vec_sub(vi, vec_scale(mij, ortho[j]))
        bi_sq = vec_dot(vi, vi)
        if bi_sq.num == 0:
            raise ValueError("Linearly dependent basis in gram_schmidt_rat")
        ortho.append(vi)
        B_sq.append(bi_sq)
    return (ortho, mu, B_sq)


def lll_reduce(
    basis: Sequence[Sequence[Scalar]], delta: Rat = Rat(3, 4)
) -> List[List[Rat]]:
    """Exact rational LLL lattice basis reduction (default Lovasz delta = 3/4)."""
    if not (Rat(1, 4) < delta <= RAT_ONE):
        raise ValueError("LLL delta must satisfy 1/4 < delta <= 1")
    b = [to_rat_vec(row) for row in basis]
    m = len(b)
    if m <= 1:
        return b

    _, mu, B_sq = gram_schmidt_rat(b)
    k = 1
    while k < m:
        # Size-reduce b[k] against b[k-1], ..., b[0]
        for j in range(k - 1, -1, -1):
            if abs(mu[k][j]) > RAT_HALF:
                q = mu[k][j].round_nearest_even_int()
                if q != 0:
                    b[k] = vec_sub(b[k], vec_scale(q, b[j]))
                    for l_idx in range(j + 1):
                        mu[k][l_idx] = mu[k][l_idx] - q * mu[j][l_idx]

        # Check Lovasz condition: B_sq[k] >= (delta - mu[k][k-1]^2) * B_sq[k-1]
        lhs = B_sq[k]
        rhs = (delta - mu[k][k - 1] * mu[k][k - 1]) * B_sq[k - 1]
        if lhs >= rhs:
            k += 1
        else:
            b[k], b[k - 1] = b[k - 1], b[k]
            _, mu, B_sq = gram_schmidt_rat(b)
            k = max(k - 1, 1)
    return b


def lll_simultaneous_diophantine(
    rats: Sequence[object], max_den: int = 10000, weight: Optional[int] = None
) -> List[Rat]:
    """Recover common-denominator rationals [p_1/q, ..., p_r/q] via Lagarias LLL lattice."""
    xs = to_rat_vec(rats)
    r = len(xs)
    if r == 0:
        return []
    W = weight if weight is not None else max(max_den * max_den * 64, 10 ** 9)

    # Basis in Q^{r + 1}:
    # Row 0: [W*x_0, W*x_1, ..., W*x_{r-1}, 1]
    # Row i (1 <= i <= r): [-W at col i-1, else 0]
    basis = zeros_rat(r + 1, r + 1)
    for j in range(r):
        basis[0][j] = W * xs[j]
    basis[0][r] = RAT_ONE
    for i in range(1, r + 1):
        basis[i][i - 1] = Rat(-W, 1)

    reduced = lll_reduce(basis)
    best_vec: Optional[List[Rat]] = None
    for row in reduced:
        q_rat = row[r]
        if q_rat.num != 0 and q_rat.den == 1 and abs(q_rat.num) <= max_den:
            best_vec = row
            break
    if best_vec is None:
        # Fallback to first non-zero q row
        for row in reduced:
            if row[r].num != 0 and row[r].den == 1:
                best_vec = row
                break
    if best_vec is None:
        raise RuntimeError("LLL simultaneous Diophantine lattice failed to find non-zero q")

    q = best_vec[r].num
    sign = 1 if q > 0 else -1
    q_pos = sign * q
    snapped: List[Rat] = []
    for j in range(r):
        err_scaled = sign * best_vec[j]
        p_rat = q_pos * xs[j] - (err_scaled / W)
        if p_rat.den != 1:
            raise AssertionError(f"Expected exact integer numerator p_j, got {p_rat}")
        snapped.append(Rat(p_rat.num, q_pos))
    return snapped


def lll_snap_rat(x: object, max_den: int = 10000, weight: Optional[int] = None) -> Rat:
    return lll_simultaneous_diophantine([x], max_den=max_den, weight=weight)[0]


def lll_snap_vector(
    vec: Sequence[object], max_den: int = 10000, weight: Optional[int] = None
) -> List[Rat]:
    return lll_simultaneous_diophantine(vec, max_den=max_den, weight=weight)


def lll_snap_matrix(
    M: Sequence[Sequence[object]],
    max_den: int = 10000,
    weight: Optional[int] = None,
    simultaneous: bool = True,
) -> List[List[Rat]]:
    rows = len(M)
    if rows == 0:
        return []
    cols = len(M[0])
    if simultaneous:
        flat = [M[i][j] for i in range(rows) for j in range(cols)]
        snapped_flat = lll_simultaneous_diophantine(flat, max_den=max_den, weight=weight)
        return [snapped_flat[i * cols : (i + 1) * cols] for i in range(rows)]
    return [
        [lll_snap_rat(M[i][j], max_den=max_den, weight=weight) for j in range(cols)]
        for i in range(rows)
    ]


# ---------------------------------------------------------------------------
# Lagrange Quadratic-Form Diagonalization, p-Adic Hilbert Symbols & Hasse-Witt
# ---------------------------------------------------------------------------


def lagrange_diagonalize(
    G: Sequence[Sequence[object]],
) -> Tuple[List[Rat], List[List[Rat]]]:
    """Diagonalize symmetric G over Q: returns (diag_entries, P) with P^T G P = diag."""
    D = to_rat_mat(G)
    n = len(D)
    if n == 0:
        return ([], [])
    for i in range(n):
        for j in range(i + 1, n):
            if D[i][j] != D[j][i]:
                raise ValueError("lagrange_diagonalize requires a symmetric matrix")

    P = eye_rat(n)

    def swap_rc(idx1: int, idx2: int) -> None:
        if idx1 == idx2:
            return
        D[idx1], D[idx2] = D[idx2], D[idx1]
        for r_idx in range(n):
            D[r_idx][idx1], D[r_idx][idx2] = D[r_idx][idx2], D[r_idx][idx1]
        for r_idx in range(n):
            P[r_idx][idx1], P[r_idx][idx2] = P[r_idx][idx2], P[r_idx][idx1]

    def add_col_sym(dst: int, src: int, factor: Rat) -> None:
        if factor.num == 0:
            return
        # Column operation col_dst += factor * col_src, plus symmetric row_dst += factor * row_src
        for r_idx in range(n):
            D[r_idx][dst] = D[r_idx][dst] + factor * D[r_idx][src]
        for c_idx in range(n):
            D[dst][c_idx] = D[dst][c_idx] + factor * D[src][c_idx]
        for r_idx in range(n):
            P[r_idx][dst] = P[r_idx][dst] + factor * P[r_idx][src]

    for k in range(n):
        if D[k][k].num == 0:
            nz_diag = -1
            for i in range(k + 1, n):
                if D[i][i].num != 0:
                    nz_diag = i
                    break
            if nz_diag >= 0:
                swap_rc(k, nz_diag)
            else:
                off_i, off_j = -1, -1
                for i in range(k, n):
                    for j in range(i + 1, n):
                        if D[i][j].num != 0:
                            off_i, off_j = i, j
                            break
                    if off_i >= 0:
                        break
                if off_i < 0:
                    break
                swap_rc(k, off_i)
                # Now D[k][k] == 0, D[off_j][off_j] == 0, and D[k][off_j] != 0:
                # Adding col off_j to col k makes new D[k][k] = 2 * D[k][off_j] != 0
                add_col_sym(k, off_j, RAT_ONE)

        piv = D[k][k]
        for j in range(k + 1, n):
            if D[k][j].num != 0:
                factor = -D[k][j] / piv
                add_col_sym(j, k, factor)

    diag_entries = [D[i][i] for i in range(n)]
    return (diag_entries, P)


def prime_factors(n: int) -> List[int]:
    """Sorted distinct prime factors of |n| for n != 0."""
    m = abs(n)
    if m == 0:
        raise ValueError("prime_factors(0) is undefined")
    factors: List[int] = []
    if m % 2 == 0:
        factors.append(2)
        while m % 2 == 0:
            m //= 2
    d = 3
    while d * d <= m:
        if m % d == 0:
            factors.append(d)
            while m % d == 0:
                m //= d
        d += 2
    if m > 1:
        factors.append(m)
    return factors


def legendre_symbol(a: int, p: int) -> int:
    """Exact Legendre symbol (a / p) in {+1, -1} for odd prime p and p not dividing a."""
    if p < 3 or p % 2 == 0:
        raise ValueError(f"legendre_symbol requires odd prime p >= 3, got {p}")
    rem = a % p
    if rem == 0:
        raise ValueError(f"{p} divides {a} in legendre_symbol")
    val = pow(rem, (p - 1) // 2, p)
    return 1 if val == 1 else -1


def _rat_to_sqclass_int(x: object) -> int:
    if type(x) is int:
        if x == 0:
            raise ValueError("Hilbert symbol requires non-zero arguments")
        return x
    r = to_rat(x)
    if r.num == 0:
        raise ValueError("Hilbert symbol requires non-zero arguments")
    # num / den = (num * den) / den^2 lies in the same Q* square class as num * den
    return r.num * r.den


def _vp_split(n: int, p: int) -> Tuple[int, int]:
    """Write n = p^alpha * u with p not dividing u; return (alpha mod 2, u)."""
    alpha = 0
    u = n
    while u % p == 0:
        u //= p
        alpha ^= 1
    return (alpha, u)


def hilbert_symbol(a: object, b: object, p: Union[int, str]) -> int:
    """Exact local Hilbert symbol (a, b)_p in {+1, -1} over Q_p (or R for p in {0, -1, 'inf'}).

    Follows Serre, 'A Course in Arithmetic', Ch. III, Theorem 1:
    - Real place (p == 0 or p == -1 or p == 'inf'): -1 iff a < 0 and b < 0, else +1.
    - p == 2: (-1)^{eps(u)*eps(v) + alpha*omega(v) + beta*omega(u)} where
      eps(u) = ((u mod 8) - 1)//2 mod 2 and omega(u) = ((u mod 8)^2 - 1)//8 mod 2.
    - Odd prime p >= 3: (-1)^{alpha*beta*(p-1)//2} * (u/p)^beta * (v/p)^alpha.
    """
    ia = _rat_to_sqclass_int(a)
    ib = _rat_to_sqclass_int(b)

    if p == "inf" or p == 0 or p == -1:
        return -1 if (ia < 0 and ib < 0) else 1

    if type(p) is not int or p < 2:
        raise ValueError(f"Invalid place p={p!r} for hilbert_symbol")

    alpha, u = _vp_split(ia, p)
    beta, v = _vp_split(ib, p)

    if p == 2:
        u8 = u % 8
        v8 = v % 8
        eps_u = ((u8 - 1) // 2) & 1
        eps_v = ((v8 - 1) // 2) & 1
        omg_u = ((u8 * u8 - 1) // 8) & 1
        omg_v = ((v8 * v8 - 1) // 8) & 1
        exp = (eps_u * eps_v + alpha * omg_v + beta * omg_u) & 1
        return -1 if exp == 1 else 1

    tame_sign = -1 if ((alpha & beta) == 1 and (((p - 1) // 2) & 1) == 1) else 1
    term_u = legendre_symbol(u, p) if beta == 1 else 1
    term_v = legendre_symbol(v, p) if alpha == 1 else 1
    return tame_sign * term_u * term_v


def check_hilbert_reciprocity(a: object, b: object) -> bool:
    """Verify Hilbert's product formula prod_{v in {inf, 2, odd p | ab}} (a, b)_v == +1."""
    ia = _rat_to_sqclass_int(a)
    ib = _rat_to_sqclass_int(b)
    places: List[Union[int, str]] = ["inf", 2]
    for p in prime_factors(ia * ib):
        if p > 2:
            places.append(p)
    prod = 1
    for pl in places:
        prod *= hilbert_symbol(ia, ib, pl)
    return prod == 1


def hasse_witt(diag_entries: Sequence[object], p: Union[int, str]) -> int:
    """Exact Hasse-Witt invariant c_p(diag(d_1, ..., d_n)) := prod_{i < j} (d_i, d_j)_p."""
    ds = [_rat_to_sqclass_int(x) for x in diag_entries]
    n = len(ds)
    acc = 1
    for i in range(n):
        for j in range(i + 1, n):
            acc *= hilbert_symbol(ds[i], ds[j], p)
    return acc


# ---------------------------------------------------------------------------
# Householder Reflections, Singular Projections & Rational Cartan-Dieudonne
# ---------------------------------------------------------------------------


def householder_reflection(u: Sequence[object]) -> List[List[Rat]]:
    """Euclidean Householder reflection H(u) = I_d - (2 / (u^T u)) u u^T."""
    ru = to_rat_vec(u)
    d = len(ru)
    norm_sq = vec_dot(ru, ru)
    if norm_sq.num == 0:
        raise ValueError("Isotropic/zero normal in householder_reflection")
    scale = Rat(2, 1) / norm_sq
    H = eye_rat(d)
    for i in range(d):
        for j in range(d):
            H[i][j] = H[i][j] - scale * ru[i] * ru[j]
    return H


def metric_householder_reflection(
    u: Sequence[object], G: Sequence[Sequence[object]]
) -> List[List[Rat]]:
    """G-metric Householder reflection H_G(u) = I_d - (2 / (u^T G u)) u (u^T G)."""
    ru = to_rat_vec(u)
    rG = to_rat_mat(G)
    d = len(ru)
    Gu = mat_vec_mul(rG, ru)
    norm_sq = vec_dot(ru, Gu)
    if norm_sq.num == 0:
        raise ValueError("G-isotropic normal in metric_householder_reflection")
    scale = Rat(2, 1) / norm_sq
    # Note (u^T G)_j = (G u)_j since G is symmetric
    uT_G = [ sum(ru[k] * rG[k][j] for k in range(d)) for j in range(d) ]
    H = eye_rat(d)
    for i in range(d):
        for j in range(d):
            H[i][j] = H[i][j] - scale * ru[i] * uT_G[j]
    return H


def singular_projection(u: Sequence[object]) -> List[List[Rat]]:
    """Euclidean rank-(d-1) orthogonal projection P(u) = I_d - (1 / (u^T u)) u u^T."""
    ru = to_rat_vec(u)
    d = len(ru)
    norm_sq = vec_dot(ru, ru)
    if norm_sq.num == 0:
        raise ValueError("Isotropic/zero normal in singular_projection")
    inv_norm = RAT_ONE / norm_sq
    P = eye_rat(d)
    for i in range(d):
        for j in range(d):
            P[i][j] = P[i][j] - inv_norm * ru[i] * ru[j]
    return P


def metric_singular_projection(
    u: Sequence[object], G: Sequence[Sequence[object]]
) -> List[List[Rat]]:
    """G-metric rank-(d-1) projection P_G(u) = I_d - (1 / (u^T G u)) u (u^T G)."""
    ru = to_rat_vec(u)
    rG = to_rat_mat(G)
    d = len(ru)
    Gu = mat_vec_mul(rG, ru)
    norm_sq = vec_dot(ru, Gu)
    if norm_sq.num == 0:
        raise ValueError("G-isotropic normal in metric_singular_projection")
    inv_norm = RAT_ONE / norm_sq
    uT_G = [sum(ru[k] * rG[k][j] for k in range(d)) for j in range(d)]
    P = eye_rat(d)
    for i in range(d):
        for j in range(d):
            P[i][j] = P[i][j] - inv_norm * ru[i] * uT_G[j]
    return P


def factor_orthogonal_reflections(
    M: Sequence[Sequence[object]],
    G: Optional[Sequence[Sequence[object]]] = None,
    primitive_normals: bool = True,
) -> List[List[Rat]]:
    """Constructive rational Cartan-Dieudonne factorization M = H_G(u_1) ... H_G(u_k).

    For any positive-definite rational metric G (default G = I_d) and M in O(d, G),
    produces exact k = rank(I_d - M) reflection normals [u_1, ..., u_k]:
    At each step with W != I_d, pick x with u = W x - x != 0. Since G is positive
    definite (or u^T G u != 0), (W x - x)^T G (W x - x) = -2 u^T G x != 0, so
    H_G(u) x = W x => H_G(u) W x = x while H_G(u) fixes ker(I_d - W), strictly
    reducing rank(I_d - W) by 1 at every step.
    """
    rM = to_rat_mat(M)
    d = len(rM)
    if d == 0:
        return []
    rG = eye_rat(d) if G is None else to_rat_mat(G)

    # Verify M^T G M == G
    lhs = mat_mul(mat_mul(mat_transpose(rM), rG), rM)
    if not mat_eq(lhs, rG):
        raise ValueError("Matrix M is not G-orthogonal (M^T G M != G)")

    id_mat = eye_rat(d)
    W = [list(row) for row in rM]
    normals: List[List[Rat]] = []

    candidate_xs: List[List[Rat]] = []
    for i in range(d):
        e_i = [RAT_ONE if j == i else RAT_ZERO for j in range(d)]
        candidate_xs.append(e_i)
    for i in range(d):
        for j in range(i + 1, d):
            e_ij = [RAT_ONE if (t == i or t == j) else RAT_ZERO for t in range(d)]
            candidate_xs.append(e_ij)

    max_steps = d + 2
    steps = 0
    while not mat_eq(W, id_mat):
        steps += 1
        if steps > max_steps:
            raise RuntimeError("Cartan-Dieudonne exceeded maximum reflection count")

        chosen_u: Optional[List[Rat]] = None
        for x in candidate_xs:
            wx = mat_vec_mul(W, x)
            u = vec_sub(wx, x)
            if any(c.num != 0 for c in u):
                if vec_metric_dot(u, rG, u).num != 0:
                    chosen_u = u
                    break

        if chosen_u is None:
            # Indefinite totally isotropic fallback: reflect across any non-isotropic vector
            for x in candidate_xs:
                if vec_metric_dot(x, rG, x).num != 0:
                    chosen_u = x
                    break
        if chosen_u is None:
            raise RuntimeError("Degenerate metric G in factor_orthogonal_reflections")

        if primitive_normals:
            chosen_u = [Rat(c, 1) for c in primitive_int_direction(chosen_u)]
        normals.append(chosen_u)
        H_u = metric_householder_reflection(chosen_u, rG)
        W = mat_mul(H_u, W)

    # Self-verify exact reconstruction H_G(u_1) ... H_G(u_k) == M
    prod = eye_rat(d)
    for u in normals:
        prod = mat_mul(prod, metric_householder_reflection(u, rG))
    if not mat_eq(prod, rM):
        raise AssertionError("Cartan-Dieudonne reconstruction mismatch")

    return normals
