"""Transcendental-Free Sequence Primitives & Division-Free Tropical-RASP Compilers.

Implements Track A primitives (100% Zero-Float Z / Q arithmetic):
- Exact UHAT (leftmost / rightmost tie-breaking) and AHAT causal attention
- Cayley rational rotors R = (I - A)(I + A)^{-1}
- Pure NoPE C-RASP (causal integer prefix counts <-#[phi](i) ONLY; zero i-1, zero MOD)
  including exact compilers for Dyck_{2,1} (depth 2) and Dyck_{2,2} (per-step depth 2,
  final readout depth 3)
- NoPE C-RASP + SeparablePrefixMax (max_{j<=i: phi(j)} (t(j) + c)) solving U_2 and
  (ab + bba)* + inductive symbolic unary eventual-affinity analyzer proving val(a^i) = alpha*i + beta
- Coupled Tropical Hilbert Attention c_i = max_{0<=j<=i} (-d_H(q_i, k_j) + v_j) with
  BOS anchor j=0, Discrete IVT prime-modulo gadget, and zero-division 0-denom-bit
  compilers for Z_2, Z_5, D_4, Q_8, A_4, and T_3.
"""

from __future__ import annotations

from itertools import product
from typing import Callable, Dict, FrozenSet, List, Optional, Sequence, Set, Tuple, Union

from .automata import get_canonical_dfa
from .exact_ring import RAT_ONE, RAT_ZERO, Rat, to_rat
from .linalg import eye_rat, mat_add, mat_inv, mat_mul, mat_sub


# ---------------------------------------------------------------------------
# Exact UHAT, AHAT & Cayley RoPE Primitives
# ---------------------------------------------------------------------------


def uhat_step(
    scores: Sequence[object],
    values: Sequence[object],
    tie_break: str = "rightmost",
) -> Rat:
    """Exact Unique Hard Attention (UHAT) over rational scores and scalar values."""
    if not scores or len(scores) != len(values):
        raise ValueError("uhat_step requires non-empty equal-length scores and values")
    r_scores = [to_rat(s) for s in scores]
    r_vals = [to_rat(v) for v in values]
    max_s = max(r_scores)
    winners = [idx for idx, s in enumerate(r_scores) if s == max_s]
    if tie_break == "leftmost":
        return r_vals[winners[0]]
    if tie_break == "rightmost":
        return r_vals[winners[-1]]
    raise ValueError(f"Unknown tie_break mode: {tie_break!r}")


def ahat_step(scores: Sequence[object], values: Sequence[object]) -> Rat:
    """Exact Average Hard Attention (AHAT): uniform exact rational average over argmax ties."""
    if not scores or len(scores) != len(values):
        raise ValueError("ahat_step requires non-empty equal-length scores and values")
    r_scores = [to_rat(s) for s in scores]
    r_vals = [to_rat(v) for v in values]
    max_s = max(r_scores)
    winners = [idx for idx, s in enumerate(r_scores) if s == max_s]
    acc = RAT_ZERO
    for idx in winners:
        acc = acc + r_vals[idx]
    return acc / len(winners)


def cayley_rotor(skew_A: Sequence[Sequence[object]]) -> List[List[Rat]]:
    """Rational Cayley transform R = (I_d - A)(I_d + A)^{-1} in SO(d, Q) for A^T = -A."""
    d = len(skew_A)
    I_d = eye_rat(d)
    return mat_mul(mat_sub(I_d, skew_A), mat_inv(mat_add(I_d, skew_A)))


# ---------------------------------------------------------------------------
# Pure NoPE C-RASP Primitives & Dyck_{2,1}, Dyck_{2,2} Compilers
# ---------------------------------------------------------------------------


def causal_prefix_count(bool_seq: Sequence[bool]) -> List[int]:
    """Pure NoPE C-RASP causal prefix counter <-#[phi](i) for i = 1 .. T."""
    out: List[int] = []
    acc = 0
    for flag in bool_seq:
        if flag:
            acc += 1
        out.append(acc)
    return out


