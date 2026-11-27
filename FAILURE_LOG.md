# Unredacted Adversarial Audit & Failure Log (`FAILURE_LOG.md`)

**Auditor:** `@inquisitor`  
**Repository:** `krohn-rhodes-sequence-decompiler`  
**Policy:** Zero redactions. Every static firewall catch, proof-kernel tamper rejection, word-order $\mathcal{R}/\mathcal{L}$ probe, nilpotent guard probe, SVG geometric/overlap defect, and remediation across Waves 0–3 is logged chronologically below.

---

## Wave 0 — Constitutional Firewall & Zero-Float Integer SVG Auditor Deployment

### 1. Deployed Audit Infrastructure
1. **`inquisitor/ast_scanner.py`** (`signal.alarm(20)` per scan stage):
   - **Python AST Gate (`ast.parse`)**:
     - Blocks all `float` and `complex` constants (`ast.Constant`).
     - Blocks all `float` and `complex` calls, references, and type annotations (`ast.Name`).
     - Blocks `.limit_denominator` (`ast.Attribute`), dynamic `getattr` bypasses, and `builtins.float` / `builtins.complex` / `builtins.isinstance`.
     - Blocks all transcendental / floating-point `math.*` symbols (`sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2`, `sinh`, `cosh`, `tanh`, `asinh`, `acosh`, `atanh`, `exp`, `expm1`, `exp2`, `log`, `log2`, `log10`, `log1p`, `sqrt`, `pow`, `hypot`, `fmod`, `fabs`, `copysign`, `isclose`, `isnan`, `isinf`, `isfinite`, `ldexp`, `frexp`, `modf`, `trunc`, `ulp`, `nextafter`, `pi`, `e`, `tau`, `inf`, `nan`, `erf`, `erfc`, `gamma`, `lgamma`, `degrees`, `radians`, `dist`, `remainder`, `fma`) including aliased module imports and `from math import ...`, while permitting exact integer `math.gcd`, `math.lcm`, `math.isqrt`, `math.comb`, `math.perm`, `math.factorial`, `math.prod`.
     - Blocks float-returning `random.*` functions (`random`, `uniform`, `gauss`, `normalvariate`, etc.).
     - Blocks `isinstance` spoofing branches (enforcing exact `type(x) is ...` checks).
     - Enforces strict Python 3.9+ standard-library (excluding `cmath`) + local repository package allowlist (`krohn_rhodes_decompiler`, `architect`, `formalist`, `simulator`, `inquisitor`, `tests`, `standalone_krohn_rhodes_decompiler`, `verify_all`), blocking `numpy`, `scipy`, `sympy`, `torch`, `networkx`, `matplotlib`, `pandas`, `z3`, `gmpy2`, `mpmath`, `lxml`, `cairosvg`, etc.
   - **Python Lexical Gate (`tokenize`)**:
     - Verifies every `tokenize.NUMBER` token not prefixed with `("0x", "0X", "0o", "0O", "0b", "0B")` is free of `.`, `e`, `E`, `j`, `J`.
   - **JSON Gate (`json.loads(..., parse_float=..., parse_constant=...)`)**:
     - Rejects every JSON floating-point token (`0.5`, `1.0`, `1e-5`) and non-finite constant (`NaN`, `Infinity`, `-Infinity`) with line diagnostics.
   - **SVG Structural & Zero-Float Attribute Gate (`xml.etree.ElementTree`)**:
     - Enforces root `<svg>` `viewBox="0 0 1400 900"`, `width="1400"`, `height="900"`.
     - Rejects all decimal (`\d+\.\d*`, `\.\d+`) and scientific-notation (`\d+[eE][+-]?\d+`) numbers across geometric/presentation XML attributes while safely allowing hex color literals (`#1e293b`) and mathematical prose inside `<text>`/`<tspan>` bodies.

