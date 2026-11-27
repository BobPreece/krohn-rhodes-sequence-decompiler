# Shared Schema & Interface Contract (`krohn-rhodes-sequence-decompiler`)

All agents MUST adhere strictly to this contract so `@architect`, `@formalist`, `@simulator`, and `@inquisitor` interoperate without friction.

## 1. Zero-Float Serialization Conventions
- **Rationals in JSON**: Every rational number $p/q$ ($\gcd(|p|, q) = 1, q \ge 1$) MUST be serialized as a 2-element integer list `[num, den]` (e.g. `[-66297, 78125000]`, `[1, 1]`). Pure integers are serialized as JSON `int` (arbitrary precision in Python `json`).
- **Rational Matrices in JSON**: `d x c` matrix serialized as list of rows of `[num, den]` pairs: `[[[num, den], ...], ...]`.
- **Integer Matrices in JSON**: `d x c` matrix serialized as list of rows of `int`: `[[int, ...], ...]`.
- **Polynomials over $\mathbb{Z}$ or $\mathbb{Q}$**: Coefficient list in ascending degree `[c_0, c_1, ..., c_k]` (either `int` list for $\mathbb{Z}[\lambda]$ or `[num, den]` list for $\mathbb{Q}[\lambda]$, monic for minimal/characteristic polynomials).
- **ZERO JSON floats anywhere** in `artifacts/*.json` and `examples/*.json`. External decimal parsing in `krohn_rhodes_decompiler/io_schema.py` MUST use `json.loads(raw, parse_float=parse_decimal_to_rat_pair)` and accept BOTH `[num, den]` pairs, integers, `"num/den"` strings, and raw decimal tokens (for external user JSONs).
- **Python Type Checks**: Avoid `isinstance(...)` calls in `.py` files (use `type(x) is int`, `type(x) is list`, `type(x) is tuple`, `type(x) is dict`, `type(x) is str`, etc.) so `ast_scanner.py` sees zero `isinstance` spoofing branches.
- **Timeouts**: Every CLI / script entrypoint MUST set `signal.alarm(20)` at the start of each stage (and reset `signal.alarm(0)` on completion).

## 2. Canonical Word-Order Semigroup Law
- Input word $w = \sigma_1 \sigma_2 \cdots \sigma_T \in \Sigma^*$ acts left-to-right on column state $h_t = M_{\sigma_t} h_{t-1}$.
- Therefore word-order semigroup multiplication is:
  $$M_x \diamond M_y := M_y M_x$$
  so the matrix for word $w = \sigma_1 \cdots \sigma_T$ is $M_{\sigma_1} \diamond \cdots \diamond M_{\sigma_T} = M_{\sigma_T} \cdots M_{\sigma_2} M_{\sigma_1}$.
- Right action of monoid element $m$ on state $q \in Q$: $q \cdot m = \delta(q, m)$, satisfying $(q \cdot x) \cdot y = q \cdot (x \diamond y)$.
- Green's relations on $(M, \diamond)$:
  - $a \,\mathcal{R}\, b \iff a \diamond M^1 = b \diamond M^1$
  - $a \,\mathcal{L}\, b \iff M^1 \diamond a = M^1 \diamond b$
  - $a \,\mathcal{J}\, b \iff M^1 \diamond a \diamond M^1 = M^1 \diamond b \diamond M^1$
  - $\mathcal{H} = \mathcal{R} \cap \mathcal{L}$, $\mathcal{D} = \mathcal{R} \circ \mathcal{L} = \mathcal{L} \circ \mathcal{R}$ (equals $\mathcal{J}$ for finite monoids).

## 3. `artifacts/theorem_ledger.json` Top-Level Schema
```json
{
  "schema_version": 1,
  "generator": "krohn_rhodes_decompiler",
  "claims": {
    "TRAP_1": {
      "claim_id": "TRAP_1",
      "title": "...",
      "verdict": "CERTIFIED_EXACT",
      "complexity_regime": "E1_UNCONDITIONAL",
      "statement": "...",
      "witness": { ... }
    }
  }
}
```
Allowed `verdict` values: `"CERTIFIED_EXACT"`, `"FALSIFIED_COUNTEREXAMPLE"`, `"OPEN_BUDGET_EXCEEDED"`.
Allowed `complexity_regime` values: `"E1_UNCONDITIONAL"`, `"E2_CONDITIONAL_TC0_NEQ_NC1"`, `"E3_BUDGET_GUARDED"`.