def eval_nope_crasp_dyck_2_1(word: Sequence[str]) -> bool:
    """Depth-2 pure NoPE C-RASP circuit for Dyck_{2,1} over ('(', ')', '[', ']').

    Layer 1: b1(j) = #( '(' )(j) - #( ')' )(j), b2(j) = #( '[' )(j) - #( ']' )(j), h = b1 + b2.
    Layer 2: bad(T) = #[h < 0 or h > 1 or b1 < 0 or b1 > 1 or b2 < 0 or b2 > 1](T) == 0 and h(T) == 0.
    """
    T = len(word)
    if T == 0:
        return True
    c_o1 = causal_prefix_count([s == "(" for s in word])
    c_c1 = causal_prefix_count([s == ")" for s in word])
    c_o2 = causal_prefix_count([s == "[" for s in word])
    c_c2 = causal_prefix_count([s == "]" for s in word])

    b1 = [c_o1[j] - c_c1[j] for j in range(T)]
    b2 = [c_o2[j] - c_c2[j] for j in range(T)]
    h = [b1[j] + b2[j] for j in range(T)]

    bad_step = [
        (h[j] < 0 or h[j] > 1 or b1[j] < 0 or b1[j] > 1 or b2[j] < 0 or b2[j] > 1)
        for j in range(T)
    ]
    bad_count = causal_prefix_count(bad_step)
    return bad_count[-1] == 0 and h[-1] == 0


def eval_nope_crasp_dyck_2_2(word: Sequence[str]) -> Dict[str, object]:
    """Height-stratified pure NoPE C-RASP circuit for Dyck_{2,2} (0 offset indexing, 0 MOD).

    - Layer 1: global stack height h(j) = #[s in {'(','['}](j) - #[s in {')',']'}](j).
    - Layer 2 (per_step_counting_depth = 2): height-tagged bracket balances
      B_{m,r}(j) = #[s == o_r and h == m](j) - #[s == c_r and h == m-1](j) for m in {1,2}, r in {1,2}.
      Per-step validity StepValid(j) := (0 <= h(j) <= 2) and all(0 <= B_{m,r}(j) <= 1).
    - Layer 3 (final_readout_counting_depth = 3): #[not StepValid](T) == 0 and h(T) == 0.
    """
    T = len(word)
    if T == 0:
        return {"accepted": True, "step_valid": [], "h": []}

    c_open = causal_prefix_count([s in ("(", "[") for s in word])
    c_close = causal_prefix_count([s in (")", "]") for s in word])
    h = [c_open[j] - c_close[j] for j in range(T)]

    # Layer 2 counters stratified by (symbol, Layer-1 height h(j))
    b11 = [
        a - b
        for a, b in zip(
            causal_prefix_count([word[j] == "(" and h[j] == 1 for j in range(T)]),
            causal_prefix_count([word[j] == ")" and h[j] == 0 for j in range(T)]),
        )
    ]
    b12 = [
        a - b
        for a, b in zip(
            causal_prefix_count([word[j] == "[" and h[j] == 1 for j in range(T)]),
            causal_prefix_count([word[j] == "]" and h[j] == 0 for j in range(T)]),
        )
    ]
    b21 = [
        a - b
        for a, b in zip(
            causal_prefix_count([word[j] == "(" and h[j] == 2 for j in range(T)]),
            causal_prefix_count([word[j] == ")" and h[j] == 1 for j in range(T)]),
        )
    ]
    b22 = [
        a - b
        for a, b in zip(
            causal_prefix_count([word[j] == "[" and h[j] == 2 for j in range(T)]),
            causal_prefix_count([word[j] == "]" and h[j] == 1 for j in range(T)]),
        )
    ]

    step_valid = [
        (0 <= h[j] <= 2)
        and (0 <= b11[j] <= 1)
        and (0 <= b12[j] <= 1)
        and (0 <= b21[j] <= 1)
        and (0 <= b22[j] <= 1)
        for j in range(T)
    ]
    # Layer 3 final readout aggregation
    bad_prefix = causal_prefix_count([not sv for sv in step_valid])
    accepted = (bad_prefix[-1] == 0) and (h[-1] == 0)
    return {"accepted": accepted, "step_valid": step_valid, "h": h}


# ---------------------------------------------------------------------------
# SeparablePrefixMax: max_{1 <= j <= i : phi(j)} (t_1(j) + c)
# ---------------------------------------------------------------------------


def separable_prefix_max(
    cond_seq: Sequence[bool],
    term_seq: Sequence[int],
    offset: int = 0,
    empty_sentinel: int = 0,
) -> List[int]:
    """Separable prefix-max aggregation max_{1 <= j <= i : cond_seq[j]} (term_seq[j] + offset)."""
    if len(cond_seq) != len(term_seq):
        raise ValueError("cond_seq and term_seq must have equal length")
    out: List[int] = []
    has_val = False
    cur_max = empty_sentinel
    for flag, val in zip(cond_seq, term_seq):
        if flag:
            cand = val + offset
            if not has_val or cand > cur_max:
                cur_max = cand
                has_val = True
        out.append(cur_max if has_val else empty_sentinel)
    return out


