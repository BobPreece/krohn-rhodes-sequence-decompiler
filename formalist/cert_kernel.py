"""Zero-trust first-principles proof checker for exact Z/Q sequence circuit theorems.

Constitutional invariants enforced in this module:
- 100% Python 3.9+ stdlib only; zero imports from krohn_rhodes_decompiler or architect.
- 100% zero binary-floating-point / complex literals, calls, or approximations.
- Canonical left-to-right word-order semigroup product: M_x <> M_y := M_y @ M_x.
- Strict type checking via `type(x) is ...` (rejecting bool-as-int spoofing).
- Bounded execution via `signal.alarm(20)` per verification stage.
"""

import argparse
import itertools
import json
import signal
import sys
from collections import Counter, deque
from math import gcd
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Sequence, Set, Tuple

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)

Rat = Tuple[int, int]
IntMat = List[List[int]]
RatMat = List[List[Rat]]

VALID_VERDICTS: Set[str] = {
    "CERTIFIED_EXACT",
    "FALSIFIED_COUNTEREXAMPLE",
    "OPEN_BUDGET_EXCEEDED",
}

VALID_REGIMES: Set[str] = {
    "E1_UNCONDITIONAL",
    "E2_CONDITIONAL_TC0_NEQ_NC1",
    "E3_BUDGET_GUARDED",
}


class CertError(Exception):
    """Raised when any schema, epistemic, or mathematical verification check fails."""


def _alarm_handler(signum: int, frame: Any) -> None:
    raise CertError("Verification stage exceeded 20-second anti-hang alarm budget")


def _enter_stage_alarm(seconds: int = 20) -> Any:
    if hasattr(signal, "SIGALRM"):
        prev = signal.signal(signal.SIGALRM, _alarm_handler)
        signal.alarm(seconds)
        return prev
    return None


def _exit_stage_alarm(prev_handler: Any) -> None:
    if hasattr(signal, "SIGALRM"):
        signal.alarm(0)
        if prev_handler is not None:
            signal.signal(signal.SIGALRM, prev_handler)


# ---------------------------------------------------------------------------
# Strict Type & Zero-Decimal JSON Guards
# ---------------------------------------------------------------------------


def _is_int(x: Any) -> bool:
    return type(x) is int


def _is_bool(x: Any) -> bool:
    return type(x) is bool


def _is_str(x: Any) -> bool:
    return type(x) is str


def _is_list(x: Any) -> bool:
    return type(x) is list


def _is_dict(x: Any) -> bool:
    return type(x) is dict


def _reject_json_decimal(token: str) -> Any:
    raise CertError(f"Forbidden decimal token in JSON ledger: {token!r}")


def _reject_json_constant(token: str) -> Any:
    raise CertError(f"Forbidden non-finite constant in JSON ledger: {token!r}")


def loads_ledger_json(raw: str) -> Dict[str, Any]:
    if not _is_str(raw):
        raise CertError("Raw JSON input must be a string")
    try:
        parsed = json.loads(
            raw,
            parse_float=_reject_json_decimal,
            parse_constant=_reject_json_constant,
        )
    except CertError:
        raise
    except Exception as exc:
        raise CertError(f"Malformed JSON ledger: {exc}") from exc
    if not _is_dict(parsed):
        raise CertError("Top-level JSON ledger must be an object")
    return parsed


def _req_key(mapping: Dict[str, Any], key: str, ctx: str) -> Any:
    if not _is_dict(mapping):
        raise CertError(f"{ctx}: expected dict")
    if key not in mapping:
        raise CertError(f"{ctx}: missing required key {key!r}")
    return mapping[key]


def _req_int(val: Any, ctx: str) -> int:
    if not _is_int(val):
        raise CertError(f"{ctx}: expected exact int, got {type(val).__name__}")
    return val


def _req_bool(val: Any, ctx: str) -> bool:
    if not _is_bool(val):
        raise CertError(f"{ctx}: expected bool, got {type(val).__name__}")
    return val


def _req_str(val: Any, ctx: str, non_empty: bool = True) -> str:
    if not _is_str(val):
        raise CertError(f"{ctx}: expected str, got {type(val).__name__}")
    if non_empty and len(val) == 0:
        raise CertError(f"{ctx}: expected non-empty str")
    return val


# ---------------------------------------------------------------------------
# Exact Integer & Rational (num, den) Arithmetic
# ---------------------------------------------------------------------------