## 4. Gate 0 Witness Schemas (`TRAP_1` .. `TRAP_9`)
Each trap's `"witness"` dict MUST contain the following exact keys (checked from scratch by `formalist/cert_kernel.py`):

- **`TRAP_1`**:
  - `"y2_T6"`: `[49, 120]`
  - `"y2_T12"`: `[86021, 332640]`
  - `"y2_T60"`: `[num_60, 193814243295544634018256000]`
  - `"T60_denom_bits"`: `88`
  - `"primes_30_to_60"`: `[31, 37, 41, 43, 47, 53, 59]`
  - `"crasp_T60_counter_bits"`: `6`
  - `"layer1_trace_T12"`: list of 12 `[num, den]` values for $y_1^{(1)}..y_{12}^{(1)}$

- **`TRAP_2`**:
  - `"M_a"`: `[[1, 1], [0, 0]]`, `"M_b"`: `[[0, 0], [1, 1]]`
  - `"elements"`: dict mapping `"I"`, `"a"`, `"b"` to 2x2 int matrices
  - `"cayley_table_word_order"`: 3x3 table of `"I"|"a"|"b"` under $M_x \diamond M_y = M_y M_x$
  - `"r_classes"`: `[["I"], ["a", "b"]]`
  - `"l_classes"`: `[["I"], ["a"], ["b"]]`
  - `"idempotents"`: `["I", "a", "b"]`
  - `"r_omega_violation"`: `{"x": "a", "y": "b", "lhs": "a", "rhs": "b"}` verifying $(x \diamond y^\omega)^\omega \diamond x \neq (x \diamond y^\omega)^\omega$
  - `"contraction_obstruction"`: `{"test_vector": [1, 1], "norm_sq_in": 2, "norm_sq_Ma_out": 4, "symmetric_collapse_identity": "E_b = E_b^T = (E_b E_a)^T = E_a^T E_b^T = E_a E_b = E_a"}`

- **`TRAP_3`**:
  - `"A"`: `[[[0, 1], [-1, 2]], [[1, 2], [0, 1]]]`
  - `"R"`: `[[[3, 5], [4, 5]], [[-4, 5], [3, 5]]]`
  - `"R5"`: `[[[-237, 3125], [-3116, 3125]], [[3116, 3125], [-237, 3125]]]`
  - `"powers_1_to_20"`: list of 20 entries `{"T": T, "R_T": 2x2 rat matrix, "reduced_denom": 5**T}`

- **`TRAP_4`**:
  - `"u_s1"`: `[1, -1]`, `"u_s2"`: `[0, 1]`
  - `"s1"`: `[[0, 1], [1, 0]]`, `"s2"`: `[[1, 0], [0, -1]]`
  - `"cayley_elements"`: list of 8 `{"name": str, "matrix": 2x2 int matrix, "rank_I_minus_M": int}`
  - `"k_gen"`: `1`, `"k_cayley"`: `2`

- **`TRAP_5`**:
  - `"elements"`: list of 8 `{"name": str, "matrix": 4x4 int matrix, "det_I_minus_M": int, "rank_I_minus_M": int, "householder_normals": list of 0 or 4 rat vectors [u_1..u_k] where each u_i is list of 4 [num, den]}` (verifying $H(u_1)H(u_2)H(u_3)H(u_4) = M$ and $\det M = 1$)
  - `"k_gen"`: `4`, `"k_cayley"`: `4`

- **`TRAP_6`**:
  - `"M_a"`: 2x2 rat matrix `[[[1,1],[1,3]], [[0,1],[0,1]]]`, `"M_b"`: `[[[0,1],[0,1]], [[3,1],[1,1]]]`
  - `"semigroup_size"`: `2`
  - `"B_lambda"`: 2x2 rat matrix `[[[1,3],[0,1]], [[0,1],[1,1]]]`
  - `"B_lambda_inv"`: 2x2 rat matrix `[[[3,1],[0,1]], [[0,1],[1,1]]]`
  - `"Z_conjugated"`: `{"a": [[1, 1], [0, 0]], "b": [[0, 0], [1, 1]]}`
  - `"added_bits_per_step"`: `0`

