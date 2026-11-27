"""Pure-integer deterministic 64-bit SplitMix64 PRNG for simulation sweeps.

Constitutional guarantees:
- 100% Python 3 standard library (`python3 -I` safe).
- Zero floating-point or complex numbers, zero `/` division, zero `isinstance`.
- Bit-exact reproducibility from `DEFAULT_SEED = 20261126`.
"""

from math import gcd

DEFAULT_SEED = 20261126
_MASK64 = 0xFFFFFFFFFFFFFFFF
_GOLDEN_GAMMA = 0x9E3779B97F4A7C15
_MIX_C1 = 0xBF58476D1CE4E5B9
_MIX_C2 = 0x94D049BB133111EB
_TWO64 = 1 << 64


class SplitMix64:
    """Deterministic 64-bit SplitMix64 pseudorandom integer generator."""

    def __init__(self, seed: int = DEFAULT_SEED) -> None:
        if type(seed) is not int:
            raise TypeError("SplitMix64 seed must be an exact int")
        self.initial_seed = seed
        self.state = seed & _MASK64

    def clone(self) -> "SplitMix64":
        """Return an exact state-identical copy of this generator."""
        dup = SplitMix64(self.initial_seed)
        dup.state = self.state
        return dup

    def fork(self, stream_tag: int = 0) -> "SplitMix64":
        """Derive an independent deterministic child stream."""
        if type(stream_tag) is not int:
            raise TypeError("stream_tag must be an exact int")
        mixed = (self.next_u64() ^ ((stream_tag * _GOLDEN_GAMMA) & _MASK64)) & _MASK64
        return SplitMix64(mixed)

    def next_u64(self) -> int:
        """Advance state and return an unbiased 64-bit unsigned integer."""
        self.state = (self.state + _GOLDEN_GAMMA) & _MASK64
        z = self.state
        z = ((z ^ (z >> 30)) * _MIX_C1) & _MASK64
        z = ((z ^ (z >> 27)) * _MIX_C2) & _MASK64
        z = (z ^ (z >> 31)) & _MASK64
        return z

    def rand_below(self, upper: int) -> int:
        """Return an unbiased integer strictly in `[0, upper - 1]`."""
        if type(upper) is not int or upper <= 0:
            raise ValueError("upper bound must be a positive int")
        if upper == 1:
            return 0
        if upper <= _TWO64:
            threshold = (_TWO64 // upper) * upper
            while True:
                candidate = self.next_u64()
                if candidate < threshold:
                    return candidate % upper
        bits = upper.bit_length()
        words = (bits + 63) // 64
        mask = (1 << bits) - 1
        while True:
            acc = 0
            for _ in range(words):
                acc = (acc << 64) | self.next_u64()
            acc &= mask
            if acc < upper:
                return acc

    def rand_int(self, lo: int, hi: int) -> int:
        """Return an unbiased integer in the closed interval `[lo, hi]`."""
        if type(lo) is not int or type(hi) is not int:
            raise TypeError("lo and hi must be exact ints")
        if lo > hi:
            raise ValueError("lo must be <= hi")
        return lo + self.rand_below(hi - lo + 1)

    def choice(self, seq):
        """Select a uniformly random element from a non-empty indexable sequence."""
        n = len(seq)
        if n == 0:
            raise IndexError("cannot choose from an empty sequence")
        return seq[self.rand_below(n)]

    def shuffle(self, lst: list) -> list:
        """In-place Fisher-Yates shuffle returning `lst`."""
        if type(lst) is not list:
            raise TypeError("shuffle expects a Python list")
        n = len(lst)
        for i in range(n - 1, 0, -1):
            j = self.rand_below(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst

    def rand_rat(
        self,
        max_num: int,
        max_den: int,
        allow_zero: bool = True,
        signed: bool = True,
    ) -> tuple:
        """Sample a reduced rational `(num, den)` with `gcd(|num|, den) == 1, den >= 1`."""
        if type(max_num) is not int or type(max_den) is not int:
            raise TypeError("max_num and max_den must be exact ints")
        if max_den < 1:
            raise ValueError("max_den must be >= 1")
        if allow_zero:
            if max_num < 0:
                raise ValueError("max_num must be >= 0")
            if signed:
                raw_num = self.rand_int(-max_num, max_num)
            else:
                raw_num = self.rand_int(0, max_num)
        else:
            if max_num < 1:
                raise ValueError("max_num must be >= 1 when allow_zero is False")
            mag = self.rand_int(1, max_num)
            if signed and self.rand_below(2) == 1:
                raw_num = -mag
            else:
                raw_num = mag
        raw_den = self.rand_int(1, max_den)
        if raw_num == 0:
            return (0, 1)
        g = gcd(abs(raw_num), raw_den)
        return (raw_num // g, raw_den // g)

    def rand_signed_perm_matrix(
        self, d: int, det_one: bool = False
    ) -> list:
        """Sample a uniform `d x d` signed permutation matrix in `O(d, Z)` (or `SO(d, Z)`)."""
        if type(d) is not int or d < 1:
            raise ValueError("dimension d must be an int >= 1")
        cols = list(range(d))
        self.shuffle(cols)
        signs = [1 if self.rand_below(2) == 0 else -1 for _ in range(d)]
        if det_one:
            inversions = 0
            for i in range(d):
                ci = cols[i]
                for j in range(i + 1, d):
                    if ci > cols[j]:
                        inversions += 1
            det_sign = -1 if (inversions & 1) == 1 else 1
            for s in signs:
                det_sign *= s
            if det_sign == -1:
                signs[0] = -signs[0]
        mat = []
        for r in range(d):
            row = [0] * d
            row[cols[r]] = signs[r]
            mat.append(row)
        return mat

    def rand_word(self, alphabet, length: int) -> list:
        """Sample a random sequence of `length` tokens from `alphabet`."""
        if type(length) is not int or length < 0:
            raise ValueError("length must be a non-negative int")
        return [self.choice(alphabet) for _ in range(length)]


def make_prng(seed: int = DEFAULT_SEED) -> SplitMix64:
    """Create a fresh SplitMix64 generator with default tournament seed."""
    return SplitMix64(seed)