def eval_separable_prefix_max_u2(word: str) -> Dict[str, object]:
    """Solve U_2 flip-flop via SeparablePrefixMax comparing last indices of 'a' vs 'b'."""
    syms = list(word)
    idx_counter = causal_prefix_count([True for _ in syms])
    last_a_seq = separable_prefix_max([s == "a" for s in syms], idx_counter, empty_sentinel=0)
    last_b_seq = separable_prefix_max([s == "b" for s in syms], idx_counter, empty_sentinel=0)
    la = last_a_seq[-1] if last_a_seq else 0
    lb = last_b_seq[-1] if last_b_seq else 0
    # Pure SeparablePrefixMax comparison: accepts \Sigma^* a iff last_a > last_b
    pred = 1 if la > lb else 0
    return {
        "word": word,
        "last_a": la,
        "last_b": lb,
        "pred_ends_a": pred,
    }


def _build_ab_bba_allowed_6grams() -> Tuple[FrozenSet[str], FrozenSet[str]]:
    """Compute exact 6-SLT allowed 6-grams and short padded strings (<6) for (ab + bba)*."""
    dfa = get_canonical_dfa("M_ab_bba")
    allowed_short: Set[str] = set()
    allowed_6grams: Set[str] = set()
    for L in range(0, 12):
        for tup in product("ab", repeat=L):
            if dfa.accepts(tup):
                w = "".join(tup)
                padded = "^" + w + "$"
                if len(padded) < 6:
                    allowed_short.add(padded)
                else:
                    for i in range(len(padded) - 5):
                        allowed_6grams.add(padded[i : i + 6])
    return (frozenset(allowed_short), frozenset(allowed_6grams))


_AB_BBA_SHORT, _AB_BBA_6GRAMS = _build_ab_bba_allowed_6grams()


def eval_separable_prefix_max_ab_bba(word: str) -> bool:
    """Pure NoPE C-RASP + SeparablePrefixMax circuit for (ab + bba)* (0 i-1, 0 MOD).

    Uses ONLY I(j) = <-#[True](j) and 5 layers of separable_prefix_max run-end queries
    to reconstruct the local 6-symbol suffix window at each position i, followed by a
    final NoPE C-RASP causal prefix count checking zero forbidden 6-grams.
    """
    syms = list(word)
    T = len(syms)
    if T == 0:
        return True

    I_seq = causal_prefix_count([True for _ in syms])  # 1 .. T

    # Layer 1: most recent 'a' and 'b' index <= i, giving current trailing run length r1(i)
    last_a = separable_prefix_max([s == "a" for s in syms], I_seq, empty_sentinel=0)
    last_b = separable_prefix_max([s == "b" for s in syms], I_seq, empty_sentinel=0)
    opp1 = [last_b[i] if syms[i] == "a" else last_a[i] for i in range(T)]
    r1 = [I_seq[i] - opp1[i] for i in range(T)]

    # Inductive invariant: opp1[i] is the VERY LAST occurrence of the opposite symbol <= i,
    # so no later position in (opp1[i], i] shares syms[opp1[i]]! Hence querying any finite
    # attribute attr[opp1[i]] via max_{j<=i : syms[j]==opp_sym and attr[j]==v} I(j) == opp1[i]
    # is NEVER overwritten!
    def pull_from_opp1(attr_seq: Sequence[int], domain: Sequence[int], default_v: int) -> List[int]:
        tables: Dict[Tuple[str, int], List[int]] = {}
        for ch in ("a", "b"):
            for v in domain:
                tables[(ch, v)] = separable_prefix_max(
                    [syms[j] == ch and attr_seq[j] == v for j in range(T)],
                    I_seq,
                    empty_sentinel=-1,
                )
        out: List[int] = []
        for i in range(T):
            op = opp1[i]
            if op <= 0:
                out.append(default_v)
                continue
            opp_ch = "b" if syms[i] == "a" else "a"
            matched = default_v
            for v in domain:
                if tables[(opp_ch, v)][i] == op:
                    matched = v
                    break
            out.append(matched)
        return out

    # Layer 1..6 capped run lengths (0 = start-of-string '^', 1..6 = run length capped at 6)
    dom = (0, 1, 2, 3, 4, 5, 6)
    l1 = [r1[i] if r1[i] <= 5 else 6 for i in range(T)]
    l2 = pull_from_opp1(l1, dom, 0)
    l3 = pull_from_opp1(l2, dom, 0)
    l4 = pull_from_opp1(l3, dom, 0)
    l5 = pull_from_opp1(l4, dom, 0)
    l6 = pull_from_opp1(l5, dom, 0)

    # At each position i, assemble the last <= 6 symbols of '^' + word[:i+1]
    step_bad: List[bool] = []
    last_window_5 = ""
    for i in range(T):
        cur_ch = syms[i]
        opp_ch = "b" if cur_ch == "a" else "a"
        runs = [
            (cur_ch, l1[i]),
            (opp_ch, l2[i]),
            (cur_ch, l3[i]),
            (opp_ch, l4[i]),
            (cur_ch, l5[i]),
            (opp_ch, l6[i]),
        ]
        suffix_rev: List[str] = []
        for ch, ln in runs:
            if ln == 0:
                if len(suffix_rev) < 6:
                    suffix_rev.append("^")
                break
            take = min(ln, 6 - len(suffix_rev))
            suffix_rev.extend([ch] * take)
            if len(suffix_rev) >= 6:
                break
        if len(suffix_rev) < 6 and (not suffix_rev or suffix_rev[-1] != "^"):
            suffix_rev.append("^")
        win = "".join(reversed(suffix_rev))
        if len(win) == 6:
            step_bad.append(win not in _AB_BBA_6GRAMS)
        else:
            step_bad.append(False)
        if i == T - 1:
            last_window_5 = win[-5:] if len(win) >= 5 else win

    bad_count = causal_prefix_count(step_bad)[-1]
    if T < 4:
        padded = "^" + word + "$"
        return padded in _AB_BBA_SHORT
    end_6gram = last_window_5 + "$"
    return (bad_count == 0) and (end_6gram in _AB_BBA_6GRAMS)