- **`TRAP_7`**:
  - `"a_0"`: `[4, 5]`, `"b_0"`: `[0, 1]`, `"a_1"`: `[-4, 5]`, `"b_1"`: `[-1, 8]`, `"h0"`: `[1, 1]`
  - `"spectral_radius_abs"`: `[4, 5]`
  - `"tested_strings_len_1_to_9"`: `1022`, `"passed_strings_len_1_to_9"`: `1022`
  - `"shortest_falsifier"`: `"1000000001"`
  - `"falsifier_length"`: `10`
  - `"falsifier_h_final"`: `[-66297, 78125000]`
  - `"expected_parity_output"`: `1`, `"actual_rnn_output"`: `0`

- **`TRAP_8`**:
  - `"u1"`: `[0, 1, 0]`, `"u2"`: `[-50, 69, 0]`, `"u2_norm_sq"`: `7261`
  - `"R_bf16_scaled_7261"`: `[[2261, -6900, 0], [6900, 2261, 0], [0, 0, 7261]]`
  - `"T_star"`: `252`
  - `"X_251"`: int, `"Y_251"`: int, `"S5_251"`: int (must be `< 0`)
  - `"X_252"`: int, `"Y_252"`: int, `"S5_252"`: int (must be `> 0`)
  - `"reversed_order_T_star"`: `1`, `"reversed_S5_1"`: int (must be `> 0`)

- **`TRAP_9`**:
  - `"part_a"`: `{"M_a": [[1,1,0],[0,-1,0],[0,0,1]], "M_b": [[1,0,0],[0,-1,0],[0,0,1]], "product_Ma_Mb": [[1,-1,0],[0,1,0],[0,0,1]], "min_poly_product": [1, -2, 1], "stripped_min_poly": [1, -2, 1], "gcd_deg": 1, "is_finite": false}`
  - `"part_b"`: `{"N": [[0,1,0],[0,0,1],[0,0,0]], "min_poly_N": [0, 0, 0, 1], "zero_multiplicity": 3, "stripped_min_poly": [1], "gcd_deg": 0, "semigroup_size": 3, "is_finite": true}`
  - `"part_c"`: `{"X": [[0,-1,0],[-1,0,1],[1,0,0]], "Y": [[-1,-1,0],[1,-1,-1],[-1,1,1]], "mortal_word": "YXYXXXYXY", "mortal_length": 9, "no_zero_up_to_len": 8, "budget_capped_infinite_pair_verdict": "OPEN_BUDGET_EXCEEDED", "budget_capped_regime": "E3_BUDGET_GUARDED"}`


## 5. Wave 1 Research Track Witness Schemas (`A1`, `A2`, `B1`, `B2`, `C1`, `C2`, `C3`, `D1`, `D2`)

`artifacts/theorem_ledger.json` in Wave 1 MUST contain all 18 claims: `TRAP_1`..`TRAP_9` (unchanged schema from §4) PLUS `A1`, `A2`, `B1`, `B2`, `C1`, `C2`, `C3`, `D1`, `D2` using the exact witness keys below so `formalist/cert_kernel.py` verifies all 18 claims from first principles:

### Claim `A1` (`verdict: "CERTIFIED_EXACT"`, `complexity_regime: "E1_UNCONDITIONAL"`)
- `"gl2_q_finite_orders"`: `[1, 2, 3, 4, 6]`
- `"gl2_q_order_witnesses"`: dict mapping `"1"`, `"2"`, `"3"`, `"4"`, `"6"` to 2x2 rat matrices `M` (`M^n == I_2` and `M^k != I_2` for `1 <= k < n`).
- `"cyclotomic_degree_obstructions"`: dict mapping `"5": 4, "7": 6, "8": 4, "9": 6, "10": 4, "12": 4` (`phi(n) > 2`).
- `"so2_q_finite_orders"`: `[1, 2, 4]`
- `"so2_q_order_witnesses"`: dict mapping `"1"`, `"2"`, `"4"` to 2x2 rat matrices `M` (`M^T M == I_2`, `det(M) == 1`, exact order `n`).
- `"so2_q_order3_gram_obstruction"`: `{"C3_matrix": [[0, -1], [1, -1]], "invariant_gram": [[2, -1], [-1, 2]], "det_gram": 3, "v3_det": 1}` (certifying $M^\top G M = G$, $\det G = 3$ has odd $3$-adic valuation, blocking congruence to $I_2$).
- `"primitives_demo"`:
  - `"uhat_leftmost_vs_rightmost"`: `{"scores": [[1,1], [2,1], [2,1]], "values": [[10,1], [20,1], [30,1]], "leftmost": [20,1], "rightmost": [30,1]}`
  - `"metric_reflection_check"`: `{"G": [[2, -1], [-1, 2]], "u": [1, 0], "H_G": 2x2 rat matrix, "P_G": 2x2 rat matrix}` (certifying $H_G^2 = I_2$, $H_G^\top G H_G = G$, $P_G^2 = P_G$, $(G P_G)^\top = G P_G$).

