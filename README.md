# `krohn-rhodes-sequence-decompiler`

[![Python >=3.9 stdlib-only](https://img.shields.io/badge/Python-%3E%3D3.9%20stdlib--only-2563eb)](standalone_krohn_rhodes_decompiler.py)
[![Zero-Float Firewall](https://img.shields.io/badge/Zero--Float%20Firewall-PASS-16a34a)](inquisitor/ast_scanner.py)
[![Ledger](https://img.shields.io/badge/Ledger-18%2F18%20certified-16a34a)](artifacts/theorem_ledger.json)
[![Tournament](https://img.shields.io/badge/Tournament-520%2F520%20verified-7c3aed)](artifacts/grand_tournament_summary.json)
[![License: MIT](https://img.shields.io/badge/License-MIT-0f766e)](LICENSE)

**Exact-$\mathbb{Z}/\mathbb{Q}$ Mechanistic Decompilation, Syntactic Krohn–Rhodes Classification & $p$-Adic Lattice Auditing of Sequence, Attention, and State-Space Circuits**

`krohn-rhodes-sequence-decompiler` is a zero-dependency, zero-floating-point mechanistic verification and decompilation suite for recurrent, Householder/DeltaProduct, hard-attention (`UHAT`/`AHAT`), and division-free Tropical-RASP sequence circuits. Given exact or noisy sequence model checkpoints, it snaps parameters via rational Gram–Schmidt LLL reduction ($\delta = 3/4$), eliminates denominator bit-growth via Hermite Normal Form (HNF) invariant $\mathbb{Z}$-lattice conjugation, extracts canonical Myhill–Nerode minimal DFAs and Holonomy Krohn–Rhodes wreath cascades, and either emits an **`exec`-verified standalone $T \to \infty$ Python transducer** (`CERTIFIED_EXACT`) or extracts the **provably length-lexicographically shortest falsifier word $w^* \in \Sigma^*$** (`FALSIFIED_COUNTEREXAMPLE`).

---

## 1. Overview & Design Invariants

Every module, theorem certificate, benchmark summary, and figure in this repository is governed by five design invariants:

1. **100% Zero-Dependency Python 3.9+ Standard Library (`/usr/bin/python3 -I`)**: Zero third-party packages (`numpy`, `scipy`, `sympy`, `torch`, `networkx`, `matplotlib` are absent). Fraction-free Bareiss determinants, Hermite/Smith Normal Forms, exact rational Gram–Schmidt LLL reduction, Lagrange quadratic-form diagonalization, Serre $p$-adic Hilbert symbols, Hopcroft DFA minimization, Tarjan/Green equivalence solvers, Reachable-Image Holonomy cascades, and `1400x900` integer SVG rendering are implemented from scratch in Python stdlib.
2. **100% Zero-Float Firewall (`inquisitor/ast_scanner.py`)**: Zero `float` or `complex` literals, calls, annotations, transcendental `math.*` functions, `.limit_denominator()`, or `isinstance` type-spoofing branches across all `.py` files; zero decimal tokens in generated `.json` ledgers; zero floating-point coordinates in `.svg` figures. External JSON decimal weights are parsed directly into reduced `(num, den)` integer pairs via `json.loads(..., parse_float=parse_decimal_to_rat_pair)`, and IEEE-754 `bfloat16` ($p = 8$) / `float32` ($p = 24$) round-to-nearest-even (`fl_p`) is simulated in pure integer bit-mantissa arithmetic over $\mathbb{Z}[1/2]$.
3. **Canonical Left-to-Right Word-Order Semigroup Law**: Sequence inputs $w = \sigma_1 \sigma_2 \cdots \sigma_T \in \Sigma^*$ act causally left-to-right on column recurrences $h_t = \mathcal{M}_{\sigma_t} h_{t-1}$, producing $h_T = \mathcal{M}_{\sigma_T} \cdots \mathcal{M}_{\sigma_1} h_0$. All transition semigroups and Green's $\mathcal{R}/\mathcal{L}/\mathcal{H}/\mathcal{J}$ relations are therefore computed under the **word-order product**
   $$\mathcal{M}_x \diamond \mathcal{M}_y := \mathcal{M}_y \mathcal{M}_x,$$
   matching right DFA actions $\delta(q, xy) = \delta(\delta(q, x), y)$ and preventing the opposite-semigroup $\mathcal{R} \leftrightarrow \mathcal{L}$ inversion bug that misclassifies flip-flop $U_2$ as $\mathcal{R}$-trivial.
4. **4-Agent Epistemic Separation of Powers**:
   - **`@architect`** (`krohn_rhodes_decompiler/`, `architect/`): Constructive algebra, LLL/HNF decompiler library, 7-subcommand CLI, and witness generation to `artifacts/theorem_ledger.json` (never self-certifies).
   - **`@formalist`** (`formalist/cert_kernel.py`, `formalist/proof_pack.py`, `PROOF_DOSSIER.md`): Epistemically independent zero-trust proof checker (`0` imports from `krohn_rhodes_decompiler`, `architect`, or `simulator`), 48-probe tamper-rejection suite, and formal mathematical derivations.
   - **`@simulator`** (`simulator/grand_tournament.py`, `simulator/checkpoint_sweeps.py`, `simulator/svg_atlas.py`): 520-instance Grand Sequence Decompilation & Falsification Tournament and 10-figure integer SVG atlas renderer.
   - **`@inquisitor`** (`inquisitor/ast_scanner.py`, `inquisitor/svg_auditor.py`, `inquisitor/torture_suite.py`, `FAILURE_LOG.md`): Zero-float/anti-spoof AST firewall, zero-overlap SVG bounding-box auditor, and 34-probe red-team torture suite.
5. **Brave & Humble Epistemic Regime Discipline**: Every claim and decompiler verdict carries a Verdict Tag in `{"CERTIFIED_EXACT", "FALSIFIED_COUNTEREXAMPLE", "OPEN_BUDGET_EXCEEDED"}` and a Complexity Regime Tag in:
   - `E1_UNCONDITIONAL`: Unconditional mathematical theorems certified by finite exact witnesses.
   - `E2_CONDITIONAL_TC0_NEQ_NC1`: Tier 6 constant-depth threshold/tropical vs. non-solvable $\mathsf{NC}^1$ depth separations conditioned explicitly on uniform $\mathsf{TC}^0 \neq \mathsf{NC}^1$.
   - `E3_BUDGET_GUARDED`: Resource-capped or undecidable searches (e.g., unbounded $M_3(\mathbb{Z})$ mortality or `max_monoid_size` caps) that halt cleanly without overclaiming certainty (`OPEN_BUDGET_EXCEEDED` $\implies$ `E3_BUDGET_GUARDED`).

---

## 2. Quickstart & Clean-Room Verification

### 2.1 Single-File `/tmp` Clean-Room Verification (`0` Workspace Imports, `0` Disk I/O)
Copy `standalone_krohn_rhodes_decompiler.py` alone into an empty directory and run under Python isolated mode (`-I`, completes in `< 25s`):

```bash
mkdir -p /tmp/kr_cleanroom
cp standalone_krohn_rhodes_decompiler.py /tmp/kr_cleanroom/
cd /tmp/kr_cleanroom
/usr/bin/python3 -I standalone_krohn_rhodes_decompiler.py
```

### 2.2 Full End-to-End Repository Gate (`< 45s`)
Runs the zero-float AST/JSON/SVG firewall, SVG geometry overlap audit across all 10 figures, independent 18-claim proof-kernel certification of `artifacts/theorem_ledger.json`, 48-attack tamper-rejection suite, 34-probe red-team torture suite, and CLI integration checks:

```bash
/usr/bin/python3 -I verify_all.py
```

Individual audit entrypoints can also be run directly in isolated mode:

```bash
/usr/bin/python3 -I formalist/cert_kernel.py --ledger artifacts/theorem_ledger.json
/usr/bin/python3 -I formalist/proof_pack.py
/usr/bin/python3 -I inquisitor/ast_scanner.py
/usr/bin/python3 -I inquisitor/svg_auditor.py --dir plots --require-count 10
/usr/bin/python3 -I inquisitor/torture_suite.py
```

### 2.3 Seven-Subcommand CLI Reference
*(Note: CPython's `-I` flag strips `""` from `sys.path` before `-m` package discovery; use `/usr/bin/python3 -I krohn_rhodes_decompiler <cmd>` for strict isolated-mode directory execution, or `python3 -m krohn_rhodes_decompiler <cmd>` for standard module execution.)*

1. **`decompile`** — Decompile an external JSON sequence model into a certified minimal DFA, syntactic monoid, Holonomy Krohn–Rhodes cascade, and standalone `.py` transducer:
   ```bash
   /usr/bin/python3 -I krohn_rhodes_decompiler decompile --input examples/a5_cartan_model.json --output-py /tmp/a5_transducer.py
   python3 -m krohn_rhodes_decompiler decompile --input examples/a5_cartan_model.json --output-py /tmp/a5_transducer.py
   ```
2. **`audit-checkpoint`** — Run simultaneous LLL snapping, optional parasitic $W_b := 0$ stripping, and HNF Product-BFS bisimulation against a target specification (emitting either an exact certificate or the shortest falsifier $w^*$):
   ```bash
   /usr/bin/python3 -I krohn_rhodes_decompiler audit-checkpoint --input examples/noisy_s5_wb_parasitic.json --spec S_5 --strip-wb
   python3 -m krohn_rhodes_decompiler audit-checkpoint --input examples/parity_recency_impostor.json --spec Z_2
   ```
3. **`classify-monoid`** — Compute $|M|$, Green's $\mathcal{J}/\mathcal{D}/\mathcal{R}/\mathcal{L}/\mathcal{H}$ eggbox invariants, 6-tier pseudovariety placement, and explicit Reachable-Image Holonomy cascade:
   ```bash
   /usr/bin/python3 -I krohn_rhodes_decompiler classify-monoid --monoid T_3
   python3 -m krohn_rhodes_decompiler classify-monoid --monoid A_5
   ```
4. **`audit-float-cliffs`** — Certify exact integer IEEE-754 `bfloat16` ($p = 8$) and `float32` ($p = 24$) horizon cliffs (`257`, `512`, `252`, `16,777,217`):
   ```bash
   /usr/bin/python3 -I krohn_rhodes_decompiler audit-float-cliffs
   python3 -m krohn_rhodes_decompiler audit-float-cliffs
   ```
5. **`audit-traps`** — Construct and emit Gate 0 adversarial sanity traps (`TRAP_1` .. `TRAP_9`):
   ```bash
   /usr/bin/python3 -I krohn_rhodes_decompiler audit-traps --output /tmp/gate0_traps.json
   python3 -m krohn_rhodes_decompiler audit-traps
   ```
6. **`tournament`** — Execute the deterministic 520-instance Grand Sequence Verification Tournament (`seed=20261126`):
   ```bash
   /usr/bin/python3 -I krohn_rhodes_decompiler tournament --output artifacts/grand_tournament_summary.json
   python3 -m krohn_rhodes_decompiler tournament --output artifacts/grand_tournament_summary.json
   ```
7. **`render-atlas`** — Render all 10 deterministic zero-float `1400x900` SVG figures:
   ```bash
   /usr/bin/python3 -I krohn_rhodes_decompiler render-atlas --output-dir plots
   python3 -m krohn_rhodes_decompiler render-atlas --output-dir plots
   ```

### 2.4 Ready-to-Run Example Models (`examples/`)
| Example File | Architecture / Algebra | Key Phenomenon Demonstrated |
| :--- | :--- | :--- |
| `examples/u2_flipflop.json` | Singular $\mathbb{Z}$-RNN ($d=2$) | Canonical word-order $U_2$ flip-flop ($|M|=3$, Tier 4 $\mathcal{A} \setminus \mathcal{R}^\omega$) |
| `examples/dyck2_depth2.json` | Bounded Stack / NoPE `C-RASP` | $\mathsf{Dyck}_{2,2}$ syntactic monoid ($|M|=60$, Tier 2 $\operatorname{wpc}(\mathsf{Dy})$) |
| `examples/d4_householder.json` | $O(2, \mathbb{Z})$ Householder | Dihedral $D_4$ ($|M|=8$, $k_{\mathrm{gen}}=1$ vs. $k_{\mathrm{Cay}}=2$) |
| `examples/q8_householder.json` | $\mathrm{SO}(4, \mathbb{Z})$ 4-Reflection | Fixed-point-free $Q_8$ ($|M|=8$, $\det(I_4 - M) \in \{4, 16\} \implies k=4$) |
| `examples/a5_cartan_model.json` | Rational Conjugated $A_4$-Cartan | Non-solvable $A_5$ ($|M|=60$, Tier 6 $\mathsf{NC}^1$, `0` bits/step via HNF) |
| `examples/a5_sl4z_cartan.json` | $\mathrm{SL}_4(\mathbb{Z})$ Metric Reflections | Integral Cartan $W^+(A_4) \cong A_5$ ($d_{\mathrm{GL}(\mathbb{Z})}(A_5)=4 < d_{O(\mathbb{Q})}(A_5)=5$) |
| `examples/dic3_o6q_hasse_witt.json` | $O(6, \mathbb{Q})$ Lagrange Lift | Dicyclic $\mathrm{Dic}_3$ ($|M|=12$) spinor lift across $d=4,5$ Hasse–Witt barrier via $L^\top L = 3 I_4$ |
| `examples/noisy_s5_wb_parasitic.json` | Noisy Checkpoint + $W_b \neq 0$ | LLL snapping + $W_b := 0$ stripping recovers exact $S_5$ ($|M|=120$) for $T \to \infty$ |
| `examples/s5_noisy_parasitic_wb.json` | Parasitic Attractor Variant | Demonstrates $16\times$ extrapolation collapse under $W_b \neq 0$ vs. $W_b := 0$ restoration |
| `examples/parity_recency_impostor.json` | Contractive 1D Affine RNN | Passes $1,022/1,022$ strings of $|w| \le 9$; BFS finds unique $|w^*|=10$ falsifier `1000000001` |

---

## 3. Summary of Certified Results (`18/18` Claims in `artifacts/theorem_ledger.json`)

### 3.1 Gate 0 — Nine Adversarial Sanity Traps (`TRAP_1` .. `TRAP_9`)

| Claim ID | Regime | Adversary / Failure Mode Caught | Certified Exact Invariant |
| :--- | :---: | :--- | :--- |
| `TRAP_1` | `E1` | 2-layer causal `AHAT` tie denominator swell | $y_6^{(2)} = 49/120$, $y_{12}^{(2)} = 86021/332640$; $\operatorname{denom}(y_{60}^{(2)}) = 193814243295544634018256000$ (`88` bits, divisible by all primes in $(30, 60]$) vs. `6`-bit `C-RASP` counter |
| `TRAP_2` | `E1` | Left-matrix $\mathcal{R}/\mathcal{L}$ inversion & contractive $U_2$ RNNs | Word-order $U_2$ ($|M|=3$) puts $\{a, b\}$ in one $\mathcal{R}$-class ($(a \diamond b^\omega)^\omega \diamond a = a \neq b$); $E^2=E, \|E\|_2 \le 1 \implies E = E^\top \implies E_b = E_a$ bars all $b_t=0$ Euclidean contractions |
| `TRAP_3` | `E1` | Rational Cayley RoPE finite-order misconception | $R = \frac{1}{5}\begin{pmatrix} 3 & 4 \\ -4 & 3 \end{pmatrix} \in \mathrm{SO}(2, \mathbb{Q})$ has $R^5 = \frac{1}{3125}\begin{pmatrix} -237 & -3116 \\ 3116 & -237 \end{pmatrix} \neq I_2$ and $\operatorname{denom}(R^T) = 5^T$ for $T=1..20$ via Gaussian splitting $5=(2+i)(2-i)$ |
| `TRAP_4` | `E1` | $D_4$ generator vs. Cayley reflection under-allocation | Reflection generators $s_1, s_2 \in O(2, \mathbb{Z})$ need $k_{\mathrm{gen}}=1$, whereas $r = s_1 s_2$ and $-I_2$ on the 8-element Cayley alphabet have $\operatorname{rank}(I_2 - M) = 2 \implies k_{\mathrm{Cay}} = 2$ |
| `TRAP_5` | `E1` | Naive $k \le d - 1 = 3$ Householder heuristic on $Q_8$ | All 7 non-identity elements of $Q_8 \le \mathrm{SO}(4, \mathbb{Z})$ satisfy $\det(I_4 - M) \in \{4, 16\}$ ($\operatorname{rank}=4$), forcing $k_{\mathrm{gen}} = k_{\mathrm{Cay}} = 4$ with explicit 4-reflection rational factorizations |
| `TRAP_6` | `E1` | Singular rational semigroup denominator clearing | Rank-1 $M_a, M_b \in M_2(\mathbb{Q})$ diverge under $(3 M_a)^T = 3^{T-1}(3 M_a)$, yet HNF lattice basis $B_\Lambda = \operatorname{diag}(1/3, 1)$ conjugates $B_\Lambda^{-1} M_\sigma B_\Lambda \in M_2(\mathbb{Z})$ at `0` added bits/step |
| `TRAP_7` | `E1` | Bounded-length Angluin $L^*$ oracle unsoundness | Contractive 1D RNN ($|\lambda| = 4/5 < 1$) matches parity on `1,022 / 1,022` strings of $1 \le |w| \le 9$ and fails uniquely at length $10$ on $w^* = \mathtt{1000000001}$ ($h_{10} = -66297/78125000 < 0$) |
| `TRAP_8` | `E1` | `bfloat16` norm-preserving phase drift on $d=3$ $A_5$ | $7261 R_{\mathrm{bf16}} = 7261 H([-50, 69, 0]^\top) H([0, 1, 0]^\top)$ preserves $\|h_t\|_2^2 = 1$ forever yet crosses De Moivre bisector $S_5(X_T, Y_T) = 5X_T^4 Y_T - 10X_T^2 Y_T^3 + Y_T^5 > 0$ at exact step $T^* = 252$ (`T*=1` if reversed) |
| `TRAP_9` | `E1`/`E3` | Involutory Jordan growth, nilpotent false-infinite & mortality | Involutions $M_a, M_b$ yield $\mu_{M_a M_b}(\lambda) = (\lambda - 1)^2$ (linear divergence); nilpotent $\mu_N(\lambda) = \lambda^3$ strips fully to $\tilde{\mu}_N = 1$ (`|S|=3`); $X, Y \in M_3(\mathbb{Z})$ hit $0_{3\times 3}$ first at length $9$ on `YXYXXXYXY` (`OPEN_BUDGET_EXCEEDED` + `E3` when unbounded) |

### 3.2 Research & Discovery Tracks (`A1` .. `D2`)

- **Track A (`A1`, `A2` — Transcendental-Free Sequence Primitives & Division-Free Tropical-RASP Dichotomy)**:
  - **`A1` (`E1_UNCONDITIONAL`)**: Certifies the crystallographic finite-order split $\mathrm{GL}_2(\mathbb{Q}) \cap \text{torsion} \leftrightarrow \{1,2,3,4,6\}$ vs. $\mathrm{SO}(2, \mathbb{Q}) \leftrightarrow \{1,2,4\}$ (via odd 3-adic valuation $v_3(\det G) = 1$ on $C_3^\top G C_3 = G$), leftmost vs. rightmost `UHAT` tie-breaking, and radical-free $G$-metric reflections $H_G(u)$ and projections $P_G(u)$.
  - **`A2` (`E1_UNCONDITIONAL`)**: Establishes the **Tropical-RASP Expressivity Dichotomy**: (i) `NoPE C-RASP + SeparablePrefixMax` unlocks $U_2$ and $(ab+bba)^*$ (`1,023/1,023` words of $|w| \le 9$), yet every unary stream is eventually affine $\alpha i + \beta$ for $i \ge T_0$, unconditionally barring $\mathbb{Z}_2$ parity ($\subseteq \mathcal{A}$); (ii) 1-layer division-free **Coupled Tropical Hilbert Attention** $c_i = \max_{0 \le j \le i}(-d_H((C_i - r, 0), (p C_j, 0)))$ anchored at $C_0 = 0$ satisfies $c_i = 0 \iff C_i \equiv r \pmod p$ (else $\le -1$) for every prime $p \ge 2$ via the Discrete Intermediate Value Theorem on $\{0, +1\}$-step walks, compiling $\mathbb{Z}_2, \mathbb{Z}_5, D_4, Q_8, A_4, T_3$ across $T \in [1, 80]$ with `0` divisions and `max_denominator == 1`.

- **Track B (`B1`, `B2` — Six-Tier Krohn–Rhodes Hierarchy & Separation Witness Table)**:
  - **`B1` (`E1_UNCONDITIONAL`)**: Certifies white-box Hopcroft minimization, syntactic monoid extraction, Green's $\mathcal{R}/\mathcal{L}/\mathcal{H}/\mathcal{J}$ equivalence, derived-series group solvability, Reachable-Image Holonomy cascades bounded by $|\{Q_{\min} \cdot m : m \in M\}| \le \min(|M|, 2^{|Q_{\min}|} - 1)$ (avoiding $2^{|Q_{\min}|}$ blowup), and `E3_BUDGET_GUARDED` enforcement on oversized monoids ($S_5$, $|M|=120 > \text{cap } 50$).
  - **`B2` (`E2_CONDITIONAL_TC0_NEQ_NC1` top-level; `E1` on Tiers 1–5)**: Machine-certifies all **13 canonical monoids** (`U_2: 3`, `D_1: 6`, `Dyck_2_1: 11`, `Dyck_2_2: 60`, `M((ab+bba)*): 26`, `M((ab+aabb)*): 21`, `Z_5: 5`, `D_4: 8`, `Q_8: 8`, `A_4: 12`, `T_3: 27`, `A_5: 60`, `S_5: 120`), exact NoPE `C-RASP` compilers on `5,461` words of $\mathsf{Dyck}_{2,1}$ and $\mathsf{Dyck}_{2,2}$, the `"[()]([])"` vs. `"([)][(])"` Layer-1 $(\sigma_j, d_1(j), d_2(j))$ multiset indistinguishability separating per-step depth `2` from final-readout depth `3`, and the Parikh determinant barrier $\det \begin{pmatrix} 1 & 1 \\ 1 & 2 \end{pmatrix} = 1 \neq 0$ (`"abbba"` $\in L$ vs. `"babba"` $\notin L$) separating `M((ab+bba)*)` ($\in \mathcal{R}^\omega$) from pure NoPE `C-RASP`.

- **Track C (`C1`, `C2`, `C3` — Zero-Bit HNF Conjugation & Pure Hasse–Witt $p$-Adic Staircases)**:
  - **`C1` (`E1_UNCONDITIONAL`)**: Certifies full zero-stripped cyclotomic finiteness + HNF $\mathbb{Z}$-lattice conjugation $B_\Lambda^{-1} M_\sigma B_\Lambda \in M_d(\mathbb{Z})$ at `0` added bits/step across singular (`U_2`, `Dyck_{2,1}`, `Dyck_{2,2}`, `T_3`) and invertible (`A_5`, `S_5`) rational semigroups.
  - **`C2` (`E1_UNCONDITIONAL`)**: Certifies the Three-Tier Arithmetic Staircase $(d_{O(\mathbb{R})}, d_{\mathrm{GL}(\mathbb{Z})}, d_{O(\mathbb{Q})}) = (2,4,5), (3,4,5), (4,4,5)$ on $\mathbb{Z}_5, A_5, S_5$ via the exact cyclotomic Gram determinant $\det G(u,v) = 5\left(\frac{4v^2+2uv-u^2}{4}\right)^2$ ($v_5(\det G) \equiv 1 \pmod 2$) and integral $A_4$ Cartan metric reflections $H_{G_{A_4}}(e_i) \in \mathrm{GL}_4(\mathbb{Z})$.
  - **`C3` (`E1_UNCONDITIONAL`)**: Resolves pure $p$-adic Hasse–Witt obstructions and Remak subdirect sector splits: (i) on dicyclic $\mathrm{Dic}_3$ ($|G|=12$), $O(4, \mathbb{Q})$ is unconditionally impossible across **all** representations—in the central-involution-faithful spinor sector ($a^3 = -I$, division algebra $B = (-1,-3)/\mathbb{Q}$), unique invariant Gram class $\operatorname{diag}(c, c, 3c, 3c)$ has **square** determinant $9c^4 = (3c^2)^2 \in (\mathbb{Q}^\times)^2$ yet $c$-independent Hasse–Witt invariants $c_2 = c_3 = -1 \neq +1$ block $O(4, \mathbb{Q})$ and $d = 5$ spinor $W_4 \oplus \mathbb{Q}_{\mathrm{triv}}$, unlocking at $d_{O(\mathbb{Q}),\mathrm{spin}} = 6$ via Lagrange $L^\top L = 3 I_4$ ($\Delta_{\mathrm{orth,spin}} = 6 - 4 = 2$), whereas in the reducible Remak subdirect sector ($\mathrm{Dic}_3 \hookrightarrow \mathbb{Z}_4 \times S_3$), $d = 4$ is blocked by odd $v_3(\det G) = v_3(3 c_1^2 c_2^2) \equiv 1 \pmod 2$ while $O(2, \mathbb{Z}) \oplus O(3, \mathbb{Z}) \le O(5, \mathbb{Z})$ unlocks globally at $d_{O(\mathbb{Q}),\mathrm{global}} = 5$ (`(4, 4, 5)`, $\Delta_{\mathrm{orth,global}} = 1$); (ii) binary tetrahedral $2T = \mathrm{SL}_2(\mathbb{F}_3)$ ($|G|=24$) embeds in both $O(4, \mathbb{Q})$ ($\operatorname{Tr}(M_\omega) = -2$) and $\mathrm{GL}_4(\mathbb{Z})$ (Hurwitz lattice), yet is barred from $O(4, \mathbb{Z}) = B_4$ because all order-3 elements among the $384$ matrices of $B_4$ satisfy $\operatorname{Tr}(g) = +1 \neq -2$; (iii) primitive integer projections satisfy $P(u) \in M_d(\mathbb{Z}) \iff u^\top u = 1$.

- **Track D (`D1`, `D2` — IEEE-754 Horizon Cliffs, Parasitic $W_b$ Recovery & 520-Instance Grand Tournament)**:
  - **`D1` (`E1_UNCONDITIONAL`)**: Certifies the pure-integer IEEE-754 cliff table (`257` `bfloat16` prefix stall & `AHAT` tie, `512` balanced `Dyck`/`MAJ` midpoint collision, `252` $d=3$ Householder $A_5$ Voronoi exit, `16,777,217` `float32` prefix stall) and reproduces Howe (2026) parasitic additive input drift ($W_b \neq 0$ collapsing length extrapolation vs. exact $T \to \infty$ group restoration upon stripping $W_b := 0$).
  - **`D2` (`E1_UNCONDITIONAL`)**: Certifies LLL ($\delta = 3/4$) simultaneous Diophantine snapping + HNF Product-BFS bisimulation across the deterministic **520-instance Grand Sequence Verification Tournament** (`seed=20261126`): **`265` `CERTIFIED_EXACT`**, **`230` `FALSIFIED_COUNTEREXAMPLE`**, and **`25` `OPEN_BUDGET_EXCEEDED`** (`E3_BUDGET_GUARDED`), achieving a **`100%` (`520/520`) independent certificate verification rate in `5.55 s`**.

---

## 4. Ten-Figure Pure-Integer SVG Atlas (`plots/`) & Repository Map

### 4.1 Deterministic Zero-Float, Zero-Overlap SVG Atlas (`1400x900` Integer `viewBox`)
All 10 figures are rendered purely in integer coordinates and verified by `inquisitor/svg_auditor.py` (`0` floats, `0` out-of-bounds elements, `0` text-to-text or text-to-geometry bounding-box overlaps):

![Fig 01 — Six-Tier Krohn–Rhodes Hierarchy](plots/fig01_six_tier_krohn_rhodes_hierarchy.svg)
*Figure 1: Six-tier regular language hierarchy, sequence architecture expressivity boundaries, and 13 canonical syntactic monoid separation witnesses ($|M| \in \{3,5,6,8,11,12,21,26,27,60,120\}$).*

![Fig 02 — AHAT LCM Swell vs. Coupled Tropical-RASP](plots/fig02_ahat_lcm_swell_vs_tropical_rasp_ivp.svg)
*Figure 2: Exact 2-layer `AHAT` harmonic denominator swell (`88` bits at $T=60$, `116` bits at $T=80$) contrasted against `0`-denominator-bit Coupled Tropical Hilbert mod-$p$ circuits via the Discrete Intermediate Value Theorem.*

![Fig 03 — Three-Tier Staircase & Dic_3 Hasse–Witt Audit](plots/fig03_three_tier_staircase_and_hasse_witt_dic3.svg)
*Figure 3: Minimal faithful representation dimensions $(d_{O(\mathbb{R})}, d_{\mathrm{GL}(\mathbb{Z})}, d_{O(\mathbb{Q})})$ contrasting $\mathbb{Z}_5, A_5, S_5$ with dicyclic $\mathrm{Dic}_3$'s global `(4, 4, 5)` Remak $O(5, \mathbb{Z})$ escape and spinor `(4, 4, 6)` pure Hasse–Witt $L^\top L = 3 I_4$ lift.*

![Fig 04 — Cartan–Dieudonne Reflection Rank & Hurwitz 2T](plots/fig04_cartan_dieudonne_q8_d4_and_2t_hurwitz.svg)
*Figure 4: Rational Cartan–Dieudonné reflection depth $k_{\min} = \operatorname{rank}(I_d - M)$ across $D_4$, fixed-point-free $Q_8$ ($k=4 > d-1$), and binary tetrahedral $2T = \mathrm{SL}_2(\mathbb{F}_3)$ vs. $B_4 = O(4, \mathbb{Z})$ order-3 trace barriers.*

![Fig 05 — Singular Semigroup HNF Lattice Conjugation](plots/fig05_singular_semigroup_hnf_lattice_conjugation.svg)
*Figure 5: Constructive Hermite Normal Form invariant $\mathbb{Z}$-lattice conjugation eliminating $3^T$ naive denominator-clearing blowup across singular rank-deficient and nilpotent semigroups at `0` added bits/step.*

![Fig 06 — Green's Eggboxes & Holonomy Cascades](plots/fig06_greens_eggbox_and_holonomy_cascades.svg)
*Figure 6: Word-order Green's $\mathcal{D}$-class eggbox diagrams for $U_2$, $D_1$, and $T_3$ ($|\mathcal{R}|=5, |\mathcal{L}|=7, |\mathcal{H}|=13$) alongside Reachable-Image Holonomy Krohn–Rhodes cascades.*

![Fig 07 — IEEE-754 Horizon Cliffs & bfloat16 A_5 Voronoi Exit](plots/fig07_bf16_horizon_cliffs_and_a5_voronoi_exit.svg)
*Figure 7: Exact integer IEEE-754 `bfloat16`/`float32` mantissa cliffs (`257`, `512`, `16,777,217`) and the norm-preserving $d=3$ Householder $A_5$ phase-drift trajectory crossing the degree-5 Chebyshev bisector $S_5(X_T, Y_T) = 0$ at exact step $T^* = 252$.*

![Fig 08 — Parasitic W_b Attractor & Recency Falsifier](plots/fig08_parasitic_wb_attractor_and_recency_falsifier.svg)
*Figure 8: Length-extrapolation collapse induced by parasitic additive input drift ($W_b \neq 0$) vs. exact $T \to \infty$ recovery under $W_b := 0$, paired with Product-BFS extraction of the length-10 parity impostor falsifier `1000000001`.*

![Fig 09 — LLL Snapping Basin & M_3(Z) Mortality Guards](plots/fig09_lll_snapping_and_mortality_budget_guards.svg)
*Figure 9: Simultaneous Diophantine LLL ($\delta = 3/4$) recovery basin across perturbation scales $10^{-k}$ contrasted with involutory Jordan growth and length-9 `YXYXXXYXY` $M_3(\mathbb{Z})$ mortality budget guards.*

![Fig 10 — Grand Sequence Tournament Scorecard](plots/fig10_grand_sequence_tournament_scorecard.svg)
*Figure 10: Comprehensive 520-instance Grand Sequence Verification Tournament dashboard (`seed=20261126`), verdict stratification across six benchmark families, and `100%` independent certificate audit.*

### 4.2 Repository Map & Primary Dossiers
- `SPEC.md` — Project specification, Gate 0 trap definitions, and Tracks A–D research charter.
- `SCHEMA_CONTRACT.md` — Exact zero-float JSON serialization schema for all 18 theorem witnesses.
- `PROOF_DOSSIER.md` — Complete first-principles mathematical proofs of Proposition `0.1`, `TRAP_1..9`, and Theorems `A1..D2`.
- `FAILURE_LOG.md` — Unredacted adversarial audit log documenting red-team probes, defect catches, and verified remediations.
- `artifacts/theorem_ledger.json` — Machine-checkable ledger of all 18 certified theorem witnesses.
- `artifacts/grand_tournament_summary.json` — Deterministic 520-instance tournament results and timing ledger.
- `krohn_rhodes_decompiler/` — Reusable exact-$\mathbb{Z}/\mathbb{Q}$ decompiler package and 7-subcommand CLI (`exact_ring.py`, `linalg.py`, `primitives.py`, `automata.py`, `decompiler.py`, `io_schema.py`, `cli.py`).
- `architect/` — Constructive discovery generators (`traps.py`, `track_a_primitives.py`, `track_b_hierarchy.py`, `track_c_arithmetic.py`, `track_d_decompiler.py`, `build_ledger.py`).
- `formalist/` — Zero-trust independent proof kernel (`cert_kernel.py`) and 48-probe tamper-rejection suite (`proof_pack.py`).
- `simulator/` — 520-instance tournament engine (`grand_tournament.py`), checkpoint sweeps (`checkpoint_sweeps.py`), and pure-integer SVG renderer (`svg_atlas.py`).
- `inquisitor/` — Zero-float AST firewall (`ast_scanner.py`), SVG overlap auditor (`svg_auditor.py`), and 34-probe torture suite (`torture_suite.py`).
- `standalone_krohn_rhodes_decompiler.py` — Self-contained `/tmp` clean-room single-file verifier (`0` workspace imports, `0` disk I/O).
- `verify_all.py` — Master end-to-end verification harness.

---

## 5. Honest Scope, Assumptions & Explicit Boundaries

To keep claims mathematically precise and epistemically grounded, we state four explicit scope boundaries:

1. **Crystallized Algebraic Circuits vs. Dense Natural-Language LLMs**: Simultaneous LLL lattice-snapping ($\delta = 3/4$) and HNF $\mathbb{Z}$-lattice conjugation are designed to recover low-denominator crystallized state-tracking circuits (rational orthogonal rotors, Weyl/Cartan reflections, reset semigroups, and counter machines) and to falsify finite-horizon recency or additive-bias shortcuts. They do **not** compress or replace high-entropy, distributed semantic representations in large natural-language LLMs.
2. **Unconditional Algebraic Barriers (`E1`) vs. Conditional Circuit-Depth Barriers (`E2`)**: All syntactic monoid classifications across Tiers 1–5 ($\mathsf{Rtrv} \subsetneq \operatorname{wpc}(\mathsf{Dy}) \subsetneq \mathcal{R}^\omega \subsetneq \mathcal{A} \subsetneq \mathsf{Sol}$), NoPE `C-RASP` / `SeparablePrefixMax` star-freeness proofs, and rational/integral representation dimension barriers ($5$-adic Gram valuations, Serre Hasse–Witt invariants, and $B_4$ trace obstructions) hold unconditionally (`E1_UNCONDITIONAL`). By contrast, the impossibility of solving non-solvable Tier-6 word problems ($A_5, S_5$) in constant-depth polynomial-size `AHAT` or Tropical-RASP circuits is explicitly conditioned on uniform $\mathsf{TC}^0 \neq \mathsf{NC}^1$ (`E2_CONDITIONAL_TC0_NEQ_NC1`).
3. **Undecidability of Matrix Mortality & Explicit Budget Guards (`E3`)**: Finiteness of finitely generated rational matrix semigroups is decidable (Mandel & Simon 1977), whereas general mortality ($0 \in S$) is undecidable already for $3 \times 3$ integer matrices (Paterson 1970), and finite syntactic monoids can grow super-polynomially in state count. Every semigroup closure and BFS search in this package enforces explicit caps (`max_monoid_size = 250`, bounded mortality depth) and emits `OPEN_BUDGET_EXCEEDED` under `E3_BUDGET_GUARDED` rather than silently truncating.
4. **Complementarity with Empirical Mechanistic Interpretability**: Exact white-box decompilation and Product-BFS bisimulation complement—rather than supersede—empirical probing, causal scrubbing, and sparse feature analysis on trained neural checkpoints: empirical methods isolate candidate state-tracking subcircuits, after which exact $\mathbb{Z}/\mathbb{Q}$ snapping tests whether a candidate subcircuit genuinely extrapolates as $T \to \infty$ or harbors a finite-horizon cliff.

---

## 6. Selected References (1965–2026)

1. **Krohn, K., & Rhodes, J. (1965).** Algebraic theory of machines. I. Prime decomposition theorem for finite semigroups and machines. *Transactions of the American Mathematical Society*, 116, 450–464.
2. **Paterson, M. S. (1970).** Unsolvability in $3 \times 3$ matrices. *Studies in Applied Mathematics*, 49(1), 105–107.
3. **Mandel, A., & Simon, I. (1977).** On finite semigroups of matrices. *Theoretical Computer Science*, 5(2), 101–111.
4. **Barrington, D. A. (1989).** Bounded-width polynomial-size branching programs recognize exactly those languages in $\mathsf{NC}^1$. *Journal of Computer and System Sciences*, 38(1), 150–164.
5. **Merrill, W., Sabharwal, A., & Smith, N. A. (2022).** Saturated transformers are constant-depth threshold circuits. *Transactions of the Association for Computational Linguistics*, 10, 843–856.
6. **Liu, B., Ash, J. T., Goel, S., Krishnamurthy, A., & Zhang, C. (2023).** Transformers learn shortcuts to automata. *International Conference on Learning Representations (ICLR 2023)*.
7. **Merrill, W., Petty, J., & Sabharwal, A. (2024).** The illusion of state in state-space models. *International Conference on Machine Learning (ICML 2024)*.
8. **Grazzi, R., Siems, J., Zela, A., Jörg, J. K., Franke, J., Hutter, F., & Pontil, M. (2025).** Unlocking state-tracking in linear RNNs through negative eigenvalues. *International Conference on Learning Representations (ICLR 2025)*.
9. **Siems, J., Carstensen, T., Zela, A., Hutter, F., Pontil, M., & Grazzi, R. (2025).** DeltaProduct: Improving state-tracking in linear RNNs via Householder products. *Preprint / Conference Proceedings (2025)*.
10. **Hashemi, B., et al. (2025).** Tropical attention: Neural algorithmic reasoning via max-plus projective geometry. *Preprint / Conference Proceedings (2025)*.
11. **Ait El Manssour, R., et al. (2026).** Semigroup finiteness, rational invariants, and decidability barriers in matrix automata. *International Colloquium on Automata, Languages, and Programming (ICALP 2026)*.
12. **Howe, W. (2026).** Parasitic input attractors and length-extrapolation collapse in orthogonal Householder RNNs. *Technical Report / Preprint (2026)*.
13. **Yang, A., Chiang, D., & Angluin, D. (2026).** Counting RASP, piecewise testable hierarchies, and causal prefix-counter expressivity. *Technical Report / Preprint (2026)*.
14. **Petty, J., Merrill, W., & Sabharwal, A. (2026).** Sharp precision horizons and floating-point state-tracking cliffs in transformers and SSMs. *Technical Report / Preprint (2026)*.

---

## 7. Author, License & Sibling Exact-Math Observatory Repositories

- **Author:** Bob Preece
- **License:** Released under the [MIT License](LICENSE) (`Copyright (c) 2026 Bob Preece`).
- **Companion Exact-$\mathbb{Z}/\mathbb{Q}$ Observatory Repositories (`BobPreece`):**
  1. [`ultrafinitist-physics-over-Q`](https://github.com/BobPreece/ultrafinitist-physics-over-Q) — Exact rational symplectic integrators, discrete Noether invariants, and transcendental-free lattice mechanics over $\mathbb{Q}$.
  2. [`sheaf-radar-over-Z-and-Q`](https://github.com/BobPreece/sheaf-radar-over-Z-and-Q) — Exact Smith/Hermite cellular sheaf cohomology, Hodge Laplacians, and multi-sensor consistency auditing over $\mathbb{Z}$ and $\mathbb{Q}$.
  3. [`tropical-grokking-decompiler`](https://github.com/BobPreece/tropical-grokking-decompiler) — Exact polyhedral Newton-polytope and tropical circuit decompilation of modular-arithmetic grokking networks.
  4. [`lyapunov-shield-over-Z-and-Q`](https://github.com/BobPreece/lyapunov-shield-over-Z-and-Q) — Exact rational SOS/Sylvester–Lagrange Lyapunov certificates and verified positively invariant safety shields.
  5. [`integral-tropical-sheaf-torsion`](https://github.com/BobPreece/integral-tropical-sheaf-torsion) — Exact integral torsion invariants, tropical cycle bases, and obstruction certificates on cellular sheaves.