2. **`inquisitor/svg_auditor.py`** (`signal.alarm(20)` per stage):
   - Pure-integer 2D affine scene-graph evaluator supporting `<g>` and element `translate(dx, dy)` and orthogonal `rotate(k*90[, cx, cy])` transforms (ignoring `<defs>`/`<marker>` templates).
   - **Canvas Bounds Gate (`OOB == 0`)**: Verifies `0 <= x1 <= x2 <= 1400` and `0 <= y1 <= y2 <= 900` across all `<text>`, `<tspan>`, `<rect>`, `<circle>`, `<ellipse>`, `<line>`, `<polyline>`, `<polygon>`, and `<path>` (including 8-chord integer-subdivided `Q`/`C`/`S`/`T` Bezier curves).
   - **Text-to-Text Disjointness Gate (`text_text_overlaps == 0`)**: Enforces pairwise disjoint conservative integer bounding boxes (`max(a.x1, b.x1) >= min(a.x2, b.x2) or max(a.y1, b.y1) >= min(a.y2, b.y2)`).
   - **Text-to-Geometry Disjointness Gate (`text_geom_overlaps == 0`)**: Exact zero-float integer segment-vs-box intersection against `<line>`, `<polyline>`, `<polygon>`, `<path>`, and all 4 `<rect>` border strokes, plus bar/swatch/marker/circle collision checks (allowing `<text>` inside a filled `<rect>` card/cell only when strictly enclosed with $\ge 1\text{px}$ interior margin and `data-kind != "bar"`, and inside `<circle>` only within the inscribed square `(cx - 7r//10, cy - 7r//10, cx + 7r//10, cy + 7r//10)`).

### 2. Shared Conservative Integer `<text>` BBox Contract (for `@simulator`)
For stripped text string `s` (`len(s) >= 1`) at `(x, y)` with integer `font_size`:
- `char_w = (font_size * 3 + 4) // 5`, `width = len(s) * char_w`
- `ascent = (font_size * 4 + 4) // 5`, `descent = (font_size + 4) // 5`
- Horizontal: `start -> [x, x + width]`; `middle -> [x - width // 2, x + (width - width // 2)]`; `end -> [x - width, x]`
- Vertical (default alphabetic baseline): `[y - ascent, y + descent]`

### 3. Wave 0 Pre-Flight Findings & Self-Test Audit Results
- **Environment Finding (`ENV-W0-01`, Informational / Pre-Emptive Guard)**:
  - System `/usr/bin/python3` is Python `3.9.6`. Under Python 3.9 isolated mode (`-I`), `python3 -I -m <pkg>.<mod>` omits `os.getcwd()` from `sys.path`, whereas `/usr/bin/python3 -I <pkg>/<mod>.py` (when the entrypoint prepends `_REPO_ROOT` to `sys.path`) and `/usr/bin/python3 -E -s -m <pkg>.<mod>` both resolve local packages cleanly.
  - **Action Taken**: Both `inquisitor/ast_scanner.py` and `inquisitor/svg_auditor.py` prepend `_REPO_ROOT` to `sys.path` so `/usr/bin/python3 -I inquisitor/ast_scanner.py` and `/usr/bin/python3 -E -s -m inquisitor.ast_scanner` execute identically with zero external environment dependence.
- **Self-Test & Self-Hygiene Verification**:
  - `ast_scanner.py --self-test`: **37 / 37 checks PASSED** (all 23 forbidden Python constructs, 5 forbidden JSON float/non-finite constructs, and 4 forbidden SVG float/canvas constructs rejected; all valid hex/int/rational/hex-color constructs accepted).
  - `svg_auditor.py --self-test`: **9 / 9 checks PASSED** (clean multi-primitive diagram accepted; OOB `<text>`, OOB `<circle>`, text-text overlap, text-line overlap, text-rect-border spill, text-bar overlap, text-Bezier-path overlap, and text-circle-marker overlap all caught).
  - Self-hygiene scan (`ast_scanner.py --root inquisitor`): **0 violations** across `inquisitor/__init__.py`, `inquisitor/ast_scanner.py`, and `inquisitor/svg_auditor.py`.

---

## Wave 1 — Independent Proof-Kernel Cross-Check Catch