### Claim `A2` (`verdict: "CERTIFIED_EXACT"`, `complexity_regime: "E1_UNCONDITIONAL"`)
- `"part_1_separable_prefix_max"`:
  - `"u2_traces"`: list of `>= 8` `{"word": str, "last_a": int, "last_b": int, "pred_ends_a": int, "exact_u2": int}`
  - `"ab_bba_star_exhaustive_len_le_9"`: `{"total_words": 1023, "accepted_count": int, "mismatches": 0, "accepted_words_len_le_6": list[str]}`
  - `"unary_eventual_affinity"`: `{"threshold_T0": int, "alpha": int, "beta": int, "unary_values_T1_to_20": list[int], "parity_mismatch_pair": [int, int]}` (certifying for $i \ge T_0$, value $= \alpha i + \beta$ and boolean threshold is constant on $[T_0, 20]$, hence disagrees with $\mathbb{Z}_2$ parity on either $T_0$ or $T_0 + 1$).
- `"part_2_coupled_tropical_hilbert"`:
  - `"prime_ivt_verified_primes"`: `[2, 3, 5, 7]`
  - `"prime_ivt_sample_traces"`: list of `{"p": int, "r": int, "prefix_counts": list[int], "tropical_scores": list[int]}` (each score computed via $\max_{0 \le j \le i} -d_H((C_i - r, 0), (p C_j, 0))$ with $C_0 = 0$; `cert_kernel` recomputes $d_H$ from scratch and verifies `score == 0 iff C_i % p == r else score <= -1` and `0` divisions).
  - `"solvable_group_circuits"`: dict for `"Z_2"`, `"Z_5"`, `"D_4"`, `"Q_8"`, `"A_4"`, `"T_3"`, each containing `{"max_length_tested": 80, "num_words_tested": int, "mismatches": 0, "max_denominator": 1, "sample_io": list[{"word": list[str], "expected_state": int, "circuit_state": int}]}` (`cert_kernel` verifies sample trajectories and `max_denominator == 1`).

### Claim `B1` (`verdict: "CERTIFIED_EXACT"`, `complexity_regime: "E1_UNCONDITIONAL"`)
- `"holonomy_witnesses"`: list of entries for `"U_2"`, `"T_3"`, `"A_4"`, `"A_5"`, each containing:
  - `"name"`: str
  - `"num_min_states"`: int
  - `"alphabet"`: list[str]
  - `"generator_transforms"`: dict[str, list[int]] (right-action maps `q -> q.sigma` on `0..num_min_states-1`)
  - `"monoid_size"`: int
  - `"reachable_image_subsets_count"`: int (must satisfy `<= monoid_size`)
  - `"power_set_size_avoided"`: int (`2 ** num_min_states`)
  - `"num_r_classes"`: int, `"num_l_classes"`: int, `"num_h_classes"`: int, `"num_j_classes"`: int, `"num_idempotents"`: int
  - `"tier"`: str
  - `"cascade_levels"`: list[{"level": int, "kind": "a_flipflop" | "solvable_group" | "non_solvable_group", "max_group_order": int, "tiles_count": int}]
- `"budget_guard_witness"`: `{"target": "S_5", "num_states": 5, "generator_transforms": dict[str, list[int]], "budget_cap": 50, "triggered_verdict": "OPEN_BUDGET_EXCEEDED", "triggered_regime": "E3_BUDGET_GUARDED"}`