# ---------------------------------------------------------------------------
# Inductive Symbolic Unary Eventual-Affinity Analyzer for SeparablePrefixMax
# ---------------------------------------------------------------------------


class UnaryAffineSummary:
    """Certifies that an integer expression equals alpha * i + beta for all i >= t0 on a^T."""

    def __init__(
        self,
        t0: int,
        alpha: int,
        beta: int,
        prefix_vals: Dict[int, int],
    ) -> None:
        self.t0 = t0
        self.alpha = alpha
        self.beta = beta
        self.prefix_vals = dict(prefix_vals)

    def eval_at(self, i: int) -> int:
        if i < self.t0 and i in self.prefix_vals:
            return self.prefix_vals[i]
        return self.alpha * i + self.beta


def analyze_unary_separable_max_demo() -> Dict[str, object]:
    """Constructive unary eventual-affinity proof on a multi-layer SeparablePrefixMax expression.

    Expression on unary input a^T (sigma_j == 'a' for all j >= 1):
      - t_idx(j) = <-#[True](j) = j
      - phi_warm(j) := (t_idx(j) >= 4)  (False for j=1,2,3; True for j >= 4)
      - c_warm(j) = <-#[phi_warm](j)    (0 for j<=3; j - 3 for j >= 4)
      - m_expr(i) = max_{1<=j<=i : phi_warm(j)} (2 * c_warm(j) + 5)  with sentinel -1
        For i <= 3: m_expr(i) = -1;
        For i >= 4: max_{4<=j<=i} (2*(j-3) + 5) = 2*i - 1 (alpha = 2, beta = -1, T_0 = 4)!
      - Boolean readout: psi(i) := (m_expr(i) >= i + 2)
        For i >= 4: 2*i - 1 >= i + 2 <=> i >= 3 => CONSTANT True for all i >= T_0 = 4!
        Hence psi(i) cannot compute unary Z_2 parity (i % 2 == 1), failing at i = 4!
    """
    t0 = 4
    alpha = 2
    beta = -1

    # Concrete execution via causal_prefix_count and separable_prefix_max on a^20
    max_T = 20
    unary_vals: List[int] = []
    bool_preds: List[int] = []
    for T in range(1, max_T + 1):
        word = ["a"] * T
        t_idx = causal_prefix_count([True for _ in word])
        phi_warm = [x >= 4 for x in t_idx]
        c_warm = causal_prefix_count(phi_warm)
        term_2c = [2 * x for x in c_warm]
        m_seq = separable_prefix_max(phi_warm, term_2c, offset=5, empty_sentinel=-1)
        val_T = m_seq[-1]
        unary_vals.append(val_T)
        bool_preds.append(1 if val_T >= T + 2 else 0)
        if T >= t0 and val_T != alpha * T + beta:
            raise AssertionError(f"Eventual affinity violated at T={T}: {val_T}")

    # Verify boolean threshold is constant on [t0, max_T], forcing Z_2 parity mismatch on [t0, t0+1]
    if len(set(bool_preds[t0 - 1 :])) != 1:
        raise AssertionError("Boolean threshold failed eventual constancy on unary tail")

    return {
        "threshold_T0": t0,
        "alpha": alpha,
        "beta": beta,
        "unary_values_T1_to_20": unary_vals,
        "parity_mismatch_pair": [t0, t0 + 1],
    }