### `CATCH-W1-01` (SOUNDNESS DEFECT — REMEDIATED)
- **Target:** `krohn_rhodes_decompiler/primitives.py` (`eval_separable_prefix_max_u2`) & `artifacts/theorem_ledger.json` (`Claim A2`)
- **Caught By:** `formalist/cert_kernel.py --ledger artifacts/theorem_ledger.json`
- **Diagnostic:** `[CERT_KERNEL REJECTED] A2.u2_traces[0]: pred_ends_a / exact_u2 mismatch on ''`
- **Root Cause:** `eval_separable_prefix_max_u2` originally included an artificial `len(syms) == 0 or la > lb` branch returning `1` on the empty word `""` when `la == 0` and `lb == 0`, contradicting both the pure `SeparablePrefixMax` comparison `la > lb` (`0 > 0 == False`) and the language $\Sigma^* a$ (which rejects $\varepsilon$).
- **Remediation & Verification:** `@architect` replaced the branch with pure `pred = 1 if la > lb else 0` (`krohn_rhodes_decompiler/primitives.py:210`), updated the corresponding `U_2_ends_a` extractor in `krohn_rhodes_decompiler/decompiler.py:173-183`, and regenerated `artifacts/theorem_ledger.json`. Re-audit via `formalist/cert_kernel.py --ledger artifacts/theorem_ledger.json` certified **18 / 18 claims**, and regression probe `P02` in `inquisitor/torture_suite.py` permanently guards `"" -> 0`.

---

## Wave 2 — Red-Team Adversarial Torture Suite (`inquisitor/torture_suite.py`)

### 1. Torture Suite Architecture (32 Probes Across 5 Categories)
Deployed `inquisitor/torture_suite.py` (`0` floats, `0` `isinstance`, `signal.alarm(20)` per probe):
- **Category 1 (`P01`–`P06`) — Word-Order Semigroup Law & $\mathcal{R}/\mathcal{L}$ Inversion Probes**:
  - Verified $U_2$ word-order product $M_a \diamond M_b = M_b M_a = M_b \neq M_a M_b$, column-vector recurrence alignment, $U_2$ Green's partition ($2$ $\mathcal{R}$-classes, $3$ $\mathcal{L}$-classes, Tier 4 $\mathcal{A} \setminus \mathcal{R}^\omega$), `cert_kernel` rejection of $\mathcal{R} \leftrightarrow \mathcal{L}$ swapped partitions and transposed left-multiplied Cayley tables, exact separation of genuine $\mathcal{R}$-trivial (`subseq_ab`, Tier 1), `wpc(Dy)` (`Dyck_{2,1}`, `Dyck_{2,2}`, Tier 2), $\mathcal{R}^\omega \setminus \operatorname{wpc}(\mathsf{Dy})$ (`M((ab+bba)*)`, Tier 3), and $\mathcal{A} \setminus \mathcal{R}^\omega$ (`M((ab+aabb)*)`, `U_2`, Tier 4), plus Holonomy reachable-subset anti-blowup (`12` subsets vs `4096` power-set states on a 12-state chain).
- **Category 2 (`P07`–`P12`) — Nilpotent $\mu(\lambda)=\lambda^3$ Guard, Jordan Growth & Mortality Budget Guards**:
  - Verified full zero-root stripping $\tilde{\mu}(\lambda) = \mu(\lambda) / \lambda^{v_0}$ on nilpotent $N_3$ ($v_0=3$), $N_4$ ($v_0=4$), and rational-conjugated $7 \times 7$ mixed block $\operatorname{diag}(N_3, C_{\Phi_5})$ ($v_0=3, \Phi_5, |S|=7$), `cert_kernel` rejection of buggy $\min(1, v_0)$ false-infinite spoofs, Jordan $(\lambda-1)^2$ rejection on involutions $M_a^2 = M_b^2 = I_3$, exhaustive `510/510` non-zero check up to length $8$ + exact length-$9$ mortality on `YXYXXXYXY`, `OPEN_BUDGET_EXCEEDED` + `E3_BUDGET_GUARDED` guards on $\mathrm{SL}_2(\mathbb{Z})$, $S_5$ (`cap=50`), and $A_5$ (`cap=30`), and $3 \times 3$ singular rational HNF $\mathbb{Z}$-conjugation at `0` added bits/step.