### Claim `B2` (`verdict: "CERTIFIED_EXACT"`, `complexity_regime: "E2_CONDITIONAL_TC0_NEQ_NC1"`)
*(Top-level regime is `E2_CONDITIONAL_TC0_NEQ_NC1` because Tier 6 `TC^0` vs `NC^1` depth separation is conditional on `TC^0 != NC^1`, while Tiers 1–5 algebraic & NoPE `C-RASP` separations carry per-row `"unconditional_algebraic": true`.)*
- `"master_table"`: list of 13 dicts in exact order `["U_2", "D_1", "Dyck_2_1", "Dyck_2_2", "M_ab_bba", "M_ab_aabb", "Z_5", "D_4", "Q_8", "A_4", "T_3", "A_5", "S_5"]` with expected `monoid_size` `[3, 6, 11, 60, 26, 21, 5, 8, 8, 12, 27, 60, 120]`, each containing:
  - `"name"`: str
  - `"num_states"`: int
  - `"generator_transforms"`: dict[str, list[int]]
  - `"monoid_size"`: int
  - `"num_r_classes"`: int, `"num_l_classes"`: int, `"num_h_classes"`: int, `"num_j_classes"`: int, `"num_idempotents"`: int
  - `"is_r_trivial"`: bool, `"is_r_omega"`: bool, `"is_aperiodic"`: bool, `"is_solvable"`: bool
  - `"tier_index"`: int (`1..6`), `"tier_name"`: str
  - `"circuit_barrier_regime"`: `"E1_UNCONDITIONAL"` for `tier_index <= 5`, `"E2_CONDITIONAL_TC0_NEQ_NC1"` for `tier_index == 6`
- `"dyck_nope_crasp_verification"`:
  - `"dyck_2_1_exhaustive_len_le_6"`: `{"total_words": 5461, "accepted_count": int, "mismatches": 0, "counting_depth_final_readout": 2}`
  - `"dyck_2_2_exhaustive_len_le_6"`: `{"total_words": 5461, "accepted_count": int, "mismatches": 0, "per_step_counting_depth": 2, "final_readout_counting_depth": 3, "depth2_final_only_indistinguishable_pair": ["[()]([])", "([)][(])"]}`
- `"parikh_separation_ab_bba"`:
  - `"generators"`: `["ab", "bba"]`
  - `"parikh_matrix"`: `[[1, 1], [1, 2]]`
  - `"parikh_det"`: `1`
  - `"anagram_collision_pair"`: `{"valid_word": "abbba", "invalid_word": "babba", "counts_a_b": [2, 3], "valid_in_L": true, "invalid_in_L": false}`

### Claim `C1` (`verdict: "CERTIFIED_EXACT"`, `complexity_regime: "E1_UNCONDITIONAL"`)
- `"conjugated_semigroups"`: list of entries for `"U_2_rat"`, `"Dyck_2_1_rat"`, `"Dyck_2_2_rat"`, `"T_3_rat"`, `"A_5_cartan_rat"`, `"S_5_cartan_rat"`, each containing:
  - `"name"`: str, `"dim"`: int, `"semigroup_size"`: int, `"is_singular"`: bool
  - `"generators_Q"`: dict[str, rat_matrix]
  - `"B_lambda"`: rat_matrix, `"B_lambda_inv"`: rat_matrix
  - `"generators_Z"`: dict[str, int_matrix] (`cert_kernel` verifies `B_lambda * B_lambda_inv == I_d`, `B_lambda_inv * M_Q * B_lambda == M_Z` in `M_d(Z)`, and single-matrix finiteness gate on generators!)
  - `"added_bits_per_step"`: `0`

### Claim `C2` (`verdict: "CERTIFIED_EXACT"`, `complexity_regime: "E1_UNCONDITIONAL"`)
- `"staircase_triples"`:
  - `"Z_5"`: `{"dims": [2, 4, 5], "gl4_z_generators": dict[str, 4x4 int_matrix], "o5_q_generators": dict[str, 5x5 rat_matrix], "order": 5}`
  - `"A_5"`: `{"dims": [3, 4, 5], "gl4_z_generators": dict[str, 4x4 int_matrix], "o5_q_generators": dict[str, 5x5 rat_matrix], "order": 60}`
  - `"S_5"`: `{"dims": [4, 4, 5], "gl4_z_generators": dict[str, 4x4 int_matrix], "o5_q_generators": dict[str, 5x5 rat_matrix], "order": 120}`
- `"phi5_gram_obstruction"`:
  - `"companion_C5"`: 4x4 int_matrix
  - `"gram_basis"`: list of two 4x4 rat_matrices `[G_u, G_v]` spanning `{G : C_5^T G C_5 = G}`
  - `"sample_uv_pairs"`: list of `{"u": int, "v": int, "det_G": [num, den], "formula_val": [num, den], "v5_det": int}` (verifying $\det G(u,v) = 5 \left(\frac{4v^2 + 2uv - u^2}{4}\right)^2$ and odd $5$-adic valuation $v_5(\det G) \equiv 1 \pmod 2$!).