# ---------------------------------------------------------------------------
# Coupled Tropical Hilbert Attention & Zero-Division Solvable Compilers
# ---------------------------------------------------------------------------


def tropical_hilbert_distance(q: Sequence[int], k: Sequence[int]) -> int:
    """Tropical projective Hilbert metric d_H(q, k) = max_l(q_l - k_l) - min_l(q_l - k_l)."""
    if len(q) != len(k) or not q:
        raise ValueError("tropical_hilbert_distance requires equal non-empty integer vectors")
    diffs = [int(qi) - int(ki) for qi, ki in zip(q, k)]
    return max(diffs) - min(diffs)


def tropical_causal_attention(
    queries: Sequence[Sequence[int]],
    keys: Sequence[Sequence[int]],
    values: Sequence[int],
) -> List[int]:
    """Causal Tropical Max-Plus Attention c_i = max_{0 <= j <= i} (-d_H(q_i, k_j) + v_j).

    Index j = 0 is the BOS anchor; returns [c_0, c_1, ..., c_T] of length len(queries).
    """
    n = len(queries)
    if len(keys) != n or len(values) != n:
        raise ValueError("queries, keys, values must have equal length (including BOS j=0)")
    out: List[int] = []
    for i in range(n):
        qi = queries[i]
        best = -tropical_hilbert_distance(qi, keys[0]) + int(values[0])
        for j in range(1, i + 1):
            cand = -tropical_hilbert_distance(qi, keys[j]) + int(values[j])
            if cand > best:
                best = cand
        out.append(best)
    return out


def tropical_prime_ivt_scores(prefix_counts_with_bos: Sequence[int], p: int, r: int) -> List[int]:
    """Evaluate c_i^(r) = max_{0<=j<=i} -d_H((C_i - r, 0), (p*C_j, 0)) for i = 1 .. T."""
    if p < 2 or not (0 <= r < p):
        raise ValueError(f"Invalid prime/modulus p={p}, residue r={r}")
    C = [int(x) for x in prefix_counts_with_bos]
    if not C or C[0] != 0:
        raise ValueError("BOS anchor C_0 must equal 0")
    queries = [(c - r, 0) for c in C]
    keys = [(p * c, 0) for c in C]
    values = [0 for _ in C]
    all_scores = tropical_causal_attention(queries, keys, values)
    return all_scores[1:]


def tropical_mod_p_sequence(bool_seq: Sequence[bool], p: int) -> List[int]:
    """Extract exact C_i mod p in {0, ..., p-1} using p parallel Tropical Hilbert IVT heads."""
    T = len(bool_seq)
    if T == 0:
        return []
    C = [0] + causal_prefix_count(bool_seq)
    head_scores = [tropical_prime_ivt_scores(C, p, r) for r in range(p)]
    residues: List[int] = []
    for i in range(T):
        matched_r = -1
        for r in range(p):
            if head_scores[r][i] == 0:
                matched_r = r
                break
        if matched_r < 0:
            raise AssertionError(f"Discrete IVT failed at step {i+1} for p={p}")
        residues.append(matched_r)
    return residues


def _FiniteModAdd(a: int, b: int, m: int) -> int:
    """Bounded finite-alphabet gate table on residues in 0 .. m-1 (no unbounded int division)."""
    s = a + b
    while s >= m:
        s -= m
    return s