- **Category 3 (`P13`–`P22`) — Hasse–Witt $p$-Adic, Cartan–Dieudonné, Tropical IVT, LLL & IEEE-754 Cliffs**:
  - Verified Hilbert reciprocity, symmetry, bilinearity, and square-class invariance across $144$ rational pairs over $\{\infty, 2, 3, 5, 7, 11, 13\}$; $\mathrm{Dic}_3$ scale invariance $c_2 = c_3 = -1$ across $5$ scalars in $\mathbb{Q}^\times$; `cert_kernel` rejection of forged Hasse–Witt signs, non-square determinants, non-orthogonal $O(6, \mathbb{Q})$ lifts, $3$-reflection $Q_8$ under-allocations, and $B_4$ trace `-2` spoofs; constructive $G_{A_4}$-Cartan–Dieudonné $k_{\min}(M) = \operatorname{rank}(I_4 - M)$ across all reflection ranks $\{0,1,2,3,4\}$ in $S_5$; Coupled Tropical Hilbert IVT exactness on $\{0, +1\}$ walks vs provable failure (`-3, -5 < 0`) on $+2/+3$ step jumps; LLL $10^{-12}$ noise recovery vs corrupted BFS falsifier extraction; parasitic $W_b \neq 0$ collapse vs $W_b := 0$ $S_5$ restoration; `1,022/1,022` length $\le 9$ recency-impostor pass vs length-$10$ `1000000001` BFS catch; and exact integer IEEE-754 ties-to-even cliffs (`257, 257, 512, 252, 16777217`).
- **Category 4 (`P23`–`P28`) — Zero-Float Decimal Ingestion & Epistemic Regime Honesty Probes**:
  - Audited raw decimal/scientific token parsing (`-0.125`, `1.5e-3`, `0.6`, `-0.8`, `0.0`), `io_schema` + `decompiler` raw decimal ingestion across recurrent and attention models, `cert_kernel` rejection of `E1_UNCONDITIONAL` overclaims on $\mathsf{TC}^0 \neq \mathsf{NC}^1$ Tier-6 barriers and `OPEN_BUDGET_EXCEEDED` claims, and rejection of JSON float/NaN tokens and Python `bool`-as-`int` (`True == 1`) spoofing.
- **Category 5 (`P29`–`P32`) — Live Repo-Wide Firewall, 10-SVG Overlap Audit, Ledger & Tournament**:
  - Repo-wide `ast_scanner`: **0 violations** across `31` `.py` files, `12` `.json` files, and `10` `.svg` files.
  - Repo-wide `svg_auditor` (`plots/`, `require_count=10`): **10 / 10 SVGs PASSED** (`1,078` text runs, `1,267` geometric primitives, `OOB = 0`, `text_text = 0`, `text_geom = 0`).
  - Independent `cert_kernel`: **18 / 18 claims CERTIFIED** (`44 / 44` `proof_pack.py` tamper attacks rejected).
  - Grand Tournament (`artifacts/grand_tournament_summary.json`): **520 / 520 instances CERTIFIED/VERIFIED** (`CE=265`, `FC=230`, `OB=25`).

### 2. New Wave 2 Defects Caught by `inquisitor/torture_suite.py` (30/32 Passed, 2 Defects Caught)