- `"a4_cartan_reflections"`:
  - `"G_A4"`: `[[2, -1, 0, 0], [-1, 2, -1, 0], [0, -1, 2, -1], [0, 0, -1, 2]]`
  - `"simple_reflections_Z"`: list of four 4x4 int_matrices `[H_1, H_2, H_3, H_4]` (`cert_kernel` verifies `H_i == H_{G_A4}(e_i)` in `GL_4(Z)`, `H_i^2 == I_4`, `H_i^T G_A4 H_i == G_A4`, and generates `|S_5| == 120` with even subgroup `|A_5| == 60`!).

### Claim `C3` (`verdict: "CERTIFIED_EXACT"`, `complexity_regime: "E1_UNCONDITIONAL"`)
- `"dic3_hasse_witt_jump"`:
  - `"order"`: `12`
  - `"gl4_z_generators"`: `{"a": 4x4 int_matrix, "x": 4x4 int_matrix}` (`|G| == 12`, `a^6 == I_4`, `x^2 == a^3 == -I_4`, `x^{-1} a x == a^{-1}` — central-involution-faithful spinor representation over division algebra $B = (-1, -3)/\mathbb{Q}$)
  - `"invariant_gram_G4"`: 4x4 rat_matrix
  - `"congruence_P4"`: 4x4 rat_matrix (`P4^T G4 P4 == diag(1, 1, 3, 3)`)
  - `"diag_d4"`: `[[1, 1], [1, 1], [3, 1], [3, 1]]`
  - `"det_diag_d4"`: `[9, 1]`, `"det_sqrt"`: `[3, 1]`
  - `"hasse_witt_d4"`: `{"p2": -1, "p3": -1, "I4_p2": 1, "I4_p3": 1}`
  - `"hasse_witt_d5_augmented"`: `{"diag_d5": [[1,1],[1,1],[3,1],[3,1],[1,1]], "p2": -1, "p3": -1, "I5_p2": 1, "I5_p3": 1}` (blocks spinor $W_4 \oplus \mathbb{Q}_{\mathrm{triv}}$ in $O(5, \mathbb{Q})$)
  - `"lagrange_four_square_L"`: `[[1, 1, 1, 0], [1, -1, 0, 1], [1, 0, -1, -1], [0, -1, 1, -1]]` (`L^T L == 3 I_4`)
  - `"o6_q_generators"`: `{"a": 6x6 rat_matrix, "x": 6x6 rat_matrix}` (`Q^T Q == I_6`, central-involution-faithful `a^3 == -I_6` or faithful spinor lift of order `12`)
  - `"reducible_subdirect_escape"`:
    - `"reducible_gl4_z_generators"`: `{"a": 4x4 int_matrix, "x": 4x4 int_matrix}` (`A_{4,red} = diag(-I_2, C_3)`, `X_{4,red} = diag([[0,-1],[1,0]], [[0,1],[1,0]])`, order `12`)
    - `"reducible_gram_basis"`: list of two 4x4 rat_matrices spanning `{G in Sym_4(Q) : M^T G M = G}`
    - `"reducible_sample_gram"`: 4x4 rat_matrix (`diag(1, 1) (+) [[2, -1], [-1, 2]]`)
    - `"reducible_det_gram"`: `[3, 1]`, `"reducible_v3_det"`: `1` (odd 3-adic valuation `v_3(3 c_1^2 c_2^2) == 1 mod 2`, blocking reducible `2 (+) 2` embeddings into `O(4, Q)`)
    - `"subdirect_o5_z_generators"`: `{"a": 5x5 int_matrix, "x": 5x5 int_matrix}` (`A_5 = diag(-I_2, P_{(123)})`, `X_5 = diag([[0,-1],[1,0]], P_{(12)})` in `O(5, Z)`, Remak subdirect embedding `Dic_3 -> Z_4 x S_3 -> O(2, Z) (+) O(3, Z)` of exact order `12`)
  - `"dims_glz_vs_oq"`: `{"d_O_R": 4, "d_GL_Z": 4, "d_O_Q_global": 5, "d_O_Q_spin": 6, "delta_orth_global": 1, "delta_orth_spin": 2}`
