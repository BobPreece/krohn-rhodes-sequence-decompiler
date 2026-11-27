"""Exact Zero-Float Ring & Polynomial Arithmetic over Z and Q.

Constitutional guarantees:
- 100% Python 3.9+ standard library only (math.gcd, math.lcm, math.isqrt).
- ZERO float/complex literals, calls, annotations, or isinstance branches.
- Exact rational arithmetic Rat(num, den), decimal token parsing without float,
  exact IEEE-754 integer bit-mantissa rounding fl_p (bfloat16 p=8, float32 p=24),
  and univariate polynomials over Z[lambda] and Q[lambda] including full zero-root
  stripping and cyclotomic polynomials Phi_n(lambda).
"""

from __future__ import annotations

from math import gcd, isqrt, lcm
from typing import Dict, List, Optional, Sequence, Tuple, Union


class Rat:
    """Immutable exact rational number num / den with gcd(|num|, den) == 1, den >= 1."""

    __slots__ = ("num", "den")

    def __init__(self, num: Union[int, "Rat"], den: Union[int, "Rat"] = 1) -> None:
        if type(num) is Rat and type(den) is int:
            if den == 1:
                object.__setattr__(self, "num", num.num)
                object.__setattr__(self, "den", num.den)
                return
            n = num.num
            d = num.den * den
        elif type(num) is Rat and type(den) is Rat:
            n = num.num * den.den
            d = num.den * den.num
        elif type(num) is int and type(den) is Rat:
            n = num * den.den
            d = den.num
        elif type(num) is int and type(den) is int:
            n = num
            d = den
        else:
            raise TypeError(f"Rat requires int or Rat arguments, got {type(num)} and {type(den)}")

        if d == 0:
            raise ZeroDivisionError("Rational denominator cannot be zero")
        if d < 0:
            n = -n
            d = -d
        if n == 0:
            d = 1
        else:
            g = gcd(n, d)
            if g > 1:
                n //= g
                d //= g
        object.__setattr__(self, "num", n)
        object.__setattr__(self, "den", d)

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError("Rat is immutable")

    def __copy__(self) -> "Rat":
        return self

    def __deepcopy__(self, _memo: object) -> "Rat":
        return self

    def __getnewargs__(self) -> Tuple[int, int]:
        return (self.num, self.den)

    def __reduce__(self) -> Tuple[object, Tuple[int, int]]:
        return (Rat, (self.num, self.den))

    def to_pair(self) -> List[int]:
        """Serialize rational to canonical 2-element integer list [num, den]."""
        return [self.num, self.den]

    def as_tuple(self) -> Tuple[int, int]:
        """Return canonical (num, den) integer tuple."""
        return (self.num, self.den)

    def is_integer(self) -> bool:
        return self.den == 1

    def floor_int(self) -> int:
        return self.num // self.den

    def ceil_int(self) -> int:
        return -((-self.num) // self.den)

    def round_nearest_even_int(self) -> int:
        """Exact round-to-nearest-even integer (ties to even)."""
        return round_rat_nearest_even_int(self.num, self.den)

    def __repr__(self) -> str:
        if self.den == 1:
            return f"Rat({self.num})"
        return f"Rat({self.num}, {self.den})"

    def __str__(self) -> str:
        if self.den == 1:
            return str(self.num)
        return f"{self.num}/{self.den}"

    def __bool__(self) -> bool:
        return self.num != 0

    def __hash__(self) -> int:
        if self.den == 1:
            return hash(self.num)
        return hash((self.num, self.den))

    def __pos__(self) -> "Rat":
        return self

    def __neg__(self) -> "Rat":
        r = object.__new__(Rat)
        object.__setattr__(r, "num", -self.num)
        object.__setattr__(r, "den", self.den)
        return r

    def __abs__(self) -> "Rat":
        if self.num >= 0:
            return self
        return -self

    def __add__(self, other: Union["Rat", int]) -> "Rat":
        if type(other) is Rat:
            return Rat(self.num * other.den + other.num * self.den, self.den * other.den)
        if type(other) is int:
            return Rat(self.num + other * self.den, self.den)
        return NotImplemented

    def __radd__(self, other: Union["Rat", int]) -> "Rat":
        if type(other) is int:
            return Rat(other * self.den + self.num, self.den)
        return NotImplemented

    def __sub__(self, other: Union["Rat", int]) -> "Rat":
        if type(other) is Rat:
            return Rat(self.num * other.den - other.num * self.den, self.den * other.den)
        if type(other) is int:
            return Rat(self.num - other * self.den, self.den)
        return NotImplemented

    def __rsub__(self, other: Union["Rat", int]) -> "Rat":
        if type(other) is int:
            return Rat(other * self.den - self.num, self.den)
        return NotImplemented

    def __mul__(self, other: Union["Rat", int]) -> "Rat":
        if type(other) is Rat:
            return Rat(self.num * other.num, self.den * other.den)
        if type(other) is int:
            return Rat(self.num * other, self.den)
        return NotImplemented

    def __rmul__(self, other: Union["Rat", int]) -> "Rat":
        if type(other) is int:
            return Rat(other * self.num, self.den)
        return NotImplemented

    def __truediv__(self, other: Union["Rat", int]) -> "Rat":
        if type(other) is Rat:
            if other.num == 0:
                raise ZeroDivisionError("Division by zero Rat")
            return Rat(self.num * other.den, self.den * other.num)
        if type(other) is int:
            if other == 0:
                raise ZeroDivisionError("Division by zero int")
            return Rat(self.num, self.den * other)
        return NotImplemented

    def __rtruediv__(self, other: Union["Rat", int]) -> "Rat":
        if type(other) is int:
            if self.num == 0:
                raise ZeroDivisionError("Division by zero Rat")
            return Rat(other * self.den, self.num)
        return NotImplemented

    def __floordiv__(self, other: Union["Rat", int]) -> int:
        q = self / other
        return q.floor_int()

    def __rfloordiv__(self, other: int) -> int:
        if type(other) is int:
            return (Rat(other, 1) / self).floor_int()
        return NotImplemented

    def __mod__(self, other: Union["Rat", int]) -> "Rat":
        q = self // other
        return self - q * other

    def __pow__(self, exp: int) -> "Rat":
        if type(exp) is not int:
            raise TypeError("Rat exponent must be an exact int")
        if exp == 0:
            return RAT_ONE
        if exp > 0:
            r = object.__new__(Rat)
            object.__setattr__(r, "num", self.num ** exp)
            object.__setattr__(r, "den", self.den ** exp)
            return r
        if self.num == 0:
            raise ZeroDivisionError("Zero Rat cannot be raised to a negative power")
        k = -exp
        n = self.den ** k
        d = self.num ** k
        if d < 0:
            n = -n
            d = -d
        r = object.__new__(Rat)
        object.__setattr__(r, "num", n)
        object.__setattr__(r, "den", d)
        return r

    def __eq__(self, other: object) -> bool:
        if type(other) is Rat:
            return self.num == other.num and self.den == other.den
        if type(other) is int:
            return self.den == 1 and self.num == other
        return False

    def __ne__(self, other: object) -> bool:
        return not self.__eq__(other)

    def __lt__(self, other: Union["Rat", int]) -> bool:
        if type(other) is Rat:
            return self.num * other.den < other.num * self.den
        if type(other) is int:
            return self.num < other * self.den
        return NotImplemented

    def __le__(self, other: Union["Rat", int]) -> bool:
        if type(other) is Rat:
            return self.num * other.den <= other.num * self.den
        if type(other) is int:
            return self.num <= other * self.den
        return NotImplemented

    def __gt__(self, other: Union["Rat", int]) -> bool:
        if type(other) is Rat:
            return self.num * other.den > other.num * self.den
        if type(other) is int:
            return self.num > other * self.den
        return NotImplemented

    def __ge__(self, other: Union["Rat", int]) -> bool:
        if type(other) is Rat:
            return self.num * other.den >= other.num * self.den
        if type(other) is int:
            return self.num >= other * self.den
        return NotImplemented


RAT_ZERO = Rat(0, 1)
RAT_ONE = Rat(1, 1)
RAT_HALF = Rat(1, 2)


def parse_decimal_to_rat_pair(token_str: str) -> Tuple[int, int]:
    """Parse an arbitrary decimal or scientific-notation token into reduced (num, den).

    Designed for json.loads(raw, parse_float=parse_decimal_to_rat_pair) so external
    JSON decimal tokens never instantiate a Python float.
    """
    if type(token_str) is not str:
        raise TypeError("token_str must be str")
    s = token_str.strip()
    if not s:
        raise ValueError("Empty rational token string")

    if "/" in s:
        parts = s.split("/")
        if len(parts) != 2:
            raise ValueError(f"Invalid rational slash string: {token_str!r}")
        r = Rat(int(parts[0].strip()), int(parts[1].strip()))
        return (r.num, r.den)

    sign = 1
    if s[0] == "-":
        sign = -1
        s = s[1:]
    elif s[0] == "+":
        s = s[1:]

    if not s:
        raise ValueError(f"Sign-only token string: {token_str!r}")

    lower_s = s.lower()
    if "e" in lower_s:
        eparts = lower_s.split("e")
        if len(eparts) != 2 or not eparts[1]:
            raise ValueError(f"Malformed exponent in token: {token_str!r}")
        mant_str, exp_str = eparts[0], eparts[1]
        exp10 = int(exp_str)
    else:
        mant_str = lower_s
        exp10 = 0

    if "." in mant_str:
        dparts = mant_str.split(".")
        if len(dparts) != 2:
            raise ValueError(f"Malformed decimal point in token: {token_str!r}")
        int_part, frac_part = dparts[0], dparts[1]
        digits = int_part + frac_part
        frac_len = len(frac_part)
    else:
        digits = mant_str
        frac_len = 0

    if not digits or not digits.isdigit():
        raise ValueError(f"Non-digit mantissa in token: {token_str!r}")

    raw_int = sign * int(digits)
    if raw_int == 0:
        return (0, 1)

    power10 = exp10 - frac_len
    if power10 >= 0:
        return (raw_int * (10 ** power10), 1)
    den = 10 ** (-power10)
    g = gcd(raw_int, den)
    return (raw_int // g, den // g)


def to_rat(x: object) -> Rat:
    """Coerce int, Rat, [num, den], (num, den), or string into Rat."""
    tx = type(x)
    if tx is Rat:
        return x  # type: ignore[return-value]
    if tx is int:
        return Rat(x, 1)  # type: ignore[arg-type]
    if tx is list or tx is tuple:
        seq = x  # type: ignore[assignment]
        if len(seq) == 2 and type(seq[0]) is int and type(seq[1]) is int:
            return Rat(seq[0], seq[1])
        raise ValueError(f"Expected 2-element int pair for Rat, got {x!r}")
    if tx is str:
        n, d = parse_decimal_to_rat_pair(x)  # type: ignore[arg-type]
        return Rat(n, d)
    raise TypeError(f"Cannot convert {tx} to Rat")


def to_exact_int(x: object) -> int:
    """Coerce int or integer-valued Rat / (n, 1) / [n, 1] / string into exact Python int."""
    if type(x) is int:
        return x
    r = to_rat(x)
    if r.den != 1:
        raise ValueError(f"Expected integer-valued quantity, got non-integer rational {r}")
    return r.num


def to_int_or_rat(x: object) -> Union[int, Rat]:
    """Coerce scalar to int if denominator is 1, else canonical Rat."""
    if type(x) is int:
        return x
    r = to_rat(x)
    return r.num if r.den == 1 else r


# ---------------------------------------------------------------------------
# Exact IEEE-754 Round-to-Nearest-Even over Z[1/2] (ZERO Python floats)
# ---------------------------------------------------------------------------


def round_rat_nearest_even_int(num: int, den: int) -> int:
    """Round num / den (with den != 0) to the nearest integer, ties to even."""
    if den == 0:
        raise ZeroDivisionError("Denominator cannot be zero")
    if den < 0:
        num = -num
        den = -den
    q, r = divmod(num, den)
    twice_r = r << 1
    if twice_r > den:
        return q + 1
    if twice_r < den:
        return q
    return q if (q & 1) == 0 else (q + 1)


def floor_log2_pos_rat(num: int, den: int) -> int:
    """Exact floor(log2(num / den)) for positive integers num > 0, den > 0."""
    if num <= 0 or den <= 0:
        raise ValueError("floor_log2_pos_rat requires strictly positive integers")
    k = num.bit_length() - den.bit_length()
    if k >= 0:
        if num >= (den << k):
            return k
        return k - 1
    shift = -k
    if (num << shift) >= den:
        return k
    return k - 1


def fl_p(
    x: Union[Rat, int],
    den: int = 1,
    p: int = 8,
    emin: Optional[int] = -126,
) -> Rat:
    """Exact IEEE-754 round-to-nearest-even in precision p over Z[1/2].

    Args:
        x: Rational value (Rat) or integer numerator (when paired with den).
        den: Integer denominator if x is int (default 1).
        p: Significand precision in bits (p=8 for bfloat16, p=24 for float32).
        emin: Minimum normal exponent (-126 for IEEE-754 bfloat16/float32;
              pass None for unbounded-exponent dyadic rounding over Z[1/2]).
    """
    if p < 1:
        raise ValueError("Precision p must be >= 1")
    r = x if (type(x) is Rat and den == 1) else Rat(x, den)
    if r.num == 0:
        return RAT_ZERO

    sign = 1 if r.num > 0 else -1
    a = abs(r.num)
    b = r.den

    e = floor_log2_pos_rat(a, b)
    eff_e = e if (emin is None or e >= emin) else emin
    q_exp = eff_e - (p - 1)

    if q_exp >= 0:
        mant = round_rat_nearest_even_int(a, b << q_exp)
        val = Rat(sign * (mant << q_exp), 1)
    else:
        shift = -q_exp
        mant = round_rat_nearest_even_int(a << shift, b)
        val = Rat(sign * mant, 1 << shift)
    return val


def fl_bf16(x: Union[Rat, int], den: int = 1) -> Rat:
    """Exact IEEE-754 bfloat16 (p=8, emin=-126) round-to-nearest-even."""
    return fl_p(x, den=den, p=8, emin=-126)


def fl_fp32(x: Union[Rat, int], den: int = 1) -> Rat:
    """Exact IEEE-754 float32 (p=24, emin=-126) round-to-nearest-even."""
    return fl_p(x, den=den, p=24, emin=-126)


def fl_p_add(a: Union[Rat, int], b: Union[Rat, int], p: int = 8, emin: Optional[int] = -126) -> Rat:
    return fl_p(to_rat(a) + to_rat(b), p=p, emin=emin)


def fl_p_mul(a: Union[Rat, int], b: Union[Rat, int], p: int = 8, emin: Optional[int] = -126) -> Rat:
    return fl_p(to_rat(a) * to_rat(b), p=p, emin=emin)


def fl_p_div(a: Union[Rat, int], b: Union[Rat, int], p: int = 8, emin: Optional[int] = -126) -> Rat:
    return fl_p(to_rat(a) / to_rat(b), p=p, emin=emin)


def primitive_int_direction(vec: Sequence[Union[Rat, int]]) -> List[int]:
    """Scale a rational vector by a positive rational to a primitive integer vector.

    Clears the positive common denominator LCM and divides by the positive GCD
    of all numerators, preserving coordinate signs (so projective / Householder
    orientation is preserved identically).
    """
    rats = [to_rat(v) for v in vec]
    if not rats:
        return []
    common_den = 1
    for r in rats:
        common_den = lcm(common_den, r.den)
    scaled = [r.num * (common_den // r.den) for r in rats]
    overall_g = 0
    for c in scaled:
        overall_g = gcd(overall_g, abs(c))
    if overall_g == 0:
        return [0 for _ in scaled]
    return [c // overall_g for c in scaled]


def derive_bf16_pentagonal_normal() -> Dict[str, object]:
    """Constructively derive and certify bfloat16 snapping of (-sin(pi/5), cos(pi/5), 0).

    1. Pure-integer algebraic midpoint inequalities in binade [1/2, 1) (quantum 1/256):
       - For c = cos(pi/5) = (1 + sqrt(5))/4, (4c - 1)^2 = 5:
         At 413/512: (285/128)^2 = 81225/16384 < 5 = 81920/16384.
         At 415/512: (287/128)^2 = 82369/16384 > 5 = 81920/16384.
         Hence 413/512 < cos(pi/5) < 415/512 => fl_8(cos(pi/5)) = 207/256.
       - For s = sin(pi/5) = sqrt((5 - sqrt(5))/8), (5 - 8s^2)^2 = 5 with 8s^2 < 5:
         At 299/512: (5 - 8*(299/512)^2)^2 = 74439^2 / 32768^2 = 5541164721 / 1073741824 > 5.
         At 301/512: (5 - 8*(301/512)^2)^2 = 73239^2 / 32768^2 = 5363951121 / 1073741824 < 5.
         Hence -301/512 < -sin(pi/5) < -299/512 => fl_8(-sin(pi/5)) = -150/256 = -75/128.
    2. Independent 128-bit integer isqrt convergent passed directly through fl_bf16.
    3. Clearing common dyadic denominator 256 gives (-150, 207, 0); dividing by
       gcd(150, 207) = 3 yields primitive integer normal u_2 = (-50, 69, 0) with
       u_2^T u_2 = 2500 + 4761 = 7261.
    """
    # Algebraic midpoint checks
    cos_low = Rat(413, 512)
    cos_high = Rat(415, 512)
    if not ((4 * cos_low - 1) ** 2 < 5 < (4 * cos_high - 1) ** 2):
        raise AssertionError("Failed algebraic bracket for cos(pi/5)")

    sin_low = Rat(299, 512)
    sin_high = Rat(301, 512)
    if not (
        5 - 8 * (sin_low ** 2) > 0
        and 5 - 8 * (sin_high ** 2) > 0
        and (5 - 8 * (sin_high ** 2)) ** 2 < 5 < (5 - 8 * (sin_low ** 2)) ** 2
    ):
        raise AssertionError("Failed algebraic bracket for sin(pi/5)")

    # Independent integer-isqrt convergent check through fl_bf16
    scale = 1 << 64
    sqrt5_floor = isqrt(5 * scale * scale)
    cos_approx = Rat(scale + sqrt5_floor, 4 * scale)
    # sin(pi/5) = sqrt(10 - 2*sqrt(5)) / 4
    radicand_scaled = (10 * scale - 2 * sqrt5_floor) * (scale ** 3)
    sin_approx = Rat(-isqrt(radicand_scaled), 4 * (scale ** 2))

    bf16_x = fl_bf16(sin_approx)
    bf16_y = fl_bf16(cos_approx)
    bf16_z = fl_bf16(0)

    if bf16_x != Rat(-150, 256) or bf16_y != Rat(207, 256):
        raise AssertionError("bfloat16 rounding mismatch on (-sin(pi/5), cos(pi/5))")

    u2 = primitive_int_direction([bf16_x, bf16_y, bf16_z])
    if u2 != [-50, 69, 0]:
        raise AssertionError(f"Expected primitive normal [-50, 69, 0], got {u2}")

    return {
        "bf16_vector": [bf16_x.to_pair(), bf16_y.to_pair(), bf16_z.to_pair()],
        "dyadic_mantissas_over_256": [-150, 207, 0],
        "mantissa_gcd": gcd(150, 207),
        "primitive_u2": u2,
        "u2_norm_sq": u2[0] * u2[0] + u2[1] * u2[1] + u2[2] * u2[2],
    }


# ---------------------------------------------------------------------------
# Exact Univariate Polynomials over Z[lambda] and Q[lambda]
# Convention: ascending degree [c_0, c_1, ..., c_k], zero polynomial is [0].
# ---------------------------------------------------------------------------


def zpoly_trim(p: Sequence[int]) -> List[int]:
    out = list(p) if p else [0]
    while len(out) > 1 and out[-1] == 0:
        out.pop()
    return out


def zpoly_degree(p: Sequence[int]) -> int:
    t = zpoly_trim(p)
    if len(t) == 1 and t[0] == 0:
        return -1
    return len(t) - 1


def zpoly_add(a: Sequence[int], b: Sequence[int]) -> List[int]:
    n = max(len(a), len(b))
    out = [(a[i] if i < len(a) else 0) + (b[i] if i < len(b) else 0) for i in range(n)]
    return zpoly_trim(out)


def zpoly_sub(a: Sequence[int], b: Sequence[int]) -> List[int]:
    n = max(len(a), len(b))
    out = [(a[i] if i < len(a) else 0) - (b[i] if i < len(b) else 0) for i in range(n)]
    return zpoly_trim(out)


def zpoly_mul(a: Sequence[int], b: Sequence[int]) -> List[int]:
    ta = zpoly_trim(a)
    tb = zpoly_trim(b)
    if (len(ta) == 1 and ta[0] == 0) or (len(tb) == 1 and tb[0] == 0):
        return [0]
    out = [0] * (len(ta) + len(tb) - 1)
    for i, ca in enumerate(ta):
        if ca == 0:
            continue
        for j, cb in enumerate(tb):
            out[i + j] += ca * cb
    return zpoly_trim(out)


def zpoly_divmod_monic(a: Sequence[int], b: Sequence[int]) -> Tuple[List[int], List[int]]:
    """Polynomial division a = q*b + r in Z[lambda] for monic (or unit-leading) b."""
    rem = zpoly_trim(a)
    div = zpoly_trim(b)
    deg_b = zpoly_degree(div)
    if deg_b < 0:
        raise ZeroDivisionError("Polynomial division by zero")
    lead_b = div[-1]
    if lead_b != 1 and lead_b != -1:
        raise ValueError("zpoly_divmod_monic requires leading coefficient +1 or -1")
    deg_r = zpoly_degree(rem)
    if deg_r < deg_b:
        return ([0], rem)
    q = [0] * (deg_r - deg_b + 1)
    while deg_r >= deg_b and not (len(rem) == 1 and rem[0] == 0):
        shift = deg_r - deg_b
        coeff = rem[-1] * lead_b
        q[shift] = coeff
        for j in range(deg_b + 1):
            rem[shift + j] -= coeff * div[j]
        rem = zpoly_trim(rem)
        deg_r = zpoly_degree(rem)
    return (zpoly_trim(q), rem)


def zpoly_div_exact(a: Sequence[int], b: Sequence[int]) -> List[int]:
    """Exact polynomial division in Z[lambda] (works for arbitrary non-zero b if b | a)."""
    rem = zpoly_trim(a)
    div = zpoly_trim(b)
    deg_b = zpoly_degree(div)
    if deg_b < 0:
        raise ZeroDivisionError("Polynomial division by zero")
    lead_b = div[-1]
    deg_r = zpoly_degree(rem)
    if deg_r < 0:
        return [0]
    if deg_r < deg_b:
        raise ValueError("Non-zero remainder in zpoly_div_exact")
    q = [0] * (deg_r - deg_b + 1)
    while deg_r >= deg_b and deg_r >= 0:
        shift = deg_r - deg_b
        top = rem[-1]
        c, rmod = divmod(top, lead_b)
        if rmod != 0:
            raise ValueError("Leading coefficient does not divide exactly in Z[lambda]")
        q[shift] = c
        for j in range(deg_b + 1):
            rem[shift + j] -= c * div[j]
        rem = zpoly_trim(rem)
        deg_r = zpoly_degree(rem)
    if deg_r >= 0:
        raise ValueError(f"Non-zero remainder {rem} in zpoly_div_exact")
    return zpoly_trim(q)


def poly_from_coeffs(coeffs: Sequence[object]) -> List[Rat]:
    if not coeffs:
        return [RAT_ZERO]
    return poly_trim([to_rat(c) for c in coeffs])


def poly_trim(p: Sequence[Union[Rat, int]]) -> List[Rat]:
    out = [to_rat(c) for c in p] if p else [RAT_ZERO]
    while len(out) > 1 and out[-1].num == 0:
        out.pop()
    return out


def poly_degree(p: Sequence[Union[Rat, int]]) -> int:
    t = poly_trim(p)
    if len(t) == 1 and t[0].num == 0:
        return -1
    return len(t) - 1


def poly_monic(p: Sequence[Union[Rat, int]]) -> List[Rat]:
    t = poly_trim(p)
    if len(t) == 1 and t[0].num == 0:
        return [RAT_ZERO]
    lead = t[-1]
    if lead == RAT_ONE:
        return t
    return [c / lead for c in t]


def poly_add(a: Sequence[Union[Rat, int]], b: Sequence[Union[Rat, int]]) -> List[Rat]:
    ta = poly_trim(a)
    tb = poly_trim(b)
    n = max(len(ta), len(tb))
    out = [
        (ta[i] if i < len(ta) else RAT_ZERO) + (tb[i] if i < len(tb) else RAT_ZERO)
        for i in range(n)
    ]
    return poly_trim(out)


def poly_sub(a: Sequence[Union[Rat, int]], b: Sequence[Union[Rat, int]]) -> List[Rat]:
    ta = poly_trim(a)
    tb = poly_trim(b)
    n = max(len(ta), len(tb))
    out = [
        (ta[i] if i < len(ta) else RAT_ZERO) - (tb[i] if i < len(tb) else RAT_ZERO)
        for i in range(n)
    ]
    return poly_trim(out)


def poly_mul(a: Sequence[Union[Rat, int]], b: Sequence[Union[Rat, int]]) -> List[Rat]:
    ta = poly_trim(a)
    tb = poly_trim(b)
    if (len(ta) == 1 and ta[0].num == 0) or (len(tb) == 1 and tb[0].num == 0):
        return [RAT_ZERO]
    out = [RAT_ZERO for _ in range(len(ta) + len(tb) - 1)]
    for i, ca in enumerate(ta):
        if ca.num == 0:
            continue
        for j, cb in enumerate(tb):
            if cb.num != 0:
                out[i + j] = out[i + j] + ca * cb
    return poly_trim(out)


def poly_divmod(
    a: Sequence[Union[Rat, int]], b: Sequence[Union[Rat, int]]
) -> Tuple[List[Rat], List[Rat]]:
    rem = poly_trim(a)
    div = poly_trim(b)
    deg_b = poly_degree(div)
    if deg_b < 0:
        raise ZeroDivisionError("Polynomial division by zero")
    deg_r = poly_degree(rem)
    if deg_r < deg_b:
        return ([RAT_ZERO], rem)
    lead_b = div[-1]
    q = [RAT_ZERO for _ in range(deg_r - deg_b + 1)]
    while deg_r >= deg_b and deg_r >= 0:
        shift = deg_r - deg_b
        coeff = rem[-1] / lead_b
        q[shift] = coeff
        for j in range(deg_b + 1):
            rem[shift + j] = rem[shift + j] - coeff * div[j]
        rem = poly_trim(rem)
        deg_r = poly_degree(rem)
    return (poly_trim(q), rem)


def poly_div_exact(a: Sequence[Union[Rat, int]], b: Sequence[Union[Rat, int]]) -> List[Rat]:
    q, r = poly_divmod(a, b)
    if poly_degree(r) >= 0:
        raise ValueError(f"Non-zero polynomial remainder: {r}")
    return q


def poly_gcd(a: Sequence[Union[Rat, int]], b: Sequence[Union[Rat, int]]) -> List[Rat]:
    """Monic polynomial GCD over Q[lambda]."""
    x = poly_trim(a)
    y = poly_trim(b)
    while poly_degree(y) >= 0:
        _, r = poly_divmod(x, y)
        x, y = y, r
    return poly_monic(x)


def poly_derivative(p: Sequence[Union[Rat, int]]) -> List[Rat]:
    t = poly_trim(p)
    if len(t) <= 1:
        return [RAT_ZERO]
    return poly_trim([i * t[i] for i in range(1, len(t))])


def poly_eval(p: Sequence[Union[Rat, int]], x: Union[Rat, int]) -> Rat:
    t = poly_trim(p)
    rx = to_rat(x)
    acc = RAT_ZERO
    for c in reversed(t):
        acc = acc * rx + c
    return acc


def poly_strip_zero_roots(p: Sequence[Union[Rat, int]]) -> Tuple[int, List[Rat]]:
    """Strip FULL zero-root multiplicity v_0 from mu(lambda): tilde_mu = mu / lambda^{v_0}."""
    t = poly_trim(p)
    if len(t) == 1 and t[0].num == 0:
        raise ValueError("Cannot strip zero roots from the identically zero polynomial")
    v0 = 0
    while v0 < len(t) and t[v0].num == 0:
        v0 += 1
    return (v0, poly_trim(t[v0:]))


def zpoly_strip_zero_roots(p: Sequence[int]) -> Tuple[int, List[int]]:
    """Integer version of full zero-root stripping tilde_mu = mu / lambda^{v_0}."""
    t = zpoly_trim(p)
    if len(t) == 1 and t[0] == 0:
        raise ValueError("Cannot strip zero roots from the identically zero polynomial")
    v0 = 0
    while v0 < len(t) and t[v0] == 0:
        v0 += 1
    return (v0, zpoly_trim(t[v0:]))


def poly_to_int_list(p: Sequence[Union[Rat, int]]) -> List[int]:
    t = poly_trim(p)
    out: List[int] = []
    for c in t:
        if c.den != 1:
            raise ValueError(f"Polynomial coefficient {c} is not an integer")
        out.append(c.num)
    return out


def poly_to_json(p: Sequence[Union[Rat, int]]) -> List[List[int]]:
    return [c.to_pair() for c in poly_trim(p)]


# ---------------------------------------------------------------------------
# Cyclotomic Polynomials Phi_n(lambda) & Exact Totient Enumeration
# ---------------------------------------------------------------------------

_CYCLOTOMIC_CACHE: Dict[int, List[int]] = {1: [-1, 1]}


def primes_up_to(limit: int) -> List[int]:
    if limit < 2:
        return []
    sieve = [True] * (limit + 1)
    sieve[0] = False
    sieve[1] = False
    p = 2
    while p * p <= limit:
        if sieve[p]:
            for mult in range(p * p, limit + 1, p):
                sieve[mult] = False
        p += 1
    return [i for i, ok in enumerate(sieve) if ok]


def euler_totient(n: int) -> int:
    if n < 1:
        raise ValueError("euler_totient requires n >= 1")
    result = n
    m = n
    d = 2
    while d * d <= m:
        if m % d == 0:
            while m % d == 0:
                m //= d
            result -= result // d
        d += 1
    if m > 1:
        result -= result // m
    return result


def all_n_with_totient_le(max_deg: int) -> List[int]:
    """Return all positive integers n >= 1 satisfying phi(n) <= max_deg.

    Exact proof: if prime p divides n, then (p - 1) divides phi(n) <= max_deg,
    so every prime factor of n satisfies p <= max_deg + 1.
    """
    if max_deg < 1:
        return []
    ps = primes_up_to(max_deg + 1)
    results: List[int] = []

    def dfs(idx: int, cur_n: int, cur_phi: int) -> None:
        if idx == len(ps):
            results.append(cur_n)
            return
        # Option 0: do not use prime ps[idx]
        dfs(idx + 1, cur_n, cur_phi)
        p = ps[idx]
        next_phi = cur_phi * (p - 1)
        next_n = cur_n * p
        while next_phi <= max_deg:
            dfs(idx + 1, next_n, next_phi)
            next_phi *= p
            next_n *= p

    dfs(0, 1, 1)
    results.sort()
    return results


def cyclotomic_poly(n: int) -> List[int]:
    """Compute exact n-th cyclotomic polynomial Phi_n(lambda) in Z[lambda]."""
    if n < 1:
        raise ValueError("cyclotomic_poly requires n >= 1")
    if n in _CYCLOTOMIC_CACHE:
        return list(_CYCLOTOMIC_CACHE[n])
    # Start with lambda^n - 1
    poly = [-1] + ([0] * (n - 1)) + [1]
    d = 1
    while d * d <= n:
        if n % d == 0:
            if d < n:
                poly = zpoly_divmod_monic(poly, cyclotomic_poly(d))[0]
            other = n // d
            if other != d and other < n:
                poly = zpoly_divmod_monic(poly, cyclotomic_poly(other))[0]
        d += 1
    _CYCLOTOMIC_CACHE[n] = poly
    return list(poly)


def is_squarefree_and_cyclotomic(mu: Sequence[Union[Rat, int]]) -> Dict[str, object]:
    """Check whether monic minimal polynomial mu has only 0 or simple roots of unity.

    Performs FULL zero-root stripping tilde_mu = mu / lambda^{v_0}, checks
    gcd(tilde_mu, tilde_mu') == 1, and checks whether tilde_mu factors completely
    into distinct cyclotomic polynomials Phi_n(lambda) with phi(n) <= deg(tilde_mu).
    """
    monic_mu = poly_monic(mu)
    v0, tilde_mu = poly_strip_zero_roots(monic_mu)
    deriv = poly_derivative(tilde_mu)
    g = poly_gcd(tilde_mu, deriv)
    gcd_deg = poly_degree(g)
    squarefree = gcd_deg == 0

    rem = list(tilde_mu)
    cyclotomic_factors: List[int] = []
    deg_tilde = poly_degree(tilde_mu)
    if squarefree and deg_tilde > 0:
        candidates = all_n_with_totient_le(deg_tilde)
        for n in candidates:
            phi_n = cyclotomic_poly(n)
            if len(phi_n) - 1 > poly_degree(rem):
                continue
            q, r = poly_divmod(rem, phi_n)
            if poly_degree(r) < 0:
                cyclotomic_factors.append(n)
                rem = q
                if poly_degree(rem) == 0:
                    break

    all_roots_of_unity = squarefree and (poly_degree(rem) == 0)
    return {
        "zero_multiplicity": v0,
        "stripped_min_poly": tilde_mu,
        "gcd_poly": g,
        "gcd_deg": gcd_deg,
        "is_squarefree_nonzero": squarefree,
        "cyclotomic_factors": cyclotomic_factors,
        "all_nonzero_roots_of_unity": all_roots_of_unity,
        "passes_single_matrix_finiteness": all_roots_of_unity,
    }