#### `CATCH-W2-01` (RAW DECIMAL JSON INGESTION / DECOMPILATION CRASH — OPEN FOR REMEDIATION)
- **Caught By:** Probe `P25` (`probe_p25_io_schema_raw_decimal_uhat_and_ahat_decompile`)
- **Exact File & Lines:**
  1. `krohn_rhodes_decompiler/io_schema.py:234` (and `io_schema.py:155`):
     - Line `234`: `return int(self.raw_dict.get("empty_output", 0))`
     - Line `155`: `return int(out_labels[best_idx])`
  2. `krohn_rhodes_decompiler/decompiler.py:197-210` (`_extract_non_matrix_dfa` for `model_type == "uhat"`):
     - Line `197`: `empty_out = int(model.raw_dict.get("empty_output", 0))`
     - Lines `199-206`: `score_map` checks `if type(raw_scores.get(s)) is list` and otherwise executes `Rat(int(raw_scores.get(s, 0)), 1)`.
     - Lines `207-210`: `val_map` checks `if type(raw_vals.get(s)) is list` and otherwise executes `int(raw_vals.get(s, 0))`.
- **Failure Diagnostic:** `TypeError: int() argument must be a string, a bytes-like object or a number, not 'tuple'`
- **Root Cause:** When external JSON containing raw decimal/scientific numbers (e.g. `"empty_output": 0.0`, `"token_scores": {"a": 1.5e-3, "b": 0.6}`, `"token_values": {"a": 1.0, "b": 2.0}`) is parsed via `json.loads(raw, parse_float=parse_decimal_to_rat_pair)`, `parse_decimal_to_rat_pair` returns a 2-element **`tuple`** `(num, den)`, NOT a `list` `[num, den]`. Both `io_schema.py:234` and `decompiler.py:197-210` check only `type(...) is list` (or call `int(...)` directly), crashing on `tuple` pairs and `"num/den"` rational strings.
- **Required Fix (`@architect`):** Use `to_rat(...)` / `_coerce_scalar(...)` (which already normalize `Rat`, `int`, `list`, `tuple`, and `"num/den"` / decimal `str` into `Rat`) for `empty_output`, `raw_scores`, `raw_vals`, and `out_labels`.

#### `CATCH-W2-02` (IMMUTABLE `Rat` STDLIB `copy.copy` / `copy.deepcopy` CRASH — OPEN FOR REMEDIATION)
- **Caught By:** Probe `P23` (`probe_p23_zero_float_decimal_and_scientific_parsing`)
- **Exact File & Lines:** `krohn_rhodes_decompiler/exact_ring.py:58-60` (`class Rat`)
- **Failure Diagnostic:** `AttributeError: Rat is immutable`
- **Root Cause:** `Rat` uses `__slots__ = ("num", "den")` and overrides `__setattr__` to raise `AttributeError("Rat is immutable")`, without implementing `__copy__`, `__deepcopy__`, or `__getnewargs__`. Calling Python stdlib `copy.copy` or `copy.deepcopy` on any `Rat` scalar, rational matrix, or `SequenceModelSpec` attempts default slot copying via `setattr`, crashing immediately with `AttributeError`.
- **Required Fix (`@architect`):** Add `def __copy__(self) -> "Rat": return self`, `def __deepcopy__(self, _memo: object) -> "Rat": return self`, and `def __getnewargs__(self) -> Tuple[int, int]: return (self.num, self.den)` to `Rat` in `krohn_rhodes_decompiler/exact_ring.py`.

---

## Wave 2 Remediation Verification — Zero Open Defects Remaining

### 1. Remediation of `CATCH-W2-01` (CLOSED / VERIFIED)
- **Fix Applied by `@architect`:** Added exact zero-float scalar normalizers (`to_exact_int` / `to_int_or_rat` / `to_rat`) across `krohn_rhodes_decompiler/exact_ring.py`, `krohn_rhodes_decompiler/io_schema.py`, `krohn_rhodes_decompiler/decompiler.py`, and `krohn_rhodes_decompiler/automata.py` so `(num, den)` tuples emitted by `json.loads(raw, parse_float=parse_decimal_to_rat_pair)`, `[num, den]` lists, `"num/den"` strings, and `int`s are uniformly coerced across `uhat` (`token_scores`, `token_values`, `empty_output`) and `readout.labels`. Also added regression coverage in `tests/test_wave1_tracks_and_cli.py`.
- **Re-Audit Result:** Probe `P25` (`probe_p25_io_schema_raw_decimal_uhat_and_ahat_decompile`) **PASSED**.