- `"binary_tetrahedral_2T"`:
  - `"order"`: `24`
  - `"o4_q_generators"`: `{"i": 4x4 int_matrix, "j": 4x4 int_matrix, "omega": 4x4 rat_matrix}` (Hurwitz rotor $M_\omega = \frac{1}{2}(-I_4 + M_i + M_j + M_k)$ of order `3` and trace $\operatorname{Tr}(M_\omega) = -2$, generating $|2T| = 24$ inside $O(4, \mathbb{Q})$)
  - `"omega_householder_normals"`: list of 4 rat vectors (`H(u_1)H(u_2)H(u_3)H(u_4) == M_omega`)
  - `"gl4_z_generators"`: `{"i": 4x4 int_matrix, "j": 4x4 int_matrix, "omega_Z": 4x4 int_matrix}` (HNF $\mathbb{Z}$-conjugation of the Hurwitz lattice into $\mathrm{GL}_4(\mathbb{Z})$ of exact order `24`)
  - `"b4_order3_trace_set"`: `[1]` (exhaustive enumeration of all $384$ signed-permutation matrices in $B_4 = O(4, \mathbb{Z})$, certifying that every order-3 element satisfies $\operatorname{Tr}(g) = +1 \neq -2$)
- `"projection_unimodular_split"`:
  - `"unit_norm_u"`: `[1, 0]`, `"P_unit"`: `[[0, 0], [0, 1]]` (in $M_2(\mathbb{Z})$)
  - `"non_unit_u"`: `[1, 1]`, `"P_non_unit"`: `[[[1,2], [-1,2]], [[-1,2], [1,2]]]` (not in $M_2(\mathbb{Z})$ because $\operatorname{Tr}(I - P(u)) = 1$ yet $(I - P(u))_{ii} = u_i^2 / \|u\|_2^2 \in \mathbb{Z} \implies u_i^2 \in \{0, \|u\|_2^2\} \implies \|u\|_2^2 = 1$ for primitive $u \in \mathbb{Z}^d$!).

### Claim `D1` (`verdict: "CERTIFIED_EXACT"`, `complexity_regime: "E1_UNCONDITIONAL"`)
- `"cliff_table"`:
  - `"bf16_prefix_stall_N"`: `257` (`fl_8(256) == 256`, `fl_8(257) == 256`)
  - `"bf16_ahat_tie_N"`: `257` (`fl_8(1/256) != fl_8(1/257)` or normalizer sum `257 -> 256` tie — verify exact integer normalizer cliff at `257`)
  - `"bf16_dyck_midpoint_T"`: `512` (`513/2` vs `512/2`: at `T = 512`, `256 + 1 == 257 -> 256` in `fl_8`!)
  - `"bf16_a5_householder_T_star"`: `252`
  - `"fp32_prefix_stall_N"`: `16777217` (`fl_24(16777216) == 16777216`, `fl_24(16777217) == 16777216`)
- `"parasitic_wb_recovery"`:
  - `"group"`: `"A_5"` (or `"S_5"`), `"generators_M"`: dict[str, rat_matrix], `"parasitic_wb"`: dict[str, rat_vec], `"h0"`: rat_vec
  - `"train_horizon"`: `16`, `"extrapolation_horizon"`: `256`
  - `"drift_falsifier_with_wb"`: `{"word": list[str], "length": int, "expected_class": int, "corrupted_class": int}`
  - `"stripped_wb_exact_monoid_size"`: int (`60` or `120`), `"stripped_wb_verified_horizon"`: `256`, `"stripped_wb_mismatches"`: `0`

### Claim `D2` (`verdict: "CERTIFIED_EXACT"`, `complexity_regime: "E1_UNCONDITIONAL"`)
- `"lll_bisimulation_demos"`:
  - `"certified_snapped_a5"`: `{"max_noise_num": int, "noise_den": int, "snapped_exact_match": true, "conjugated_Z_generators": dict[str, int_matrix], "minimized_states": int, "monoid_size": 60, "transducer_exec_verified_words": int}`
  - `"falsified_impostor"`: `{"shortest_falsifier": "1000000001", "falsifier_length": 10}`
- `"tournament_summary_check"`: `{"seed": 20261126, "total_instances": int, "certified_exact_count": int, "falsified_counterexample_count": int, "open_budget_exceeded_count": int, "all_certificates_verified": true}` (`total_instances >= 500`!)