def _ilcm(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    aa = abs(a)
    bb = abs(b)
    return (aa // gcd(aa, bb)) * bb


def rat(num: int, den: int = 1) -> Rat:
    if not (_is_int(num) and _is_int(den)):
        raise CertError("Rational components must be exact ints")
    if den == 0:
        raise CertError("Zero denominator in rational construction")
    if den < 0:
        num = -num
        den = -den
    if num == 0:
        return (0, 1)
    g = gcd(abs(num), den)
    return (num // g, den // g)


def parse_rat(val: Any, ctx: str, allow_int: bool = False) -> Rat:
    if allow_int and _is_int(val):
        return (val, 1)
    if not _is_list(val) or len(val) != 2:
        raise CertError(f"{ctx}: expected [num, den] rational pair")
    num, den = val[0], val[1]
    if not (_is_int(num) and _is_int(den)):
        raise CertError(f"{ctx}: rational [num, den] entries must be exact ints")
    if den < 1:
        raise CertError(f"{ctx}: rational denominator must be >= 1, got {den}")
    if gcd(abs(num), den) != 1:
        raise CertError(f"{ctx}: rational [{num}, {den}] is not in reduced form")
    return (num, den)


def rat_add(a: Rat, b: Rat) -> Rat:
    return rat(a[0] * b[1] + b[0] * a[1], a[1] * b[1])


def rat_sub(a: Rat, b: Rat) -> Rat:
    return rat(a[0] * b[1] - b[0] * a[1], a[1] * b[1])


def rat_mul(a: Rat, b: Rat) -> Rat:
    return rat(a[0] * b[0], a[1] * b[1])


def rat_div(a: Rat, b: Rat) -> Rat:
    if b[0] == 0:
        raise CertError("Division by zero in exact rational arithmetic")
    return rat(a[0] * b[1], a[1] * b[0])


def rat_neg(a: Rat) -> Rat:
    return (-a[0], a[1])


def rat_abs(a: Rat) -> Rat:
    return (abs(a[0]), a[1])


def rat_lt(a: Rat, b: Rat) -> bool:
    return a[0] * b[1] < b[0] * a[1]


def rat_le(a: Rat, b: Rat) -> bool:
    return a[0] * b[1] <= b[0] * a[1]


# ---------------------------------------------------------------------------
# Exact IEEE-754 Binary16/Binary32 Integer Bit-Mantissa Arithmetic
# ---------------------------------------------------------------------------


def ieee_fl_rat(q: Rat, p: int = 8, emin: Optional[int] = -126) -> Rat:
    """Round exact rational q to precision-p binary significand (ties-to-even) in pure int."""
    if not _is_int(p) or p < 2:
        raise CertError("Precision bits p must be int >= 2")
    num, den = q
    if num == 0:
        return (0, 1)
    sign = -1 if num < 0 else 1
    n = abs(num)
    d = den

    e_est = (n.bit_length() - 1) - (d.bit_length() - 1)
    if e_est >= 0:
        e = e_est if n >= (d << e_est) else (e_est - 1)
    else:
        e = e_est if (n << (-e_est)) >= d else (e_est - 1)

    if emin is not None and e < emin:
        q_exp = emin - (p - 1)
    else:
        q_exp = e - (p - 1)

    if q_exp >= 0:
        scaled_n = n
        scaled_d = d << q_exp
    else:
        scaled_n = n << (-q_exp)
        scaled_d = d

    quot, rem = divmod(scaled_n, scaled_d)
    twice_rem = rem << 1
    if twice_rem > scaled_d:
        m = quot + 1
    elif twice_rem < scaled_d:
        m = quot
    else:
        m = quot + (quot & 1)

    if m == 0:
        return (0, 1)
    if q_exp >= 0:
        return rat(sign * (m << q_exp), 1)
    return rat(sign * m, 1 << (-q_exp))


def is_exact_bf16(q: Rat) -> bool:
    return ieee_fl_rat(q, p=8, emin=-126) == q


def is_exact_fp32(q: Rat) -> bool:
    return ieee_fl_rat(q, p=24, emin=-126) == q


# ---------------------------------------------------------------------------
# Exact Integer & Rational Matrix Operations + Word-Order Semigroup Law
# ---------------------------------------------------------------------------


def parse_imat(val: Any, rows: int, cols: int, ctx: str) -> IntMat:
    if not _is_list(val) or len(val) != rows:
        raise CertError(f"{ctx}: expected {rows}x{cols} integer matrix")
    out: IntMat = []
    for r_idx, row in enumerate(val):
        if not _is_list(row) or len(row) != cols:
            raise CertError(f"{ctx}[{r_idx}]: expected row of length {cols}")
        out.append([_req_int(entry, f"{ctx}[{r_idx}][{c_idx}]") for c_idx, entry in enumerate(row)])
    return out


def parse_rmat(val: Any, rows: int, cols: int, ctx: str, allow_int: bool = False) -> RatMat:
    if not _is_list(val) or len(val) != rows:
        raise CertError(f"{ctx}: expected {rows}x{cols} rational matrix")
    out: RatMat = []
    for r_idx, row in enumerate(val):
        if not _is_list(row) or len(row) != cols:
            raise CertError(f"{ctx}[{r_idx}]: expected row of length {cols}")
        out.append(
            [
                parse_rat(entry, f"{ctx}[{r_idx}][{c_idx}]", allow_int=allow_int)
                for c_idx, entry in enumerate(row)
            ]
        )
    return out


def parse_ivec(val: Any, dim: int, ctx: str) -> List[int]:
    if not _is_list(val) or len(val) != dim:
        raise CertError(f"{ctx}: expected int vector of length {dim}")
    return [_req_int(v, f"{ctx}[{i}]") for i, v in enumerate(val)]


def parse_rvec(val: Any, dim: int, ctx: str, allow_int: bool = False) -> List[Rat]:
    if not _is_list(val) or len(val) != dim:
        raise CertError(f"{ctx}: expected rational vector of length {dim}")
    return [parse_rat(v, f"{ctx}[{i}]", allow_int=allow_int) for i, v in enumerate(val)]


def imat_eye(d: int) -> IntMat:
    return [[1 if i == j else 0 for j in range(d)] for i in range(d)]


def imat_zeros(rows: int, cols: int) -> IntMat:
    return [[0 for _ in range(cols)] for _ in range(rows)]


def imat_transpose(a: IntMat) -> IntMat:
    rows = len(a)
    cols = len(a[0])
    return [[a[r][c] for r in range(rows)] for c in range(cols)]


def imat_sub(a: IntMat, b: IntMat) -> IntMat:
    return [[a[i][j] - b[i][j] for j in range(len(a[0]))] for i in range(len(a))]


def imat_scale(c: int, a: IntMat) -> IntMat:
    return [[c * entry for entry in row] for row in a]


def imat_mul(a: IntMat, b: IntMat) -> IntMat:
    rows = len(a)
    mid = len(a[0])
    if len(b) != mid:
        raise CertError("Incompatible integer matrix dimensions in imat_mul")
    cols = len(b[0])
    return [
        [sum(a[i][k] * b[k][j] for k in range(mid)) for j in range(cols)]
        for i in range(rows)
    ]


def imat_word_mul(mx: IntMat, my: IntMat) -> IntMat:
    """Canonical word-order semigroup product: M_x <> M_y := M_y @ M_x."""
    return imat_mul(my, mx)


def imat_vec_mul(a: IntMat, v: Sequence[int]) -> List[int]:
    if len(a[0]) != len(v):
        raise CertError("Incompatible matrix/vector dimensions")
    return [sum(row[k] * v[k] for k in range(len(v))) for row in a]


def imat_to_rmat(a: IntMat) -> RatMat:
    return [[(entry, 1) for entry in row] for row in a]


def imat_key(a: IntMat) -> Tuple[Tuple[int, ...], ...]:
    return tuple(tuple(row) for row in a)


def rmat_eye(d: int) -> RatMat:
    return [[(1, 1) if i == j else (0, 1) for j in range(d)] for i in range(d)]


def rmat_zeros(rows: int, cols: int) -> RatMat:
    return [[(0, 1) for _ in range(cols)] for _ in range(rows)]


def rmat_transpose(a: RatMat) -> RatMat:
    rows = len(a)
    cols = len(a[0])
    return [[a[r][c] for r in range(rows)] for c in range(cols)]


def rmat_add(a: RatMat, b: RatMat) -> RatMat:
    return [[rat_add(a[i][j], b[i][j]) for j in range(len(a[0]))] for i in range(len(a))]


def rmat_sub(a: RatMat, b: RatMat) -> RatMat:
    return [[rat_sub(a[i][j], b[i][j]) for j in range(len(a[0]))] for i in range(len(a))]


def rmat_neg(a: RatMat) -> RatMat:
    return [[rat_neg(entry) for entry in row] for row in a]


def rmat_scale(c: Rat, a: RatMat) -> RatMat:
    return [[rat_mul(c, entry) for entry in row] for row in a]


def rmat_mul(a: RatMat, b: RatMat) -> RatMat:
    rows = len(a)
    mid = len(a[0])
    if len(b) != mid:
        raise CertError("Incompatible rational matrix dimensions in rmat_mul")
    cols = len(b[0])
    out: RatMat = []
    for i in range(rows):
        row_out: List[Rat] = []
        for j in range(cols):
            acc: Rat = (0, 1)
            for k in range(mid):
                acc = rat_add(acc, rat_mul(a[i][k], b[k][j]))
            row_out.append(acc)
        out.append(row_out)
    return out


def rmat_word_mul(mx: RatMat, my: RatMat) -> RatMat:
    """Canonical word-order semigroup product: M_x <> M_y := M_y @ M_x."""
    return rmat_mul(my, mx)


def rmat_is_integral(a: RatMat) -> bool:
    return all(entry[1] == 1 for row in a for entry in row)


def rmat_to_imat(a: RatMat, ctx: str) -> IntMat:
    if not rmat_is_integral(a):
        raise CertError(f"{ctx}: rational matrix is not integral")
    return [[entry[0] for entry in row] for row in a]


def rmat_common_denom(a: RatMat) -> int:
    lcm_den = 1
    for row in a:
        for entry in row:
            lcm_den = _ilcm(lcm_den, entry[1])
    return lcm_den


def rmat_key(a: RatMat) -> Tuple[Tuple[Rat, ...], ...]:
    return tuple(tuple(row) for row in a)


def householder_rat(u: Sequence[Rat]) -> RatMat:
    """Exact Euclidean Householder reflection H(u) = I_d - (2 / (u^T u)) u u^T over Q."""
    d = len(u)
    norm_sq: Rat = (0, 1)
    for comp in u:
        norm_sq = rat_add(norm_sq, rat_mul(comp, comp))
    if norm_sq[0] <= 0:
        raise CertError("Householder normal must have strictly positive squared norm")
    scale = rat_div((2, 1), norm_sq)
    out = rmat_eye(d)
    for i in range(d):
        for j in range(d):
            term = rat_mul(scale, rat_mul(u[i], u[j]))
            out[i][j] = rat_sub(out[i][j], term)
    return out


# ---------------------------------------------------------------------------
# Bareiss Fraction-Free Determinant & Exact Gauss-Jordan Rank over Q
# ---------------------------------------------------------------------------


def bareiss_det_int(mat: IntMat) -> int:
    """Exact fraction-free Bareiss determinant over Z."""
    n = len(mat)
    if n == 0:
        return 1
    if any(len(row) != n for row in mat):
        raise CertError("Bareiss determinant requires a square integer matrix")
    m = [list(row) for row in mat]
    sign = 1
    prev_pivot = 1
    for k in range(n - 1):
        if m[k][k] == 0:
            swap_row = -1
            for r in range(k + 1, n):
                if m[r][k] != 0:
                    swap_row = r
                    break
            if swap_row == -1:
                return 0
            m[k], m[swap_row] = m[swap_row], m[k]
            sign = -sign
        pivot = m[k][k]
        for i in range(k + 1, n):
            for j in range(k + 1, n):
                num = m[i][j] * pivot - m[i][k] * m[k][j]
                quot, rem = divmod(num, prev_pivot)
                if rem != 0:
                    raise CertError("Internal Bareiss exact-division invariant failed")
                m[i][j] = quot
            m[i][k] = 0
        prev_pivot = pivot
    return sign * m[n - 1][n - 1]


def det_rat(mat: RatMat) -> Rat:
    """Exact determinant over Q via row denominator clearing + Bareiss."""
    n = len(mat)
    if n == 0:
        return (1, 1)
    if any(len(row) != n for row in mat):
        raise CertError("det_rat requires a square matrix")
    int_rows: IntMat = []
    denom_prod = 1
    for row in mat:
        row_lcm = 1
        for entry in row:
            row_lcm = _ilcm(row_lcm, entry[1])
        denom_prod *= row_lcm
        int_rows.append([entry[0] * (row_lcm // entry[1]) for entry in row])
    det_num = bareiss_det_int(int_rows)
    return rat(det_num, denom_prod)


def rref_rat(mat: RatMat) -> Tuple[RatMat, List[int]]:
    """Exact Gauss-Jordan Reduced Row Echelon Form over Q."""
    if len(mat) == 0:
        return ([], [])
    rows = len(mat)
    cols = len(mat[0])
    m = [list(row) for row in mat]
    pivots: List[int] = []
    r = 0
    for c in range(cols):
        if r >= rows:
            break
        piv = -1
        for i in range(r, rows):
            if m[i][c][0] != 0:
                piv = i
                break
        if piv == -1:
            continue
        if piv != r:
            m[r], m[piv] = m[piv], m[r]
        piv_val = m[r][c]
        m[r] = [rat_div(entry, piv_val) for entry in m[r]]
        for i in range(rows):
            if i != r and m[i][c][0] != 0:
                factor = m[i][c]
                m[i] = [
                    rat_sub(m[i][j], rat_mul(factor, m[r][j]))
                    for j in range(cols)
                ]
        pivots.append(c)
        r += 1
    return (m, pivots)


def rank_rat(mat: RatMat) -> int:
    _, pivots = rref_rat(mat)
    return len(pivots)


def rank_int(mat: IntMat) -> int:
    return rank_rat(imat_to_rmat(mat))


# ---------------------------------------------------------------------------
# Exact Polynomial Arithmetic over Q[lambda] & Matrix Minimal Polynomial
# ---------------------------------------------------------------------------

PolyQ = List[Rat]


def poly_strip(p: Sequence[Rat]) -> PolyQ:
    out = list(p)
    while len(out) > 0 and out[-1][0] == 0:
        out.pop()
    return out


def parse_poly_q(val: Any, ctx: str, require_monic: bool = False) -> PolyQ:
    if not _is_list(val) or len(val) == 0:
        raise CertError(f"{ctx}: expected non-empty ascending polynomial coefficient list")
    coeffs = [parse_rat(c, f"{ctx}[{i}]", allow_int=True) for i, c in enumerate(val)]
    stripped = poly_strip(coeffs)
    if len(stripped) != len(coeffs):
        raise CertError(f"{ctx}: polynomial has trailing zero high-degree coefficients")
    if require_monic and stripped[-1] != (1, 1):
        raise CertError(f"{ctx}: expected monic polynomial, leading coeff is {stripped[-1]}")
    return stripped


def poly_deg(p: Sequence[Rat]) -> int:
    sp = poly_strip(p)
    return len(sp) - 1


def poly_monic(p: Sequence[Rat]) -> PolyQ:
    sp = poly_strip(p)
    if len(sp) == 0:
        return []
    lead = sp[-1]
    return [rat_div(c, lead) for c in sp]


def poly_add(a: Sequence[Rat], b: Sequence[Rat]) -> PolyQ:
    n = max(len(a), len(b))
    out: PolyQ = []
    for i in range(n):
        ca = a[i] if i < len(a) else (0, 1)
        cb = b[i] if i < len(b) else (0, 1)
        out.append(rat_add(ca, cb))
    return poly_strip(out)


def poly_sub(a: Sequence[Rat], b: Sequence[Rat]) -> PolyQ:
    n = max(len(a), len(b))
    out: PolyQ = []
    for i in range(n):
        ca = a[i] if i < len(a) else (0, 1)
        cb = b[i] if i < len(b) else (0, 1)
        out.append(rat_sub(ca, cb))
    return poly_strip(out)


def poly_mul(a: Sequence[Rat], b: Sequence[Rat]) -> PolyQ:
    sa = poly_strip(a)
    sb = poly_strip(b)
    if len(sa) == 0 or len(sb) == 0:
        return []
    out: PolyQ = [(0, 1) for _ in range(len(sa) + len(sb) - 1)]
    for i, ca in enumerate(sa):
        for j, cb in enumerate(sb):
            out[i + j] = rat_add(out[i + j], rat_mul(ca, cb))
    return poly_strip(out)


def poly_divmod(a: Sequence[Rat], b: Sequence[Rat]) -> Tuple[PolyQ, PolyQ]:
    rem = poly_strip(a)
    div = poly_strip(b)
    if len(div) == 0:
        raise CertError("Polynomial division by zero")
    deg_b = len(div) - 1
    if len(rem) < len(div):
        return ([], rem)
    quot: PolyQ = [(0, 1) for _ in range(len(rem) - deg_b)]
    lead_b = div[-1]
    while len(rem) >= len(div) and len(rem) > 0:
        shift = len(rem) - len(div)
        factor = rat_div(rem[-1], lead_b)
        quot[shift] = factor
        for j in range(len(div)):
            rem[shift + j] = rat_sub(rem[shift + j], rat_mul(factor, div[j]))
        rem = poly_strip(rem)
    return (poly_strip(quot), rem)


def poly_deriv(p: Sequence[Rat]) -> PolyQ:
    sp = poly_strip(p)
    if len(sp) <= 1:
        return []
    return poly_strip([rat_mul((k, 1), sp[k]) for k in range(1, len(sp))])


def poly_gcd_monic(a: Sequence[Rat], b: Sequence[Rat]) -> PolyQ:
    x = poly_strip(a)
    y = poly_strip(b)
    while len(y) > 0:
        _, r = poly_divmod(x, y)
        x, y = y, r
    return poly_monic(x)


def poly_zero_strip(p: Sequence[Rat]) -> Tuple[PolyQ, int]:
    """Strip ALL roots at lambda = 0: p(lambda) = lambda^{v_0} * tilde_p(lambda)."""
    sp = poly_strip(p)
    if len(sp) == 0:
        raise CertError("Cannot zero-strip the zero polynomial")
    v0 = 0
    while v0 < len(sp) and sp[v0][0] == 0:
        v0 += 1
    return (sp[v0:], v0)


def eval_poly_rmat(p: Sequence[Rat], mat: RatMat) -> RatMat:
    d = len(mat)
    acc = rmat_zeros(d, d)
    power = rmat_eye(d)
    for coeff in p:
        if coeff[0] != 0:
            acc = rmat_add(acc, rmat_scale(coeff, power))
        power = rmat_mul(power, mat)
    return acc


def min_poly_rat(mat: RatMat) -> PolyQ:
    """Compute exact monic minimal polynomial mu_M(lambda) over Q via Krylov RREF."""
    d = len(mat)
    if d == 0:
        return [(1, 1)]
    powers: List[RatMat] = [rmat_eye(d)]
    vecs: List[List[Rat]] = [[entry for row in powers[0] for entry in row]]

    for m in range(1, d + 1):
        nxt = rmat_mul(powers[-1], mat)
        powers.append(nxt)
        vecs.append([entry for row in nxt for entry in row])

        # Columns are vec(I), vec(M), ..., vec(M^m)
        aug: RatMat = [
            [vecs[col][row_idx] for col in range(m + 1)]
            for row_idx in range(d * d)
        ]
        rref_aug, pivots = rref_rat(aug)
        if m not in pivots:
            if pivots != list(range(m)):
                raise CertError("Internal minimal-polynomial Krylov independence invariant failed")
            # Column m is sum_{j=0}^{m-1} alpha_j * col_j => M^m - sum alpha_j M^j = 0
            coeffs: PolyQ = [rat_neg(rref_aug[j][m]) for j in range(m)] + [(1, 1)]
            if eval_poly_rmat(coeffs, mat) != rmat_zeros(d, d):
                raise CertError("Internal minimal-polynomial evaluation check failed")
            return coeffs

    raise CertError("Cayley-Hamilton violated: no linear dependence up to degree d")


# ---------------------------------------------------------------------------
# Semigroup / Monoid Word-Order Closure, Green's Relations & Omega Power
# ---------------------------------------------------------------------------


def closure_word_order(
    generators: Sequence[Any],
    word_mul_fn: Callable[[Any, Any], Any],
    key_fn: Callable[[Any], Any],
    identity: Optional[Any] = None,
    max_size: int = 500,
) -> List[Any]:
    seen: Set[Any] = set()
    elements: List[Any] = []
    queue: deque = deque()

    if identity is not None:
        ik = key_fn(identity)
        seen.add(ik)
        elements.append(identity)
        queue.append(identity)

    for g in generators:
        gk = key_fn(g)
        if gk not in seen:
            seen.add(gk)
            elements.append(g)
            queue.append(g)

    while queue:
        cur = queue.popleft()
        for g in generators:
            for prod in (word_mul_fn(cur, g), word_mul_fn(g, cur)):
                pk = key_fn(prod)
                if pk not in seen:
                    if len(elements) >= max_size:
                        raise CertError(f"Closure exceeded max_size={max_size}")
                    seen.add(pk)
                    elements.append(prod)
                    queue.append(prod)
    return elements


def greens_relations_from_table(
    labels: Sequence[str],
    mult: Callable[[str, str], str],
    has_identity: bool = True,
) -> Dict[str, Any]:
    r_ideals: Dict[str, Set[str]] = {}
    l_ideals: Dict[str, Set[str]] = {}
    for x in labels:
        r_set = {mult(x, m) for m in labels}
        l_set = {mult(m, x) for m in labels}
        if not has_identity:
            r_set.add(x)
            l_set.add(x)
        r_ideals[x] = r_set
        l_ideals[x] = l_set

    r_groups: Dict[FrozenSet[str], Set[str]] = {}
    l_groups: Dict[FrozenSet[str], Set[str]] = {}
    h_groups: Dict[Tuple[FrozenSet[str], FrozenSet[str]], Set[str]] = {}
    idempotents: Set[str] = set()

    for x in labels:
        rk = frozenset(r_ideals[x])
        lk = frozenset(l_ideals[x])
        r_groups.setdefault(rk, set()).add(x)
        l_groups.setdefault(lk, set()).add(x)
        h_groups.setdefault((rk, lk), set()).add(x)
        if mult(x, x) == x:
            idempotents.add(x)

    return {
        "r_classes": {frozenset(c) for c in r_groups.values()},
        "l_classes": {frozenset(c) for c in l_groups.values()},
        "h_classes": {frozenset(c) for c in h_groups.values()},
        "idempotents": idempotents,
    }


def omega_power_label(x: str, mult: Callable[[str, str], str], max_steps: int = 256) -> str:
    powers: List[str] = [x]
    for _ in range(max_steps):
        # Check if any existing power k (1-indexed) satisfies p_k == p_{2k}
        n = len(powers)
        for k in range(1, (n // 2) + 1):
            if powers[k - 1] == powers[2 * k - 1]:
                cand = powers[k - 1]
                if mult(cand, cand) == cand:
                    return cand
        powers.append(mult(powers[-1], x))
    raise CertError(f"Failed to find idempotent omega power for {x!r}")


# ---------------------------------------------------------------------------
# Algebraic Expression Step Checker for TRAP_2 Symmetric Contraction Collapse
# ---------------------------------------------------------------------------


class _ExprParser:
    """Minimal parser for involution-semigroup expressions over {E_a, E_b, (), ^T}."""

    def __init__(self, tokens: List[str]) -> None:
        self.tokens = tokens
        self.pos = 0

    def parse(self) -> Any:
        node = self._parse_prod()
        if self.pos != len(self.tokens):
            raise CertError(f"Unexpected token {self.tokens[self.pos]!r} in algebraic identity")
        return node

    def _parse_prod(self) -> Any:
        factors: List[Any] = []
        while self.pos < len(self.tokens) and self.tokens[self.pos] != ")":
            factors.append(self._parse_postfix())
        if len(factors) == 0:
            raise CertError("Empty product in algebraic identity")
        node = factors[0]
        for f in factors[1:]:
            node = ("mul", node, f)
        return node

    def _parse_postfix(self) -> Any:
        node = self._parse_atom()
        while self.pos < len(self.tokens) and self.tokens[self.pos] == "^T":
            self.pos += 1
            node = ("trans", node)
        return node

    def _parse_atom(self) -> Any:
        if self.pos >= len(self.tokens):
            raise CertError("Unexpected end of algebraic identity")
        tok = self.tokens[self.pos]
        if tok == "(":
            self.pos += 1
            node = self._parse_prod()
            if self.pos >= len(self.tokens) or self.tokens[self.pos] != ")":
                raise CertError("Unclosed '(' in algebraic identity")
            self.pos += 1
            return node
        if tok in ("E_a", "E_b"):
            self.pos += 1
            return ("var", tok)
        raise CertError(f"Unsupported symbol {tok!r} in symmetric_collapse_identity")


def _tokenize_collapse_expr(raw: str) -> List[str]:
    s = raw.replace("\\top", "T").replace("*", " ").replace("@", " ")
    tokens: List[str] = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch.isspace():
            i += 1
        elif ch in ("(", ")"):
            tokens.append(ch)
            i += 1
        elif s.startswith("^T", i):
            tokens.append("^T")
            i += 2
        elif s.startswith("E_a", i):
            tokens.append("E_a")
            i += 3
        elif s.startswith("E_b", i):
            tokens.append("E_b")
            i += 3
        else:
            raise CertError(f"Invalid syntax in symmetric_collapse_identity near {s[i:]!r}")
    return tokens


def _eval_collapse_ast(node: Any, env: Dict[str, RatMat]) -> RatMat:
    kind = node[0]
    if kind == "var":
        return env[node[1]]
    if kind == "trans":
        return rmat_transpose(_eval_collapse_ast(node[1], env))
    if kind == "mul":
        return rmat_mul(_eval_collapse_ast(node[1], env), _eval_collapse_ast(node[2], env))
    raise CertError(f"Unknown AST node {kind!r}")


def _verify_symmetric_collapse_proof(identity_str: str) -> None:
    """Verify both algebraic lemmas for contractive U_2 impossibility from scratch."""
    # Lemma 1: E^2 = E and ||E||_2 <= 1 => E^T = E.
    # On canonical non-symmetric 2x2 rank-1 idempotent [[1, alpha], [0, 0]] applied to [1, alpha]^T,
    # ||E z||_2^2 - ||z||_2^2 = (1 + alpha^2)^2 - (1 + alpha^2) = alpha^2 + alpha^4 > 0 for alpha != 0.
    one_plus_a2: PolyQ = [(1, 1), (0, 1), (1, 1)]
    diff_poly = poly_sub(poly_mul(one_plus_a2, one_plus_a2), one_plus_a2)
    if diff_poly != [(0, 1), (0, 1), (1, 1), (0, 1), (1, 1)]:
        raise CertError("Internal Lemma 1 contractive idempotent polynomial check failed")

    # Lemma 2: Verify the step-by-step chain in symmetric_collapse_identity using two concrete models:
    # - Model S: Two non-commuting symmetric matrices (captures E_sigma^T = E_sigma and (XY)^T = Y^T X^T).
    # - Model U: The exact U_2 matrices M_a, M_b (captures E_b E_a = E_b, E_a E_b = E_a, and (XY)^T = Y^T X^T).
    # Every valid single-reason deduction step holds in Model S OR Model U, whereas invalid jumps
    # (e.g. E_b = E_a directly, or (E_b E_a)^T = E_b^T E_a^T) fail in BOTH models!
    parts = [seg.strip() for seg in identity_str.split("=")]
    if len(parts) < 5:
        raise CertError("TRAP_2 symmetric_collapse_identity must show explicit multi-step chain")
    asts = [_ExprParser(_tokenize_collapse_expr(seg)).parse() for seg in parts]
    if {asts[0], asts[-1]} != {("var", "E_a"), ("var", "E_b")}:
        raise CertError("TRAP_2 symmetric_collapse_identity must connect E_b to E_a")

    env_sym = {
        "E_a": householder_rat([(1, 1), (0, 1)]),
        "E_b": householder_rat([(1, 1), (2, 1)]),
    }
    env_u2 = {
        "E_a": imat_to_rmat([[1, 1], [0, 0]]),
        "E_b": imat_to_rmat([[0, 0], [1, 1]]),
    }

    used_sym_only = False
    used_u2_only = False
    for idx in range(len(asts) - 1):
        lhs_ast, rhs_ast = asts[idx], asts[idx + 1]
        ok_sym = _eval_collapse_ast(lhs_ast, env_sym) == _eval_collapse_ast(rhs_ast, env_sym)
        ok_u2 = _eval_collapse_ast(lhs_ast, env_u2) == _eval_collapse_ast(rhs_ast, env_u2)
        if not (ok_sym or ok_u2):
            raise CertError(
                f"TRAP_2 invalid algebraic step in symmetric_collapse_identity: "
                f"{parts[idx]!r} = {parts[idx + 1]!r}"
            )
        if ok_sym and not ok_u2:
            used_sym_only = True
        if ok_u2 and not ok_sym:
            used_u2_only = True

    if not (used_sym_only and used_u2_only):
        raise CertError("TRAP_2 collapse proof did not exercise both symmetry and U_2 absorption")


# ---------------------------------------------------------------------------
# Gate 0 Trap Verifiers (TRAP_1 .. TRAP_9)
# ---------------------------------------------------------------------------


def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n == 2:
        return True
    if n % 2 == 0:
        return False
    d = 3
    while d * d <= n:
        if n % d == 0:
            return False
        d += 2
    return True


def _verify_trap_1(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT" or claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("TRAP_1 must carry CERTIFIED_EXACT + E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "TRAP_1")

    y2_t6 = parse_rat(_req_key(w, "y2_T6", "TRAP_1.witness"), "TRAP_1.y2_T6")
    y2_t12 = parse_rat(_req_key(w, "y2_T12", "TRAP_1.witness"), "TRAP_1.y2_T12")
    y2_t60 = parse_rat(_req_key(w, "y2_T60", "TRAP_1.witness"), "TRAP_1.y2_T60")
    t60_bits = _req_int(_req_key(w, "T60_denom_bits", "TRAP_1.witness"), "TRAP_1.T60_denom_bits")
    primes_raw = _req_key(w, "primes_30_to_60", "TRAP_1.witness")
    crasp_bits = _req_int(
        _req_key(w, "crasp_T60_counter_bits", "TRAP_1.witness"),
        "TRAP_1.crasp_T60_counter_bits",
    )
    l1_raw = _req_key(w, "layer1_trace_T12", "TRAP_1.witness")

    if not _is_list(l1_raw) or len(l1_raw) != 12:
        raise CertError("TRAP_1.layer1_trace_T12 must be a list of 12 rationals")
    l1_trace = [parse_rat(x, f"TRAP_1.layer1_trace_T12[{i}]") for i, x in enumerate(l1_raw)]

    # Recompute 2-layer causal AHAT with v_1^(0)=1, v_{t>1}^(0)=0, q_t=k_t=0 for T=1..60
    v0: List[Rat] = [(1, 1)] + [(0, 1) for _ in range(59)]
    y1: List[Rat] = []
    prefix_v0: Rat = (0, 1)
    for t in range(1, 61):
        prefix_v0 = rat_add(prefix_v0, v0[t - 1])
        y1.append(rat_div(prefix_v0, (t, 1)))

    y2: List[Rat] = []
    prefix_y1: Rat = (0, 1)
    for t in range(1, 61):
        prefix_y1 = rat_add(prefix_y1, y1[t - 1])
        y2.append(rat_div(prefix_y1, (t, 1)))

    if l1_trace != y1[:12]:
        raise CertError("TRAP_1.layer1_trace_T12 mismatch against recomputed Layer 1 outputs")
    if y2[5] != (49, 120) or y2_t6 != y2[5]:
        raise CertError(f"TRAP_1.y2_T6 mismatch: got {y2_t6}, expected {y2[5]}")
    if y2[11] != (86021, 332640) or y2_t12 != y2[11]:
        raise CertError(f"TRAP_1.y2_T12 mismatch: got {y2_t12}, expected {y2[11]}")

    expected_den_60 = 193814243295544634018256000
    if y2[59][1] != expected_den_60 or y2_t60 != y2[59]:
        raise CertError(f"TRAP_1.y2_T60 mismatch: got {y2_t60}, expected {y2[59]}")
    if y2[59][1].bit_length() != 88 or t60_bits != 88:
        raise CertError(f"TRAP_1.T60_denom_bits mismatch: got {t60_bits}, expected 88")

    if not _is_list(primes_raw):
        raise CertError("TRAP_1.primes_30_to_60 must be a list of ints")
    primes_witness = [_req_int(p, f"TRAP_1.primes[{i}]") for i, p in enumerate(primes_raw)]
    true_primes = [n for n in range(31, 61) if _is_prime(n)]
    if primes_witness != true_primes:
        raise CertError(f"TRAP_1.primes_30_to_60 mismatch: got {primes_witness}, expected {true_primes}")
    for p in true_primes:
        if y2[59][1] % p != 0:
            raise CertError(f"TRAP_1: prime {p} does not divide reduced denominator at T=60")

    expected_crasp_bits = (60).bit_length()
    if expected_crasp_bits != 6 or crasp_bits != 6:
        raise CertError(f"TRAP_1.crasp_T60_counter_bits must be 6, got {crasp_bits}")


def _parse_class_partition(raw: Any, universe: Set[str], ctx: str) -> Set[FrozenSet[str]]:
    if not _is_list(raw):
        raise CertError(f"{ctx}: expected list of equivalence classes")
    seen: Set[str] = set()
    classes: Set[FrozenSet[str]] = set()
    for idx, cls_raw in enumerate(raw):
        if not _is_list(cls_raw) or len(cls_raw) == 0:
            raise CertError(f"{ctx}[{idx}]: expected non-empty list")
        items = [_req_str(x, f"{ctx}[{idx}][{j}]") for j, x in enumerate(cls_raw)]
        if len(set(items)) != len(items):
            raise CertError(f"{ctx}[{idx}]: duplicate element in equivalence class")
        for item in items:
            if item not in universe:
                raise CertError(f"{ctx}[{idx}]: unknown element {item!r}")
            if item in seen:
                raise CertError(f"{ctx}: element {item!r} appears in multiple classes")
            seen.add(item)
        classes.add(frozenset(items))
    if seen != universe:
        raise CertError(f"{ctx}: partition misses elements {universe - seen}")
    return classes


def _verify_trap_2(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT" or claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("TRAP_2 must carry CERTIFIED_EXACT + E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "TRAP_2")

    ma = parse_imat(_req_key(w, "M_a", "TRAP_2.witness"), 2, 2, "TRAP_2.M_a")
    mb = parse_imat(_req_key(w, "M_b", "TRAP_2.witness"), 2, 2, "TRAP_2.M_b")
    if ma != [[1, 1], [0, 0]] or mb != [[0, 0], [1, 1]]:
        raise CertError("TRAP_2: M_a / M_b do not match canonical U_2 column generators")

    elems_raw = _req_key(w, "elements", "TRAP_2.witness")
    if not _is_dict(elems_raw) or set(elems_raw.keys()) != {"I", "a", "b"}:
        raise CertError("TRAP_2.elements must map exact keys {'I', 'a', 'b'}")
    elems = {k: parse_imat(elems_raw[k], 2, 2, f"TRAP_2.elements[{k}]") for k in ("I", "a", "b")}
    if elems["I"] != imat_eye(2) or elems["a"] != ma or elems["b"] != mb:
        raise CertError("TRAP_2.elements matrices mismatch I_2, M_a, M_b")

    closure = closure_word_order(
        [ma, mb],
        word_mul_fn=imat_word_mul,
        key_fn=imat_key,
        identity=imat_eye(2),
        max_size=16,
    )
    if len(closure) != 3 or {imat_key(m) for m in closure} != {imat_key(m) for m in elems.values()}:
        raise CertError("TRAP_2: recomputed word-order monoid closure does not equal {I, a, b}")

    key_to_name = {imat_key(mat): name for name, mat in elems.items()}

    def mult_u2(x: str, y: str) -> str:
        prod = imat_word_mul(elems[x], elems[y])
        return key_to_name[imat_key(prod)]

    table_raw = _req_key(w, "cayley_table_word_order", "TRAP_2.witness")
    if not _is_list(table_raw) or len(table_raw) != 3:
        raise CertError("TRAP_2.cayley_table_word_order must be 3x3")
    table: List[List[str]] = []
    for r_i, row in enumerate(table_raw):
        if not _is_list(row) or len(row) != 3:
            raise CertError("TRAP_2.cayley_table_word_order row must have length 3")
        table.append([_req_str(c, f"TRAP_2.table[{r_i}][{c_i}]") for c_i, c in enumerate(row)])

    # Identify ordering from the unique identity row/column where I <> x = x and x <> I = x
    id_indices = [
        idx
        for idx in range(3)
        if set(table[idx]) == {"I", "a", "b"} and table[idx][idx] == "I"
    ]
    if len(id_indices) != 1:
        raise CertError("TRAP_2.cayley_table_word_order has no valid identity row")
    id_idx = id_indices[0]
    order = table[id_idx]
    row_order = [table[r][id_idx] for r in range(3)]
    if order != row_order:
        raise CertError("TRAP_2.cayley_table_word_order row/column label order mismatch")
    for i, rx in enumerate(order):
        for j, cy in enumerate(order):
            if table[i][j] != mult_u2(rx, cy):
                raise CertError(
                    f"TRAP_2.cayley_table_word_order[{i}][{j}] = {table[i][j]!r}, "
                    f"expected {rx} <> {cy} = {mult_u2(rx, cy)!r}"
                )

    greens = greens_relations_from_table(["I", "a", "b"], mult_u2, has_identity=True)
    r_witness = _parse_class_partition(
        _req_key(w, "r_classes", "TRAP_2.witness"), {"I", "a", "b"}, "TRAP_2.r_classes"
    )
    l_witness = _parse_class_partition(
        _req_key(w, "l_classes", "TRAP_2.witness"), {"I", "a", "b"}, "TRAP_2.l_classes"
    )
    if greens["r_classes"] != {frozenset({"I"}), frozenset({"a", "b"})}:
        raise CertError("Internal TRAP_2 R-class check failed")
    if r_witness != greens["r_classes"]:
        raise CertError(f"TRAP_2.r_classes mismatch: got {r_witness}, expected {greens['r_classes']}")
    if greens["l_classes"] != {frozenset({"I"}), frozenset({"a"}), frozenset({"b"})}:
        raise CertError("Internal TRAP_2 L-class check failed")
    if l_witness != greens["l_classes"]:
        raise CertError(f"TRAP_2.l_classes mismatch: got {l_witness}, expected {greens['l_classes']}")

    idem_raw = _req_key(w, "idempotents", "TRAP_2.witness")
    if not _is_list(idem_raw):
        raise CertError("TRAP_2.idempotents must be a list")
    idem_list = [_req_str(x, f"TRAP_2.idempotents[{i}]") for i, x in enumerate(idem_raw)]
    if len(set(idem_list)) != len(idem_list) or set(idem_list) != greens["idempotents"]:
        raise CertError("TRAP_2.idempotents mismatch")
    if len(frozenset({"a", "b"}) & greens["idempotents"]) != 2:
        raise CertError("TRAP_2: R-class {'a', 'b'} must contain 2 distinct idempotents")

    viol = _req_key(w, "r_omega_violation", "TRAP_2.witness")
    vx = _req_str(_req_key(viol, "x", "TRAP_2.r_omega_violation"), "TRAP_2.r_omega.x")
    vy = _req_str(_req_key(viol, "y", "TRAP_2.r_omega_violation"), "TRAP_2.r_omega.y")
    vlhs = _req_str(_req_key(viol, "lhs", "TRAP_2.r_omega_violation"), "TRAP_2.r_omega.lhs")
    vrhs = _req_str(_req_key(viol, "rhs", "TRAP_2.r_omega_violation"), "TRAP_2.r_omega.rhs")
    if vx not in elems or vy not in elems:
        raise CertError("TRAP_2.r_omega_violation uses unknown element label")
    y_om = omega_power_label(vy, mult_u2)
    xy_om = omega_power_label(mult_u2(vx, y_om), mult_u2)
    true_lhs = mult_u2(xy_om, vx)
    true_rhs = xy_om
    if vlhs != true_lhs or vrhs != true_rhs or true_lhs == true_rhs:
        raise CertError("TRAP_2.r_omega_violation does not witness (x <> y^w)^w <> x != (x <> y^w)^w")

    obs = _req_key(w, "contraction_obstruction", "TRAP_2.witness")
    tvec = parse_ivec(
        _req_key(obs, "test_vector", "TRAP_2.contraction_obstruction"),
        2,
        "TRAP_2.test_vector",
    )
    ns_in = _req_int(_req_key(obs, "norm_sq_in", "TRAP_2.contraction_obstruction"), "TRAP_2.norm_sq_in")
    ns_out = _req_int(
        _req_key(obs, "norm_sq_Ma_out", "TRAP_2.contraction_obstruction"),
        "TRAP_2.norm_sq_Ma_out",
    )
    collapse_str = _req_str(
        _req_key(obs, "symmetric_collapse_identity", "TRAP_2.contraction_obstruction"),
        "TRAP_2.symmetric_collapse_identity",
    )
    true_ns_in = tvec[0] * tvec[0] + tvec[1] * tvec[1]
    mv = imat_vec_mul(ma, tvec)
    true_ns_out = mv[0] * mv[0] + mv[1] * mv[1]
    if true_ns_in <= 0 or ns_in != true_ns_in or ns_out != true_ns_out or true_ns_out <= true_ns_in:
        raise CertError("TRAP_2.contraction_obstruction norm growth check failed")
    _verify_symmetric_collapse_proof(collapse_str)


def _verify_trap_3(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT" or claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("TRAP_3 must carry CERTIFIED_EXACT + E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "TRAP_3")

    mat_a = parse_rmat(_req_key(w, "A", "TRAP_3.witness"), 2, 2, "TRAP_3.A")
    mat_r = parse_rmat(_req_key(w, "R", "TRAP_3.witness"), 2, 2, "TRAP_3.R")
    mat_r5 = parse_rmat(_req_key(w, "R5", "TRAP_3.witness"), 2, 2, "TRAP_3.R5")
    powers_raw = _req_key(w, "powers_1_to_20", "TRAP_3.witness")

    expected_a: RatMat = [[(0, 1), (-1, 2)], [(1, 2), (0, 1)]]
    expected_r: RatMat = [[(3, 5), (4, 5)], [(-4, 5), (3, 5)]]
    expected_r5: RatMat = [[(-237, 3125), (-3116, 3125)], [(3116, 3125), (-237, 3125)]]
    if mat_a != expected_a or mat_r != expected_r or mat_r5 != expected_r5:
        raise CertError("TRAP_3: A, R, or R5 does not match canonical Pythagorean rotor")

    if rmat_transpose(mat_a) != rmat_neg(mat_a):
        raise CertError("TRAP_3: A is not skew-symmetric")
    i2 = rmat_eye(2)
    i_plus_a = rmat_add(i2, mat_a)
    i_minus_a = rmat_sub(i2, mat_a)
    if det_rat(i_plus_a) == (0, 1):
        raise CertError("TRAP_3: I_2 + A is singular")
    if rmat_mul(mat_r, i_plus_a) != i_minus_a:
        raise CertError("TRAP_3: Cayley identity R(I_2 + A) == (I_2 - A) failed")
    if rmat_mul(rmat_transpose(mat_r), mat_r) != i2 or det_rat(mat_r) != (1, 1):
        raise CertError("TRAP_3: R is not in SO(2, Q)")

    if not _is_list(powers_raw) or len(powers_raw) != 20:
        raise CertError("TRAP_3.powers_1_to_20 must contain 20 entries")

    cur = rmat_eye(2)
    for idx in range(20):
        t_step = idx + 1
        cur = rmat_mul(cur, mat_r)
        entry = powers_raw[idx]
        if not _is_dict(entry):
            raise CertError(f"TRAP_3.powers_1_to_20[{idx}] must be a dict")
        wt = _req_int(_req_key(entry, "T", f"TRAP_3.powers[{idx}]"), f"TRAP_3.powers[{idx}].T")
        wrt = parse_rmat(
            _req_key(entry, "R_T", f"TRAP_3.powers[{idx}]"),
            2,
            2,
            f"TRAP_3.powers[{idx}].R_T",
        )
        wden = _req_int(
            _req_key(entry, "reduced_denom", f"TRAP_3.powers[{idx}]"),
            f"TRAP_3.powers[{idx}].reduced_denom",
        )
        if wt != t_step or wrt != cur:
            raise CertError(f"TRAP_3: R^{t_step} mismatch")
        if cur == i2:
            raise CertError(f"TRAP_3: R^{t_step} unexpectedly equaled I_2")
        if t_step == 5 and cur != mat_r5:
            raise CertError("TRAP_3: R^5 mismatch")
        true_den = rmat_common_denom(cur)
        if true_den != 5 ** t_step or wden != true_den:
            raise CertError(
                f"TRAP_3: reduced_denom at T={t_step} is {wden}, expected {5 ** t_step}"
            )


def _verify_trap_4(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT" or claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("TRAP_4 must carry CERTIFIED_EXACT + E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "TRAP_4")

    u_s1 = parse_rvec(_req_key(w, "u_s1", "TRAP_4.witness"), 2, "TRAP_4.u_s1", allow_int=True)
    u_s2 = parse_rvec(_req_key(w, "u_s2", "TRAP_4.witness"), 2, "TRAP_4.u_s2", allow_int=True)
    s1 = parse_imat(_req_key(w, "s1", "TRAP_4.witness"), 2, 2, "TRAP_4.s1")
    s2 = parse_imat(_req_key(w, "s2", "TRAP_4.witness"), 2, 2, "TRAP_4.s2")
    k_gen = _req_int(_req_key(w, "k_gen", "TRAP_4.witness"), "TRAP_4.k_gen")
    k_cayley = _req_int(_req_key(w, "k_cayley", "TRAP_4.witness"), "TRAP_4.k_cayley")

    if u_s1 != [(1, 1), (-1, 1)] or u_s2 != [(0, 1), (1, 1)]:
        raise CertError("TRAP_4: u_s1 / u_s2 do not match [1,-1], [0,1]")
    h_s1 = rmat_to_imat(householder_rat(u_s1), "TRAP_4.H(u_s1)")
    h_s2 = rmat_to_imat(householder_rat(u_s2), "TRAP_4.H(u_s2)")
    if h_s1 != s1 or s1 != [[0, 1], [1, 0]]:
        raise CertError("TRAP_4: s1 != H(u_s1)")
    if h_s2 != s2 or s2 != [[1, 0], [0, -1]]:
        raise CertError("TRAP_4: s2 != H(u_s2)")

    i2 = imat_eye(2)
    for name, mat in (("s1", s1), ("s2", s2)):
        if imat_mul(imat_transpose(mat), mat) != i2 or bareiss_det_int(mat) != -1:
            raise CertError(f"TRAP_4: {name} is not a reflection in O(2, Z)")
        if rank_int(imat_sub(i2, mat)) != 1:
            raise CertError(f"TRAP_4: rank(I_2 - {name}) != 1")

    d4_closure = closure_word_order(
        [s1, s2], word_mul_fn=imat_word_mul, key_fn=imat_key, identity=i2, max_size=32
    )
    if len(d4_closure) != 8:
        raise CertError(f"TRAP_4: generated group size is {len(d4_closure)}, expected 8")

    cayley_raw = _req_key(w, "cayley_elements", "TRAP_4.witness")
    if not _is_list(cayley_raw) or len(cayley_raw) != 8:
        raise CertError("TRAP_4.cayley_elements must contain 8 entries")

    seen_names: Set[str] = set()
    seen_mats: Dict[Tuple[Tuple[int, ...], ...], int] = {}
    max_rank = 0
    for idx, entry in enumerate(cayley_raw):
        if not _is_dict(entry):
            raise CertError(f"TRAP_4.cayley_elements[{idx}] must be a dict")
        nm = _req_str(_req_key(entry, "name", f"TRAP_4.cayley[{idx}]"), f"TRAP_4.cayley[{idx}].name")
        mat = parse_imat(
            _req_key(entry, "matrix", f"TRAP_4.cayley[{idx}]"),
            2,
            2,
            f"TRAP_4.cayley[{idx}].matrix",
        )
        rk_w = _req_int(
            _req_key(entry, "rank_I_minus_M", f"TRAP_4.cayley[{idx}]"),
            f"TRAP_4.cayley[{idx}].rank_I_minus_M",
        )
        if nm in seen_names:
            raise CertError(f"TRAP_4: duplicate element name {nm!r}")
        seen_names.add(nm)
        mk = imat_key(mat)
        if mk in seen_mats:
            raise CertError("TRAP_4: duplicate matrix in cayley_elements")
        true_rk = rank_int(imat_sub(i2, mat))
        if rk_w != true_rk:
            raise CertError(f"TRAP_4: rank(I_2 - M) mismatch for {nm!r}: got {rk_w}, expected {true_rk}")
        seen_mats[mk] = true_rk
        if true_rk > max_rank:
            max_rank = true_rk

    if set(seen_mats.keys()) != {imat_key(m) for m in d4_closure}:
        raise CertError("TRAP_4: cayley_elements matrices do not match D_4 closure")

    rot_r = imat_mul(s1, s2)
    neg_i2 = [[-1, 0], [0, -1]]
    if seen_mats.get(imat_key(rot_r)) != 2 or seen_mats.get(imat_key(neg_i2)) != 2:
        raise CertError("TRAP_4: r = s1 s2 and -I_2 must have rank(I_2 - M) == 2")
    if k_gen != 1 or k_cayley != 2 or max_rank != 2:
        raise CertError(f"TRAP_4: expected k_gen=1, k_cayley=2; got k_gen={k_gen}, k_cayley={k_cayley}")


def _verify_trap_5(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT" or claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("TRAP_5 must carry CERTIFIED_EXACT + E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "TRAP_5")

    elems_raw = _req_key(w, "elements", "TRAP_5.witness")
    k_gen = _req_int(_req_key(w, "k_gen", "TRAP_5.witness"), "TRAP_5.k_gen")
    k_cayley = _req_int(_req_key(w, "k_cayley", "TRAP_5.witness"), "TRAP_5.k_cayley")
    if not _is_list(elems_raw) or len(elems_raw) != 8:
        raise CertError("TRAP_5.elements must contain 8 entries")

    i4 = imat_eye(4)
    i4_rat = rmat_eye(4)
    neg_i4 = imat_scale(-1, i4)

    seen_names: Set[str] = set()
    mats: List[IntMat] = []
    mat_keys: Set[Tuple[Tuple[int, ...], ...]] = set()
    order4_count = 0

    for idx, entry in enumerate(elems_raw):
        if not _is_dict(entry):
            raise CertError(f"TRAP_5.elements[{idx}] must be a dict")
        nm = _req_str(_req_key(entry, "name", f"TRAP_5.elem[{idx}]"), f"TRAP_5.elem[{idx}].name")
        mat = parse_imat(
            _req_key(entry, "matrix", f"TRAP_5.elem[{idx}]"),
            4,
            4,
            f"TRAP_5.elem[{idx}].matrix",
        )
        det_w = _req_int(
            _req_key(entry, "det_I_minus_M", f"TRAP_5.elem[{idx}]"),
            f"TRAP_5.elem[{idx}].det_I_minus_M",
        )
        rk_w = _req_int(
            _req_key(entry, "rank_I_minus_M", f"TRAP_5.elem[{idx}]"),
            f"TRAP_5.elem[{idx}].rank_I_minus_M",
        )
        normals_raw = _req_key(entry, "householder_normals", f"TRAP_5.elem[{idx}]")
        if not _is_list(normals_raw):
            raise CertError(f"TRAP_5.elem[{idx}].householder_normals must be a list")

        if nm in seen_names:
            raise CertError(f"TRAP_5: duplicate element name {nm!r}")
        seen_names.add(nm)
        mk = imat_key(mat)
        if mk in mat_keys:
            raise CertError("TRAP_5: duplicate 4x4 matrix in Q_8 elements")
        mat_keys.add(mk)
        mats.append(mat)

        if imat_mul(imat_transpose(mat), mat) != i4 or bareiss_det_int(mat) != 1:
            raise CertError(f"TRAP_5: element {nm!r} is not in SO(4, Z)")

        diff = imat_sub(i4, mat)
        true_det = bareiss_det_int(diff)
        true_rk = rank_int(diff)
        if det_w != true_det or rk_w != true_rk:
            raise CertError(
                f"TRAP_5: det/rank(I_4 - M) mismatch for {nm!r}: "
                f"got ({det_w}, {rk_w}), expected ({true_det}, {true_rk})"
            )

        if mat == i4:
            if true_det != 0 or true_rk != 0 or len(normals_raw) != 0:
                raise CertError("TRAP_5: identity element must have det=0, rank=0, 0 normals")
        else:
            if true_det not in (4, 16) or true_rk != 4:
                raise CertError(
                    f"TRAP_5: non-identity {nm!r} must have det(I_4-M) in {{4, 16}} and rank 4"
                )
            if mat != neg_i4:
                if imat_mul(mat, mat) != neg_i4 or true_det != 4:
                    raise CertError(f"TRAP_5: element {nm!r} fails Q_8 order-4 relation M^2 = -I_4")
                order4_count += 1
            else:
                if true_det != 16:
                    raise CertError("TRAP_5: -I_4 must have det(I_4 - (-I_4)) == 16")

            if len(normals_raw) != 4:
                raise CertError(
                    f"TRAP_5: non-identity {nm!r} must have 4 Householder normals, got {len(normals_raw)}"
                )
            prod = i4_rat
            for u_idx, u_raw in enumerate(normals_raw):
                u_vec = parse_rvec(
                    u_raw, 4, f"TRAP_5.elem[{idx}].normals[{u_idx}]", allow_int=True
                )
                h_u = householder_rat(u_vec)
                if rmat_mul(rmat_transpose(h_u), h_u) != i4_rat or det_rat(h_u) != (-1, 1):
                    raise CertError(f"TRAP_5: invalid Householder factor {u_idx} for {nm!r}")
                prod = rmat_mul(prod, h_u)
            if prod != imat_to_rmat(mat):
                raise CertError(f"TRAP_5: H(u_1)H(u_2)H(u_3)H(u_4) != M for {nm!r}")

    # Verify group closure and unique Q_8 isomorphism (1 id, 1 order-2 (-I_4), 6 order-4 squaring to -I_4)
    if imat_key(i4) not in mat_keys or imat_key(neg_i4) not in mat_keys or order4_count != 6:
        raise CertError("TRAP_5: elements do not have the exact order structure of Q_8")
    non_abelian = False
    for a in mats:
        for b in mats:
            ab = imat_word_mul(a, b)
            ba = imat_word_mul(b, a)
            if imat_key(ab) not in mat_keys:
                raise CertError("TRAP_5: Q_8 matrix set is not closed under multiplication")
            if ab != ba:
                non_abelian = True
    if not non_abelian:
        raise CertError("TRAP_5: group is abelian, cannot be Q_8")
    if k_gen != 4 or k_cayley != 4:
        raise CertError(f"TRAP_5: expected k_gen=4, k_cayley=4; got ({k_gen}, {k_cayley})")


def _verify_trap_6(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT" or claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("TRAP_6 must carry CERTIFIED_EXACT + E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "TRAP_6")

    ma = parse_rmat(_req_key(w, "M_a", "TRAP_6.witness"), 2, 2, "TRAP_6.M_a")
    mb = parse_rmat(_req_key(w, "M_b", "TRAP_6.witness"), 2, 2, "TRAP_6.M_b")
    sg_size = _req_int(_req_key(w, "semigroup_size", "TRAP_6.witness"), "TRAP_6.semigroup_size")
    b_lam = parse_rmat(_req_key(w, "B_lambda", "TRAP_6.witness"), 2, 2, "TRAP_6.B_lambda")
    b_inv = parse_rmat(_req_key(w, "B_lambda_inv", "TRAP_6.witness"), 2, 2, "TRAP_6.B_lambda_inv")
    z_conj = _req_key(w, "Z_conjugated", "TRAP_6.witness")
    added_bits = _req_int(
        _req_key(w, "added_bits_per_step", "TRAP_6.witness"),
        "TRAP_6.added_bits_per_step",
    )

    if ma != [[(1, 1), (1, 3)], [(0, 1), (0, 1)]] or mb != [[(0, 1), (0, 1)], [(3, 1), (1, 1)]]:
        raise CertError("TRAP_6: M_a / M_b do not match canonical singular rational pair")
    if det_rat(ma) != (0, 1) or rank_rat(ma) != 1 or det_rat(mb) != (0, 1) or rank_rat(mb) != 1:
        raise CertError("TRAP_6: M_a and M_b must be singular rank-1 matrices")

    # Semigroup closure (without identity) under word-order product
    sg_closure = closure_word_order(
        [ma, mb], word_mul_fn=rmat_word_mul, key_fn=rmat_key, identity=None, max_size=16
    )
    if len(sg_closure) != 2 or sg_size != 2:
        raise CertError(f"TRAP_6: expected semigroup_size=2, got witness={sg_size}, true={len(sg_closure)}")

    # Verify naive denominator clearing blowup: (3 M_a)^2 = 3 * (3 M_a) != (3 M_a)
    three_ma = rmat_scale((3, 1), ma)
    if rmat_mul(three_ma, three_ma) != rmat_scale((3, 1), three_ma):
        raise CertError("Internal TRAP_6 scaling blowup check failed")

    i2 = rmat_eye(2)
    if rmat_mul(b_lam, b_inv) != i2 or rmat_mul(b_inv, b_lam) != i2:
        raise CertError("TRAP_6: B_lambda * B_lambda_inv != I_2")

    # Verify Z^2 + M_a Z^2 + M_b Z^2 <= B_lambda Z^2
    if not rmat_is_integral(b_inv):
        raise CertError("TRAP_6: Z^2 is not contained in B_lambda Z^2 (B_lambda_inv not integral)")
    if not rmat_is_integral(rmat_mul(b_inv, ma)) or not rmat_is_integral(rmat_mul(b_inv, mb)):
        raise CertError("TRAP_6: M_sigma Z^2 is not contained in B_lambda Z^2")

    if not _is_dict(z_conj) or set(z_conj.keys()) != {"a", "b"}:
        raise CertError("TRAP_6.Z_conjugated must have exact keys {'a', 'b'}")
    za_w = parse_imat(z_conj["a"], 2, 2, "TRAP_6.Z_conjugated.a")
    zb_w = parse_imat(z_conj["b"], 2, 2, "TRAP_6.Z_conjugated.b")

    za_true = rmat_to_imat(rmat_mul(rmat_mul(b_inv, ma), b_lam), "TRAP_6.B_inv M_a B")
    zb_true = rmat_to_imat(rmat_mul(rmat_mul(b_inv, mb), b_lam), "TRAP_6.B_inv M_b B")
    if za_w != za_true or zb_w != zb_true:
        raise CertError("TRAP_6: Z_conjugated does not match B_lambda_inv M_sigma B_lambda")
    if za_true != [[1, 1], [0, 0]] or zb_true != [[0, 0], [1, 1]]:
        raise CertError("TRAP_6: conjugated integer matrices do not equal canonical U_2 matrices")
    if added_bits != 0:
        raise CertError(f"TRAP_6: added_bits_per_step must be 0, got {added_bits}")


def _verify_trap_7(claim: Dict[str, Any]) -> None:
    if claim["verdict"] not in ("CERTIFIED_EXACT", "FALSIFIED_COUNTEREXAMPLE"):
        raise CertError("TRAP_7 verdict must be CERTIFIED_EXACT or FALSIFIED_COUNTEREXAMPLE")
    if claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("TRAP_7 must carry E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "TRAP_7")

    a0 = parse_rat(_req_key(w, "a_0", "TRAP_7.witness"), "TRAP_7.a_0")
    b0 = parse_rat(_req_key(w, "b_0", "TRAP_7.witness"), "TRAP_7.b_0")
    a1 = parse_rat(_req_key(w, "a_1", "TRAP_7.witness"), "TRAP_7.a_1")
    b1 = parse_rat(_req_key(w, "b_1", "TRAP_7.witness"), "TRAP_7.b_1")
    h0 = parse_rat(_req_key(w, "h0", "TRAP_7.witness"), "TRAP_7.h0")
    rho = parse_rat(_req_key(w, "spectral_radius_abs", "TRAP_7.witness"), "TRAP_7.spectral_radius_abs")
    tested = _req_int(
        _req_key(w, "tested_strings_len_1_to_9", "TRAP_7.witness"),
        "TRAP_7.tested_strings_len_1_to_9",
    )
    passed = _req_int(
        _req_key(w, "passed_strings_len_1_to_9", "TRAP_7.witness"),
        "TRAP_7.passed_strings_len_1_to_9",
    )
    falsifier = _req_str(_req_key(w, "shortest_falsifier", "TRAP_7.witness"), "TRAP_7.shortest_falsifier")
    falsifier_len = _req_int(
        _req_key(w, "falsifier_length", "TRAP_7.witness"), "TRAP_7.falsifier_length"
    )
    h_final = parse_rat(_req_key(w, "falsifier_h_final", "TRAP_7.witness"), "TRAP_7.falsifier_h_final")
    exp_out = _req_int(
        _req_key(w, "expected_parity_output", "TRAP_7.witness"),
        "TRAP_7.expected_parity_output",
    )
    act_out = _req_int(
        _req_key(w, "actual_rnn_output", "TRAP_7.witness"),
        "TRAP_7.actual_rnn_output",
    )

    if a0 != (4, 5) or b0 != (0, 1) or a1 != (-4, 5) or b1 != (-1, 8) or h0 != (1, 1):
        raise CertError("TRAP_7: affine RNN parameters do not match canonical impostor")
    true_rho = rat_abs(a0) if rat_le(rat_abs(a1), rat_abs(a0)) else rat_abs(a1)
    if rho != true_rho or not rat_lt(true_rho, (1, 1)):
        raise CertError("TRAP_7: spectral_radius_abs mismatch or not strictly contractive")

    # Exhaustive BFS simulation over all binary words of length 1..10
    # State tuple: (word, h_val, parity_even_target) where empty word has h0 = 1 > 0 -> target 1
    total_1_to_9 = 0
    passed_1_to_9 = 0
    len10_falsifiers: List[Tuple[str, Rat, int, int]] = []

    level: List[Tuple[str, Rat, int]] = [("", h0, 1)]
    for length in range(1, 11):
        next_level: List[Tuple[str, Rat, int]] = []
        for word, h_prev, even_flag in level:
            # Symbol '0'
            h_zero = rat_add(rat_mul(a0, h_prev), b0)
            w_zero = word + "0"
            t_zero = even_flag
            next_level.append((w_zero, h_zero, t_zero))
            # Symbol '1'
            h_one = rat_add(rat_mul(a1, h_prev), b1)
            w_one = word + "1"
            t_one = 1 - even_flag
            next_level.append((w_one, h_one, t_one))

        for w_cur, h_cur, target in next_level:
            yhat = 1 if h_cur[0] > 0 else 0
            if length <= 9:
                total_1_to_9 += 1
                if yhat == target:
                    passed_1_to_9 += 1
            else:
                if yhat != target:
                    len10_falsifiers.append((w_cur, h_cur, target, yhat))
        level = next_level

    if total_1_to_9 != 1022 or passed_1_to_9 != 1022:
        raise CertError("Internal TRAP_7 length 1..9 exhaustive check failed")
    if tested != 1022 or passed != 1022:
        raise CertError(f"TRAP_7: expected 1022/1022 on lengths 1..9, got {passed}/{tested}")

    if len(len10_falsifiers) != 1:
        raise CertError("Internal TRAP_7 unique length-10 falsifier check failed")
    true_w, true_h, true_exp, true_act = len10_falsifiers[0]
    if (
        true_w != "1000000001"
        or falsifier != true_w
        or falsifier_len != 10
        or len(falsifier) != falsifier_len
        or h_final != true_h
        or true_h != (-66297, 78125000)
        or exp_out != true_exp
        or act_out != true_act
        or exp_out == act_out
    ):
        raise CertError("TRAP_7: shortest falsifier witness mismatch")


def _s5_bisector(x: int, y: int) -> int:
    """Exact degree-5 De Moivre imaginary-part polynomial Im((X + iY)^5)."""
    x2 = x * x
    y2 = y * y
    return 5 * (x2 * x2) * y - 10 * x2 * (y2 * y) + (y2 * y2 * y)


def _verify_trap_8(claim: Dict[str, Any]) -> None:
    if claim["verdict"] not in ("CERTIFIED_EXACT", "FALSIFIED_COUNTEREXAMPLE"):
        raise CertError("TRAP_8 verdict must be CERTIFIED_EXACT or FALSIFIED_COUNTEREXAMPLE")
    if claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("TRAP_8 must carry E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "TRAP_8")

    u1 = parse_ivec(_req_key(w, "u1", "TRAP_8.witness"), 3, "TRAP_8.u1")
    u2 = parse_ivec(_req_key(w, "u2", "TRAP_8.witness"), 3, "TRAP_8.u2")
    u2_ns = _req_int(_req_key(w, "u2_norm_sq", "TRAP_8.witness"), "TRAP_8.u2_norm_sq")
    r_scaled = parse_imat(
        _req_key(w, "R_bf16_scaled_7261", "TRAP_8.witness"),
        3,
        3,
        "TRAP_8.R_bf16_scaled_7261",
    )
    t_star = _req_int(_req_key(w, "T_star", "TRAP_8.witness"), "TRAP_8.T_star")
    x_251 = _req_int(_req_key(w, "X_251", "TRAP_8.witness"), "TRAP_8.X_251")
    y_251 = _req_int(_req_key(w, "Y_251", "TRAP_8.witness"), "TRAP_8.Y_251")
    s5_251 = _req_int(_req_key(w, "S5_251", "TRAP_8.witness"), "TRAP_8.S5_251")
    x_252 = _req_int(_req_key(w, "X_252", "TRAP_8.witness"), "TRAP_8.X_252")
    y_252 = _req_int(_req_key(w, "Y_252", "TRAP_8.witness"), "TRAP_8.Y_252")
    s5_252 = _req_int(_req_key(w, "S5_252", "TRAP_8.witness"), "TRAP_8.S5_252")
    rev_t = _req_int(
        _req_key(w, "reversed_order_T_star", "TRAP_8.witness"),
        "TRAP_8.reversed_order_T_star",
    )
    rev_s5 = _req_int(_req_key(w, "reversed_S5_1", "TRAP_8.witness"), "TRAP_8.reversed_S5_1")

    if u1 != [0, 1, 0] or u2 != [-50, 69, 0]:
        raise CertError("TRAP_8: u1 / u2 do not match canonical bf16 Householder normals")
    true_u2_ns = u2[0] * u2[0] + u2[1] * u2[1] + u2[2] * u2[2]
    if true_u2_ns != 7261 or u2_ns != 7261:
        raise CertError("TRAP_8: u2_norm_sq must equal 7261")

    # Verify bfloat16 (p=8) bit-mantissa representability of quantized normal (-150/256, 207/256, 0)
    bf16_u2 = [rat(-150, 256), rat(207, 256), (0, 1)]
    if not all(is_exact_bf16(c) for c in bf16_u2):
        raise CertError("Internal TRAP_8 bf16 mantissa check failed")
    if householder_rat(bf16_u2) != householder_rat([(c, 1) for c in u2]):
        raise CertError("Internal TRAP_8 scale-invariant bf16 normal check failed")

    h_u1 = householder_rat([(c, 1) for c in u1])
    h_u2 = householder_rat([(c, 1) for c in u2])
    r_bf16 = rmat_mul(h_u2, h_u1)
    i3_rat = rmat_eye(3)
    if rmat_mul(rmat_transpose(r_bf16), r_bf16) != i3_rat or det_rat(r_bf16) != (1, 1):
        raise CertError("TRAP_8: R_bf16 is not in SO(3, Q)")

    true_r_scaled = rmat_to_imat(rmat_scale((7261, 1), r_bf16), "TRAP_8.7261*R_bf16")
    if r_scaled != true_r_scaled or true_r_scaled != [[2261, -6900, 0], [6900, 2261, 0], [0, 0, 7261]]:
        raise CertError("TRAP_8: R_bf16_scaled_7261 mismatch")

    # Pure-integer trajectory (X_T, Y_T, Z_T)^T = (7261 R_bf16)^T (1, 0, 0)^T for T=1..252
    vec = [1, 0, 0]
    norm_sq_pow = 1
    for step in range(1, 253):
        vec = imat_vec_mul(true_r_scaled, vec)
        norm_sq_pow *= 7261 * 7261
        if vec[2] != 0 or (vec[0] * vec[0] + vec[1] * vec[1]) != norm_sq_pow:
            raise CertError(f"TRAP_8: norm preservation violated at T={step}")
        s5_val = _s5_bisector(vec[0], vec[1])
        if step <= 251:
            if s5_val >= 0:
                raise CertError(f"TRAP_8: premature Voronoi exit at T={step}")
            if step == 251:
                if x_251 != vec[0] or y_251 != vec[1] or s5_251 != s5_val or s5_251 >= 0:
                    raise CertError("TRAP_8: T=251 state or S5_251 witness mismatch")
        else:
            if s5_val <= 0:
                raise CertError("TRAP_8: S5_252 failed to cross > 0 at T=252")
            if t_star != 252 or x_252 != vec[0] or y_252 != vec[1] or s5_252 != s5_val:
                raise CertError("TRAP_8: T*=252 state or S5_252 witness mismatch")

    # Reversed reflection order H(u1) H(u2) exits immediately at T = 1
    r_rev_scaled = rmat_to_imat(rmat_scale((7261, 1), rmat_mul(h_u1, h_u2)), "TRAP_8.rev")
    rev_vec1 = imat_vec_mul(r_rev_scaled, [1, 0, 0])
    true_rev_s5 = _s5_bisector(rev_vec1[0], rev_vec1[1])
    if rev_t != 1 or true_rev_s5 <= 0 or rev_s5 != true_rev_s5:
        raise CertError("TRAP_8: reversed reflection order T*=1 witness mismatch")


def _verify_trap_9(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT":
        raise CertError("TRAP_9 top-level verdict must be CERTIFIED_EXACT")
    if claim["complexity_regime"] not in ("E1_UNCONDITIONAL", "E3_BUDGET_GUARDED"):
        raise CertError("TRAP_9 top-level complexity_regime invalid")
    w = _req_key(claim, "witness", "TRAP_9")

    # --- Part A: Involutory Jordan growth at spectral radius 1 ---
    pa = _req_key(w, "part_a", "TRAP_9.witness")
    ma = parse_imat(_req_key(pa, "M_a", "TRAP_9.part_a"), 3, 3, "TRAP_9.part_a.M_a")
    mb = parse_imat(_req_key(pa, "M_b", "TRAP_9.part_a"), 3, 3, "TRAP_9.part_a.M_b")
    prod_ab = parse_imat(
        _req_key(pa, "product_Ma_Mb", "TRAP_9.part_a"),
        3,
        3,
        "TRAP_9.part_a.product_Ma_Mb",
    )
    mp_prod = parse_poly_q(
        _req_key(pa, "min_poly_product", "TRAP_9.part_a"),
        "TRAP_9.part_a.min_poly_product",
        require_monic=True,
    )
    strip_pa = parse_poly_q(
        _req_key(pa, "stripped_min_poly", "TRAP_9.part_a"),
        "TRAP_9.part_a.stripped_min_poly",
        require_monic=True,
    )
    gcd_deg_pa = _req_int(_req_key(pa, "gcd_deg", "TRAP_9.part_a"), "TRAP_9.part_a.gcd_deg")
    fin_pa = _req_bool(_req_key(pa, "is_finite", "TRAP_9.part_a"), "TRAP_9.part_a.is_finite")

    i3 = imat_eye(3)
    if imat_mul(ma, ma) != i3 or imat_mul(mb, mb) != i3 or ma == i3 or mb == i3:
        raise CertError("TRAP_9.part_a: M_a, M_b must be non-trivial involutions")
    if prod_ab != imat_mul(ma, mb):
        raise CertError("TRAP_9.part_a: product_Ma_Mb != M_a @ M_b")
    true_mp_pa = min_poly_rat(imat_to_rmat(prod_ab))
    true_strip_pa, v0_pa = poly_zero_strip(true_mp_pa)
    true_gcd_pa = poly_gcd_monic(true_strip_pa, poly_deriv(true_strip_pa))
    if (
        mp_prod != true_mp_pa
        or true_mp_pa != [(1, 1), (-2, 1), (1, 1)]
        or v0_pa != 0
        or strip_pa != true_strip_pa
        or gcd_deg_pa != poly_deg(true_gcd_pa)
        or gcd_deg_pa < 1
        or fin_pa is not False
    ):
        raise CertError("TRAP_9.part_a: minimal polynomial / Jordan non-finiteness check failed")

    # Confirm unbounded linear growth of powers of product_Ma_Mb
    p_cur = i3
    seen_01: Set[int] = set()
    for _ in range(1, 10):
        p_cur = imat_mul(p_cur, prod_ab)
        seen_01.add(p_cur[0][1])
    if len(seen_01) != 9:
        raise CertError("TRAP_9.part_a: product_Ma_Mb failed to exhibit unbounded growth")

    # --- Part B: Nilpotent generator N with mu_N(lambda) = lambda^3 ---
    pb = _req_key(w, "part_b", "TRAP_9.witness")
    mat_n = parse_imat(_req_key(pb, "N", "TRAP_9.part_b"), 3, 3, "TRAP_9.part_b.N")
    mp_n = parse_poly_q(
        _req_key(pb, "min_poly_N", "TRAP_9.part_b"),
        "TRAP_9.part_b.min_poly_N",
        require_monic=True,
    )
    v0_w = _req_int(
        _req_key(pb, "zero_multiplicity", "TRAP_9.part_b"),
        "TRAP_9.part_b.zero_multiplicity",
    )
    strip_pb = parse_poly_q(
        _req_key(pb, "stripped_min_poly", "TRAP_9.part_b"),
        "TRAP_9.part_b.stripped_min_poly",
        require_monic=True,
    )
    gcd_deg_pb = _req_int(_req_key(pb, "gcd_deg", "TRAP_9.part_b"), "TRAP_9.part_b.gcd_deg")
    sg_size_pb = _req_int(
        _req_key(pb, "semigroup_size", "TRAP_9.part_b"),
        "TRAP_9.part_b.semigroup_size",
    )
    fin_pb = _req_bool(_req_key(pb, "is_finite", "TRAP_9.part_b"), "TRAP_9.part_b.is_finite")

    z3 = imat_zeros(3, 3)
    n2 = imat_mul(mat_n, mat_n)
    n3 = imat_mul(n2, mat_n)
    if mat_n == z3 or n2 == z3 or n3 != z3:
        raise CertError("TRAP_9.part_b: N must satisfy N^2 != 0 and N^3 == 0")
    true_mp_pb = min_poly_rat(imat_to_rmat(mat_n))
    true_strip_pb, true_v0_pb = poly_zero_strip(true_mp_pb)
    true_gcd_pb = poly_gcd_monic(true_strip_pb, poly_deriv(true_strip_pb))

    sg_n = closure_word_order([mat_n], imat_word_mul, imat_key, identity=None, max_size=16)
    mon_n = closure_word_order([mat_n], imat_word_mul, imat_key, identity=i3, max_size=16)
    if (
        mp_n != true_mp_pb
        or true_mp_pb != [(0, 1), (0, 1), (0, 1), (1, 1)]
        or v0_w != true_v0_pb
        or true_v0_pb != 3
        or strip_pb != true_strip_pb
        or true_strip_pb != [(1, 1)]
        or gcd_deg_pb != poly_deg(true_gcd_pb)
        or gcd_deg_pb != 0
        or sg_size_pb not in (len(sg_n), len(mon_n))
        or fin_pb is not True
    ):
        raise CertError("TRAP_9.part_b: full zero-stripping nilpotent finiteness check failed")

    # --- Part C: Length-9 M_3(Z) mortality & budget-guarded infinite query ---
    pc = _req_key(w, "part_c", "TRAP_9.witness")
    mat_x = parse_imat(_req_key(pc, "X", "TRAP_9.part_c"), 3, 3, "TRAP_9.part_c.X")
    mat_y = parse_imat(_req_key(pc, "Y", "TRAP_9.part_c"), 3, 3, "TRAP_9.part_c.Y")
    mortal_word = _req_str(_req_key(pc, "mortal_word", "TRAP_9.part_c"), "TRAP_9.part_c.mortal_word")
    mortal_len = _req_int(
        _req_key(pc, "mortal_length", "TRAP_9.part_c"),
        "TRAP_9.part_c.mortal_length",
    )
    no_zero_len = _req_int(
        _req_key(pc, "no_zero_up_to_len", "TRAP_9.part_c"),
        "TRAP_9.part_c.no_zero_up_to_len",
    )
    bc_verdict = _req_str(
        _req_key(pc, "budget_capped_infinite_pair_verdict", "TRAP_9.part_c"),
        "TRAP_9.part_c.budget_capped_infinite_pair_verdict",
    )
    bc_regime = _req_str(
        _req_key(pc, "budget_capped_regime", "TRAP_9.part_c"),
        "TRAP_9.part_c.budget_capped_regime",
    )

    if mat_x != [[0, -1, 0], [-1, 0, 1], [1, 0, 0]] or mat_y != [
        [-1, -1, 0],
        [1, -1, -1],
        [-1, 1, 1],
    ]:
        raise CertError("TRAP_9.part_c: X / Y matrices mismatch canonical mortality pair")
    if imat_mul(imat_mul(mat_x, mat_x), mat_x) == z3 or imat_mul(imat_mul(mat_y, mat_y), mat_y) == z3:
        raise CertError("TRAP_9.part_c: X and Y must both be non-nilpotent")
    if no_zero_len != 8 or mortal_len != 9 or len(mortal_word) != 9:
        raise CertError("TRAP_9.part_c: expected no_zero_up_to_len=8 and mortal_length=9")
    if any(ch not in ("X", "Y") for ch in mortal_word):
        raise CertError("TRAP_9.part_c: mortal_word must use alphabet {'X', 'Y'}")

    # Exhaustively verify all 2^1 + ... + 2^8 = 510 non-empty words up to length 8 are non-zero
    gen_map = {"X": mat_x, "Y": mat_y}
    cur_products: List[IntMat] = [i3]
    checked_words = 0
    for _ in range(1, no_zero_len + 1):
        nxt_products: List[IntMat] = []
        for prev_m in cur_products:
            for sym in ("X", "Y"):
                prod_m = imat_word_mul(prev_m, gen_map[sym])
                checked_words += 1
                if prod_m == z3:
                    raise CertError("TRAP_9.part_c: zero matrix reached at length <= 8")
                nxt_products.append(prod_m)
        cur_products = nxt_products
    if checked_words != 510:
        raise CertError("Internal TRAP_9.part_c word count check failed")

    # Evaluate mortal_word under canonical word-order product
    acc_m = i3
    for ch in mortal_word:
        acc_m = imat_word_mul(acc_m, gen_map[ch])
    if acc_m != z3:
        raise CertError(f"TRAP_9.part_c: mortal_word {mortal_word!r} does not multiply to 0_3x3")

    if bc_verdict != "OPEN_BUDGET_EXCEEDED" or bc_regime != "E3_BUDGET_GUARDED":
        raise CertError(
            "TRAP_9.part_c: budget-capped unbounded mortality query must carry "
            "OPEN_BUDGET_EXCEEDED + E3_BUDGET_GUARDED"
        )


# ---------------------------------------------------------------------------
# Wave 1 First-Principles Engines: Totient, Cyclotomic, Hilbert Symbols,
# Invariant Gram Nullity, Transformation Monoids & Solvable Derived Series
# ---------------------------------------------------------------------------


def euler_phi(n: int) -> int:
    if n < 1:
        raise CertError("euler_phi requires n >= 1")
    return sum(1 for k in range(1, n + 1) if gcd(k, n) == 1)


def p_adic_val_int(n: int, p: int) -> int:
    if n == 0 or not _is_prime(p):
        raise CertError("p_adic_val_int requires non-zero n and prime p")
    m = abs(n)
    v = 0
    while m % p == 0:
        m //= p
        v += 1
    return v


def p_adic_val_rat(q: Rat, p: int) -> int:
    if q[0] == 0:
        raise CertError("Zero has infinite p-adic valuation")
    return p_adic_val_int(q[0], p) - p_adic_val_int(q[1], p)


_CYCLO_CACHE: Dict[int, PolyQ] = {}


def cyclotomic_poly(n: int) -> PolyQ:
    if n < 1:
        raise CertError("cyclotomic_poly requires n >= 1")
    cached = _CYCLO_CACHE.get(n)
    if cached is not None:
        return list(cached)
    # x^n - 1
    xn_minus_1: PolyQ = [(-1, 1)] + [(0, 1) for _ in range(n - 1)] + [(1, 1)]
    cur = xn_minus_1
    for d in range(1, n):
        if n % d == 0:
            phi_d = cyclotomic_poly(d)
            quot, rem = poly_divmod(cur, phi_d)
            if len(rem) != 0:
                raise CertError("Internal cyclotomic polynomial exact division failed")
            cur = poly_monic(quot)
    _CYCLO_CACHE[n] = list(cur)
    return cur


def passes_single_matrix_finiteness_gate(mat: RatMat) -> bool:
    """Certify single-matrix finiteness: full zero-stripped min_poly is squarefree & cyclotomic."""
    d = len(mat)
    mu = min_poly_rat(mat)
    tilde_mu, _ = poly_zero_strip(mu)
    if len(tilde_mu) == 1:
        return True
    g = poly_gcd_monic(tilde_mu, poly_deriv(tilde_mu))
    if poly_deg(g) != 0:
        return False
    rem_poly = tilde_mu
    # Bound n where euler_phi(n) <= d (for d <= 8, n <= 60 suffices; generally 6*(d+2)^2)
    max_n = max(60, 6 * (d + 2) * (d + 2))
    for n in range(1, max_n + 1):
        if euler_phi(n) <= d:
            phi_n = cyclotomic_poly(n)
            if len(phi_n) <= len(rem_poly):
                q_div, r_div = poly_divmod(rem_poly, phi_n)
                if len(r_div) == 0:
                    rem_poly = poly_monic(q_div)
                    if len(rem_poly) == 1:
                        return True
    return len(rem_poly) == 1


def legendre_symbol(a: int, p: int) -> int:
    if p <= 2 or not _is_prime(p):
        raise CertError("legendre_symbol requires an odd prime p")
    r = a % p
    if r == 0:
        raise CertError("legendre_symbol called on multiple of p")
    val = pow(r, (p - 1) // 2, p)
    if val == 1:
        return 1
    if val == p - 1:
        return -1
    raise CertError("Internal Euler criterion failure")


def hilbert_symbol_p(a: Rat, b: Rat, p: int) -> int:
    """Exact p-adic Hilbert symbol (a, b)_p in {+1, -1} over Q_p (Serre Ch. III Thm 1)."""
    if a[0] == 0 or b[0] == 0:
        raise CertError("Hilbert symbol requires non-zero rationals")
    if not _is_prime(p):
        raise CertError(f"Hilbert symbol requires prime p, got {p}")
    # Clear denominators up to squares: a * den(a)^2 = num(a) * den(a) in Z \ {0}
    ia = a[0] * a[1]
    ib = b[0] * b[1]
    alpha = 0
    while ia % p == 0:
        ia //= p
        alpha += 1
    beta = 0
    while ib % p == 0:
        ib //= p
        beta += 1
    u = ia
    v = ib

    if p == 2:
        eps_u = ((u % 4) - 1) // 2
        eps_v = ((v % 4) - 1) // 2
        om_u = (((u % 8) * (u % 8) - 1) // 8) & 1
        om_v = (((v % 8) * (v % 8) - 1) // 8) & 1
        exp_mod2 = (eps_u * eps_v + alpha * om_v + beta * om_u) & 1
        return -1 if exp_mod2 == 1 else 1

    sign_exp = (alpha * beta * ((p - 1) // 2)) & 1
    res = -1 if sign_exp == 1 else 1
    if (beta & 1) == 1:
        res *= legendre_symbol(u, p)
    if (alpha & 1) == 1:
        res *= legendre_symbol(v, p)
    return res


def hasse_witt_diag(diag_entries: Sequence[Rat], p: int) -> int:
    """Serre Hasse-Witt invariant prod_{0 <= i < j < n} (d_i, d_j)_p in {+1, -1}."""
    if len(diag_entries) == 0:
        raise CertError("Empty diagonal in hasse_witt_diag")
    for idx, d in enumerate(diag_entries):
        if d[0] == 0:
            raise CertError(f"Zero diagonal entry at {idx} in hasse_witt_diag")
    acc = 1
    n = len(diag_entries)
    for i in range(n):
        for j in range(i + 1, n):
            acc *= hilbert_symbol_p(diag_entries[i], diag_entries[j], p)
    return acc


def rvec_dot(u: Sequence[Rat], v: Sequence[Rat]) -> Rat:
    acc: Rat = (0, 1)
    for x, y in zip(u, v):
        acc = rat_add(acc, rat_mul(x, y))
    return acc


def rmat_vec_mul(mat: RatMat, vec: Sequence[Rat]) -> List[Rat]:
    if len(mat[0]) != len(vec):
        raise CertError("Incompatible dimensions in rmat_vec_mul")
    return [rvec_dot(row, vec) for row in mat]


def rmat_trace(mat: RatMat) -> Rat:
    acc: Rat = (0, 1)
    for i in range(len(mat)):
        acc = rat_add(acc, mat[i][i])
    return acc


def metric_householder_rat(g_mat: RatMat, u: Sequence[Rat]) -> Tuple[RatMat, RatMat]:
    """Return (H_G(u), P_G(u)) for G-symmetric metric reflection & projection."""
    d = len(u)
    gu = rmat_vec_mul(g_mat, u)
    denom = rvec_dot(u, gu)
    if denom[0] == 0:
        raise CertError("Isotropic vector u^T G u == 0 in metric_householder_rat")
    # row vector u^T G = (G u)^T since G is symmetric
    ut_g = rmat_mul([[x for x in u]], g_mat)[0]
    i_d = rmat_eye(d)
    h_g = rmat_eye(d)
    p_g = rmat_eye(d)
    two_inv = rat_div((2, 1), denom)
    one_inv = rat_div((1, 1), denom)
    for i in range(d):
        for j in range(d):
            outer_ij = rat_mul(u[i], ut_g[j])
            h_g[i][j] = rat_sub(i_d[i][j], rat_mul(two_inv, outer_ij))
            p_g[i][j] = rat_sub(i_d[i][j], rat_mul(one_inv, outer_ij))
    return (h_g, p_g)


def sym_invariant_nullity(generators: Sequence[RatMat]) -> int:
    """Compute exact Q-dimension of {X in Sym_d(Q) : M^T X M == X for all M in generators}."""
    if len(generators) == 0:
        raise CertError("sym_invariant_nullity requires at least one generator")
    d = len(generators[0])
    basis: List[RatMat] = []
    for r in range(d):
        for c in range(r, d):
            b_mat = rmat_zeros(d, d)
            b_mat[r][c] = (1, 1)
            b_mat[c][r] = (1, 1)
            basis.append(b_mat)
    num_vars = len(basis)
    rows: RatMat = []
    for gen in generators:
        gen_t = rmat_transpose(gen)
        images = [rmat_sub(rmat_mul(gen_t, rmat_mul(b_mat, gen)), b_mat) for b_mat in basis]
        for i in range(d):
            for j in range(i, d):
                rows.append([images[col][i][j] for col in range(num_vars)])
    return num_vars - rank_rat(rows)


def _indexed_group_is_solvable(
    elements: Set[int],
    mul_table: Sequence[Sequence[int]],
    identity_idx: int,
) -> bool:
    """First-principles derived-series commutator test on a finite subgroup."""
    if len(elements) <= 1:
        return True
    # Precompute inverses inside subgroup
    inv_map: Dict[int, int] = {}
    for x in elements:
        found = -1
        for y in elements:
            if mul_table[x][y] == identity_idx and mul_table[y][x] == identity_idx:
                found = y
                break
        if found == -1:
            raise CertError("Subgroup check failed: element lacks inverse in H_e")
        inv_map[x] = found

    cur_sub = set(elements)
    while len(cur_sub) > 1:
        comm_gens: Set[int] = {identity_idx}
        for x in cur_sub:
            ix = inv_map[x]
            for y in cur_sub:
                iy = inv_map[y]
                comm = mul_table[mul_table[ix][iy]][mul_table[x][y]]
                comm_gens.add(comm)
        # Subgroup closure of commutators
        derived: Set[int] = set(comm_gens)
        q: deque = deque(comm_gens)
        while q:
            u = q.popleft()
            for g in comm_gens:
                for p_idx in (mul_table[u][g], mul_table[g][u]):
                    if p_idx not in derived:
                        derived.add(p_idx)
                        q.append(p_idx)
        if len(derived) == len(cur_sub):
            return False
        cur_sub = derived
    return True


def parse_transform_gens(
    raw: Any, num_states: int, ctx: str
) -> Dict[str, Tuple[int, ...]]:
    if not _is_dict(raw) or len(raw) == 0:
        raise CertError(f"{ctx}: expected non-empty generator_transforms dict")
    if num_states < 1:
        raise CertError(f"{ctx}: num_states must be >= 1")
    out: Dict[str, Tuple[int, ...]] = {}
    for sym, tf_raw in raw.items():
        s_key = _req_str(sym, f"{ctx}.key")
        vec = parse_ivec(tf_raw, num_states, f"{ctx}[{s_key!r}]")
        for q_val in vec:
            if q_val < 0 or q_val >= num_states:
                raise CertError(
                    f"{ctx}[{s_key!r}]: target state {q_val} outside 0..{num_states - 1}"
                )
        out[s_key] = tuple(vec)
    return out


def analyze_transformation_monoid(
    num_states: int,
    gen_map: Dict[str, Tuple[int, ...]],
    max_size: int = 260,
) -> Dict[str, Any]:
    """Generate syntactic monoid under right-action word-order & compute all Green/KR invariants."""
    id_tf = tuple(range(num_states))
    elems: List[Tuple[int, ...]] = [id_tf]
    idx_of: Dict[Tuple[int, ...], int] = {id_tf: 0}
    queue: deque = deque([id_tf])
    gens = list(gen_map.values())

    while queue:
        cur = queue.popleft()
        for g in gens:
            # Right-action word order: (q . cur) . g = g[cur[q]]
            nxt = tuple(g[cur[q]] for q in range(num_states))
            if nxt not in idx_of:
                if len(elems) >= max_size:
                    raise CertError(f"Transformation monoid exceeded max_size={max_size}")
                idx_of[nxt] = len(elems)
                elems.append(nxt)
                queue.append(nxt)

    n = len(elems)
    mul: List[List[int]] = [
        [idx_of[tuple(elems[j][elems[i][q]] for q in range(num_states))] for j in range(n)]
        for i in range(n)
    ]

    r_sets: List[FrozenSet[int]] = [frozenset(mul[i][m] for m in range(n)) for i in range(n)]
    l_sets: List[FrozenSet[int]] = [frozenset(mul[m][i] for m in range(n)) for i in range(n)]
    j_sets: List[FrozenSet[int]] = [
        frozenset().union(*(l_sets[r] for r in r_sets[i])) for i in range(n)
    ]

    r_groups: Dict[FrozenSet[int], Set[int]] = {}
    l_groups: Dict[FrozenSet[int], Set[int]] = {}
    h_groups: Dict[Tuple[FrozenSet[int], FrozenSet[int]], Set[int]] = {}
    j_groups: Dict[FrozenSet[int], Set[int]] = {}
    idempotents: Set[int] = set()

    for i in range(n):
        r_groups.setdefault(r_sets[i], set()).add(i)
        l_groups.setdefault(l_sets[i], set()).add(i)
        h_groups.setdefault((r_sets[i], l_sets[i]), set()).add(i)
        j_groups.setdefault(j_sets[i], set()).add(i)
        if mul[i][i] == i:
            idempotents.add(i)

    # Green's D-class (= J-class for finite monoids) eggbox grid partition check
    eggbox_dims: List[Tuple[int, int, int]] = []
    for d_elems in j_groups.values():
        d_r_keys = {r_sets[x] for x in d_elems}
        d_l_keys = {l_sets[x] for x in d_elems}
        r_d = len(d_r_keys)
        l_d = len(d_l_keys)
        h_sizes = {len(h_groups.get((rk, lk), set())) for rk in d_r_keys for lk in d_l_keys}
        if len(h_sizes) != 1 or 0 in h_sizes:
            raise CertError("Internal Green's D-class uniform H-class eggbox invariant failed")
        h_d = next(iter(h_sizes))
        if r_d * l_d * h_d != len(d_elems):
            raise CertError("Internal Green's D-class cardinality r_D * l_D * h_D != |D|")
        eggbox_dims.append((r_d, l_d, h_d))

    if (
        sum(r_d for r_d, _, _ in eggbox_dims) != len(r_groups)
        or sum(l_d for _, l_d, _ in eggbox_dims) != len(l_groups)
        or sum(r_d * l_d for r_d, l_d, _ in eggbox_dims) != len(h_groups)
        or sum(r_d * l_d * h_d for r_d, l_d, h_d in eggbox_dims) != n
    ):
        raise CertError("Internal Green's global eggbox partition sum check failed")

    # Precompute unique idempotent omega power x^omega in <x> for every element
    omega: List[int] = [0 for _ in range(n)]
    for i in range(n):
        p_cur = i
        found_om = -1
        for _ in range(n + 1):
            if mul[p_cur][p_cur] == p_cur:
                found_om = p_cur
                break
            p_cur = mul[p_cur][i]
        if found_om == -1:
            raise CertError("Internal omega power computation failed")
        omega[i] = found_om

    is_r_trivial = len(r_groups) == n
    is_aperiodic = len(h_groups) == n
    r_omega_by_idem = is_aperiodic and all(len(cls & idempotents) <= 1 for cls in r_groups.values())
    r_omega_by_eq = all(
        mul[omega[mul[x][omega[y]]]][x] == omega[mul[x][omega[y]]]
        for x in range(n)
        for y in range(n)
    )
    if r_omega_by_idem != r_omega_by_eq:
        raise CertError("Internal R^omega algebraic equivalence sanity check failed")

    # Solvability: every maximal subgroup H_e (for e in E(M)) is solvable
    is_solvable = True
    max_subgroup_order = 1
    for e in idempotents:
        h_e = h_groups[(r_sets[e], l_sets[e])]
        if len(h_e) > max_subgroup_order:
            max_subgroup_order = len(h_e)
        if not _indexed_group_is_solvable(h_e, mul, e):
            is_solvable = False

    reachable_images = {frozenset(tf) for tf in elems}

    return {
        "monoid_size": n,
        "reachable_images_count": len(reachable_images),
        "num_r_classes": len(r_groups),
        "num_l_classes": len(l_groups),
        "num_h_classes": len(h_groups),
        "num_j_classes": len(j_groups),
        "num_idempotents": len(idempotents),
        "is_r_trivial": is_r_trivial,
        "is_r_omega": r_omega_by_idem,
        "is_aperiodic": is_aperiodic,
        "is_solvable": is_solvable,
        "max_subgroup_order": max_subgroup_order,
    }


def _analyze_finite_matrix_group(
    generators: Sequence[Any],
    word_mul_fn: Callable[[Any, Any], Any],
    key_fn: Callable[[Any], Any],
    identity: Any,
    max_size: int = 260,
) -> Dict[str, Any]:
    elems = closure_word_order(
        generators, word_mul_fn=word_mul_fn, key_fn=key_fn, identity=identity, max_size=max_size
    )
    n = len(elems)
    idx_of = {key_fn(e): i for i, e in enumerate(elems)}
    id_idx = idx_of[key_fn(identity)]
    mul = [
        [idx_of[key_fn(word_mul_fn(elems[i], elems[j]))] for j in range(n)]
        for i in range(n)
    ]
    orders: Counter = Counter()
    for i in range(n):
        cur = i
        ord_i = 1
        while cur != id_idx:
            cur = mul[cur][i]
            ord_i += 1
            if ord_i > n + 1:
                raise CertError("Finite matrix closure is not a group (element not periodic to I)")
        orders[ord_i] += 1

    solvable = _indexed_group_is_solvable(set(range(n)), mul, id_idx)
    # Also compute first commutator subgroup [G, G] size
    inv_map = {}
    for x in range(n):
        for y in range(n):
            if mul[x][y] == id_idx and mul[y][x] == id_idx:
                inv_map[x] = y
                break
    comm_gens = {
        mul[mul[inv_map[x]][inv_map[y]]][mul[x][y]]
        for x in range(n)
        for y in range(n)
    }
    derived = set(comm_gens)
    dq: deque = deque(comm_gens)
    while dq:
        u = dq.popleft()
        for g in comm_gens:
            for p_idx in (mul[u][g], mul[g][u]):
                if p_idx not in derived:
                    derived.add(p_idx)
                    dq.append(p_idx)

    return {
        "size": n,
        "orders": dict(orders),
        "is_solvable": solvable,
        "derived_size": len(derived),
        "elements": elems,
    }


def _in_ab_bba_star(word: str) -> bool:
    if any(ch not in ("a", "b") for ch in word):
        return False
    ln = len(word)
    dp = [False for _ in range(ln + 1)]
    dp[0] = True
    for i in range(1, ln + 1):
        if i >= 2 and word[i - 2 : i] == "ab" and dp[i - 2]:
            dp[i] = True
        if i >= 3 and word[i - 3 : i] == "bba" and dp[i - 3]:
            dp[i] = True
    return dp[ln]


def _is_valid_dyck_2_k(word: str, k: int, require_empty_end: bool = True) -> bool:
    stack: List[str] = []
    match = {")": "(", "]": "["}
    for ch in word:
        if ch in ("(", "["):
            if len(stack) >= k:
                return False
            stack.append(ch)
        elif ch in (")", "]"):
            if len(stack) == 0 or stack[-1] != match[ch]:
                return False
            stack.pop()
        else:
            return False
    return (len(stack) == 0) if require_empty_end else True


def _dyck_2_k_exhaustive_counts(k: int, max_len: int = 6) -> Tuple[int, int, int]:
    """Return (total_words, complete_balanced_count, valid_prefix_count) for length 0..max_len."""
    alpha = ("(", ")", "[", "]")
    match = {")": "(", "]": "["}
    # State is Optional[Tuple[str, ...]] where None = dead sink
    cur_states: List[Optional[Tuple[str, ...]]] = [()]
    total = 0
    complete_cnt = 0
    prefix_cnt = 0
    for length in range(0, max_len + 1):
        total += len(cur_states)
        for st in cur_states:
            if st is not None:
                prefix_cnt += 1
                if len(st) == 0:
                    complete_cnt += 1
        if length < max_len:
            nxt_states: List[Optional[Tuple[str, ...]]] = []
            for st in cur_states:
                for ch in alpha:
                    if st is None:
                        nxt_states.append(None)
                    elif ch in ("(", "["):
                        nxt_states.append(None if len(st) >= k else (st + (ch,)))
                    else:
                        if len(st) == 0 or st[-1] != match[ch]:
                            nxt_states.append(None)
                        else:
                            nxt_states.append(st[:-1])
            cur_states = nxt_states
    return (total, complete_cnt, prefix_cnt)


def _dyck_depth1_multisets(word: str) -> Tuple[Counter, Counter]:
    d1 = 0
    d2 = 0
    incl: Counter = Counter()
    excl: Counter = Counter()
    for ch in word:
        excl[(ch, d1, d2)] += 1
        if ch == "(":
            d1 += 1
        elif ch == ")":
            d1 -= 1
        elif ch == "[":
            d2 += 1
        elif ch == "]":
            d2 -= 1
        else:
            raise CertError(f"Invalid Dyck symbol {ch!r}")
        incl[(ch, d1, d2)] += 1
    return (incl, excl)


def _enumerate_b4_signed_perms() -> List[IntMat]:
    out: List[IntMat] = []
    for perm in itertools.permutations(range(4)):
        for mask in range(16):
            mat = imat_zeros(4, 4)
            for col in range(4):
                sign = -1 if ((mask >> col) & 1) == 1 else 1
                mat[perm[col]][col] = sign
            out.append(mat)
    return out


# ---------------------------------------------------------------------------
# Wave 1 Research Track Verifiers (A1, A2, B1, B2, C1, C2, C3, D1, D2)
# ---------------------------------------------------------------------------


def _verify_exact_matrix_order(mat: RatMat, order_n: int, ctx: str) -> None:
    d = len(mat)
    eye = rmat_eye(d)
    if det_rat(mat) == (0, 1):
        raise CertError(f"{ctx}: matrix is singular")
    cur = eye
    for step in range(1, order_n + 1):
        cur = rmat_mul(cur, mat)
        if step < order_n and cur == eye:
            raise CertError(f"{ctx}: matrix has smaller order {step} < {order_n}")
    if cur != eye:
        raise CertError(f"{ctx}: M^{order_n} != I_{d}")


def _verify_a1(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT" or claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("A1 must carry CERTIFIED_EXACT + E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "A1")

    gl2_orders = parse_ivec(_req_key(w, "gl2_q_finite_orders", "A1"), 5, "A1.gl2_q_finite_orders")
    if gl2_orders != [1, 2, 3, 4, 6]:
        raise CertError("A1.gl2_q_finite_orders must equal [1, 2, 3, 4, 6]")

    gl2_wit = _req_key(w, "gl2_q_order_witnesses", "A1")
    if not _is_dict(gl2_wit) or set(gl2_wit.keys()) != {"1", "2", "3", "4", "6"}:
        raise CertError("A1.gl2_q_order_witnesses must have keys {'1','2','3','4','6'}")
    for k_str in ("1", "2", "3", "4", "6"):
        m_q = parse_rmat(gl2_wit[k_str], 2, 2, f"A1.gl2_wit[{k_str}]", allow_int=True)
        _verify_exact_matrix_order(m_q, int(k_str), f"A1.gl2_wit[{k_str}]")

    cyclo_obs = _req_key(w, "cyclotomic_degree_obstructions", "A1")
    if not _is_dict(cyclo_obs):
        raise CertError("A1.cyclotomic_degree_obstructions must be a dict")
    req_obs = {"5": 4, "7": 6, "8": 4, "9": 6, "10": 4, "12": 4}
    for k_str, expected_phi in req_obs.items():
        if k_str not in cyclo_obs:
            raise CertError(f"A1.cyclotomic_degree_obstructions missing key {k_str!r}")
        val = _req_int(cyclo_obs[k_str], f"A1.cyclo[{k_str}]")
        true_phi = euler_phi(int(k_str))
        if val != true_phi or true_phi != expected_phi or true_phi <= 2:
            raise CertError(f"A1: Euler totient obstruction mismatch at n={k_str}")

    so2_orders = parse_ivec(_req_key(w, "so2_q_finite_orders", "A1"), 3, "A1.so2_q_finite_orders")
    if so2_orders != [1, 2, 4]:
        raise CertError("A1.so2_q_finite_orders must equal [1, 2, 4]")
    so2_wit = _req_key(w, "so2_q_order_witnesses", "A1")
    if not _is_dict(so2_wit) or set(so2_wit.keys()) != {"1", "2", "4"}:
        raise CertError("A1.so2_q_order_witnesses must have keys {'1','2','4'}")
    i2 = rmat_eye(2)
    for k_str in ("1", "2", "4"):
        m_so = parse_rmat(so2_wit[k_str], 2, 2, f"A1.so2_wit[{k_str}]", allow_int=True)
        if rmat_mul(rmat_transpose(m_so), m_so) != i2 or det_rat(m_so) != (1, 1):
            raise CertError(f"A1.so2_wit[{k_str}] is not in SO(2, Q)")
        _verify_exact_matrix_order(m_so, int(k_str), f"A1.so2_wit[{k_str}]")

    gram_obs = _req_key(w, "so2_q_order3_gram_obstruction", "A1")
    c3 = parse_rmat(_req_key(gram_obs, "C3_matrix", "A1.gram_obs"), 2, 2, "A1.C3", allow_int=True)
    g_inv = parse_rmat(
        _req_key(gram_obs, "invariant_gram", "A1.gram_obs"), 2, 2, "A1.G", allow_int=True
    )
    det_g_w = parse_rat(_req_key(gram_obs, "det_gram", "A1.gram_obs"), "A1.det_gram", allow_int=True)
    v3_w = _req_int(_req_key(gram_obs, "v3_det", "A1.gram_obs"), "A1.v3_det")

    _verify_exact_matrix_order(c3, 3, "A1.C3_matrix")
    if rmat_transpose(g_inv) != g_inv or g_inv[0][0][0] <= 0:
        raise CertError("A1.invariant_gram must be symmetric positive definite")
    true_det_g = det_rat(g_inv)
    if true_det_g[0] <= 0 or det_g_w != true_det_g:
        raise CertError("A1.det_gram mismatch")
    if rmat_mul(rmat_transpose(c3), rmat_mul(g_inv, c3)) != g_inv:
        raise CertError("A1: C3^T G C3 != G")
    if sym_invariant_nullity([c3]) != 1:
        raise CertError("A1: C3-invariant Sym_2 space must have dimension 1")
    true_v3 = p_adic_val_rat(true_det_g, 3)
    if v3_w != true_v3 or (true_v3 % 2) != 1:
        raise CertError("A1: v_3(det G) must be odd")

    p_demo = _req_key(w, "primitives_demo", "A1")
    uhat = _req_key(p_demo, "uhat_leftmost_vs_rightmost", "A1.primitives_demo")
    scores_raw = _req_key(uhat, "scores", "A1.uhat")
    values_raw = _req_key(uhat, "values", "A1.uhat")
    if not _is_list(scores_raw) or not _is_list(values_raw) or len(scores_raw) != len(values_raw) or len(scores_raw) < 2:
        raise CertError("A1.uhat scores/values must be equal-length lists of length >= 2")
    scores = [parse_rat(s, f"A1.scores[{i}]", allow_int=True) for i, s in enumerate(scores_raw)]
    values = [parse_rat(v, f"A1.values[{i}]", allow_int=True) for i, v in enumerate(values_raw)]
    left_w = parse_rat(_req_key(uhat, "leftmost", "A1.uhat"), "A1.leftmost", allow_int=True)
    right_w = parse_rat(_req_key(uhat, "rightmost", "A1.uhat"), "A1.rightmost", allow_int=True)

    max_sc = scores[0]
    for sc in scores[1:]:
        if rat_lt(max_sc, sc):
            max_sc = sc
    tie_indices = [idx for idx, sc in enumerate(scores) if sc == max_sc]
    if values[tie_indices[0]] != left_w or values[tie_indices[-1]] != right_w or left_w == right_w:
        raise CertError("A1.uhat leftmost vs rightmost tie-breaking mismatch")

    m_chk = _req_key(p_demo, "metric_reflection_check", "A1.primitives_demo")
    g_m = parse_rmat(_req_key(m_chk, "G", "A1.metric"), 2, 2, "A1.metric.G", allow_int=True)
    u_m = parse_rvec(_req_key(m_chk, "u", "A1.metric"), 2, "A1.metric.u", allow_int=True)
    hg_w = parse_rmat(_req_key(m_chk, "H_G", "A1.metric"), 2, 2, "A1.metric.H_G", allow_int=True)
    pg_w = parse_rmat(_req_key(m_chk, "P_G", "A1.metric"), 2, 2, "A1.metric.P_G", allow_int=True)

    hg_true, pg_true = metric_householder_rat(g_m, u_m)
    gp = rmat_mul(g_m, pg_w)
    if (
        hg_w != hg_true
        or pg_w != pg_true
        or rmat_mul(hg_w, hg_w) != i2
        or rmat_mul(rmat_transpose(hg_w), rmat_mul(g_m, hg_w)) != g_m
        or rmat_mul(pg_w, pg_w) != pg_w
        or rmat_transpose(gp) != gp
    ):
        raise CertError("A1.metric_reflection_check algebraic identities failed")


def _verify_a2(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT" or claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("A2 must carry CERTIFIED_EXACT + E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "A2")

    p1 = _req_key(w, "part_1_separable_prefix_max", "A2")
    u2_traces = _req_key(p1, "u2_traces", "A2.part_1")
    if not _is_list(u2_traces) or len(u2_traces) < 8:
        raise CertError("A2.u2_traces must contain >= 8 entries")

    # Determine consistent position convention: (base=1, default=0), (base=1, default=-1), or (base=0, default=-1)
    valid_convs = [(1, 0), (1, -1), (0, -1)]
    seen_outputs: Set[int] = set()
    for idx, tr_item in enumerate(u2_traces):
        if not _is_dict(tr_item):
            raise CertError(f"A2.u2_traces[{idx}] must be a dict")
        wd = _req_str(_req_key(tr_item, "word", f"A2.u2[{idx}]"), f"A2.u2[{idx}].word", non_empty=False)
        la = _req_int(_req_key(tr_item, "last_a", f"A2.u2[{idx}]"), f"A2.u2[{idx}].last_a")
        lb = _req_int(_req_key(tr_item, "last_b", f"A2.u2[{idx}]"), f"A2.u2[{idx}].last_b")
        pred = _req_int(_req_key(tr_item, "pred_ends_a", f"A2.u2[{idx}]"), f"A2.u2[{idx}].pred_ends_a")
        ex = _req_int(_req_key(tr_item, "exact_u2", f"A2.u2[{idx}]"), f"A2.u2[{idx}].exact_u2")

        still_ok = []
        for base, dflt in valid_convs:
            exp_la = max([pos + base for pos, ch in enumerate(wd) if ch == "a"] + [dflt])
            exp_lb = max([pos + base for pos, ch in enumerate(wd) if ch == "b"] + [dflt])
            if la == exp_la and lb == exp_lb:
                still_ok.append((base, dflt))
        valid_convs = still_ok
        if len(valid_convs) == 0:
            raise CertError(f"A2.u2_traces[{idx}]: last_a / last_b mismatch on {wd!r}")

        ab_only = [ch for ch in wd if ch in ("a", "b")]
        true_u2 = 1 if (len(ab_only) > 0 and ab_only[-1] == "a") else 0
        if pred != (1 if la > lb else 0) or ex != true_u2 or pred != ex:
            raise CertError(f"A2.u2_traces[{idx}]: pred_ends_a / exact_u2 mismatch on {wd!r}")
        seen_outputs.add(ex)
    if seen_outputs != {0, 1}:
        raise CertError("A2.u2_traces must exercise both 0 and 1 outputs")

    ab_bba = _req_key(p1, "ab_bba_star_exhaustive_len_le_9", "A2.part_1")
    tot_w = _req_int(_req_key(ab_bba, "total_words", "A2.ab_bba"), "A2.ab_bba.total_words")
    acc_w = _req_int(_req_key(ab_bba, "accepted_count", "A2.ab_bba"), "A2.ab_bba.accepted_count")
    mis_w = _req_int(_req_key(ab_bba, "mismatches", "A2.ab_bba"), "A2.ab_bba.mismatches")
    le6_raw = _req_key(ab_bba, "accepted_words_len_le_6", "A2.ab_bba")
    if not _is_list(le6_raw):
        raise CertError("A2.accepted_words_len_le_6 must be a list")
    le6_list = [_req_str(x, f"A2.le6[{i}]", non_empty=False) for i, x in enumerate(le6_raw)]

    true_tot = 0
    true_acc = 0
    true_le6: Set[str] = set()
    for length in range(0, 10):
        for mask in range(1 << length):
            wd = "".join("a" if ((mask >> (length - 1 - b)) & 1) == 0 else "b" for b in range(length))
            true_tot += 1
            if _in_ab_bba_star(wd):
                true_acc += 1
                if length <= 6:
                    true_le6.add(wd)
    if (
        tot_w != 1023
        or true_tot != 1023
        or acc_w != true_acc
        or mis_w != 0
        or len(set(le6_list)) != len(le6_list)
        or set(le6_list) != true_le6
    ):
        raise CertError("A2.ab_bba_star_exhaustive_len_le_9 verification failed")

    unary = _req_key(p1, "unary_eventual_affinity", "A2.part_1")
    t0 = _req_int(_req_key(unary, "threshold_T0", "A2.unary"), "A2.unary.T0")
    alpha_u = _req_int(_req_key(unary, "alpha", "A2.unary"), "A2.unary.alpha")
    beta_u = _req_int(_req_key(unary, "beta", "A2.unary"), "A2.unary.beta")
    u_vals = parse_ivec(
        _req_key(unary, "unary_values_T1_to_20", "A2.unary"), 20, "A2.unary_values_T1_to_20"
    )
    pm_pair = parse_ivec(
        _req_key(unary, "parity_mismatch_pair", "A2.unary"), 2, "A2.parity_mismatch_pair"
    )
    if t0 < 1 or t0 > 19:
        raise CertError("A2.unary.threshold_T0 must lie in 1..19")
    for idx_i in range(t0, 21):
        if u_vals[idx_i - 1] != alpha_u * idx_i + beta_u:
            raise CertError(f"A2.unary eventual affinity violated at i={idx_i}")
    t1, t2 = pm_pair[0], pm_pair[1]
    if not (t0 <= t1 < t2 <= 20) or (t1 % 2) == (t2 % 2):
        raise CertError("A2.unary.parity_mismatch_pair must be in [T0, 20] with opposite parity")
    # Confirm constant sign/threshold across [T0, 20]
    gt0_tail = {u_vals[i - 1] > 0 for i in range(t0, 21)}
    ge0_tail = {u_vals[i - 1] >= 0 for i in range(t0, 21)}
    if len(gt0_tail) != 1 or len(ge0_tail) != 1:
        raise CertError("A2.unary boolean threshold is not constant on [T0, 20]")

    p2 = _req_key(w, "part_2_coupled_tropical_hilbert", "A2")
    primes_p2 = parse_ivec(
        _req_key(p2, "prime_ivt_verified_primes", "A2.part_2"), 4, "A2.prime_ivt_verified_primes"
    )
    if primes_p2 != [2, 3, 5, 7] or not all(_is_prime(p) for p in primes_p2):
        raise CertError("A2.prime_ivt_verified_primes must equal [2, 3, 5, 7]")

    ivt_traces = _req_key(p2, "prime_ivt_sample_traces", "A2.part_2")
    if not _is_list(ivt_traces) or len(ivt_traces) < 4:
        raise CertError("A2.prime_ivt_sample_traces must contain >= 4 sample traces")
    covered_primes: Set[int] = set()
    for idx, tr_obj in enumerate(ivt_traces):
        if not _is_dict(tr_obj):
            raise CertError(f"A2.ivt_trace[{idx}] must be a dict")
        p_val = _req_int(_req_key(tr_obj, "p", f"A2.ivt[{idx}]"), f"A2.ivt[{idx}].p")
        r_val = _req_int(_req_key(tr_obj, "r", f"A2.ivt[{idx}]"), f"A2.ivt[{idx}].r")
        c_raw = _req_key(tr_obj, "prefix_counts", f"A2.ivt[{idx}]")
        s_raw = _req_key(tr_obj, "tropical_scores", f"A2.ivt[{idx}]")
        if not _is_prime(p_val) or not (0 <= r_val < p_val):
            raise CertError(f"A2.ivt[{idx}]: invalid (p={p_val}, r={r_val})")
        if not _is_list(c_raw) or not _is_list(s_raw) or len(c_raw) == 0 or len(c_raw) != len(s_raw):
            raise CertError(f"A2.ivt[{idx}]: prefix_counts / tropical_scores length mismatch")
        c_vec = [_req_int(x, f"A2.ivt[{idx}].c") for x in c_raw]
        s_vec = [_req_int(x, f"A2.ivt[{idx}].s") for x in s_raw]

        # Enforce {0, +1}-step walk from BOS C_0 = 0
        if c_vec[0] not in (0, 1):
            raise CertError(f"A2.ivt[{idx}]: prefix walk must start in {{0, 1}} from C_0=0")
        for step_k in range(1, len(c_vec)):
            if (c_vec[step_k] - c_vec[step_k - 1]) not in (0, 1):
                raise CertError(f"A2.ivt[{idx}]: prefix walk violates {{0, +1}}-step IVT hypothesis")

        for pos_i, c_i in enumerate(c_vec):
            # Recompute max_{0 <= j <= i} -d_H((C_i - r, 0), (p * C_j, 0)) with BOS C_0 = 0
            q0, q1 = c_i - r_val, 0
            candidates: List[int] = []
            for c_j in [0] + c_vec[: pos_i + 1]:
                d0 = q0 - p_val * c_j
                d1 = q1 - 0
                d_h = max(d0, d1) - min(d0, d1)
                candidates.append(-d_h)
            best = max(candidates)
            if s_vec[pos_i] != best:
                raise CertError(f"A2.ivt[{idx}]: tropical score mismatch at step {pos_i}")
            if (c_i % p_val == r_val) and best != 0:
                raise CertError(f"A2.ivt[{idx}]: IVT mod-p hit failed to score 0")
            if (c_i % p_val != r_val) and best > -1:
                raise CertError(f"A2.ivt[{idx}]: IVT mod-p non-hit scored > -1")
        covered_primes.add(p_val)

    if not set(primes_p2).issubset(covered_primes):
        raise CertError("A2.prime_ivt_sample_traces did not cover all verified primes [2,3,5,7]")

    sol_circs = _req_key(p2, "solvable_group_circuits", "A2.part_2")
    req_groups = {"Z_2", "Z_5", "D_4", "Q_8", "A_4", "T_3"}
    if not _is_dict(sol_circs) or set(sol_circs.keys()) != req_groups:
        raise CertError("A2.solvable_group_circuits must cover exact keys Z_2, Z_5, D_4, Q_8, A_4, T_3")
    for g_name in req_groups:
        gc = sol_circs[g_name]
        if not _is_dict(gc):
            raise CertError(f"A2.solvable_group_circuits[{g_name}] must be a dict")
        ml = _req_int(_req_key(gc, "max_length_tested", g_name), f"{g_name}.max_length_tested")
        nw = _req_int(_req_key(gc, "num_words_tested", g_name), f"{g_name}.num_words_tested")
        mm = _req_int(_req_key(gc, "mismatches", g_name), f"{g_name}.mismatches")
        md = _req_int(_req_key(gc, "max_denominator", g_name), f"{g_name}.max_denominator")
        sio = _req_key(gc, "sample_io", g_name)
        if ml < 80 or nw < 1 or mm != 0 or md != 1 or not _is_list(sio) or len(sio) == 0:
            raise CertError(f"A2.solvable_group_circuits[{g_name}] failed exactness/horizon check")
        for s_idx, item in enumerate(sio):
            if not _is_dict(item):
                raise CertError(f"{g_name}.sample_io[{s_idx}] must be a dict")
            w_toks = _req_key(item, "word", f"{g_name}.sample[{s_idx}]")
            if not _is_list(w_toks) or any(not _is_str(tok, non_empty=False) if False else (type(tok) is not str) for tok in w_toks):
                raise CertError(f"{g_name}.sample_io[{s_idx}].word must be list[str]")
            es = _req_int(_req_key(item, "expected_state", f"{g_name}.s"), f"{g_name}.expected_state")
            cs = _req_int(_req_key(item, "circuit_state", f"{g_name}.s"), f"{g_name}.circuit_state")
            if es != cs:
                raise CertError(f"{g_name}.sample_io[{s_idx}]: expected_state != circuit_state")


def _verify_b1(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT" or claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("B1 must carry CERTIFIED_EXACT + E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "B1")

    hol_list = _req_key(w, "holonomy_witnesses", "B1")
    if not _is_list(hol_list) or len(hol_list) < 4:
        raise CertError("B1.holonomy_witnesses must cover U_2, T_3, A_4, A_5")

    expected_sizes = {"U_2": 3, "T_3": 27, "A_4": 12, "A_5": 60}
    seen_targets: Set[str] = set()

    for idx, hw in enumerate(hol_list):
        if not _is_dict(hw):
            raise CertError(f"B1.holonomy_witnesses[{idx}] must be a dict")
        nm = _req_str(_req_key(hw, "name", f"B1.hol[{idx}]"), f"B1.hol[{idx}].name")
        nq = _req_int(_req_key(hw, "num_min_states", nm), f"B1.{nm}.num_min_states")
        alpha = _req_key(hw, "alphabet", nm)
        if not _is_list(alpha) or len(alpha) == 0:
            raise CertError(f"B1.{nm}.alphabet must be non-empty list")
        alpha_strs = [_req_str(a, f"B1.{nm}.alpha") for a in alpha]
        gen_map = parse_transform_gens(_req_key(hw, "generator_transforms", nm), nq, f"B1.{nm}.gens")
        if set(gen_map.keys()) != set(alpha_strs):
            raise CertError(f"B1.{nm}: alphabet keys mismatch generator_transforms")

        info = analyze_transformation_monoid(nq, gen_map, max_size=260)
        ms_w = _req_int(_req_key(hw, "monoid_size", nm), f"B1.{nm}.monoid_size")
        reach_w = _req_int(
            _req_key(hw, "reachable_image_subsets_count", nm), f"B1.{nm}.reachable_images"
        )
        pset_w = _req_int(
            _req_key(hw, "power_set_size_avoided", nm), f"B1.{nm}.power_set_size_avoided"
        )
        nr_w = _req_int(_req_key(hw, "num_r_classes", nm), f"B1.{nm}.num_r")
        nl_w = _req_int(_req_key(hw, "num_l_classes", nm), f"B1.{nm}.num_l")
        nh_w = _req_int(_req_key(hw, "num_h_classes", nm), f"B1.{nm}.num_h")
        nj_w = _req_int(_req_key(hw, "num_j_classes", nm), f"B1.{nm}.num_j")
        ni_w = _req_int(_req_key(hw, "num_idempotents", nm), f"B1.{nm}.num_idem")
        _req_str(_req_key(hw, "tier", nm), f"B1.{nm}.tier")
        casc = _req_key(hw, "cascade_levels", nm)

        if nm in expected_sizes and info["monoid_size"] != expected_sizes[nm]:
            raise CertError(f"B1.{nm}: expected monoid size {expected_sizes[nm]}, got {info['monoid_size']}")
        if (
            ms_w != info["monoid_size"]
            or nr_w != info["num_r_classes"]
            or nl_w != info["num_l_classes"]
            or nh_w != info["num_h_classes"]
            or nj_w != info["num_j_classes"]
            or ni_w != info["num_idempotents"]
        ):
            raise CertError(f"B1.{nm}: Green's class / monoid invariant mismatch")
        if nm == "T_3" and (nr_w, nl_w, nh_w) != (5, 7, 13):
            raise CertError(f"B1.T_3: expected (|R|,|L|,|H|)=(5,7,13), got ({nr_w},{nl_w},{nh_w})")

        if pset_w != (1 << nq):
            raise CertError(f"B1.{nm}: power_set_size_avoided must equal 2^{nq}")
        if not (1 <= reach_w <= info["reachable_images_count"] <= info["monoid_size"]):
            raise CertError(
                f"B1.{nm}: reachable_image_subsets_count={reach_w} violates anti-blowup bound "
                f"<= {info['reachable_images_count']} (< {pset_w})"
            )

        if not _is_list(casc) or len(casc) == 0:
            raise CertError(f"B1.{nm}.cascade_levels must be a non-empty list")
        kinds_seen: Set[str] = set()
        for c_idx, lvl in enumerate(casc):
            if not _is_dict(lvl):
                raise CertError(f"B1.{nm}.cascade[{c_idx}] must be a dict")
            _req_int(_req_key(lvl, "level", nm), f"B1.{nm}.level")
            knd = _req_str(_req_key(lvl, "kind", nm), f"B1.{nm}.kind")
            mgo = _req_int(_req_key(lvl, "max_group_order", nm), f"B1.{nm}.max_group_order")
            tc = _req_int(_req_key(lvl, "tiles_count", nm), f"B1.{nm}.tiles_count")
            if knd not in ("a_flipflop", "solvable_group", "non_solvable_group") or mgo < 1 or tc < 1:
                raise CertError(f"B1.{nm}: invalid cascade level metadata")
            kinds_seen.add(knd)

        if info["is_aperiodic"] and kinds_seen != {"a_flipflop"}:
            raise CertError(f"B1.{nm}: aperiodic cascade cannot use non-trivial group levels")
        if info["is_solvable"] and ("non_solvable_group" in kinds_seen):
            raise CertError(f"B1.{nm}: solvable monoid cascade cannot contain non_solvable_group")
        if (not info["is_solvable"]) and ("non_solvable_group" not in kinds_seen):
            raise CertError(f"B1.{nm}: non-solvable monoid must expose a non_solvable_group level")

        seen_targets.add(nm)

    if not set(expected_sizes.keys()).issubset(seen_targets):
        raise CertError("B1.holonomy_witnesses missing required canonical targets")

    bg = _req_key(w, "budget_guard_witness", "B1")
    bg_target = _req_str(_req_key(bg, "target", "B1.bg"), "B1.bg.target")
    bg_nq = _req_int(_req_key(bg, "num_states", "B1.bg"), "B1.bg.num_states")
    bg_gens = parse_transform_gens(_req_key(bg, "generator_transforms", "B1.bg"), bg_nq, "B1.bg.gens")
    bg_cap = _req_int(_req_key(bg, "budget_cap", "B1.bg"), "B1.bg.budget_cap")
    bg_verdict = _req_str(_req_key(bg, "triggered_verdict", "B1.bg"), "B1.bg.triggered_verdict")
    bg_regime = _req_str(_req_key(bg, "triggered_regime", "B1.bg"), "B1.bg.triggered_regime")

    bg_info = analyze_transformation_monoid(bg_nq, bg_gens, max_size=260)
    if (
        bg_target != "S_5"
        or bg_nq != 5
        or bg_cap != 50
        or bg_info["monoid_size"] != 120
        or bg_info["monoid_size"] <= bg_cap
        or bg_verdict != "OPEN_BUDGET_EXCEEDED"
        or bg_regime != "E3_BUDGET_GUARDED"
    ):
        raise CertError("B1.budget_guard_witness failed S_5 cap=50 epistemic guard verification")


def _verify_b2(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT":
        raise CertError("B2 verdict must be CERTIFIED_EXACT")
    if claim["complexity_regime"] != "E2_CONDITIONAL_TC0_NEQ_NC1":
        raise CertError(
            "B2 top-level complexity_regime must be E2_CONDITIONAL_TC0_NEQ_NC1 "
            "(cannot overclaim Tier 6 TC^0 vs NC^1 barrier as E1_UNCONDITIONAL)"
        )
    w = _req_key(claim, "witness", "B2")

    expected_master = [
        ("U_2", 3),
        ("D_1", 6),
        ("Dyck_2_1", 11),
        ("Dyck_2_2", 60),
        ("M_ab_bba", 26),
        ("M_ab_aabb", 21),
        ("Z_5", 5),
        ("D_4", 8),
        ("Q_8", 8),
        ("A_4", 12),
        ("T_3", 27),
        ("A_5", 60),
        ("S_5", 120),
    ]
    mtable = _req_key(w, "master_table", "B2")
    if not _is_list(mtable) or len(mtable) != len(expected_master):
        raise CertError("B2.master_table must contain the exact 13 canonical monoids")

    for idx, (exp_name, exp_size) in enumerate(expected_master):
        row = mtable[idx]
        if not _is_dict(row):
            raise CertError(f"B2.master_table[{idx}] must be a dict")
        nm = _req_str(_req_key(row, "name", f"B2.row[{idx}]"), f"B2.row[{idx}].name")
        if nm != exp_name:
            raise CertError(f"B2.master_table[{idx}]: expected {exp_name!r}, got {nm!r}")
        ns = _req_int(_req_key(row, "num_states", nm), f"B2.{nm}.num_states")
        gens = parse_transform_gens(_req_key(row, "generator_transforms", nm), ns, f"B2.{nm}.gens")
        info = analyze_transformation_monoid(ns, gens, max_size=260)

        ms_w = _req_int(_req_key(row, "monoid_size", nm), f"B2.{nm}.monoid_size")
        nr_w = _req_int(_req_key(row, "num_r_classes", nm), f"B2.{nm}.num_r_classes")
        nl_w = _req_int(_req_key(row, "num_l_classes", nm), f"B2.{nm}.num_l_classes")
        nh_w = _req_int(_req_key(row, "num_h_classes", nm), f"B2.{nm}.num_h_classes")
        nj_w = _req_int(_req_key(row, "num_j_classes", nm), f"B2.{nm}.num_j_classes")
        ni_w = _req_int(_req_key(row, "num_idempotents", nm), f"B2.{nm}.num_idempotents")
        rtr_w = _req_bool(_req_key(row, "is_r_trivial", nm), f"B2.{nm}.is_r_trivial")
        rom_w = _req_bool(_req_key(row, "is_r_omega", nm), f"B2.{nm}.is_r_omega")
        ap_w = _req_bool(_req_key(row, "is_aperiodic", nm), f"B2.{nm}.is_aperiodic")
        sol_w = _req_bool(_req_key(row, "is_solvable", nm), f"B2.{nm}.is_solvable")
        t_idx = _req_int(_req_key(row, "tier_index", nm), f"B2.{nm}.tier_index")
        _req_str(_req_key(row, "tier_name", nm), f"B2.{nm}.tier_name")
        cbar = _req_str(_req_key(row, "circuit_barrier_regime", nm), f"B2.{nm}.circuit_barrier_regime")

        if (
            info["monoid_size"] != exp_size
            or ms_w != exp_size
            or nr_w != info["num_r_classes"]
            or nl_w != info["num_l_classes"]
            or nh_w != info["num_h_classes"]
            or nj_w != info["num_j_classes"]
            or ni_w != info["num_idempotents"]
            or rtr_w != info["is_r_trivial"]
            or rom_w != info["is_r_omega"]
            or ap_w != info["is_aperiodic"]
            or sol_w != info["is_solvable"]
        ):
            raise CertError(f"B2.{nm}: recomputed syntactic monoid invariants mismatch witness")
        if nm == "T_3" and (nr_w, nl_w, nh_w) != (5, 7, 13):
            raise CertError(f"B2.T_3: expected (|R|,|L|,|H|)=(5,7,13), got ({nr_w},{nl_w},{nh_w})")

        if t_idx < 1 or t_idx > 6:
            raise CertError(f"B2.{nm}: tier_index={t_idx} outside 1..6")
        if (t_idx == 6) != (not info["is_solvable"]):
            raise CertError(f"B2.{nm}: tier_index == 6 iff non-solvable violated")
        if t_idx <= 5 and cbar != "E1_UNCONDITIONAL":
            raise CertError(f"B2.{nm}: Tiers 1..5 must carry E1_UNCONDITIONAL")
        if t_idx == 6 and cbar != "E2_CONDITIONAL_TC0_NEQ_NC1":
            raise CertError(f"B2.{nm}: Tier 6 non-solvable barrier must carry E2_CONDITIONAL_TC0_NEQ_NC1")

    dyck_v = _req_key(w, "dyck_nope_crasp_verification", "B2")
    d21 = _req_key(dyck_v, "dyck_2_1_exhaustive_len_le_6", "B2.dyck")
    d22 = _req_key(dyck_v, "dyck_2_2_exhaustive_len_le_6", "B2.dyck")

    tot21, comp21, pref21 = _dyck_2_k_exhaustive_counts(1, 6)
    tot22, comp22, pref22 = _dyck_2_k_exhaustive_counts(2, 6)
    acc21_w = _req_int(_req_key(d21, "accepted_count", "B2.d21"), "B2.d21.accepted_count")
    acc22_w = _req_int(_req_key(d22, "accepted_count", "B2.d22"), "B2.d22.accepted_count")
    if (
        _req_int(_req_key(d21, "total_words", "B2.d21"), "B2.d21.total") != tot21
        or _req_int(_req_key(d22, "total_words", "B2.d22"), "B2.d22.total") != tot22
        or tot21 != 5461
        or _req_int(_req_key(d21, "mismatches", "B2.d21"), "B2.d21.mis") != 0
        or _req_int(_req_key(d22, "mismatches", "B2.d22"), "B2.d22.mis") != 0
        or (acc21_w, acc22_w) not in ((comp21, comp22), (pref21, pref22))
        or _req_int(_req_key(d21, "counting_depth_final_readout", "B2.d21"), "B2.d21.depth") != 2
        or _req_int(_req_key(d22, "per_step_counting_depth", "B2.d22"), "B2.d22.ps_depth") != 2
        or _req_int(_req_key(d22, "final_readout_counting_depth", "B2.d22"), "B2.d22.fr_depth") != 3
    ):
        raise CertError("B2.dyck_nope_crasp_verification counts or depths mismatch")

    pair_raw = _req_key(d22, "depth2_final_only_indistinguishable_pair", "B2.d22")
    if not _is_list(pair_raw) or len(pair_raw) != 2:
        raise CertError("B2.depth2_final_only_indistinguishable_pair must have 2 strings")
    pw1 = _req_str(pair_raw[0], "B2.pair[0]")
    pw2 = _req_str(pair_raw[1], "B2.pair[1]")
    v1 = _is_valid_dyck_2_k(pw1, 2, require_empty_end=True)
    v2 = _is_valid_dyck_2_k(pw2, 2, require_empty_end=True)
    incl1, excl1 = _dyck_depth1_multisets(pw1)
    incl2, excl2 = _dyck_depth1_multisets(pw2)
    if {pw1, pw2} != {"[()]([])", "([)][(])"} or v1 == v2 or incl1 != incl2 or excl1 != excl2:
        raise CertError("B2: depth-2 indistinguishable Dyck_{2,2} pair check failed")

    parikh = _req_key(w, "parikh_separation_ab_bba", "B2")
    gens_p = _req_key(parikh, "generators", "B2.parikh")
    pmat = parse_imat(_req_key(parikh, "parikh_matrix", "B2.parikh"), 2, 2, "B2.parikh_matrix")
    pdet = _req_int(_req_key(parikh, "parikh_det", "B2.parikh"), "B2.parikh_det")
    acoll = _req_key(parikh, "anagram_collision_pair", "B2.parikh")
    if gens_p != ["ab", "bba"] or pmat != [[1, 1], [1, 2]] or bareiss_det_int(pmat) != 1 or pdet != 1:
        raise CertError("B2.parikh_separation_ab_bba determinant check failed")

    vw = _req_str(_req_key(acoll, "valid_word", "B2.anagram"), "B2.valid_word")
    iw = _req_str(_req_key(acoll, "invalid_word", "B2.anagram"), "B2.invalid_word")
    cab = parse_ivec(_req_key(acoll, "counts_a_b", "B2.anagram"), 2, "B2.counts_a_b")
    v_flag = _req_bool(_req_key(acoll, "valid_in_L", "B2.anagram"), "B2.valid_in_L")
    i_flag = _req_bool(_req_key(acoll, "invalid_in_L", "B2.anagram"), "B2.invalid_in_L")
    if (
        [vw.count("a"), vw.count("b")] != cab
        or [iw.count("a"), iw.count("b")] != cab
        or cab != [2, 3]
        or not _in_ab_bba_star(vw)
        or _in_ab_bba_star(iw)
        or v_flag is not True
        or i_flag is not False
    ):
        raise CertError("B2.parikh anagram collision witness check failed")


def _verify_c1(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT" or claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("C1 must carry CERTIFIED_EXACT + E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "C1")

    cs_list = _req_key(w, "conjugated_semigroups", "C1")
    req_names = {
        "U_2_rat",
        "Dyck_2_1_rat",
        "Dyck_2_2_rat",
        "T_3_rat",
        "A_5_cartan_rat",
        "S_5_cartan_rat",
    }
    if not _is_list(cs_list) or len(cs_list) < 6:
        raise CertError("C1.conjugated_semigroups must contain all 6 canonical targets")

    seen: Set[str] = set()
    for idx, entry in enumerate(cs_list):
        if not _is_dict(entry):
            raise CertError(f"C1.conjugated_semigroups[{idx}] must be a dict")
        nm = _req_str(_req_key(entry, "name", f"C1[{idx}]"), f"C1[{idx}].name")
        dim = _req_int(_req_key(entry, "dim", nm), f"C1.{nm}.dim")
        sg_sz = _req_int(_req_key(entry, "semigroup_size", nm), f"C1.{nm}.semigroup_size")
        is_sing = _req_bool(_req_key(entry, "is_singular", nm), f"C1.{nm}.is_singular")
        gens_q_raw = _req_key(entry, "generators_Q", nm)
        b_lam = parse_rmat(_req_key(entry, "B_lambda", nm), dim, dim, f"C1.{nm}.B_lambda")
        b_inv = parse_rmat(_req_key(entry, "B_lambda_inv", nm), dim, dim, f"C1.{nm}.B_lambda_inv")
        gens_z_raw = _req_key(entry, "generators_Z", nm)
        added_bits = _req_int(_req_key(entry, "added_bits_per_step", nm), f"C1.{nm}.added_bits")

        if dim < 2 or added_bits != 0:
            raise CertError(f"C1.{nm}: invalid dim={dim} or added_bits_per_step={added_bits}")
        id_r = rmat_eye(dim)
        if rmat_mul(b_lam, b_inv) != id_r or rmat_mul(b_inv, b_lam) != id_r:
            raise CertError(f"C1.{nm}: B_lambda * B_lambda_inv != I_{dim}")

        if not _is_dict(gens_q_raw) or not _is_dict(gens_z_raw) or len(gens_q_raw) == 0:
            raise CertError(f"C1.{nm}: generators_Q / generators_Z must be non-empty dicts")
        if set(gens_q_raw.keys()) != set(gens_z_raw.keys()):
            raise CertError(f"C1.{nm}: generators_Q and generators_Z keys mismatch")

        gens_z_list: List[IntMat] = []
        any_singular = False
        for sym in gens_q_raw:
            mq = parse_rmat(gens_q_raw[sym], dim, dim, f"C1.{nm}.Q[{sym}]")
            mz_w = parse_imat(gens_z_raw[sym], dim, dim, f"C1.{nm}.Z[{sym}]")
            if det_rat(mq) == (0, 1):
                any_singular = True
            if not passes_single_matrix_finiteness_gate(mq):
                raise CertError(f"C1.{nm}: generator {sym!r} failed single-matrix finiteness gate")
            conj_r = rmat_mul(rmat_mul(b_inv, mq), b_lam)
            mz_true = rmat_to_imat(conj_r, f"C1.{nm}.conj[{sym}]")
            if mz_true != mz_w:
                raise CertError(f"C1.{nm}: B_inv M_Q B != M_Z for {sym!r}")
            gens_z_list.append(mz_true)

        if is_sing != any_singular:
            raise CertError(f"C1.{nm}: is_singular={is_sing} mismatches generator determinants")

        sg_cl = closure_word_order(gens_z_list, imat_word_mul, imat_key, identity=None, max_size=260)
        mon_cl = closure_word_order(
            gens_z_list, imat_word_mul, imat_key, identity=imat_eye(dim), max_size=260
        )
        if sg_sz not in (len(sg_cl), len(mon_cl)):
            raise CertError(
                f"C1.{nm}: semigroup_size={sg_sz} mismatches closure sizes ({len(sg_cl)}, {len(mon_cl)})"
            )
        seen.add(nm)

    if not req_names.issubset(seen):
        raise CertError("C1: missing canonical conjugated semigroups")


def _verify_c2(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT" or claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("C2 must carry CERTIFIED_EXACT + E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "C2")

    triples = _req_key(w, "staircase_triples", "C2")
    if not _is_dict(triples):
        raise CertError("C2.staircase_triples must be a dict")

    expected_triples = {
        "Z_5": ([2, 4, 5], 5, True),
        "A_5": ([3, 4, 5], 60, False),
        "S_5": ([4, 4, 5], 120, False),
    }
    i5_rat = rmat_eye(5)
    for g_name, (exp_dims, exp_ord, exp_sol) in expected_triples.items():
        tr_item = _req_key(triples, g_name, "C2.staircase_triples")
        dims_w = parse_ivec(_req_key(tr_item, "dims", g_name), 3, f"C2.{g_name}.dims")
        ord_w = _req_int(_req_key(tr_item, "order", g_name), f"C2.{g_name}.order")
        gl4_raw = _req_key(tr_item, "gl4_z_generators", g_name)
        o5_raw = _req_key(tr_item, "o5_q_generators", g_name)
        if dims_w != exp_dims or ord_w != exp_ord or not _is_dict(gl4_raw) or not _is_dict(o5_raw):
            raise CertError(f"C2.{g_name}: invalid staircase metadata")

        gl4_mats = [parse_imat(m, 4, 4, f"C2.{g_name}.gl4[{k}]") for k, m in gl4_raw.items()]
        if len(gl4_mats) == 0 or any(bareiss_det_int(m) not in (-1, 1) for m in gl4_mats):
            raise CertError(f"C2.{g_name}: gl4_z_generators are not unimodular in GL_4(Z)")
        gl4_grp = _analyze_finite_matrix_group(gl4_mats, imat_word_mul, imat_key, imat_eye(4))
        if gl4_grp["size"] != exp_ord or gl4_grp["is_solvable"] != exp_sol:
            raise CertError(f"C2.{g_name}: GL_4(Z) group order/solvability mismatch")

        o5_mats = [
            parse_rmat(m, 5, 5, f"C2.{g_name}.o5[{k}]", allow_int=True) for k, m in o5_raw.items()
        ]
        if len(o5_mats) == 0 or any(rmat_mul(rmat_transpose(m), m) != i5_rat for m in o5_mats):
            raise CertError(f"C2.{g_name}: o5_q_generators are not orthogonal in O(5, Q)")
        o5_grp = _analyze_finite_matrix_group(o5_mats, rmat_word_mul, rmat_key, i5_rat)
        if o5_grp["size"] != exp_ord or o5_grp["is_solvable"] != exp_sol:
            raise CertError(f"C2.{g_name}: O(5, Q) group order/solvability mismatch")

    phi5 = _req_key(w, "phi5_gram_obstruction", "C2")
    c5 = parse_imat(_req_key(phi5, "companion_C5", "C2.phi5"), 4, 4, "C2.companion_C5")
    c5_rat = imat_to_rmat(c5)
    _verify_exact_matrix_order(c5_rat, 5, "C2.companion_C5")
    if min_poly_rat(c5_rat) != [(1, 1), (1, 1), (1, 1), (1, 1), (1, 1)]:
        raise CertError("C2.companion_C5 minimal polynomial must be Phi_5")
    if sym_invariant_nullity([c5_rat]) != 2:
        raise CertError("C2: C5-invariant symmetric space must have dimension 2")

    gbasis_raw = _req_key(phi5, "gram_basis", "C2.phi5")
    if not _is_list(gbasis_raw) or len(gbasis_raw) != 2:
        raise CertError("C2.gram_basis must contain 2 matrices [G_u, G_v]")
    gb0 = parse_rmat(gbasis_raw[0], 4, 4, "C2.gram_basis[0]", allow_int=True)
    gb1 = parse_rmat(gbasis_raw[1], 4, 4, "C2.gram_basis[1]", allow_int=True)
    for b_idx, gb in enumerate((gb0, gb1)):
        if rmat_transpose(gb) != gb or rmat_mul(rmat_transpose(c5_rat), rmat_mul(gb, c5_rat)) != gb:
            raise CertError(f"C2.gram_basis[{b_idx}] is not C5-invariant symmetric")
    flat0 = [e for row in gb0 for e in row]
    flat1 = [e for row in gb1 for e in row]
    if rank_rat([flat0, flat1]) != 2:
        raise CertError("C2.gram_basis matrices are linearly dependent")

    uv_list = _req_key(phi5, "sample_uv_pairs", "C2.phi5")
    if not _is_list(uv_list) or len(uv_list) < 3:
        raise CertError("C2.sample_uv_pairs must contain >= 3 non-zero pairs")
    for s_idx, item in enumerate(uv_list):
        if not _is_dict(item):
            raise CertError(f"C2.sample_uv[{s_idx}] must be a dict")
        u_val = _req_int(_req_key(item, "u", "C2.uv"), "C2.uv.u")
        v_val = _req_int(_req_key(item, "v", "C2.uv"), "C2.uv.v")
        det_w = parse_rat(_req_key(item, "det_G", "C2.uv"), "C2.uv.det_G", allow_int=True)
        form_w = parse_rat(_req_key(item, "formula_val", "C2.uv"), "C2.uv.formula_val", allow_int=True)
        v5_w = _req_int(_req_key(item, "v5_det", "C2.uv"), "C2.uv.v5_det")
        if u_val == 0 and v_val == 0:
            raise CertError("C2.sample_uv_pairs cannot include (0, 0)")

        g_uv = rmat_add(rmat_scale((u_val, 1), gb0), rmat_scale((v_val, 1), gb1))
        true_det = det_rat(g_uv)
        inner_num = 4 * v_val * v_val + 2 * u_val * v_val - u_val * u_val
        inner_rat = rat(inner_num, 4)
        true_formula = rat_mul((5, 1), rat_mul(inner_rat, inner_rat))
        true_v5 = p_adic_val_rat(true_det, 5)
        if (
            true_det != true_formula
            or det_w != true_det
            or form_w != true_formula
            or v5_w != true_v5
            or (true_v5 % 2) != 1
        ):
            raise CertError(f"C2.sample_uv_pairs[{s_idx}] failed det/formula/5-adic check")

    cartan = _req_key(w, "a4_cartan_reflections", "C2")
    ga4 = parse_imat(_req_key(cartan, "G_A4", "C2.cartan"), 4, 4, "C2.G_A4")
    if ga4 != [[2, -1, 0, 0], [-1, 2, -1, 0], [0, -1, 2, -1], [0, 0, -1, 2]]:
        raise CertError("C2.G_A4 does not match canonical A_4 Cartan matrix")
    ga4_rat = imat_to_rmat(ga4)
    refl_raw = _req_key(cartan, "simple_reflections_Z", "C2.cartan")
    if not _is_list(refl_raw) or len(refl_raw) != 4:
        raise CertError("C2.simple_reflections_Z must have 4 matrices")
    refl_mats: List[IntMat] = []
    i4 = imat_eye(4)
    for idx in range(4):
        hi = parse_imat(refl_raw[idx], 4, 4, f"C2.H_{idx + 1}")
        ei = [(1, 1) if j == idx else (0, 1) for j in range(4)]
        hi_true_r, _ = metric_householder_rat(ga4_rat, ei)
        hi_true = rmat_to_imat(hi_true_r, f"C2.H_G(e_{idx + 1})")
        if (
            hi != hi_true
            or imat_mul(hi, hi) != i4
            or bareiss_det_int(hi) != -1
            or imat_mul(imat_transpose(hi), imat_mul(ga4, hi)) != ga4
        ):
            raise CertError(f"C2.simple_reflections_Z[{idx}] failed Cartan reflection check")
        refl_mats.append(hi)

    s5_grp = _analyze_finite_matrix_group(refl_mats, imat_word_mul, imat_key, i4)
    even_cnt = sum(1 for m in s5_grp["elements"] if bareiss_det_int(m) == 1)
    if s5_grp["size"] != 120 or s5_grp["derived_size"] != 60 or even_cnt != 60:
        raise CertError("C2.simple_reflections_Z failed to generate S_5 (120) / A_5 (60)")


def _verify_dic3_relations(
    mat_a: RatMat, mat_x: RatMat, eye: RatMat, ctx: str
) -> None:
    _verify_exact_matrix_order(mat_a, 6, f"{ctx}.a")
    _verify_exact_matrix_order(mat_x, 4, f"{ctx}.x")
    a3 = rmat_mul(rmat_mul(mat_a, mat_a), mat_a)
    x2 = rmat_mul(mat_x, mat_x)
    if a3 != x2 or a3 == eye or rmat_mul(rmat_mul(mat_a, mat_x), mat_a) != mat_x:
        raise CertError(f"{ctx}: Dic_3 defining relations (a^3 == x^2 != I, a x a == x) failed")


def _verify_c3(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT" or claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("C3 must carry CERTIFIED_EXACT + E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "C3")

    # --- Part 1: Dic_3 Hasse-Witt p-adic jump (d_GL_Z = 4 -> d_O_Q = 6, delta = 2) ---
    dic = _req_key(w, "dic3_hasse_witt_jump", "C3")
    if _req_int(_req_key(dic, "order", "C3.dic3"), "C3.dic3.order") != 12:
        raise CertError("C3.dic3.order must be 12")
    gl4_gens = _req_key(dic, "gl4_z_generators", "C3.dic3")
    if not _is_dict(gl4_gens) or set(gl4_gens.keys()) != {"a", "x"}:
        raise CertError("C3.dic3.gl4_z_generators must have exact keys {'a', 'x'}")
    a4 = parse_imat(gl4_gens["a"], 4, 4, "C3.dic3.a4")
    x4 = parse_imat(gl4_gens["x"], 4, 4, "C3.dic3.x4")
    if bareiss_det_int(a4) not in (-1, 1) or bareiss_det_int(x4) not in (-1, 1):
        raise CertError("C3.dic3: a4, x4 must lie in GL_4(Z)")
    a4_r = imat_to_rmat(a4)
    x4_r = imat_to_rmat(x4)
    _verify_dic3_relations(a4_r, x4_r, rmat_eye(4), "C3.dic3.GL4")
    if rmat_mul(rmat_mul(a4_r, a4_r), a4_r) != rmat_scale((-1, 1), rmat_eye(4)):
        raise CertError("C3.dic3: spinor GL_4(Z) representation must satisfy a^3 == -I_4")
    dic4_grp = _analyze_finite_matrix_group([a4, x4], imat_word_mul, imat_key, imat_eye(4))
    if dic4_grp["size"] != 12:
        raise CertError(f"C3.dic3: GL_4(Z) closure has size {dic4_grp['size']}, expected 12")
    if sym_invariant_nullity([a4_r, x4_r]) != 1:
        raise CertError("C3.dic3: Dic_3-invariant Sym_4 space must have unique dimension 1")

    g4 = parse_rmat(_req_key(dic, "invariant_gram_G4", "C3.dic3"), 4, 4, "C3.G4", allow_int=True)
    p4 = parse_rmat(_req_key(dic, "congruence_P4", "C3.dic3"), 4, 4, "C3.P4", allow_int=True)
    diag4 = parse_rvec(_req_key(dic, "diag_d4", "C3.dic3"), 4, "C3.diag_d4", allow_int=True)
    det_d4 = parse_rat(_req_key(dic, "det_diag_d4", "C3.dic3"), "C3.det_diag_d4", allow_int=True)
    det_sq = parse_rat(_req_key(dic, "det_sqrt", "C3.dic3"), "C3.det_sqrt", allow_int=True)

    if (
        rmat_transpose(g4) != g4
        or det_rat(p4) == (0, 1)
        or rmat_mul(rmat_transpose(a4_r), rmat_mul(g4, a4_r)) != g4
        or rmat_mul(rmat_transpose(x4_r), rmat_mul(g4, x4_r)) != g4
    ):
        raise CertError("C3.dic3: G4 invariance or P4 invertibility failed")
    expected_diag_mat = [
        [diag4[i] if i == j else (0, 1) for j in range(4)] for i in range(4)
    ]
    if any(d[0] <= 0 for d in diag4) or rmat_mul(rmat_transpose(p4), rmat_mul(g4, p4)) != expected_diag_mat:
        raise CertError("C3.dic3: P4^T G4 P4 != diag(diag_d4) or not positive definite")

    prod_d4: Rat = (1, 1)
    for d in diag4:
        prod_d4 = rat_mul(prod_d4, d)
    if prod_d4 != det_d4 or rat_mul(det_sq, det_sq) != prod_d4 or det_sq[0] <= 0:
        raise CertError("C3.dic3: det(diag_d4) is not the square of det_sqrt")

    hw4 = _req_key(dic, "hasse_witt_d4", "C3.dic3")
    c2_d4 = hasse_witt_diag(diag4, 2)
    c3_d4 = hasse_witt_diag(diag4, 3)
    i4_diag: List[Rat] = [(1, 1), (1, 1), (1, 1), (1, 1)]
    if (
        c2_d4 != -1
        or c3_d4 != -1
        or _req_int(_req_key(hw4, "p2", "C3.hw4"), "C3.hw4.p2") != -1
        or _req_int(_req_key(hw4, "p3", "C3.hw4"), "C3.hw4.p3") != -1
        or _req_int(_req_key(hw4, "I4_p2", "C3.hw4"), "C3.hw4.I4_p2") != hasse_witt_diag(i4_diag, 2)
        or _req_int(_req_key(hw4, "I4_p3", "C3.hw4"), "C3.hw4.I4_p3") != hasse_witt_diag(i4_diag, 3)
    ):
        raise CertError("C3.dic3: d=4 Hasse-Witt obstruction check failed")

    hw5 = _req_key(dic, "hasse_witt_d5_augmented", "C3.dic3")
    diag5 = parse_rvec(_req_key(hw5, "diag_d5", "C3.hw5"), 5, "C3.diag_d5", allow_int=True)
    if any(d[0] <= 0 for d in diag5):
        raise CertError("C3.dic3: diag_d5 must be strictly positive definite")

    def _is_pos_int_sq(m_sq: int) -> bool:
        if m_sq <= 0:
            return False
        lo, hi = 1, m_sq
        while lo < hi:
            mid = (lo + hi) // 2
            if mid * mid < m_sq:
                lo = mid + 1
            else:
                hi = mid
        return lo * lo == m_sq

    def _is_pos_rat_sq(q_val: Rat) -> bool:
        return q_val[0] > 0 and _is_pos_int_sq(q_val[0]) and _is_pos_int_sq(q_val[1])

    prod_d5: Rat = (1, 1)
    for d in diag5:
        prod_d5 = rat_mul(prod_d5, d)
    prod_d5_head: Rat = (1, 1)
    for d in diag5[:4]:
        prod_d5_head = rat_mul(prod_d5_head, d)
    if not _is_pos_rat_sq(prod_d5) or not _is_pos_rat_sq(rat_mul(prod_d5_head, prod_d4)):
        raise CertError("C3.dic3: diag_d5 must have square determinant and extend diag_d4 class")
    for p_chk in (2, 3, 5, 7):
        if hasse_witt_diag(diag5[:4], p_chk) != hasse_witt_diag(diag4, p_chk):
            raise CertError(f"C3.dic3: diag_d5[:4] not isometric to diag_d4 at p={p_chk}")

    i5_diag: List[Rat] = [(1, 1) for _ in range(5)]
    if (
        hasse_witt_diag(diag5, 2) != -1
        or hasse_witt_diag(diag5, 3) != -1
        or _req_int(_req_key(hw5, "p2", "C3.hw5"), "C3.hw5.p2") != -1
        or _req_int(_req_key(hw5, "p3", "C3.hw5"), "C3.hw5.p3") != -1
        or _req_int(_req_key(hw5, "I5_p2", "C3.hw5"), "C3.hw5.I5_p2") != hasse_witt_diag(i5_diag, 2)
        or _req_int(_req_key(hw5, "I5_p3", "C3.hw5"), "C3.hw5.I5_p3") != hasse_witt_diag(i5_diag, 3)
    ):
        raise CertError("C3.dic3: d=5 Hasse-Witt obstruction check failed")

    l_mat = parse_imat(_req_key(dic, "lagrange_four_square_L", "C3.dic3"), 4, 4, "C3.L")
    if imat_mul(imat_transpose(l_mat), l_mat) != imat_scale(3, imat_eye(4)):
        raise CertError("C3.dic3: L^T L != 3 I_4")

    o6_gens = _req_key(dic, "o6_q_generators", "C3.dic3")
    if not _is_dict(o6_gens) or set(o6_gens.keys()) != {"a", "x"}:
        raise CertError("C3.dic3.o6_q_generators must have exact keys {'a', 'x'}")
    a6 = parse_rmat(o6_gens["a"], 6, 6, "C3.dic3.a6", allow_int=True)
    x6 = parse_rmat(o6_gens["x"], 6, 6, "C3.dic3.x6", allow_int=True)
    i6_rat = rmat_eye(6)
    if rmat_mul(rmat_transpose(a6), a6) != i6_rat or rmat_mul(rmat_transpose(x6), x6) != i6_rat:
        raise CertError("C3.dic3: o6_q_generators are not orthogonal in O(6, Q)")
    _verify_dic3_relations(a6, x6, i6_rat, "C3.dic3.O6Q")
    a6_cubed = rmat_mul(rmat_mul(a6, a6), a6)
    if rmat_trace(a6_cubed) not in ((-6, 1), (-2, 1)):
        raise CertError("C3.dic3: O(6, Q) generators do not lie in the 4D spinor sector")
    dic6_grp = _analyze_finite_matrix_group([a6, x6], rmat_word_mul, rmat_key, i6_rat)
    if dic6_grp["size"] != 12 or dic6_grp["orders"] != dic4_grp["orders"]:
        raise CertError("C3.dic3: O(6, Q) group is not isomorphic to Dic_3 of order 12")

    # Reducible Remak subdirect sector (Dic_3 -> Z_4 x S_3): blocked in O(4, Q), unlocked in O(5, Z)
    red_esc = _req_key(dic, "reducible_subdirect_escape", "C3.dic3")
    red_gl4 = _req_key(red_esc, "reducible_gl4_z_generators", "C3.dic3.red")
    if not _is_dict(red_gl4) or set(red_gl4.keys()) != {"a", "x"}:
        raise CertError("C3.dic3.reducible_gl4_z_generators must have exact keys {'a', 'x'}")
    a4_red = parse_imat(red_gl4["a"], 4, 4, "C3.dic3.red.a")
    x4_red = parse_imat(red_gl4["x"], 4, 4, "C3.dic3.red.x")
    if bareiss_det_int(a4_red) not in (-1, 1) or bareiss_det_int(x4_red) not in (-1, 1):
        raise CertError("C3.dic3.red: generators must lie in GL_4(Z)")
    a4_red_r = imat_to_rmat(a4_red)
    x4_red_r = imat_to_rmat(x4_red)
    _verify_dic3_relations(a4_red_r, x4_red_r, rmat_eye(4), "C3.dic3.red.GL4")
    a4_red_cubed = rmat_mul(rmat_mul(a4_red_r, a4_red_r), a4_red_r)
    if a4_red_cubed == rmat_scale((-1, 1), rmat_eye(4)) or rmat_trace(a4_red_cubed) != (0, 1):
        raise CertError("C3.dic3.red: reducible 2(+)2 representation must have Tr(a^3) == 0 != -4")
    red4_grp = _analyze_finite_matrix_group([a4_red, x4_red], imat_word_mul, imat_key, imat_eye(4))
    if red4_grp["size"] != 12 or red4_grp["orders"] != dic4_grp["orders"]:
        raise CertError("C3.dic3.red: reducible GL_4(Z) group is not Dic_3 of order 12")
    if sym_invariant_nullity([a4_red_r, x4_red_r]) != 2:
        raise CertError("C3.dic3.red: reducible invariant Sym_4 space must have dimension 2")

    red_gbasis_raw = _req_key(red_esc, "reducible_gram_basis", "C3.dic3.red")
    if not _is_list(red_gbasis_raw) or len(red_gbasis_raw) != 2:
        raise CertError("C3.dic3.reducible_gram_basis must contain 2 matrices")
    rgb0 = parse_rmat(red_gbasis_raw[0], 4, 4, "C3.dic3.red.gb[0]", allow_int=True)
    rgb1 = parse_rmat(red_gbasis_raw[1], 4, 4, "C3.dic3.red.gb[1]", allow_int=True)
    for b_idx, rgb in enumerate((rgb0, rgb1)):
        if (
            rmat_transpose(rgb) != rgb
            or rmat_mul(rmat_transpose(a4_red_r), rmat_mul(rgb, a4_red_r)) != rgb
            or rmat_mul(rmat_transpose(x4_red_r), rmat_mul(rgb, x4_red_r)) != rgb
        ):
            raise CertError(f"C3.dic3.reducible_gram_basis[{b_idx}] is not invariant symmetric")
    rflat0 = [e for row in rgb0 for e in row]
    rflat1 = [e for row in rgb1 for e in row]
    if rank_rat([rflat0, rflat1]) != 2:
        raise CertError("C3.dic3.reducible_gram_basis matrices are linearly dependent")

    # Confirm non-degenerate combinations in span(rgb0, rgb1) carry odd 3-adic valuation
    nondeg_checked = 0
    for c1_v, c2_v in ((1, 1), (1, 2), (2, 1), (3, 2)):
        g_comb = rmat_add(rmat_scale((c1_v, 1), rgb0), rmat_scale((c2_v, 1), rgb1))
        d_comb = det_rat(g_comb)
        if d_comb != (0, 1):
            nondeg_checked += 1
            if (p_adic_val_rat(d_comb, 3) % 2) != 1:
                raise CertError("C3.dic3.red: found non-degenerate invariant Gram with even v_3(det)")
    if nondeg_checked == 0:
        raise CertError("C3.dic3.red: reducible_gram_basis produced only singular matrices")

    red_gsamp = parse_rmat(
        _req_key(red_esc, "reducible_sample_gram", "C3.dic3.red"),
        4,
        4,
        "C3.dic3.red.sample_gram",
        allow_int=True,
    )
    red_det_w = parse_rat(
        _req_key(red_esc, "reducible_det_gram", "C3.dic3.red"),
        "C3.dic3.red.det_gram",
        allow_int=True,
    )
    red_v3_w = _req_int(
        _req_key(red_esc, "reducible_v3_det", "C3.dic3.red"), "C3.dic3.red.v3_det"
    )
    rflat_s = [e for row in red_gsamp for e in row]
    true_red_det = det_rat(red_gsamp)
    if (
        rmat_transpose(red_gsamp) != red_gsamp
        or any(red_gsamp[i][i][0] <= 0 for i in range(4))
        or rmat_mul(rmat_transpose(a4_red_r), rmat_mul(red_gsamp, a4_red_r)) != red_gsamp
        or rmat_mul(rmat_transpose(x4_red_r), rmat_mul(red_gsamp, x4_red_r)) != red_gsamp
        or rank_rat([rflat0, rflat1, rflat_s]) != 2
        or true_red_det[0] <= 0
        or red_det_w != true_red_det
    ):
        raise CertError("C3.dic3.red: reducible_sample_gram invariance/determinant check failed")
    true_red_v3 = p_adic_val_rat(true_red_det, 3)
    if red_v3_w != true_red_v3 or (true_red_v3 % 2) != 1:
        raise CertError("C3.dic3.red: reducible_v3_det must be odd")

    o5_z_gens = _req_key(red_esc, "subdirect_o5_z_generators", "C3.dic3.red")
    if not _is_dict(o5_z_gens) or set(o5_z_gens.keys()) != {"a", "x"}:
        raise CertError("C3.dic3.subdirect_o5_z_generators must have exact keys {'a', 'x'}")
    a5_z = parse_imat(o5_z_gens["a"], 5, 5, "C3.dic3.o5z.a")
    x5_z = parse_imat(o5_z_gens["x"], 5, 5, "C3.dic3.o5z.x")
    i5_int = imat_eye(5)
    if imat_mul(imat_transpose(a5_z), a5_z) != i5_int or imat_mul(imat_transpose(x5_z), x5_z) != i5_int:
        raise CertError("C3.dic3.subdirect_o5_z_generators must lie in O(5, Z)")
    _verify_dic3_relations(imat_to_rmat(a5_z), imat_to_rmat(x5_z), rmat_eye(5), "C3.dic3.O5Z")
    dic5_grp = _analyze_finite_matrix_group([a5_z, x5_z], imat_word_mul, imat_key, i5_int)
    if dic5_grp["size"] != 12 or dic5_grp["orders"] != dic4_grp["orders"]:
        raise CertError("C3.dic3.O5Z: subdirect O(5, Z) group is not faithful Dic_3 of order 12")

    dims_jump = _req_key(dic, "dims_glz_vs_oq", "C3.dic3")
    d_or = _req_int(_req_key(dims_jump, "d_O_R", "C3.dims"), "C3.d_O_R")
    d_glz = _req_int(_req_key(dims_jump, "d_GL_Z", "C3.dims"), "C3.d_GL_Z")
    d_oq_glob = _req_int(_req_key(dims_jump, "d_O_Q_global", "C3.dims"), "C3.d_O_Q_global")
    d_oq_spin = _req_int(_req_key(dims_jump, "d_O_Q_spin", "C3.dims"), "C3.d_O_Q_spin")
    del_glob = _req_int(_req_key(dims_jump, "delta_orth_global", "C3.dims"), "C3.delta_orth_global")
    del_spin = _req_int(_req_key(dims_jump, "delta_orth_spin", "C3.dims"), "C3.delta_orth_spin")
    if (
        d_or != 4
        or d_glz != 4
        or d_oq_glob != 5
        or d_oq_spin != 6
        or del_glob != (d_oq_glob - d_glz)
        or del_spin != (d_oq_spin - d_glz)
    ):
        raise CertError("C3.dic3.dims_glz_vs_oq global/spinor jump metadata mismatch")

    # --- Part 2: Binary tetrahedral 2T = SL_2(F_3) in O(4, Q) & GL_4(Z) vs B_4 ---
    bt = _req_key(w, "binary_tetrahedral_2T", "C3")
    if _req_int(_req_key(bt, "order", "C3.2T"), "C3.2T.order") != 24:
        raise CertError("C3.2T.order must be 24")

    o4_gens = _req_key(bt, "o4_q_generators", "C3.2T")
    if not _is_dict(o4_gens) or set(o4_gens.keys()) != {"i", "j", "omega"}:
        raise CertError("C3.2T.o4_q_generators must have keys {'i', 'j', 'omega'}")
    mi = imat_to_rmat(parse_imat(o4_gens["i"], 4, 4, "C3.2T.i"))
    mj = imat_to_rmat(parse_imat(o4_gens["j"], 4, 4, "C3.2T.j"))
    m_om = parse_rmat(o4_gens["omega"], 4, 4, "C3.2T.omega")
    i4_rat = rmat_eye(4)
    for g_nm, g_m in (("i", mi), ("j", mj), ("omega", m_om)):
        if rmat_mul(rmat_transpose(g_m), g_m) != i4_rat:
            raise CertError(f"C3.2T.o4_q_generators[{g_nm}] is not in O(4, Q)")
    _verify_exact_matrix_order(m_om, 3, "C3.2T.omega")
    if rmat_trace(m_om) != (-2, 1):
        raise CertError(f"C3.2T: Tr(M_omega) must equal -2, got {rmat_trace(m_om)}")

    om_norms = _req_key(bt, "omega_householder_normals", "C3.2T")
    if not _is_list(om_norms) or len(om_norms) != 4:
        raise CertError("C3.2T.omega_householder_normals must have 4 normals")
    om_prod = i4_rat
    for n_idx, u_raw in enumerate(om_norms):
        u_v = parse_rvec(u_raw, 4, f"C3.2T.norm[{n_idx}]", allow_int=True)
        om_prod = rmat_mul(om_prod, householder_rat(u_v))
    if om_prod != m_om:
        raise CertError("C3.2T: H(u_1)H(u_2)H(u_3)H(u_4) != M_omega")

    expected_2t_orders = {1: 1, 2: 1, 3: 8, 4: 6, 6: 8}
    bt_o4_grp = _analyze_finite_matrix_group([mi, mj, m_om], rmat_word_mul, rmat_key, i4_rat)
    if bt_o4_grp["size"] != 24 or bt_o4_grp["orders"] != expected_2t_orders:
        raise CertError("C3.2T: O(4, Q) generators do not form 2T = SL_2(F_3) of order 24")

    z4_gens = _req_key(bt, "gl4_z_generators", "C3.2T")
    if not _is_dict(z4_gens) or set(z4_gens.keys()) != {"i", "j", "omega_Z"}:
        raise CertError("C3.2T.gl4_z_generators must have keys {'i', 'j', 'omega_Z'}")
    zi = parse_imat(z4_gens["i"], 4, 4, "C3.2T.zi")
    zj = parse_imat(z4_gens["j"], 4, 4, "C3.2T.zj")
    zom = parse_imat(z4_gens["omega_Z"], 4, 4, "C3.2T.omega_Z")
    if any(bareiss_det_int(m) not in (-1, 1) for m in (zi, zj, zom)):
        raise CertError("C3.2T.gl4_z_generators are not in GL_4(Z)")
    bt_z4_grp = _analyze_finite_matrix_group([zi, zj, zom], imat_word_mul, imat_key, imat_eye(4))
    if bt_z4_grp["size"] != 24 or bt_z4_grp["orders"] != expected_2t_orders:
        raise CertError("C3.2T: GL_4(Z) generators do not form 2T = SL_2(F_3) of order 24")

    b4_traces_raw = _req_key(bt, "b4_order3_trace_set", "C3.2T")
    if not _is_list(b4_traces_raw):
        raise CertError("C3.2T.b4_order3_trace_set must be a list")
    b4_traces_w = {_req_int(t, "C3.2T.b4_trace") for t in b4_traces_raw}
    b4_all = _enumerate_b4_signed_perms()
    if len(b4_all) != 384:
        raise CertError("Internal B_4 enumeration size check failed")
    i4_int = imat_eye(4)
    true_b4_ord3_traces: Set[int] = set()
    for g_b4 in b4_all:
        if g_b4 != i4_int and imat_mul(imat_mul(g_b4, g_b4), g_b4) == i4_int:
            true_b4_ord3_traces.add(sum(g_b4[k][k] for k in range(4)))
    if true_b4_ord3_traces != {1} or b4_traces_w != true_b4_ord3_traces or (-2 in true_b4_ord3_traces):
        raise CertError("C3.2T: B_4 = O(4, Z) order-3 trace obstruction verification failed")

    # --- Part 3: Singular projection unimodular split ---
    psplit = _req_key(w, "projection_unimodular_split", "C3")
    u_unit = parse_rvec(_req_key(psplit, "unit_norm_u", "C3.psplit"), 2, "C3.u_unit", allow_int=True)
    p_unit_w = parse_imat(_req_key(psplit, "P_unit", "C3.psplit"), 2, 2, "C3.P_unit")
    u_non = parse_rvec(_req_key(psplit, "non_unit_u", "C3.psplit"), 2, "C3.u_non", allow_int=True)
    p_non_w = parse_rmat(_req_key(psplit, "P_non_unit", "C3.psplit"), 2, 2, "C3.P_non_unit")

    _, p_unit_true = metric_householder_rat(rmat_eye(2), u_unit)
    _, p_non_true = metric_householder_rat(rmat_eye(2), u_non)
    if (
        rvec_dot(u_unit, u_unit) != (1, 1)
        or rmat_to_imat(p_unit_true, "C3.P_unit") != p_unit_w
        or rvec_dot(u_non, u_non) == (1, 1)
        or p_non_true != p_non_w
        or rmat_is_integral(p_non_true)
    ):
        raise CertError("C3.projection_unimodular_split verification failed")


def _verify_d1(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT" or claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("D1 must carry CERTIFIED_EXACT + E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "D1")

    cliffs = _req_key(w, "cliff_table", "D1")
    bf16_stall = _req_int(_req_key(cliffs, "bf16_prefix_stall_N", "D1.cliffs"), "D1.bf16_stall")
    bf16_ahat = _req_int(_req_key(cliffs, "bf16_ahat_tie_N", "D1.cliffs"), "D1.bf16_ahat")
    bf16_dyck = _req_int(_req_key(cliffs, "bf16_dyck_midpoint_T", "D1.cliffs"), "D1.bf16_dyck")
    bf16_a5 = _req_int(_req_key(cliffs, "bf16_a5_householder_T_star", "D1.cliffs"), "D1.bf16_a5")
    fp32_stall = _req_int(_req_key(cliffs, "fp32_prefix_stall_N", "D1.cliffs"), "D1.fp32_stall")

    # Recompute exact integer mantissa cliffs
    acc_bf16: Rat = (0, 1)
    first_bf16_stall = -1
    for step in range(1, 260):
        acc_bf16 = ieee_fl_rat(rat_add(acc_bf16, (1, 1)), p=8)
        if acc_bf16 != (step, 1):
            first_bf16_stall = step
            break
    if (
        first_bf16_stall != 257
        or bf16_stall != 257
        or bf16_ahat != 257
        or ieee_fl_rat((1, 256), p=8) != ieee_fl_rat(rat_div((1, 1), ieee_fl_rat((257, 1), p=8)), p=8)
        or bf16_dyck != 512
        or (first_bf16_stall - 1) * 2 != 512
        or ieee_fl_rat((16777216, 1), p=24) != (16777216, 1)
        or ieee_fl_rat(rat_add((16777216, 1), (1, 1)), p=24) != (16777216, 1)
        or fp32_stall != 16777217
    ):
        raise CertError("D1.cliff_table bf16/fp32 integer mantissa cliff check failed")

    # Recompute T* = 252 A_5 Householder Voronoi exit
    r_sc = [[2261, -6900, 0], [6900, 2261, 0], [0, 0, 7261]]
    v_a5 = [1, 0, 0]
    found_t_star = -1
    for step in range(1, 255):
        v_a5 = imat_vec_mul(r_sc, v_a5)
        if _s5_bisector(v_a5[0], v_a5[1]) > 0:
            found_t_star = step
            break
    if found_t_star != 252 or bf16_a5 != 252:
        raise CertError("D1.cliff_table bf16_a5_householder_T_star check failed")

    # Parasitic W_b drift vs W_b := 0 exact recovery
    wb_rec = _req_key(w, "parasitic_wb_recovery", "D1")
    grp_name = _req_str(_req_key(wb_rec, "group", "D1.wb"), "D1.wb.group")
    if grp_name not in ("A_5", "S_5"):
        raise CertError("D1.wb.group must be 'A_5' or 'S_5'")
    exp_msize = 60 if grp_name == "A_5" else 120

    gens_m_raw = _req_key(wb_rec, "generators_M", "D1.wb")
    p_wb_raw = _req_key(wb_rec, "parasitic_wb", "D1.wb")
    h0_raw = _req_key(wb_rec, "h0", "D1.wb")
    if not _is_dict(gens_m_raw) or not _is_dict(p_wb_raw) or not _is_list(h0_raw) or len(h0_raw) < 2:
        raise CertError("D1.wb: invalid generators_M / parasitic_wb / h0 structure")
    dim = len(h0_raw)
    if set(gens_m_raw.keys()) != set(p_wb_raw.keys()) or len(gens_m_raw) == 0:
        raise CertError("D1.wb: generators_M and parasitic_wb keys mismatch")

    gens_m = {
        k: parse_rmat(m, dim, dim, f"D1.wb.M[{k}]", allow_int=True) for k, m in gens_m_raw.items()
    }
    p_wb = {
        k: parse_rvec(v, dim, f"D1.wb.b[{k}]", allow_int=True) for k, v in p_wb_raw.items()
    }
    h0 = parse_rvec(h0_raw, dim, "D1.wb.h0", allow_int=True)
    if all(all(c == (0, 1) for c in vec) for vec in p_wb.values()):
        raise CertError("D1.wb: parasitic_wb cannot be identically zero")

    clean_grp = _analyze_finite_matrix_group(
        list(gens_m.values()), rmat_word_mul, rmat_key, rmat_eye(dim), max_size=260
    )
    stripped_sz = _req_int(
        _req_key(wb_rec, "stripped_wb_exact_monoid_size", "D1.wb"), "D1.wb.stripped_size"
    )
    train_h = _req_int(_req_key(wb_rec, "train_horizon", "D1.wb"), "D1.wb.train_horizon")
    extrap_h = _req_int(_req_key(wb_rec, "extrapolation_horizon", "D1.wb"), "D1.wb.extrap_horizon")
    ver_h = _req_int(_req_key(wb_rec, "stripped_wb_verified_horizon", "D1.wb"), "D1.wb.ver_horizon")
    mis_clean = _req_int(_req_key(wb_rec, "stripped_wb_mismatches", "D1.wb"), "D1.wb.mismatches")

    if (
        clean_grp["size"] != exp_msize
        or stripped_sz != exp_msize
        or clean_grp["is_solvable"] is not False
        or train_h != 16
        or extrap_h < 256
        or ver_h < 256
        or mis_clean != 0
    ):
        raise CertError("D1.wb: stripped W_b:=0 exact group recovery check failed")

    fals = _req_key(wb_rec, "drift_falsifier_with_wb", "D1.wb")
    f_word_raw = _req_key(fals, "word", "D1.wb.falsifier")
    f_len = _req_int(_req_key(fals, "length", "D1.wb.falsifier"), "D1.wb.falsifier.length")
    exp_cls = _req_int(_req_key(fals, "expected_class", "D1.wb.falsifier"), "D1.wb.exp_cls")
    cor_cls = _req_int(_req_key(fals, "corrupted_class", "D1.wb.falsifier"), "D1.wb.cor_cls")
    if not _is_list(f_word_raw) or len(f_word_raw) != f_len or f_len == 0:
        raise CertError("D1.wb.falsifier word/length mismatch")
    f_word = [_req_str(tok, "D1.wb.tok") for tok in f_word_raw]

    h_clean = list(h0)
    h_corrupt = list(h0)
    for tok in f_word:
        if tok not in gens_m:
            raise CertError(f"D1.wb.falsifier unknown token {tok!r}")
        h_clean = rmat_vec_mul(gens_m[tok], h_clean)
        mh = rmat_vec_mul(gens_m[tok], h_corrupt)
        h_corrupt = [rat_add(mh[i], p_wb[tok][i]) for i in range(dim)]

    if h_clean == h_corrupt or exp_cls == cor_cls:
        raise CertError("D1.wb.falsifier did not cause state/class divergence")

    # Confirm genuine Voronoi-orbit OR coordinate-argmax decision flip on h_corrupt vs h_clean
    orbit_pts = {tuple(rmat_vec_mul(g_mat, h0)) for g_mat in clean_grp["elements"]}
    target_pt = tuple(h_clean)
    best_pt = None
    best_dist: Optional[Rat] = None
    for pt in orbit_pts:
        dist_sq: Rat = (0, 1)
        for i in range(dim):
            diff_i = rat_sub(h_corrupt[i], pt[i])
            dist_sq = rat_add(dist_sq, rat_mul(diff_i, diff_i))
        if best_dist is None or rat_lt(dist_sq, best_dist):
            best_dist = dist_sq
            best_pt = pt
    argmax_clean = max(range(dim), key=lambda i: h_clean[i][0] * 1 if False else 0)
    # Exact rational argmax helper
    argmax_clean = 0
    argmax_corrupt = 0
    for i in range(1, dim):
        if rat_lt(h_clean[argmax_clean], h_clean[i]):
            argmax_clean = i
        if rat_lt(h_corrupt[argmax_corrupt], h_corrupt[i]):
            argmax_corrupt = i
    if best_pt == target_pt and argmax_clean == argmax_corrupt:
        raise CertError("D1.wb.falsifier did not cross either orbit-Voronoi or argmax boundary")


def _verify_d2(claim: Dict[str, Any]) -> None:
    if claim["verdict"] != "CERTIFIED_EXACT" or claim["complexity_regime"] != "E1_UNCONDITIONAL":
        raise CertError("D2 must carry CERTIFIED_EXACT + E1_UNCONDITIONAL")
    w = _req_key(claim, "witness", "D2")

    demos = _req_key(w, "lll_bisimulation_demos", "D2")
    snap = _req_key(demos, "certified_snapped_a5", "D2.demos")
    mn_num = _req_int(_req_key(snap, "max_noise_num", "D2.snap"), "D2.snap.max_noise_num")
    mn_den = _req_int(_req_key(snap, "noise_den", "D2.snap"), "D2.snap.noise_den")
    exact_ok = _req_bool(_req_key(snap, "snapped_exact_match", "D2.snap"), "D2.snap.exact_match")
    z_gens_raw = _req_key(snap, "conjugated_Z_generators", "D2.snap")
    min_st = _req_int(_req_key(snap, "minimized_states", "D2.snap"), "D2.snap.minimized_states")
    msz = _req_int(_req_key(snap, "monoid_size", "D2.snap"), "D2.snap.monoid_size")
    exec_w = _req_int(
        _req_key(snap, "transducer_exec_verified_words", "D2.snap"), "D2.snap.exec_words"
    )

    if mn_num < 0 or mn_den <= 1 or mn_num >= mn_den or exact_ok is not True:
        raise CertError("D2.certified_snapped_a5 noise/snapped metadata invalid")
    if not _is_dict(z_gens_raw) or len(z_gens_raw) == 0:
        raise CertError("D2.conjugated_Z_generators must be a non-empty dict")
    first_mat = next(iter(z_gens_raw.values()))
    if not _is_list(first_mat) or len(first_mat) < 3:
        raise CertError("D2.conjugated_Z_generators must have dimension >= 3")
    d_snap = len(first_mat)
    z_mats = [parse_imat(m, d_snap, d_snap, f"D2.Z[{k}]") for k, m in z_gens_raw.items()]
    if any(bareiss_det_int(m) not in (-1, 1) for m in z_mats):
        raise CertError("D2.conjugated_Z_generators must lie in GL_d(Z)")

    a5_grp = _analyze_finite_matrix_group(z_mats, imat_word_mul, imat_key, imat_eye(d_snap))
    if (
        a5_grp["size"] != 60
        or a5_grp["is_solvable"] is not False
        or msz != 60
        or min_st < 5
        or exec_w < 10
    ):
        raise CertError("D2.certified_snapped_a5 failed A_5 order-60 non-solvable check")

    imp = _req_key(demos, "falsified_impostor", "D2.demos")
    sf = _req_str(_req_key(imp, "shortest_falsifier", "D2.imp"), "D2.imp.shortest_falsifier")
    sfl = _req_int(_req_key(imp, "falsifier_length", "D2.imp"), "D2.imp.falsifier_length")
    if sf != "1000000001" or sfl != 10:
        raise CertError("D2.falsified_impostor mismatch")
    # Re-verify h(1000000001) = -66297 / 78125000 < 0
    h_imp: Rat = (1, 1)
    for ch in sf:
        h_imp = rat_mul((4, 5), h_imp) if ch == "0" else rat_add(rat_mul((-4, 5), h_imp), (-1, 8))
    if h_imp != (-66297, 78125000):
        raise CertError("Internal D2 impostor state check failed")

    tsum = _req_key(w, "tournament_summary_check", "D2")
    seed = _req_int(_req_key(tsum, "seed", "D2.tsum"), "D2.tsum.seed")
    tot = _req_int(_req_key(tsum, "total_instances", "D2.tsum"), "D2.tsum.total")
    ce = _req_int(_req_key(tsum, "certified_exact_count", "D2.tsum"), "D2.tsum.ce")
    fc = _req_int(_req_key(tsum, "falsified_counterexample_count", "D2.tsum"), "D2.tsum.fc")
    ob = _req_int(_req_key(tsum, "open_budget_exceeded_count", "D2.tsum"), "D2.tsum.ob")
    all_ok = _req_bool(_req_key(tsum, "all_certificates_verified", "D2.tsum"), "D2.tsum.all_ok")

    if (
        seed != 20261126
        or tot < 500
        or ce <= 0
        or fc <= 0
        or ob <= 0
        or (ce + fc + ob) != tot
        or all_ok is not True
    ):
        raise CertError("D2.tournament_summary_check failed >=500 partition / verification invariant")


CLAIM_VERIFIERS: Dict[str, Callable[[Dict[str, Any]], None]] = {
    "TRAP_1": _verify_trap_1,
    "TRAP_2": _verify_trap_2,
    "TRAP_3": _verify_trap_3,
    "TRAP_4": _verify_trap_4,
    "TRAP_5": _verify_trap_5,
    "TRAP_6": _verify_trap_6,
    "TRAP_7": _verify_trap_7,
    "TRAP_8": _verify_trap_8,
    "TRAP_9": _verify_trap_9,
    "A1": _verify_a1,
    "A2": _verify_a2,
    "B1": _verify_b1,
    "B2": _verify_b2,
    "C1": _verify_c1,
    "C2": _verify_c2,
    "C3": _verify_c3,
    "D1": _verify_d1,
    "D2": _verify_d2,
}


# ---------------------------------------------------------------------------
# Top-Level Ledger Validation & CLI Entrypoint
# ---------------------------------------------------------------------------


def verify_claim(claim_id: str, claim_obj: Any) -> None:
    if not _is_str(claim_id) or len(claim_id) == 0:
        raise CertError("Claim key must be a non-empty string")
    if not _is_dict(claim_obj):
        raise CertError(f"Claim {claim_id!r} must be a dict")

    cid = _req_str(_req_key(claim_obj, "claim_id", claim_id), f"{claim_id}.claim_id")
    if cid != claim_id:
        raise CertError(f"Claim key {claim_id!r} mismatches inner claim_id {cid!r}")

    _req_str(_req_key(claim_obj, "title", claim_id), f"{claim_id}.title")
    _req_str(_req_key(claim_obj, "statement", claim_id), f"{claim_id}.statement")
    verdict = _req_str(_req_key(claim_obj, "verdict", claim_id), f"{claim_id}.verdict")
    regime = _req_str(
        _req_key(claim_obj, "complexity_regime", claim_id),
        f"{claim_id}.complexity_regime",
    )
    witness = _req_key(claim_obj, "witness", claim_id)
    if not _is_dict(witness):
        raise CertError(f"{claim_id}.witness must be a dict")

    if verdict not in VALID_VERDICTS:
        raise CertError(f"{claim_id}: invalid verdict {verdict!r}")
    if regime not in VALID_REGIMES:
        raise CertError(f"{claim_id}: invalid complexity_regime {regime!r}")

    # Global epistemic honesty law: budget-exceeded claims can NEVER claim E1/E2 certainty
    if verdict == "OPEN_BUDGET_EXCEEDED" and regime != "E3_BUDGET_GUARDED":
        raise CertError(
            f"{claim_id}: OPEN_BUDGET_EXCEEDED claim overclaimed regime {regime!r} != E3_BUDGET_GUARDED"
        )

    verifier = CLAIM_VERIFIERS.get(claim_id)
    if verifier is None:
        raise CertError(f"Unrecognized / unverified claim_id {claim_id!r} in theorem ledger")

    prev = _enter_stage_alarm(20)
    try:
        verifier(claim_obj)
    finally:
        _exit_stage_alarm(prev)


def verify_ledger_dict(ledger: Any) -> List[str]:
    if not _is_dict(ledger):
        raise CertError("Top-level ledger must be a dict")
    sv = _req_int(_req_key(ledger, "schema_version", "ledger"), "ledger.schema_version")
    if sv != 1:
        raise CertError(f"Unsupported ledger schema_version={sv}, expected 1")
    _req_str(_req_key(ledger, "generator", "ledger"), "ledger.generator")

    claims = _req_key(ledger, "claims", "ledger")
    if not _is_dict(claims) or len(claims) == 0:
        raise CertError("ledger.claims must be a non-empty dict")

    verified_ids: List[str] = []
    for cid, cobj in claims.items():
        verify_claim(cid, cobj)
        verified_ids.append(cid)
    return verified_ids


def verify_ledger_file(path: str) -> List[str]:
    prev = _enter_stage_alarm(20)
    try:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                raw = handle.read()
        except OSError as exc:
            raise CertError(f"Unable to read ledger file {path!r}: {exc}") from exc
        ledger = loads_ledger_json(raw)
    finally:
        _exit_stage_alarm(prev)
    return verify_ledger_dict(ledger)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Zero-trust first-principles theorem ledger verifier."
    )
    parser.add_argument(
        "--ledger",
        required=True,
        help="Path to theorem_ledger.json",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress per-claim summary output on success",
    )
    args = parser.parse_args(argv)

    try:
        verified = verify_ledger_file(args.ledger)
    except CertError as exc:
        if not args.quiet:
            sys.stderr.write(f"[CERT_KERNEL REJECTED] {exc}\n")
        return 1

    if not args.quiet:
        sys.stdout.write(
            f"[CERT_KERNEL CERTIFIED] {len(verified)}/{len(verified)} claims verified: "
            f"{', '.join(verified)}\n"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