### 2. Remediation of `CATCH-W2-02` (CLOSED / VERIFIED)
- **Fix Applied by `@architect`:** Implemented `__copy__`, `__deepcopy__`, `__getnewargs__`, and `__reduce__` on immutable `Rat` in `krohn_rhodes_decompiler/exact_ring.py`, enabling standard-library `copy.copy`, `copy.deepcopy`, and `pickle` round-trips without triggering `__setattr__` `AttributeError`. Also added regression coverage in `tests/test_wave1_tracks_and_cli.py`.
- **Re-Audit Result:** Probe `P23` (`probe_p23_zero_float_decimal_and_scientific_parsing`) **PASSED**.

### 3. Full Red-Team Torture Suite Re-Run Summary
- **Command:** `/usr/bin/python3 -I inquisitor/torture_suite.py`
- **Verdict:** **32 / 32 adversarial probes PASSED (`0` open defects remaining across the entire repository)**.
  - Category 1 (`P01`–`P06`, Word-Order Semigroup Law & $\mathcal{R}/\mathcal{L}$ Inversion): **6 / 6 PASSED**
  - Category 2 (`P07`–`P12`, Nilpotent $\mu=\lambda^3$ Guard, Jordan Growth & Mortality Budgets): **6 / 6 PASSED**
  - Category 3 (`P13`–`P22`, Hasse–Witt $p$-Adic, Cartan–Dieudonné, Tropical IVT, LLL & IEEE-754): **10 / 10 PASSED**
  - Category 4 (`P23`–`P28`, Zero-Float Raw Decimal JSON Ingestion & Epistemic Regime Honesty): **6 / 6 PASSED**
  - Category 5 (`P29`–`P32`, Live Repo AST Firewall, 10-SVG Overlap Audit, 18-Claim Ledger & 520-Instance Tournament): **4 / 4 PASSED**

---

## Wave 3 — Master End-to-End Verification Harness (`verify_all.py`)

### Deployed 8-Gate Clean-Room Verification Suite
- **File:** `verify_all.py` (`0` floats/complex, `0` `isinstance`, `signal.alarm(20)` per stage, `/usr/bin/python3 -I verify_all.py` isolated-mode compliant).
- **Enforced Gates (`G1`–`G8`)**:
  1. **`G1` — Repo-Wide AST / JSON / SVG Zero-Float Firewall**: `ast_scanner` (`37/37` self-tests + `0` violations across `32+` `.py`, `12` `.json`, `10` `.svg` files).
  2. **`G2` — 10-SVG Pure-Integer 1400x900 Geometry & Overlap Audit**: `svg_auditor` (`9/9` self-tests + `10/10` canonical figures `fig01..fig10.svg`, `OOB=0`, `text_text=0`, `text_geom=0`).
  3. **`G3` — Epistemic Separation Check (`formalist/`)**: AST verification that `formalist/*.py` contains `0` imports from `krohn_rhodes_decompiler`, `architect`, or `simulator`, plus presence of `PROOF_DOSSIER.md` and `FAILURE_LOG.md`.
  4. **`G4` — 18-Claim Ledger & Independent Proof Kernel**: `formalist.cert_kernel.verify_ledger_file` (`18/18` claims `TRAP_1..9, A1..D2` independently certified).
  5. **`G5` — 44-Attack Adversarial Tamper Rejection Suite**: `formalist/proof_pack.py` (`18/18` golden claims accepted, `44/44` tamper attacks rejected).
  6. **`G6` — 32-Probe Red-Team Torture Suite**: `inquisitor/torture_suite.py` (`32/32` adversarial probes passed, `0` defects).
  7. **`G7` — Unit Test Suites, 7-Subcommand CLI & 520-Instance Tournament Audit**: `tests/test_wave0_exact_linalg.py`, `tests/test_wave1_tracks_and_cli.py`, and `artifacts/grand_tournament_summary.json` (`520/520` verified).
  8. **`G8` — Clean-Room `/tmp` Standalone Check**: Mandatory AST check (`0` workspace imports) + isolated `/tmp` single-file execution (`python3 -I standalone_krohn_rhodes_decompiler.py`) + `os.listdir(tmpdir) == ["standalone_krohn_rhodes_decompiler.py"]` (`0` disk writes).