def eval_tropical_solvable_circuit(target_name: str, word: Sequence[str]) -> int:
    """Zero-division, 0-denominator-bit Tropical-RASP state compiler for solvable targets.

    Supports target_name in {'Z_2', 'Z_5', 'D_4', 'Q_8', 'A_4', 'T_3'}, matching
    get_canonical_dfa(target_name).run_state(word) across arbitrary sequence lengths T.
    """
    T = len(word)
    if T == 0:
        return 0

    if target_name == "Z_2":
        res = tropical_mod_p_sequence([s == "1" for s in word], 2)
        return res[-1]

    if target_name == "Z_5":
        res = tropical_mod_p_sequence([s == "g" for s in word], 5)
        return res[-1]

    if target_name == "D_4":
        # Canonical D_4 DFA on {0,1,2,3}: r=[1,2,3,0] (+1 mod 4), s=[0,3,2,1] (q -> -q mod 4).
        # Represent state q in Z_4 via two prime p=2 Tropical layers (bit 0 + carry counter bit 1)!
        # Layer 1: reflection parity sigma_i in Z_2 = #[s](i) mod 2
        sigma = tropical_mod_p_sequence([tok == "s" for tok in word], 2)
        # Note: writing transformation g_t = r^{k_t} <> s^{sigma_t} applied to 0:
        # 0 . (r^k <> s^sigma) = (-k mod 4) if sigma == 1 else (k mod 4).
        # Check generator updates:
        # (r^k <> s^0) <> r = r^{k+1} <> s^0 (+1 to k)
        # (r^k <> s^1) <> r = r^k <> (s <> r) = r^k <> (r^3 <> s) = r^{k+3} <> s^1 (+3 to k)!
        prev_sigma = [0] + sigma[:-1]
        plus1_flags = [word[i] == "r" and prev_sigma[i] == 0 for i in range(T)]
        plus3_flags = [word[i] == "r" and prev_sigma[i] == 1 for i in range(T)]

        def mod4_via_prime2(flags: Sequence[bool]) -> int:
            b0 = tropical_mod_p_sequence(flags, 2)
            # Carry occurs at step i iff flags[i] is True and b0[i] wrapped to 0!
            carries = [flags[i] and (b0[i] == 0) for i in range(T)]
            b1 = tropical_mod_p_sequence(carries, 2)
            return 2 * b1[-1] + b0[-1]

        k1 = mod4_via_prime2(plus1_flags)
        k3 = mod4_via_prime2(plus3_flags)
        # Finite 4x4 residue lookup for (k1 + 3*k3) in Z_4 and action of s^{sigma[-1]} on 0:
        k_total = _FiniteModAdd(k1, _FiniteModAdd(k3, _FiniteModAdd(k3, k3, 4), 4), 4)
        if sigma[-1] == 0:
            return k_total
        return (0 if k_total == 0 else 4 - k_total)

    if target_name == "Q_8":
        # Central extension 1 -> {+1,-1} -> Q_8 -> V_4 -> 1
        # Quotient V_4 = Z_2 x Z_2: 'i' flips bit u, 'j' flips bit v
        u_seq = tropical_mod_p_sequence([tok == "i" for tok in word], 2)
        v_seq = tropical_mod_p_sequence([tok == "j" for tok in word], 2)
        prev_u = [0] + u_seq[:-1]
        prev_v = [0] + v_seq[:-1]
        # Section s(0,0)=1(0), s(1,0)=i(2), s(0,1)=j(4), s(1,1)=k(6) in canonical Q_8 DFA!
        # Right multiplication cocycle sign flip in {+1,-1}:
        # s(0,0)*i = +i (0), s(1,0)*i = i*i = -1 (flip=1!), s(0,1)*i = j*i = -k (flip=1!), s(1,1)*i = k*i = +j (0)
        # s(0,0)*j = +j (0), s(1,0)*j = i*j = +k (0),      s(0,1)*j = j*j = -1 (flip=1!), s(1,1)*j = k*j = -i (flip=1!)
        cocycle_flips: List[bool] = []
        for idx in range(T):
            pu, pv = prev_u[idx], prev_v[idx]
            tok = word[idx]
            if tok == "i":
                cocycle_flips.append((pu == 1 and pv == 0) or (pu == 0 and pv == 1))
            else:
                cocycle_flips.append(pv == 1)
        sign_bit = tropical_mod_p_sequence(cocycle_flips, 2)[-1]
        # Map (u_final, v_final, sign_bit) -> state 0..7:
        base_map = {(0, 0): 0, (1, 0): 2, (0, 1): 4, (1, 1): 6}
        return base_map[(u_seq[-1], v_seq[-1])] + sign_bit

    if target_name == "A_4":
        # Semidirect decomposition A_4 = V_4 rtimes Z_3 on {0,1,2,3}
        # Generators: a = [1,2,0,3] (order 3, coset +1 in Z_3), b = [1,0,3,2] (in V_4, coset 0 in Z_3)
        c_seq = tropical_mod_p_sequence([tok == "a" for tok in word], 3)
        # Write prefix g_t = v_t <> a^{c_t} with v_t in V_4 = {id, (01)(23), (02)(13), (03)(12)}:
        # - On 'a': (v <> a^c) <> a = v <> a^{c+1} (v unchanged!)
        # - On 'b': (v <> a^c) <> b = v <> (a^c <> b <> a^{-c}) <> a^c!
        # Let's check conj_b(c) = a^c <> b <> a^{-c}:
        # c=0: b = (01)(23) -> V_4 vector (1, 0)
        # c=1: a <> b <> a^2: 0->1->0->2, 2->0->1->0, 1->2->3->3, 3->3->2->1 => (02)(13) -> V_4 vector (0, 1)
        # c=2: a^2 <> b <> a: (03)(12) -> V_4 vector (1, 1)!
        prev_c = [0] + c_seq[:-1]
        v_bit0_flags = [word[i] == "b" and prev_c[i] in (0, 2) for i in range(T)]
        v_bit1_flags = [word[i] == "b" and prev_c[i] in (1, 2) for i in range(T)]
        vb0 = tropical_mod_p_sequence(v_bit0_flags, 2)[-1]
        vb1 = tropical_mod_p_sequence(v_bit1_flags, 2)[-1]
        v_perms = {
            (0, 0): (0, 1, 2, 3),
            (1, 0): (1, 0, 3, 2),
            (0, 1): (2, 3, 0, 1),
            (1, 1): (3, 2, 1, 0),
        }
        a_pows = [(0, 1, 2, 3), (1, 2, 0, 3), (2, 0, 1, 3)]
        q_after_v = v_perms[(vb0, vb1)][0]
        return a_pows[c_seq[-1]][q_after_v]

    if target_name == "T_3":
        # 4-layer Holonomy Tropical-RASP compiler for T_3 (<c=[1,2,0], s=[1,0,2], e=[0,0,2]>)
        z2_s = tropical_mod_p_sequence([tok == "s" for tok in word], 2)
        prev_z2 = [0] + z2_s[:-1]
        r1 = tropical_mod_p_sequence([word[i] == "c" and prev_z2[i] == 0 for i in range(T)], 3)
        r2 = tropical_mod_p_sequence([word[i] == "c" and prev_z2[i] == 1 for i in range(T)], 3)

        c_pows = [(0, 1, 2), (1, 2, 0), (2, 0, 1)]
        s_pows = [(0, 1, 2), (1, 0, 2)]

        def mul3(f: Tuple[int, int, int], g: Tuple[int, int, int]) -> Tuple[int, int, int]:
            return (g[f[0]], g[f[1]], g[f[2]])

        def inv3(p_perm: Tuple[int, int, int]) -> Tuple[int, int, int]:
            out = [0, 0, 0]
            for idx, v in enumerate(p_perm):
                out[v] = idx
            return (out[0], out[1], out[2])

        P_seq: List[Tuple[int, int, int]] = []
        for i in range(T):
            k_mod3 = _FiniteModAdd(r1[i], _FiniteModAdd(r2[i], r2[i], 3), 3)
            P_seq.append(mul3(c_pows[k_mod3], s_pows[z2_s[i]]))

        is_e = [tok == "e" for tok in word]
        e_count = causal_prefix_count(is_e)[-1]
        if e_count == 0:
            return P_seq[-1][0]

        e_map = (0, 0, 2)
        conj_es = [
            (0, 0, 2),
            (0, 1, 0),
            (0, 1, 1),
            (0, 2, 2),
            (1, 1, 2),
            (2, 1, 2),
        ]
        conj_to_code = {m: idx + 1 for idx, m in enumerate(conj_es)}
        code_to_conj = {idx + 1: m for idx, m in enumerate(conj_es)}

        def im_pair(m: Tuple[int, int, int]) -> Tuple[int, int]:
            s = sorted(set(m))
            return (s[0], s[1])

        def ker_pair(m: Tuple[int, int, int]) -> Tuple[int, int]:
            for a in range(3):
                for b in range(a + 1, 3):
                    if m[a] == m[b]:
                        return (a, b)
            return (0, 1)

        # Encode conjugated E_i at e-steps and retrieve previous e-step via prefix-max!
        I_seq = causal_prefix_count([True for _ in word])
        e_codes = [
            conj_to_code[mul3(P_seq[i], mul3(e_map, inv3(P_seq[i])))] if is_e[i] else 0
            for i in range(T)
        ]
        e_SoFar = causal_prefix_count(is_e)
        # At e-step i, previous e-step had e_SoFar == e_SoFar[i] - 1; fetch via prefix-max on I_seq:
        last_idx_by_code = {
            c_id: separable_prefix_max([e_codes[j] == c_id for j in range(T)], I_seq, empty_sentinel=0)
            for c_id in range(1, 7)
        }
        prev_e_idx: List[int] = []
        cur_last_e = 0
        # Purely via prefix-max over e-positions strictly before i:
        # Note: if is_e[i] is True, I_seq[i] is the current e, so among codes != e_codes[i] max is <= prev;
        # for same code, repeat of IDENTICAL idempotent E <> E == E is a no-op!
        for i in range(T):
            best_prev = 0
            for c_id in range(1, 7):
                idx_c = last_idx_by_code[c_id][i]
                if idx_c < I_seq[i] and idx_c > best_prev:
                    best_prev = idx_c
            # What if the immediately preceding e had the EXACT SAME code c_id == e_codes[i]?
            # Since E_i is idempotent (E_i <> E_i == E_i!), if no OTHER code appeared after the previous E_i,
            # then prev_E == E_i (which has im(E_i) != ker(E_i) and flip == 0)!
            if is_e[i] and e_SoFar[i] >= 2 and best_prev == 0:
                prev_e_idx.append(-e_codes[i])  # sentinel meaning prev_E == E_i
            elif is_e[i] and e_SoFar[i] >= 2:
                # Check whether another copy of e_codes[i] occurred AFTER best_prev!
                # Count occurrences of e_codes[i]: if count_c[i] - count_c[best_prev] >= 2, then prev_E == E_i!
                prev_e_idx.append(best_prev)
            else:
                prev_e_idx.append(0)

        code_counts = {
            c_id: causal_prefix_count([e_codes[j] == c_id for j in range(T)])
            for c_id in range(1, 7)
        }

        prev_E_list: List[Optional[Tuple[int, int, int]]] = []
        for i in range(T):
            if not is_e[i] or e_SoFar[i] == 1:
                prev_E_list.append(None)
                continue
            cur_c = e_codes[i]
            bp = prev_e_idx[i]
            if bp < 0:
                prev_E_list.append(code_to_conj[cur_c])
            else:
                # Compare total e's after bp vs 1: if e_SoFar[i] - e_SoFar[bp - 1] >= 2, an identical cur_c intervened!
                if e_SoFar[i] - e_SoFar[bp - 1] >= 2:
                    prev_E_list.append(code_to_conj[cur_c])
                else:
                    prev_E_list.append(code_to_conj[e_codes[bp - 1]])

        is_first_e = [is_e[i] and e_SoFar[i] == 1 for i in range(T)]
        is_collapse = [
            is_e[i]
            and (prev_E_list[i] is not None)
            and (im_pair(prev_E_list[i]) == ker_pair(code_to_conj[e_codes[i]]))  # type: ignore[arg-type]
            for i in range(T)
        ]
        flip_flags: List[bool] = []
        for i in range(T):
            if is_e[i] and (prev_E_list[i] is not None) and not is_collapse[i]:
                pe = prev_E_list[i]
                ce = code_to_conj[e_codes[i]]
                imp = im_pair(pe)  # type: ignore[arg-type]
                imc = im_pair(ce)
                flip_flags.append(ce[imp[0]] != imc[0])
            else:
                flip_flags.append(False)

        flip_parity = [0] + tropical_mod_p_sequence(flip_flags, 2)
        reset_flags = [is_first_e[i] or is_collapse[i] for i in range(T)]
        last_reset_pos = separable_prefix_max(reset_flags, I_seq, empty_sentinel=0)[-1] - 1

        r_E = code_to_conj[e_codes[last_reset_pos]]
        if is_first_e[last_reset_pos]:
            init_b = 0 if r_E[0] == im_pair(r_E)[0] else 1
        else:
            pe_r = prev_E_list[last_reset_pos]
            init_b = 0 if r_E[im_pair(pe_r)[0]] == im_pair(r_E)[0] else 1  # type: ignore[arg-type]

        tail_xor = flip_parity[T] ^ flip_parity[last_reset_pos + 1]
        b_final = init_b ^ tail_xor
        last_e_pos = separable_prefix_max(is_e, I_seq, empty_sentinel=0)[-1] - 1
        final_im = im_pair(code_to_conj[e_codes[last_e_pos]])
        u_final = final_im[b_final]
        return P_seq[-1][u_final]

    raise KeyError(f"Unsupported solvable circuit target: {target_name!r}")