---

## Wave 4 — Post-Audit Surgical Remediations (`CATCH-W4-01`, `CATCH-W4-02`, `HYGIENE-W4-03`)

### 1. `CATCH-W4-01` (`Dic_3` Two-Sector Orthogonal Dimension Audit — Spinor $O(6, \mathbb{Q})$ vs. Remak Subdirect $O(5, \mathbb{Z})$ & Total $d=4$ Obstruction)
- **Target:** `architect/track_c_staircase.py` (`Claim C3`), `formalist/cert_kernel.py` (`_verify_c3`), `PROOF_DOSSIER.md`, `SCHEMA_CONTRACT.md`, `plots/fig03_three_tier_staircase_and_hasse_witt_dic3.svg`, and `inquisitor/torture_suite.py` (`Probe P33`).
- **Audit Finding:** Dicyclic $\mathrm{Dic}_3 = \langle a, x \mid a^6 = 1, x^2 = a^3 = z, x^{-1} a x = a^{-1} \rangle$ ($|\mathrm{Dic}_3| = 12$) possesses two faithful linear representation sectors over $\mathbb{Q}$ that must be separated explicitly:
  1. **Central-Involution-Faithful Spinor Sector ($z \mapsto -I_d$):** Over the rational quaternion division algebra $B = (-1, -3)/\mathbb{Q}$, $\mathrm{Dic}_3 \hookrightarrow \mathrm{GL}_4(\mathbb{Z})$ with unique invariant Gram class $\operatorname{diag}(c, c, 3c, 3c)$ ($\det = 9c^4 = (3c^2)^2 \in (\mathbb{Q}^\times)^2$). Pure Hasse–Witt invariants $c_2 = c_3 = -1 \neq +1$ block both $d = 4$ and spinor-augmented $d = 5$ ($W_4 \oplus \mathbb{Q}_{\mathrm{triv}}$), while Lagrange's four-square matrix $L^\top L = 3 I_4$ unlocks $O(6, \mathbb{Q})$ with $z = -I_6$, certifying $\Delta_{\mathrm{orth}}^{\mathrm{spin}}(\mathrm{Dic}_3) = 6 - 4 = 2$.
  2. **Reducible Remak Subdirect Sector ($\mathrm{Dic}_3 \hookrightarrow \mathbb{Z}_4 \times S_3$):** Since $\ker(\mathrm{Dic}_3 \to \mathbb{Z}_4) = \langle a^2 \rangle$ and $\ker(\mathrm{Dic}_3 \to S_3) = \langle z \rangle$ satisfy $\langle a^2 \rangle \cap \langle z \rangle = \{1\}$, Remak's subdirect product embedding realizes $\mathrm{Dic}_3$ inside $\mathbb{Z}_4 \times S_3$:
     - **Unconditional $d = 4$ Obstruction Preserved:** On the reducible $2 \oplus 2$ realization $A_{4,\mathrm{red}} = \operatorname{diag}(-I_2, C_3), X_{4,\mathrm{red}} = \operatorname{diag}(J_2, S) \in \mathrm{GL}_4(\mathbb{Z})$, the invariant symmetric Gram space in $\mathrm{Sym}_4(\mathbb{Q})$ has dimension $2$, spanned by $I_2 \oplus 0_2$ and $0_2 \oplus \begin{pmatrix} 2 & -1 \\ -1 & 2 \end{pmatrix}$. Every positive-definite combination $G(c_1, c_2)$ has $\det G(c_1, c_2) = 3 c_1^2 c_2^2$ with odd $3$-adic valuation $v_3(\det G) \equiv 1 \pmod 2$. Hence **$O(4, \mathbb{Q})$ is unconditionally impossible across both irreducible and reducible sectors**.
     - **Global $d = 5$ Subdirect Realization in $O(5, \mathbb{Z})$:** Embedding $S_3 \hookrightarrow O(3, \mathbb{Z})$ via $3 \times 3$ permutation matrices gives $A_5 = \operatorname{diag}(-I_2, P_{(123)}), X_5 = \operatorname{diag}(J_2, P_{(12)}) \in O(5, \mathbb{Z}) \subset O(5, \mathbb{Q})$ of exact order $12$, yielding global orthogonal minimum $d_{O(\mathbb{Q})}^{\mathrm{global}}(\mathrm{Dic}_3) = d_{O(\mathbb{Z})}(\mathrm{Dic}_3) = 5$ ($\Delta_{\mathrm{orth}}^{\mathrm{global}}(\mathrm{Dic}_3) = 5 - 4 = 1$).
- **Remediation & Regression Guard:** Extended `C3` schema with `reducible_subdirect_escape` and explicit two-sector dimensions `{"d_O_R": 4, "d_GL_Z": 4, "d_O_Q_global": 5, "d_O_Q_spin": 6, "delta_orth_global": 1, "delta_orth_spin": 2}`. Added **Probe `P33`** in `inquisitor/torture_suite.py` independently verifying both $d=4$ obstructions, the $O(5, \mathbb{Z})$ subdirect embedding, the $O(6, \mathbb{Q})$ spinor embedding, and `cert_kernel` rejection of non-faithful order-$6$ $S_3$ spoofs and forged `d_O_Q_global` values.

### 2. `CATCH-W4-02` (`T_3` Green's Eggbox `(5, 7, 13)` Table Fix & Universal $\sum_D r_D \cdot l_D = |\mathcal{H}|$ Invariant)
- **Target:** `PROOF_DOSSIER.md`, `formalist/cert_kernel.py`, and `inquisitor/torture_suite.py` (`Probe P34`).
- **Audit Finding:** While `krohn_rhodes_decompiler/automata.py` and `artifacts/theorem_ledger.json` computed the exact right-action Green's counts $(|\mathcal{R}|, |\mathcal{L}|, |\mathcal{H}|, |\mathcal{D}|) = (5, 7, 13, 3)$ on the full transformation monoid $T_3$ ($|T_3| = 27$: rank-$3$ $1 \times 1$ $\mathcal{D}$-class of size $6$, rank-$2$ $3 \times 3$ $\mathcal{D}$-class of size $18$, and rank-$1$ constant $1 \times 3$ $\mathcal{D}$-class of size $3$), a prose table row in `PROOF_DOSSIER.md` had listed $|\mathcal{R}| = 7$ instead of $5$.
- **Remediation & Regression Guard:** Corrected the prose table in `PROOF_DOSSIER.md`, enforced the universal finite-monoid Green's eggbox identity $\sum_{D \in M/\mathcal{D}} r_D \cdot l_D = |\mathcal{H}|$ in `formalist/cert_kernel.py`, and added **Probe `P34`** in `inquisitor/torture_suite.py` verifying $(5, 7, 13, 3)$ on $T_3$, $\sum_D r_D \cdot l_D = |\mathcal{H}|$ across all $13$ canonical monoids, and `cert_kernel` rejection of forged `num_r_classes = 7` on $T_3$ in both `B1` and `B2`.

### 3. `HYGIENE-W4-03` (Documentation Scratchpad & Local Host-Path Sanitization)
- **Target:** `SCHEMA_CONTRACT.md` and repository-wide `.py` / `.json` / `.md` / `.svg` files (`Probe P34`).
- **Remediation & Regression Guard:** Removed informal scratchpad phrasing from `SCHEMA_CONTRACT.md` and added an automated repository-wide text audit inside **Probe `P34`** (`inquisitor/torture_suite.py`, `34` total probes) enforcing zero host user-home absolute path leaks across all `.py`, `.json`, `.md`, and `.svg` files and zero scratchpad markers across all documentation files.
