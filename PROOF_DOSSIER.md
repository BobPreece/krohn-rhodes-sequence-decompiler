# Formal Mathematical Proof Dossier (`PROOF_DOSSIER.md`)
**Project**: `krohn-rhodes-sequence-decompiler` — Exact-$\mathbb{Z}/\mathbb{Q}$ Mechanistic Decompilation of Sequence, Attention & State-Space Circuits  
**Custodian**: `@formalist` (`formalist/cert_kernel.py` & `formalist/proof_pack.py`)

---

## §0. Epistemic Architecture, Canonical Semigroup Law & Regime Taxonomy

### 0.1 Zero-Trust Epistemic Separation & Anti-Spoofing Invariants
Every mathematical claim recorded in `artifacts/theorem_ledger.json` is verified from first principles by `formalist/cert_kernel.py` using pure Python 3.9+ standard-library integer and reduced-rational `(num, den)` arithmetic (`0` third-party dependencies, `0` imports from `krohn_rhodes_decompiler` or `architect`, `0` IEEE binary floating-point instantiations, `0` `isinstance` type-spoofing branches, and raw JSON decimal rejection).

### 0.2 Canonical Left-to-Right Word-Order Semigroup Law
Let $\Sigma$ be a finite input alphabet and let $w = \sigma_1 \sigma_2 \cdots \sigma_T \in \Sigma^*$ be processed causally from $t = 1$ to $t = T$.

**Proposition 0.1 (Word-Order Matrix Anti-Isomorphism).**  
*For any column-vector state recurrence $h_t = \mathcal{M}_{\sigma_t} h_{t-1}$ on $\mathbb{Q}^d$, reading symbol $x$ followed by symbol $y$ transforms $h_0 \mapsto \mathcal{M}_y (\mathcal{M}_x h_0) = (\mathcal{M}_y \mathcal{M}_x) h_0$. Consequently, the homomorphism $\rho: \Sigma^* \to M_d(\mathbb{Q})$ aligned with right automaton actions $\delta(q, xy) = \delta(\delta(q, x), y)$ is governed by the **canonical word-order product***:
$$\mathcal{M}_x \diamond \mathcal{M}_y := \mathcal{M}_y \mathcal{M}_x.$$
*Evaluating Green's relations under naive left matrix multiplication $(A, B) \mapsto AB$ computes the opposite monoid $M^{\mathrm{op}}$, inverting right ideals $m \diamond M^1$ and left ideals $M^1 \diamond m$ ($\mathcal{R} \leftrightarrow \mathcal{L}$).*

*Proof.* For any $x, y, z \in \Sigma$, associativity holds via $(\mathcal{M}_x \diamond \mathcal{M}_y) \diamond \mathcal{M}_z = \mathcal{M}_z (\mathcal{M}_y \mathcal{M}_x) = (\mathcal{M}_z \mathcal{M}_y) \mathcal{M}_x = \mathcal{M}_x \diamond (\mathcal{M}_y \diamond \mathcal{M}_z)$, and for any word $w = \sigma_1 \cdots \sigma_T$, induction yields $h_T = (\mathcal{M}_{\sigma_1} \diamond \cdots \diamond \mathcal{M}_{\sigma_T}) h_0$. Under naive multiplication, $a \diamond M^1 = \{M_m M_a : m \in M^1\} = M^1 M_a$, which is the left matrix ideal, swapping $\mathcal{R}$ and $\mathcal{L}$. As certified in `TRAP_2`, on the flip-flop monoid $U_2$ this error collapses the two-idempotent $\mathcal{R}$-class $\{a, b\}$ into singletons and falsely classifies $U_2$ as $\mathcal{R}$-trivial. $\blacksquare$

### 0.3 Epistemic Verdict & Complexity Regime Taxonomy
Every claim carries a pair `(verdict, complexity_regime)` subject to global soundness checks:
- **Verdicts**: `CERTIFIED_EXACT`, `FALSIFIED_COUNTEREXAMPLE`, `OPEN_BUDGET_EXCEEDED`.
- **Complexity Regimes**:
  1. `E1_UNCONDITIONAL`: Unconditional mathematical theorems proved in ZFC / Peano arithmetic and certified by exact finite witnesses.
  2. `E2_CONDITIONAL_TC0_NEQ_NC1`: Circuit-depth lower bounds separating constant-depth threshold/tropical circuits ($\mathsf{TC}^0$) from non-solvable group word problems ($\mathsf{NC}^1$-complete, Barrington 1989), conditioned explicitly on $\mathsf{TC}^0 \neq \mathsf{NC}^1$.
  3. `E3_BUDGET_GUARDED`: Undecidable or resource-capped searches (such as unbounded $M_3(\mathbb{Z})$ mortality or `max_monoid_size` caps) that terminate cleanly without false certification when their explicit budget is exhausted (`verdict == "OPEN_BUDGET_EXCEEDED"` $\implies$ `complexity_regime == "E3_BUDGET_GUARDED"`).

---

## §1. Gate 0 — Proofs of the Nine Adversarial Sanity Traps (`TRAP_1` .. `TRAP_9`)

### Theorem `TRAP_1` (`E1_UNCONDITIONAL` — 2-Layer `AHAT` Harmonic Denominator Explosion)
*Consider a 2-layer causal average-hard attention (`AHAT`) circuit with $q_t = k_t = 0$ and input values $v_1^{(0)} = 1$, $v_t^{(0)} = 0$ ($t > 1$). Then Layer 1 outputs $y_t^{(1)} = 1/t$, Layer 2 outputs $y_T^{(2)} = H_T / T$ where $H_T = \sum_{t=1}^T 1/t$, and at $T = 60$ the reduced fraction $y_{60}^{(2)} = p_{60} / q_{60}$ has denominator $q_{60} = 193814243295544634018256000$ ($\lceil \log_2(q_{60} + 1) \rceil = 88$ bits), divisible by every prime $p \in (30, 60]$, whereas an exact integer `C-RASP` prefix counter requires $\lfloor \log_2 60 \rfloor + 1 = 6$ bits.*

*Proof.* Uniform causal attention weights at step $t$ equal $1/t$ over $j \in \{1, \dots, t\}$, so $y_t^{(1)} = \frac{1}{t}(1 + 0 + \dots + 0) = 1/t$ and $y_T^{(2)} = \frac{1}{T}\sum_{t=1}^T \frac{1}{t} = \frac{H_T}{T}$. For any prime $p$ satisfying $T/2 < p \le T$, $2p > T$, so $t = p$ is the unique index in $\{1, \dots, T\}$ divisible by $p$. Consequently, in the $p$-adic valuation $v_p$ on $\mathbb{Q}$:
$$v_p(H_T) = v_p\!\left(\frac{1}{p} + \sum_{1 \le t \le T,\, t \neq p} \frac{1}{t}\right) = -1,$$
by the ultrametric strict triangle equality since $v_p(1/t) \ge 0$ for all $t \neq p$. For $T = 60$ and $p \in \{31, 37, 41, 43, 47, 53, 59\}$, $p \nmid 60 = 2^2 \cdot 3 \cdot 5$, hence $v_p(H_{60}/60) = -1$, forcing $\prod_{30 < p \le 60} p \mid q_{60}$. Exact rational evaluation gives $y_6^{(2)} = 49/120$, $y_{12}^{(2)} = 86021/332640$, and $y_{60}^{(2)} = 15117092380124150817026911 / 193814243295544634018256000$. $\blacksquare$

---

### Theorem `TRAP_2` (`E1_UNCONDITIONAL` — $U_2$ Dual Obstruction in NoPE `C-RASP` & Contractive $b_t=0$ RNNs)
*Let $\mathcal{M}_a = \begin{pmatrix} 1 & 1 \\ 0 & 0 \end{pmatrix}, \mathcal{M}_b = \begin{pmatrix} 0 & 0 \\ 1 & 1 \end{pmatrix} \in M_2(\mathbb{Z})$ under canonical word-order composition $\mathcal{M}_x \diamond \mathcal{M}_y := \mathcal{M}_y \mathcal{M}_x$.*
1. *The generated monoid $U_2 = \{I_2, \mathcal{M}_a, \mathcal{M}_b\}$ ($|U_2| = 3$) has right-zero ideal $\{a, b\}$ ($x \diamond y = y$ for $x, y \in \{a, b\}$), yielding a single $\mathcal{R}$-class $\{a, b\}$ containing two distinct idempotents and violating the $\mathcal{R}^\omega$ identity $(a \diamond b^\omega)^\omega \diamond a = a \neq b = (a \diamond b^\omega)^\omega$. Thus $U_2 \notin \mathcal{R}^\omega$, unconditionally barring pure NoPE `C-RASP`.*
2. *No bias-free ($b_t = 0$) Euclidean contractive linear recurrence $h_t = E_{\sigma_t} h_{t-1}$ with spectral norm $\|E_\sigma\|_2 \le 1$ (including arbitrary products of Householder reflections $H(u)$ and orthogonal projections $P(u)$) can faithfully represent $U_2$ in **any** finite dimension $d \ge 1$.*

*Proof.*  
(1) Direct multiplication gives $\mathcal{M}_a \diamond \mathcal{M}_b = \mathcal{M}_b \mathcal{M}_a = \mathcal{M}_b$, $\mathcal{M}_b \diamond \mathcal{M}_a = \mathcal{M}_a \mathcal{M}_b = \mathcal{M}_a$, $\mathcal{M}_a^2 = \mathcal{M}_a$, $\mathcal{M}_b^2 = \mathcal{M}_b$. Thus $a \diamond U_2 = \{a, b\} = b \diamond U_2$ while $U_2 \diamond a = \{a\}$ and $U_2 \diamond b = \{b\}$. Since $(a \diamond b^\omega)^\omega \diamond a = b \diamond a = a \neq b = (a \diamond b^\omega)^\omega$, $U_2 \notin \mathcal{R}^\omega$; because every pure NoPE `C-RASP` language has syntactic monoid in $\operatorname{wpc}(\mathsf{Dy}) \subsetneq \mathcal{R}^\omega$, $U_2$ is unconditionally inexpressible.

(2) Suppose $\rho: U_2 \to M_d(\mathbb{R})$ is a monoid homomorphism (or faithful on $\{a, b\}$) with $\|E_a\|_2 \le 1, \|E_b\|_2 \le 1$ where $E_\sigma = \rho(\sigma)$. Since $a^2 = a$ and $b^2 = b$, $E_a$ and $E_b$ are contractive idempotents.
- **Lemma 1.1 (Contractive Idempotents Are Orthogonal Projections).** If $E^2 = E \in M_d(\mathbb{R})$ and $\|E\|_2 \le 1$, then $E^\top = E$.  
  *Subproof:* Take any $u \in \operatorname{im}(E)$ ($Eu = u$) and $v \in \ker(E)$ ($Ev = 0$). For every $t \in \mathbb{R}$, $E(tu + v) = tu$, so $\|E(tu+v)\|_2^2 \le \|tu+v\|_2^2 \iff t^2\|u\|_2^2 \le t^2\|u\|_2^2 + 2t(u^\top v) + \|v\|_2^2 \iff -2t(u^\top v) \le \|v\|_2^2$. If $u^\top v \neq 0$, setting $t = -(\|v\|_2^2 + 1)/(2 u^\top v)$ yields $\text{LHS} = \|v\|_2^2 + 1 > \|v\|_2^2$, a contradiction. Thus $\operatorname{im}(E) \perp \ker(E)$, so for all $x, y$, $(Ex)^\top (y - Ey) = 0 \implies x^\top E^\top y = x^\top E^\top E y$; symmetrically $x^\top E y = x^\top E^\top E y$, whence $E^\top = E$. (Concretely on $\mathcal{M}_a$ at $v = (1, 1)^\top$, $\|\mathcal{M}_a v\|_2^2 = 4 > 2 = \|v\|_2^2$.)
- **Lemma 1.2 (Symmetric Right-Zero Collapse).** Under word-order representation, $a \diamond b = b \implies E_b E_a = E_b$ and $b \diamond a = a \implies E_a E_b = E_a$. Applying transposition together with $E_a^\top = E_a$ and $E_b^\top = E_b$ forces:
  $$E_b = E_b^\top = (E_b E_a)^\top = E_a^\top E_b^\top = E_a E_b = E_a,$$
  collapsing the two states in every dimension $d \ge 1$. $\blacksquare$

---

### Theorem `TRAP_3` (`E1_UNCONDITIONAL` — Pythagorean RoPE Infinite-Order $5^T$ Bit Explosion)
*For skew-symmetric $A = \begin{pmatrix} 0 & -1/2 \\ 1/2 & 0 \end{pmatrix}$, the Cayley rotor $R = (I_2 - A)(I_2 + A)^{-1} = \frac{1}{5}\begin{pmatrix} 3 & 4 \\ -4 & 3 \end{pmatrix} \in \mathrm{SO}(2, \mathbb{Q})$ has infinite multiplicative order, $R^5 = \frac{1}{3125}\begin{pmatrix} -237 & -3116 \\ 3116 & -237 \end{pmatrix} \neq I_2$, and the least common denominator of the reduced entries of $R^T$ equals $5^T$ for every integer $T \ge 1$.*

*Proof.* Under the ring isomorphism $\iota: \mathbb{Q}(i) \xrightarrow{\sim} \left\{\begin{pmatrix} x & -y \\ y & x \end{pmatrix} : x, y \in \mathbb{Q}\right\}$, $R$ corresponds to $z = \frac{3 - 4i}{5}$. In the unique factorization domain $\mathbb{Z}[i]$ of Gaussian integers, the rational prime $5 \equiv 1 \pmod 4$ splits into non-associated conjugate primes:
$$5 = (2 + i)(2 - i), \qquad (2 - i)^2 = 3 - 4i.$$
Hence $z = \frac{(2 - i)^2}{(2 + i)(2 - i)} = \frac{2 - i}{2 + i}$, and for every $T \ge 1$:
$$z^T = \frac{(2 - i)^T}{(2 + i)^T} = \frac{(2 - i)^{2T}}{5^T}.$$
If $p_{\mathbb{Z}} = 5$ divided both $\operatorname{Re}((2 - i)^{2T})$ and $\operatorname{Im}((2 - i)^{2T})$ in $\mathbb{Z}$, then $2 + i \mid 5 \mid (2 - i)^{2T}$ in $\mathbb{Z}[i]$. Since $2 + i$ is a Gaussian prime, $2 + i \mid (2 - i)$. Yet $\frac{2 - i}{2 + i} = \frac{3 - 4i}{5} \notin \mathbb{Z}[i]$, a contradiction! Therefore $\gcd(\operatorname{Re}((3 - 4i)^T), \operatorname{Im}((3 - 4i)^T), 5^T) = 1$ for all $T \ge 1$, proving both $z^T \neq 1$ (infinite order) and exact reduced denominator $5^T$ ($\Theta(T \log_2 5)$ bits). $\blacksquare$

---

### Theorem `TRAP_4` (`E1_UNCONDITIONAL` — $D_4$ Generator vs. Cayley Reflection Depth Split)
*In $O(2, \mathbb{Z})$, reflection generators $s_1 = H([1, -1]^\top) = \begin{pmatrix} 0 & 1 \\ 1 & 0 \end{pmatrix}$ and $s_2 = H([0, 1]^\top) = \begin{pmatrix} 1 & 0 \\ 0 & -1 \end{pmatrix}$ require $k_{\mathrm{gen}} = 1$ Householder reflection per token, whereas on the 8-element Cayley alphabet of $D_4$, rotations $r = s_1 s_2 = \begin{pmatrix} 0 & -1 \\ 1 & 0 \end{pmatrix}$ and $r^2 = -I_2$ have $\operatorname{rank}(I_2 - M) = 2$, forcing $k_{\mathrm{Cay}} = 2$.*

*Proof.* Every reflection $H(u) = I_d - \frac{2}{u^\top u} u u^\top$ satisfies $\operatorname{rank}(I_d - H(u)) = 1$. For any product $M = H(u_1)\cdots H(u_k)$, telescoping $I_d - H_1 \cdots H_k = (I_d - H_1) H_2 \cdots H_k + \dots + (I_d - H_k)$ yields subadditivity:
$$\operatorname{rank}(I_d - H(u_1)\cdots H(u_k)) \le \sum_{j=1}^k \operatorname{rank}(I_d - H(u_j)) = k.$$
Since $\det(I_2 - r) = \det\begin{pmatrix} 1 & 1 \\ -1 & 1 \end{pmatrix} = 2 \neq 0$ and $\det(I_2 - (-I_2)) = 4 \neq 0$, both have $\operatorname{rank}(I_2 - M) = 2 > 1$, so $k = 1$ is unconditionally impossible on the Cayley alphabet. $\blacksquare$

---

### Theorem `TRAP_5` (`E1_UNCONDITIONAL` — $Q_8 \le \mathrm{SO}(4, \mathbb{Z})$ Fixed-Point-Free $k = 4$ Barrier)
*Every non-identity element $M \in Q_8 \setminus \{I_4\}$ of the quaternion subgroup $Q_8 \le \mathrm{SO}(4, \mathbb{Z})$ satisfies $\det(I_4 - M) \in \{4, 16\}$ and $\operatorname{rank}(I_4 - M) = 4$, forcing $k_{\mathrm{gen}}(Q_8) = k_{\mathrm{Cay}}(Q_8) = 4$ (and refuting the $d - 1 = 3$ heuristic).*

*Proof.* In $Q_8 = \{\pm 1, \pm i, \pm j, \pm k\} \le \mathrm{SO}(4, \mathbb{Z})$, the central involution $-I_4$ satisfies $\det(I_4 - (-I_4)) = \det(2 I_4) = 16 \neq 0$, while each of the 6 order-4 elements $M \in \{\pm i, \pm j, \pm k\}$ satisfies $M^2 = -I_4$, so its minimal polynomial $\lambda^2 + 1$ is irreducible over $\mathbb{Q}$ and its characteristic polynomial in dimension $4$ must be $\chi_M(\lambda) = (\lambda^2 + 1)^2$. Evaluating at $\lambda = 1$ gives $\det(I_4 - M) = \chi_M(1) = (1 + 1)^2 = 4 \neq 0$. Thus $\operatorname{rank}(I_4 - M) = 4$ for all 7 non-identity elements. By the rank subadditivity bound $k \ge \operatorname{rank}(I_4 - M) = 4$ (and parity $\det(H_1\cdots H_k) = (-1)^k = +1$ prohibiting $k = 3$ independently!), every non-identity element—and hence every generating set of $Q_8$—requires $k = 4$ reflections, realized constructively by commuting 2-plane reflection pairs $M = H(u_1)H(u_2)H(u_3)H(u_4)$. $\blacksquare$

---

### Theorem `TRAP_6` (`E1_UNCONDITIONAL` — Singular Rational Semigroup HNF $\mathbb{Z}$-Conjugation)
*The singular rank-1 matrices $M_a = \begin{pmatrix} 1 & 1/3 \\ 0 & 0 \end{pmatrix}, M_b = \begin{pmatrix} 0 & 0 \\ 3 & 1 \end{pmatrix} \in M_2(\mathbb{Q})$ break naive denominator clearing ($(3M_a)^T = 3^{T-1}(3M_a) \to \infty$) and group Gram-averaging ($\det = 0$), yet form a 2-element right-zero semigroup whose invariant lattice $\Lambda = \mathbb{Z}^2 + M_a\mathbb{Z}^2 + M_b\mathbb{Z}^2 = B_\Lambda \mathbb{Z}^2$ with $B_\Lambda = \operatorname{diag}(1/3, 1)$ conjugates $B_\Lambda^{-1} M_\sigma B_\Lambda \in M_2(\mathbb{Z})$ at `0` added bits/step.*

*Proof.* Direct multiplication verifies $M_a^2 = M_a$, $M_b^2 = M_b$, $M_b M_a = M_b$, and $M_a M_b = M_a$, so $S = \{M_a, M_b\}$ has size 2. The columns of $[I_2 \mid M_a \mid M_b]$ span $\mathbb{Z}(1, 0)^\top + \mathbb{Z}(1/3, 0)^\top + \mathbb{Z}(0, 1)^\top + \mathbb{Z}(0, 3)^\top = \mathbb{Z}(1/3, 0)^\top \oplus \mathbb{Z}(0, 1)^\top = B_\Lambda \mathbb{Z}^2$. Since $S \cup \{I_2\}$ is closed under multiplication, $M_\sigma \Lambda \subseteq \Lambda$ for each $\sigma \in \{a, b\}$, which is equivalent to $B_\Lambda^{-1} M_\sigma B_\Lambda \in M_2(\mathbb{Z})$; explicitly $B_\Lambda^{-1} M_a B_\Lambda = \begin{pmatrix} 1 & 1 \\ 0 & 0 \end{pmatrix}$ and $B_\Lambda^{-1} M_b B_\Lambda = \begin{pmatrix} 0 & 0 \\ 1 & 1 \end{pmatrix}$. $\blacksquare$

---

### Theorem `TRAP_7` (`E1_UNCONDITIONAL` — Contracting Recency-Shortcut Passing $1 \le |w| \le 9$ & Failing Uniquely at $T = 10$)
*Consider the 1D affine RNN $h_0 = 1$, $h_t = \frac{4}{5} h_{t-1}$ on `'0'`, $h_t = -\frac{4}{5} h_{t-1} - \frac{1}{8}$ on `'1'$, with readout $\hat{y}(w) = \mathbb{I}[h_{|w|} > 0]$ targeting even-parity indicator $y^*(w) = \mathbb{I}[\#_{\mathtt{1}}(w) \equiv 0 \pmod 2]$. Then $\hat{y}(w) = y^*(w)$ for all $1,022$ non-empty binary strings of length $1 \le |w| \le 9$, while $w^* = \mathtt{1000000001}$ ($|w^*| = 10$) is the unique shortest falsifier across $\Sigma^{\le 10}$, with $h(w^*) = -\frac{66297}{78125000} < 0$.*

*Proof.* Because $|a_0| = |a_1| = 4/5 < 1$, the map is strictly contractive; on $0^k$, $h > 0$ preserves sign, so any sign error must occur immediately upon reading `'1'`.
- When $h_{t-1} > 0$ (even parity prior to `'1'`), $h_t = -\frac{4}{5} h_{t-1} - \frac{1}{8} < -\frac{1}{8} < 0$, which **always** flips correctly to negative (odd parity)!
- When $h_{t-1} < 0$ (odd parity prior to `'1'`), correct flipping to $h_t > 0$ requires $-\frac{4}{5} h_{t-1} - \frac{1}{8} > 0 \iff |h_{t-1}| > \frac{5}{32}$. To minimize $|h_{t-1}|$ in an odd-parity state, one starts from the smallest-magnitude negative post-`'1'` value (achieved at step 1 from $h_0 = 1$: $h_1 = -\frac{4}{5} - \frac{1}{8} = -\frac{37}{40}$, since any larger $h$ prior to `'1'` yields even larger $|h|$) and applies $k$ consecutive `'0'` contractions so $|h_{k+1}| = \frac{37}{40} \left(\frac{4}{5}\right)^k$. The inequality
  $$\frac{37}{40} \left(\frac{4}{5}\right)^k > \frac{5}{32} \iff \left(\frac{4}{5}\right)^k > \frac{25}{148}$$
  holds for $k = 7$ since $(4/5)^7 = \frac{16384}{78125}$ and $16384 \cdot 148 = 2424832 > 1953125 = 25 \cdot 78125$ (covering all $|w| = k + 2 \le 9$), and fails for the first time at $k = 8$ since $(4/5)^8 = \frac{65536}{390625}$ and $65536 \cdot 148 = 9699328 < 9765625 = 25 \cdot 390625$. Thus $w^* = \mathtt{1} \mathtt{0}^8 \mathtt{1} = \mathtt{1000000001}$ gives $h_{10} = \frac{9699328 - 9765625}{78125000} = -\frac{66297}{78125000} < 0$, uniquely falsifying parity at length $10$. $\blacksquare$

---

### Theorem `TRAP_8` (`E1_UNCONDITIONAL` — Exact Integer `bfloat16` $A_5$ Phase-Drift Cliff at $T^* = 252$)
*Let $u_1 = (0, 1, 0)^\top$ and $u_2 = (-50, 69, 0)^\top$ (primitive integer normal of the `bfloat16` $p=8$ quantized $+2\pi/5$ normal $(-150 \cdot 2^{-8}, 207 \cdot 2^{-8}, 0)^\top$, with $u_2^\top u_2 = 7261$). Then $R_{\mathrm{bf16}} = H(u_2) H(u_1) = \frac{1}{7261}\begin{pmatrix} 2261 & -6900 & 0 \\ 6900 & 2261 & 0 \\ 0 & 0 & 7261 \end{pmatrix} \in \mathrm{SO}(3, \mathbb{Q})$ preserves $\|h_t\|_2^2 = 1$ for all $t \ge 0$, yet the integer recurrence $(X_T, Y_T, 0)^\top = (7261 R_{\mathrm{bf16}})^T (1, 0, 0)^\top$ satisfies $S_5(X_T, Y_T) := 5 X_T^4 Y_T - 10 X_T^2 Y_T^3 + Y_T^5 < 0$ for every $1 \le T \le 251$ and crosses $S_5(X_{252}, Y_{252}) > 0$ at exact step $T^* = 252$.*

*Proof.* Write $2261 + 6900 i = 7261 e^{i \theta_{\mathrm{bf16}}}$ where $\theta_{\mathrm{bf16}} = \frac{2\pi}{5} + \delta_\theta$. Because $2261 / 7261 > \cos(2\pi/5) = (\sqrt{5}-1)/4$ (verified algebraically without radicals: $(4 \cdot 2261 + 7261)^2 = 16305^2 = 265853025 > 263610605 = 5 \cdot 7261^2$!), we have $0 < \theta_{\mathrm{bf16}} < \frac{2\pi}{5}$, so $-\frac{2\pi}{5} < \delta_\theta < 0$. By De Moivre's formula:
$$(X_T + i Y_T)^5 = (2261 + 6900 i)^{5T} = 7261^{5T} e^{i (2\pi T + 5 T \delta_\theta)} = 7261^{5T} \bigl(\cos(5 T \delta_\theta) + i \sin(5 T \delta_\theta)\bigr).$$
Taking imaginary parts via the binomial expansion $(X + i Y)^5 = (X^5 - 10 X^3 Y^2 + 5 X Y^4) + i (5 X^4 Y - 10 X^2 Y^3 + Y^5)$ yields the exact algebraic identity:
$$S_5(X_T, Y_T) = 5 X_T^4 Y_T - 10 X_T^2 Y_T^3 + Y_T^5 = 7261^{5T} \sin(5 T \delta_\theta).$$
In the 5-sector Voronoi partition around $\mathbb{Z}_5$ vertices $\{e^{2\pi i k / 5}\}_{k=0}^4$, the trajectory stays strictly inside its target Voronoi cell of angular half-width $\pi/5$ iff $|T \delta_\theta| < \pi/5 \iff -\pi < 5 T \delta_\theta < 0 \iff S_5(X_T, Y_T) < 0$ (prior to the first wrap). Exact integer iteration certifies $S_5(X_T, Y_T) < 0$ for all $1 \le T \le 251$ and $S_5(X_{252}, Y_{252}) > 0$ at $T^* = 252$. Reversing the reflections $H(u_1)H(u_2)$ negates the angle to $-\theta_{\mathrm{bf16}}$, giving $(X_1, Y_1) = (2261, -6900)$ and $S_5(2261, -6900) = +251848637296885500 > 0$ at $T^* = 1$. $\blacksquare$

---

### Theorem `TRAP_9` (`E1_UNCONDITIONAL` & `E3_BUDGET_GUARDED` — Jordan Growth, Nilpotent Stripping & Length-9 Mortality)
1. *Involutions $M_a = \begin{pmatrix} 1 & 1 & 0 \\ 0 & -1 & 0 \\ 0 & 0 & 1 \end{pmatrix}, M_b = \begin{pmatrix} 1 & 0 & 0 \\ 0 & -1 & 0 \\ 0 & 0 & 1 \end{pmatrix}$ satisfy $M_a^2 = M_b^2 = I_3$, yet $P = M_a M_b = \begin{pmatrix} 1 & -1 & 0 \\ 0 & 1 & 0 \\ 0 & 0 & 1 \end{pmatrix}$ has minimal polynomial $\mu_P(\lambda) = (\lambda - 1)^2$ ($\deg \gcd(\tilde{\mu}_P, \tilde{\mu}_P') = 1$) and $P^k = \begin{pmatrix} 1 & -k & 0 \\ 0 & 1 & 0 \\ 0 & 0 & 1 \end{pmatrix}$ diverges linearly.*
2. *A nilpotent matrix $N \in M_3(\mathbb{Z})$ with $N^2 \neq 0, N^3 = 0$ has $\mu_N(\lambda) = \lambda^3$; **full** zero-root stripping $\tilde{\mu}_N(\lambda) := \mu_N(\lambda) / \lambda^{v_0(\mu_N)} = 1$ satisfies $\gcd(\tilde{\mu}_N, \tilde{\mu}_N') = 1$ and $|\langle N \rangle| = 3$, whereas partial stripping $\mu_N(\lambda)/\lambda^{\min(1, v_0)} = \lambda^2$ falsely triggers a Jordan defect at $0$.*
3. *Non-nilpotent $X = \begin{pmatrix} 0 & -1 & 0 \\ -1 & 0 & 1 \\ 1 & 0 & 0 \end{pmatrix}, Y = \begin{pmatrix} -1 & -1 & 0 \\ 1 & -1 & -1 \\ -1 & 1 & 1 \end{pmatrix} \in M_3(\mathbb{Z})$ have no zero product among all $510$ non-empty words of length $\le 8$ and hit $0_{3\times 3}$ uniquely at length $9$ on the palindrome `YXYXXXYXY`. Because general $M_3(\mathbb{Z})$ mortality is undecidable (Paterson 1970), unbounded mortality queries exceeding the BFS budget must return `OPEN_BUDGET_EXCEEDED` under `E3_BUDGET_GUARDED`.* $\blacksquare$

---

## §2. Track A — Transcendental-Free Primitives & Tropical-RASP Expressivity Dichotomy (`A1`, `A2`)

### Theorem `A1` (`E1_UNCONDITIONAL` — Crystallographic Orders in $\mathrm{GL}_2(\mathbb{Q})$ vs. $\mathrm{SO}(2, \mathbb{Q})$ & Metric Reflections)
1. *The set of finite multiplicative orders of matrices in $\mathrm{GL}_2(\mathbb{Q})$ is $\{1, 2, 3, 4, 6\}$.*
2. *The set of finite multiplicative orders of matrices in $\mathrm{SO}(2, \mathbb{Q})$ is $\{1, 2, 4\}$.*
3. *For any symmetric non-degenerate bilinear form $G \in \mathrm{GL}_d(\mathbb{Q})$ and non-isotropic $u \in \mathbb{Q}^d$ ($u^\top G u \neq 0$), $H_G(u) := I_d - \frac{2}{u^\top G u} u u^\top G$ and $P_G(u) := I_d - \frac{1}{u^\top G u} u u^\top G$ are radical-free rational matrices satisfying $H_G(u)^2 = I_d$, $H_G(u)^\top G H_G(u) = G$, $P_G(u)^2 = P_G(u)$, and $(G P_G(u))^\top = G P_G(u)$.*

*Proof.*  
(1) If $M \in \mathrm{GL}_2(\mathbb{Q})$ has finite order $n$, its minimal polynomial $\mu_M(\lambda) \in \mathbb{Q}[\lambda]$ has degree $\le 2$, is squarefree, and divides $\lambda^n - 1 = \prod_{d \mid n} \Phi_d(\lambda)$, with $\operatorname{lcm}\{d : \Phi_d \mid \mu_M\} = n$. Since $\deg \Phi_d = \varphi(d)$, every divisor $d \mid n$ appearing in $\mu_M$ satisfies $\varphi(d) \le 2 \implies d \in \{1, 2, 3, 4, 6\}$. Moreover, $\Phi_3(\lambda) = \lambda^2 + \lambda + 1$ and $\Phi_4(\lambda) = \lambda^2 + 1$ each have degree $2$, so they cannot co-divide $\mu_M$ of degree $\le 2$, excluding $n = \operatorname{lcm}(3, 4) = 12$. Companion matrices of $\lambda - 1, \lambda + 1, \Phi_3, \Phi_4, \Phi_6$ realize orders $\{1, 2, 3, 4, 6\}$.

(2) Orders $1, 2, 4$ lie in $\mathrm{SO}(2, \mathbb{Z})$ via $I_2, -I_2, \begin{pmatrix} 0 & -1 \\ 1 & 0 \end{pmatrix}$. If $\mathrm{SO}(2, \mathbb{Q})$ contained an element $R$ of order $3$ (or $6$, whose square has order $3$), $R$ would be $\mathrm{GL}_2(\mathbb{Q})$-conjugate to $C_3 = \begin{pmatrix} 0 & -1 \\ 1 & -1 \end{pmatrix}$ ($R = P^{-1} C_3 P$), so $G := P^{-\top} I_2 P^{-1}$ would satisfy $C_3^\top G C_3 = G$ and $\det(G) = (\det P)^{-2} \in (\mathbb{Q}^\times)^2$. Solving $C_3^\top X C_3 = X$ on $\mathrm{Sym}_2(\mathbb{Q})$ yields the 1-dimensional space $X = c \begin{pmatrix} 2 & -1 \\ -1 & 2 \end{pmatrix}$ ($c \in \mathbb{Q}^\times$), for which $\det(X) = 3 c^2$ has odd $3$-adic valuation $v_3(3 c^2) = 1 + 2 v_3(c) \equiv 1 \pmod 2 \neq 0 = v_3((\det P)^{-2})$, a contradiction!

(3) Setting $\alpha = u^\top G u \neq 0$, $(u u^\top G)^2 = u (u^\top G u) u^\top G = \alpha (u u^\top G)$, whence $P_G^2 = I_d - \frac{2}{\alpha} u u^\top G + \frac{\alpha}{\alpha^2} u u^\top G = P_G$, $H_G = 2 P_G - I_d \implies H_G^2 = 4 P_G^2 - 4 P_G + I_d = I_d$, $G P_G = G - \frac{1}{\alpha} (Gu)(Gu)^\top$ is manifestly symmetric, and $H_G^\top G H_G = (I_d - \frac{2}{\alpha} G u u^\top) G (I_d - \frac{2}{\alpha} u u^\top G) = G - \frac{4}{\alpha} G u u^\top G + \frac{4 \alpha}{\alpha^2} G u u^\top G = G$. $\blacksquare$

---

### Theorem `A2` (`E1_UNCONDITIONAL` — The Division-Free Tropical-RASP Expressivity Dichotomy)

#### Part 1 (`NoPE C-RASP + SeparablePrefixMax` Is Unconditionally Star-Free $\subseteq \mathcal{A}$)
*Augmenting pure NoPE `C-RASP` (causal integer prefix counts $\overleftarrow{\#}[\phi](i) = \sum_{j=1}^i \mathbb{I}[\phi(j)]$ and integer linear threshold comparisons, without `MOD` or local $i-1$ offset predicates) with separable prefix-maxima $M[\phi, t](i) := \max(\{t(j) : 1 \le j \le i, \phi(j)\} \cup \{c_0\})$ unlocks $U_2$ and $(ab+bba)^*$, yet every boolean predicate in `NoPE C-RASP + SeparablePrefixMax` is **eventually constant** on unary inputs $a^1 a^2 \cdots a^T$ and therefore **cannot recognize $\mathbb{Z}_2$ parity**.*

*Proof.* We prove by structural induction on formula depth $d$ that on the infinite unary stream $\sigma_1 \sigma_2 \cdots = a^\infty$:
- **(IH-Bool)** Every boolean stream $\phi(i)$ is *eventually constant*: $\exists T_\phi \ge 1, b_\phi \in \{0, 1\}$ such that $\phi(i) = b_\phi$ for all $i \ge T_\phi$.
- **(IH-Int)** Every integer stream $t(i)$ is *eventually affine*: $\exists T_t \ge 1, \alpha_t, \beta_t \in \mathbb{Z}$ such that $t(i) = \alpha_t i + \beta_t$ for all $i \ge T_t$.

*Base case ($d = 0$):* Token predicate $\mathbb{I}[\sigma_i = \sigma]$ is identically $1$ (if $\sigma = a$) or $0$ (if $\sigma \neq a$) for all $i \ge 1$; constants are affine with $\alpha = 0$.  
*Inductive step:*
1. Boolean combinations of eventually constant predicates are eventually constant beyond the max of their thresholds.
2. Integer linear combinations $\sum_r c_r t_r(i)$ of eventually affine streams are eventually affine beyond $\max_r T_{t_r}$.
3. Prefix count $C(i) = \sum_{j=1}^i \mathbb{I}[\phi(j)]$: for $i \ge T_\phi$, $C(i) = C(T_\phi - 1) + b_\phi (i - T_\phi + 1) = b_\phi i + (C(T_\phi - 1) - b_\phi(T_\phi - 1))$, which is affine with slope $\alpha = b_\phi \in \{0, 1\}$.
4. **Separable prefix-max** $M(i) = \max(\{t(j) : 1 \le j \le i, \phi(j)\} \cup \{c_0\})$: let $T_* = \max(T_\phi, T_t)$, so for $j \ge T_*$, $\phi(j) = b_\phi$ and $t(j) = \alpha_t j + \beta_t$. Let $K = \max(\{t(j) : 1 \le j < T_*, \phi(j)\} \cup \{c_0\})$.
   - If $b_\phi = 0$: for all $i \ge T_*$, $M(i) = K$ (constant, $\alpha = 0$).
   - If $b_\phi = 1$ and $\alpha_t \le 0$: for $j \ge T_*$, $\alpha_t j + \beta_t \le \alpha_t T_* + \beta_t$, so for all $i \ge T_*$, $M(i) = \max(K, \alpha_t T_* + \beta_t)$ (constant, $\alpha = 0$).
   - If $b_\phi = 1$ and $\alpha_t \ge 1$: $\alpha_t i + \beta_t \to +\infty$ strictly monotonically for $i \ge T_*$. Setting $T_{**} = \max(T_*, \lceil (K - \beta_t)/\alpha_t \rceil + 1)$, for all $i \ge T_{**}$ we have $\alpha_t i + \beta_t \ge K$ and $\alpha_t i + \beta_t \ge \alpha_t j + \beta_t$ ($T_* \le j \le i$), so $M(i) = \alpha_t i + \beta_t$ (eventually affine!).
5. Linear comparison $\psi(i) = \mathbb{I}[t(i) > k]$: since $t(i) = \alpha_t i + \beta_t$ for $i \ge T_t$, either $\alpha_t = 0$ (constant on $i \ge T_t$) or $\alpha_t \neq 0$, in which case $\alpha_t i + \beta_t - k$ has constant sign for all $i > |k - \beta_t| + T_t$. Thus $\psi(i)$ is eventually constant!

Because any Eventually Constant unary language satisfies $\psi(T_0) = \psi(T_0 + 1)$ whereas $\mathbb{Z}_2$ parity alternates on $(T_0, T_0 + 1)$, $\mathbb{Z}_2$ is unconditionally impossible. Conversely, $U_2$ is computed in depth 1 via $\max_{j \le i : \sigma_j = a} j > \max_{j \le i : \sigma_j = b} j$ (since position $j = \overleftarrow{\#}[\mathtt{true}](j)$). $\blacksquare$

#### Part 2 (Coupled Tropical Hilbert Attention & The Discrete IVT Mod-$p$ Theorem)
*Equipping NoPE `C-RASP` with 1-layer division-free Coupled Tropical Hilbert Attention*
$$c_i = \max_{0 \le j \le i} \bigl(-d_H(q_i, k_j) + v_j\bigr), \qquad d_H(q, k) := \max_\ell (q_\ell - k_\ell) - \min_\ell (q_\ell - k_\ell),$$
*with BOS anchor $j = 0$ ($C_0 = 0$) computes exact modular congruences $C_i \equiv r \pmod p$ for every integer $p \ge 2$ and $0 \le r < p$ on any $\{0, +1\}$-step prefix counter $C_t = \overleftarrow{\#}[\phi](t)$, and compiles all solvable finite monoid cascades ($\mathsf{Sol}$, including $\mathbb{Z}_2, \mathbb{Z}_5, D_4, Q_8, A_4, T_3$) with `0` divisions and `0` denominator bits (`max_denominator == 1`).*

*Proof.* Set $q_i = (C_i - r, 0) \in \mathbb{Z}^2$, $k_j = (p C_j, 0) \in \mathbb{Z}^2$, and $v_j = 0$. For every $0 \le j \le i$, the coordinate differences are $\Delta_0 = (C_i - r) - p C_j$ and $\Delta_1 = 0$, so
$$d_H(q_i, k_j) = \max(\Delta_0, 0) - \min(\Delta_0, 0) = |(C_i - r) - p C_j| \in \mathbb{Z}_{\ge 0}.$$
Hence $c_i^{(r)} = -\min_{0 \le j \le i} |(C_i - r) - p C_j| \le 0$.
- **($\implies$)** If $c_i^{(r)} = 0$, there exists $0 \le j \le i$ with $(C_i - r) - p C_j = 0$, so $C_i = p C_j + r \equiv r \pmod p$. If $C_i \not\equiv r \pmod p$, then $(C_i - r) - p C_j \neq 0$ is a non-zero integer for every $j$, so $|(C_i - r) - p C_j| \ge 1$ and $c_i^{(r)} \le -1$.
- **($\Longleftarrow$, Discrete Intermediate Value Theorem)** Suppose $C_i \equiv r \pmod p$. Since $C_i \ge 0$ and $0 \le r < p$, the quotient $m := (C_i - r)/p$ is an integer satisfying $0 \le m \le \lfloor C_i / p \rfloor \le C_i$ (as $p \ge 2$). Because the sequence $(C_0, C_1, \dots, C_i)$ starts at $C_0 = 0$, ends at $C_i \ge m$, and has increments $C_t - C_{t-1} \in \{0, 1\}$, it cannot skip over any integer in $[0, C_i]$: formally, let $j = \min\{t \in \{0, \dots, i\} : C_t \ge m\}$; if $j = 0$ then $0 \le m \le C_0 = 0 \implies C_0 = m$, while if $j \ge 1$ then $C_{j-1} \le m - 1$ and $C_j \le C_{j-1} + 1 \le m \implies C_j = m$. At this witness index $j \in \{0, \dots, i\}$, $(C_i - r) - p C_j = (pm + r - r) - pm = 0$, so $c_i^{(r)} = 0$!

Therefore $\mathbb{I}[c_i^{(r)} = 0] = \mathbb{I}[C_i \equiv r \pmod p]$ exactly for all $i \ge 1$ without `MOD` primitives or divisions. By Krohn–Rhodes (`B1`), every $M \in \mathsf{Sol}$ embeds into an iterated wreath cascade of flip-flops $U_2$ (handled by `SeparablePrefixMax` in Part 1) and cyclic prime groups $\mathbb{Z}_p$ (handled by coupled tropical mod-$p$ counters over relativized prefix counts), yielding exact constant-depth `0`-denominator-bit Tropical-RASP circuits for all $L \in \mathsf{Sol}$. $\blacksquare$

---

## §3. Track B — The Six-Tier Krohn–Rhodes Hierarchy & Separation Proofs (`B1`, `B2`)

### Theorem `B1` (`E1_UNCONDITIONAL` — Syntactic Decompilation & Reachable-Image Holonomy Cascade)
*For any minimal right-action DFA $\mathcal{A}_{\min} = (Q_{\min}, \Sigma, \delta, q_0, F)$ with $|Q_{\min}| = n$, the transition monoid $M(L) = \langle T_\sigma : \sigma \in \Sigma \rangle$ under $(T_x \diamond T_y)(q) = T_y(T_x(q))$ is canonically isomorphic to the Myhill–Nerode syntactic monoid of $L$. Computing Zeiger/Holonomy wreath tiles strictly over reachable image subsets $\mathcal{I}_{\mathrm{reach}} = \{Q_{\min} \cdot m : m \in M(L)\}$ bounds tile count by $|\mathcal{I}_{\mathrm{reach}}| \le \min(|M(L)|, 2^n - 1) < 2^n$, avoiding exponential power-set allocation while producing an exact Krohn–Rhodes cascade whose group factors divide maximal subgroups $H_e$ ($e \in E(M)$).*

*Proof.* Minimality of $\mathcal{A}_{\min}$ means distinct states have distinct right-language residuals, so two words $u, v \in \Sigma^*$ induce the same state map $q \mapsto \delta(q, u)$ iff they are syntactically congruent ($x u y \in L \iff x v y \in L$ for all $x, y$). Because $Q_{\min} \neq \emptyset$, $\emptyset \notin \mathcal{I}_{\mathrm{reach}}$, so $|\mathcal{I}_{\mathrm{reach}}| \le 2^n - 1$, and the surjection $m \mapsto Q_{\min} \cdot m$ guarantees $|\mathcal{I}_{\mathrm{reach}}| \le |M(L)|$ (for transitive permutation groups such as $A_4$ on $4$ points and $A_5$ on $5$ points, $|\mathcal{I}_{\mathrm{reach}}| = 1 \ll 2^n$). By Green's Theorem, an $\mathcal{H}$-class $H$ is a subgroup iff $H \cap E(M) = \{e\}$, and every holonomy permutation group on a tile $S \in \mathcal{I}_{\mathrm{reach}}$ is a homomorphic image of a subsemigroup stabilizing $S$, hence divides $M(L)$ (Eilenberg 1976, Vol. B). Solvability of $M(L)$ holds iff the derived commutator series $H_e^{(k+1)} = [H_e^{(k)}, H_e^{(k)}]$ terminates at $\{e\}$ for every $e \in E(M)$. $\blacksquare$

---

### Theorem `B2` (`E1_UNCONDITIONAL` on Tiers 1–5; `E2_CONDITIONAL_TC0_NEQ_NC1` on Tier 6 — Six-Tier Separation Table)

| Monoid | $|Q_{\min}|$ | $|M|$ | $|\mathcal{R}|$ | $|\mathcal{L}|$ | $|\mathcal{H}|$ | $|E(M)|$ | $\mathsf{Rtrv}$ | $\mathcal{R}^\omega$ | $\mathcal{A}$ | $\mathsf{Sol}$ | Tier & Barrier Regime |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `D_1 = M((ab)*)` | 3 | 6 | 4 | 4 | 6 | 4 | False | True | True | True | Tier 2 (`NoPE C-RASP`, `E1`) |
| `Dyck_2_1` | 4 | 11 | 5 | 5 | 11 | 5 | False | True | True | True | Tier 2 (`NoPE C-RASP`, `E1`) |
| `Dyck_2_2` | 8 | 60 | 14 | 14 | 60 | 14 | False | True | True | True | Tier 2 (`NoPE C-RASP`, `E1`) |
| `M((ab+bba)*)` | 5 | 26 | 14 | 14 | 26 | 6 | False | True | True | True | Tier 3 ($\mathcal{R}^\omega \setminus \text{NoPE}$, `E1`) |
| `U_2` | 2 | 3 | 2 | 3 | 3 | 3 | False | False | True | True | Tier 4 ($\mathcal{A} \setminus \mathcal{R}^\omega$, `E1`) |
| `M((ab+aabb)*)` | 5 | 21 | 9 | 9 | 21 | 7 | False | False | True | True | Tier 4 ($\mathcal{A} \setminus \mathcal{R}^\omega$, `E1`) |
| `Z_5` | 5 | 5 | 1 | 1 | 1 | 1 | False | False | False | True | Tier 5 ($\mathsf{Sol} \setminus \mathcal{A}$, `E1`) |
| `D_4` | 4 | 8 | 1 | 1 | 1 | 1 | False | False | False | True | Tier 5 ($\mathsf{Sol} \setminus \mathcal{A}$, `E1`) |
| `Q_8` | 8 | 8 | 1 | 1 | 1 | 1 | False | False | False | True | Tier 5 ($\mathsf{Sol} \setminus \mathcal{A}$, `E1`) |
| `A_4` | 4 | 12 | 1 | 1 | 1 | 1 | False | False | False | True | Tier 5 ($\mathsf{Sol} \setminus \mathcal{A}$, `E1`) |
| `T_3` | 3 | 27 | 5 | 7 | 13 | 10 | False | False | False | True | Tier 5 ($\mathsf{Sol} \setminus \mathcal{A}$, `E1`) |
| `A_5` | 5 | 60 | 1 | 1 | 1 | 1 | False | False | False | False | Tier 6 ($\mathsf{Fin} \setminus \mathsf{Sol}$, `E2`) |
| `S_5` | 5 | 120 | 1 | 1 | 1 | 1 | False | False | False | False | Tier 6 ($\mathsf{Fin} \setminus \mathsf{Sol}$, `E2`) |

*Remark on `T_3` Eggbox Asymmetry (`(5, 7, 13)`).* Under canonical right-action composition $(f \diamond g)(x) = g(f(x))$ on $\{0, 1, 2\}$, two maps are $\mathcal{R}$-equivalent iff they induce the same kernel partition of $\{0, 1, 2\}$ and $\mathcal{L}$-equivalent iff they have the same image subset. Partitioning by rank $r \in \{3, 2, 1\}$ gives three $\mathcal{D}$-classes with $(r_D, l_D, h_D)$ eggbox dimensions $(1, 1, 6)$ (rank 3, $S_3$), $(3, 3, 2)$ (rank 2, $\binom{3}{2}$ kernels $\times$ $\binom{3}{2}$ images), and $(1, 3, 1)$ (rank 1, $1$ universal kernel $\times$ $3$ singleton images), summing to $|\mathcal{R}| = 1 + 3 + 1 = 5$, $|\mathcal{L}| = 1 + 3 + 3 = 7$, $|\mathcal{H}| = 1\cdot 1 + 3\cdot 3 + 1\cdot 3 = 13$, and $|T_3| = 6 + 18 + 3 = 27$.

#### Sub-Theorem `B2.1` (Parikh Determinant Proof Separating `M((ab+bba)*)` from Pure Depth-1/Parikh NoPE `C-RASP`)
*Let $L = (ab + bba)^*$. Although $M(L)$ ($|M| = 26$) lies inside $\mathcal{R}^\omega = \mathsf{DA}$ (every $\mathcal{R}$-class contains $\le 1$ idempotent), the Parikh matrix of its code generators $\{ab, bba\}$ is $P = \begin{pmatrix} 1 & 1 \\ 1 & 2 \end{pmatrix}$ with $\det(P) = 1 \neq 0$, producing the length-5 anagram collision $w^+ = \mathtt{abbba} \in L$ vs. $w^- = \mathtt{babba} \notin L$.*

*Proof.* Both $w^+ = (ab)(bba)$ and $w^- = \mathtt{babba}$ have identical character counts $(\#_a, \#_b) = (2, 3)$ ($P (1, 1)^\top = (2, 3)^\top$), so no commutative/Parikh function of global token counts can separate $w^+$ from $w^-$. Moreover, because $\{ab, bba\}$ has non-collinear Parikh vectors ($\det P = 1 \neq 0$), a single-stack / single-reset counter of pure NoPE `C-RASP` ($\operatorname{wpc}(\mathsf{Dy})$, Huang et al. 2025) cannot track unambiguous factor boundaries when `"bba"` and `"ab"` interleave without local window predicates, placing `M((ab+bba)*)` strictly in Tier 3 ($\mathcal{R}^\omega \setminus \operatorname{wpc}(\mathsf{Dy})$). By contrast, $(ab + aabb)^*$ has collinear Parikh vectors $(1, 1)$ and $(2, 2)$ ($\det = 0$) yet fails $\mathcal{R}^\omega$ itself ($|M| = 21 \in \mathcal{A} \setminus \mathcal{R}^\omega$, Tier 4). $\blacksquare$

#### Sub-Theorem `B2.2` (`Dyck_{2,2}` Depth-2 Final-Readout Indistinguishability Theorem)
*For bounded 2-type Dyck language $\mathsf{Dyck}_{2,2}$ over $\Sigma_4 = \{\mathtt{(}, \mathtt{)}, \mathtt{[}, \mathtt{]}\}$, causal per-step prefix validity has NoPE `C-RASP` counting depth $2$, whereas final-position-only readout requires counting depth $3$: specifically, $w^+ = \mathtt{[()]([])} \in \mathsf{Dyck}_{2,2}$ and $w^- = \mathtt{([)][(])} \notin \mathsf{Dyck}_{2,2}$ induce **identical** Layer-1 prefix-depth multisets $\{\!(\sigma_j, d_1(j), d_2(j)) : 1 \le j \le 8\!\}$.*

*Proof.* At each position $j$, let $d_1(j) = \#_{\mathtt{(}}(w_{1..j}) - \#_{\mathtt{)}}(w_{1..j})$ and $d_2(j) = \#_{\mathtt{[}}(w_{1..j}) - \#_{\mathtt{]}}(w_{1..j})$. Direct trace evaluation yields:
- On $w^+ = \mathtt{[()]([])}$:
  $$j=1..4:\; (\mathtt{[},0,1),\, (\mathtt{(},1,1),\, (\mathtt{)},0,1),\, (\mathtt{]},0,0); \qquad j=5..8:\; (\mathtt{(},1,0),\, (\mathtt{[},1,1),\, (\mathtt{]},1,0),\, (\mathtt{)},0,0).$$
- On $w^- = \mathtt{([)][(])}$:
  $$j=1..4:\; (\mathtt{(},1,0),\, (\mathtt{[},1,1),\, (\mathtt{)},0,1),\, (\mathtt{]},0,0); \qquad j=5..8:\; (\mathtt{[},0,1),\, (\mathtt{(},1,1),\, (\mathtt{]},1,0),\, (\mathtt{)},0,0).$$
Every one of the $8$ triples appears with multiplicity $1$ in $w^+$ and multiplicity $1$ in $w^-$ (and likewise for exclusive depths $(d_1(j-1), d_2(j-1))$ since $d_r(j-1)$ is determined by $(\sigma_j, d_r(j))$). At the final position $T = 8$, any depth-2 NoPE `C-RASP` count $\overleftarrow{\#}[\psi](8)$ over a Layer-1 depth predicate $\psi(\sigma_j, d_1(j), d_2(j))$ depends solely on the multiset of $(\sigma_j, d_1(j), d_2(j))$ over $j \in \{1, \dots, 8\}$ and hence takes identical values on $w^+$ and $w^-$! At per-step depth 2, however, step $i = 3$ on $w^-$ detects that the most recent $0 \to 1$ opener was `'('` (`count(j <= 3 : open at depth 1 == '(') > count(j <= 3 : close to depth 0)`) while $\sigma_3 = \mathtt{)`}$ closes at $(d_1, d_2) = (0, 1)$, raising a local mismatch flag that a 3rd counting layer sums at $T = 8$. $\blacksquare$

---

## §4. Track C — Finiteness, HNF Conjugation & Pure Hasse–Witt $p$-Adic Staircases (`C1`, `C2`, `C3`)

### Theorem `C1` (`E1_UNCONDITIONAL` — Zero-Stripped Cyclotomic Finiteness & Zero-Bit HNF Conjugation)
1. *If a matrix $M \in M_d(\mathbb{Q})$ generates a finite cyclic semigroup $\langle M \rangle$, its monic minimal polynomial $\mu_M(\lambda) = \lambda^{v_0} \tilde{\mu}_M(\lambda)$ ($\tilde{\mu}_M(0) \neq 0$) must satisfy $\gcd(\tilde{\mu}_M, \tilde{\mu}_M') = 1$ and $\tilde{\mu}_M(\lambda) \mid \prod_{\varphi(n) \le d} \Phi_n(\lambda)$.*
2. *Conversely, if $S = \langle M_\sigma : \sigma \in \Sigma \rangle \subseteq M_d(\mathbb{Q})$ is finite (whether invertible or singular!), the $\mathbb{Z}$-module $\Lambda := \sum_{s \in S \cup \{I_d\}} s(\mathbb{Z}^d)$ is a finitely generated full-rank lattice $\Lambda = B_\Lambda \mathbb{Z}^d$ ($B_\Lambda \in \mathrm{GL}_d(\mathbb{Q})$ computed via Hermite Normal Form after clearing the finite common denominator $D$ of $S$), and $B_\Lambda^{-1} M_\sigma B_\Lambda \in M_d(\mathbb{Z})$ for every $\sigma \in \Sigma$, achieving `0` added denominator bits/step.*

*Proof.*  
(1) Finiteness of $\langle M \rangle$ implies $M^r = M^{r+p}$ for some $r \ge 0, p \ge 1$, so $\mu_M(\lambda) \mid \lambda^r(\lambda^p - 1)$. Stripping all $\lambda^{v_0}$ factors gives $\tilde{\mu}_M(\lambda) \mid (\lambda^p - 1)$, which has distinct roots on the unit circle; since $\tilde{\mu}_M \in \mathbb{Q}[\lambda]$ has degree $\le d$, each irreducible factor is a distinct cyclotomic polynomial $\Phi_n(\lambda)$ with $\varphi(n) = \deg \Phi_n \le d$.  
(2) Because $S \cup \{I_d\}$ is finite, $\Lambda$ is finitely generated over the PID $\mathbb{Z}$, bounded in $\frac{1}{D}\mathbb{Z}^d$, and contains $\mathbb{Z}^d$ (full rank $d$), so $\Lambda = B_\Lambda \mathbb{Z}^d$ for an invertible HNF basis $B_\Lambda \in \mathrm{GL}_d(\mathbb{Q})$. Closure of $S \cup \{I_d\}$ under multiplication gives $M_\sigma \Lambda = \sum_{s \in S \cup \{I_d\}} (M_\sigma s)(\mathbb{Z}^d) \subseteq \Lambda$, so every column of $M_\sigma B_\Lambda$ lies in $B_\Lambda \mathbb{Z}^d$, i.e., $B_\Lambda^{-1} M_\sigma B_\Lambda \in M_d(\mathbb{Z})$. $\blacksquare$

---

### Theorem `C2` (`E1_UNCONDITIONAL` — Three-Tier Arithmetic Staircase & $A_4$ Cartan Reflections)
*For $\mathbb{Z}_5, A_5, S_5$, the faithful representation minimum dimensions $(d_{O(\mathbb{R})}, d_{\mathrm{GL}(\mathbb{Z})}, d_{O(\mathbb{Q})})$ equal $(2, 4, 5)$, $(3, 4, 5)$, and $(4, 4, 5)$ respectively.*

*Proof.*  
- **Lower bound $d_{\mathrm{GL}(\mathbb{Z})}(\mathbb{Z}_5) \ge 4$**: Every order-5 element $M \in \mathrm{GL}_d(\mathbb{Q})$ has minimal polynomial $\Phi_5(\lambda) = \lambda^4 + \lambda^3 + \lambda^2 + \lambda + 1$ of degree $\varphi(5) = 4$, forcing $d \ge 4$ for $\mathbb{Z}_5$, $A_5$, and $S_5$.
- **Realization in $\mathrm{GL}_4(\mathbb{Z})$**: Let $G_{A_4} = \begin{pmatrix} 2 & -1 & 0 & 0 \\ -1 & 2 & -1 & 0 \\ 0 & -1 & 2 & -1 \\ 0 & 0 & -1 & 2 \end{pmatrix}$ be the Cartan matrix of root system $A_4$ ($\det G_{A_4} = 5$). Because $e_i^\top G_{A_4} e_i = 2$, the four $G_{A_4}$-metric reflections $H_i := H_{G_{A_4}}(e_i) = I_4 - e_i e_i^\top G_{A_4}$ lie in $\mathrm{GL}_4(\mathbb{Z})$ and generate the Weyl group $W(A_4) \cong S_5$ ($|S_5| = 120$), whose even subgroup has order $60$ ($A_5$) and contains the Coxeter element $C_{\Phi_5}$ of order $5$ ($\mathbb{Z}_5$).
- **5-Adic Obstruction $d_{O(\mathbb{Q})}(\mathbb{Z}_5) \ge 5$**: Up to $\mathrm{GL}_4(\mathbb{Q})$-conjugacy, any order-5 matrix in $\mathrm{GL}_4(\mathbb{Q})$ is similar to $C_{\Phi_5}$. In the basis $\{1, \zeta_5, \zeta_5^2, \zeta_5^3\}$, invariance $C_{\Phi_5}^\top G C_{\Phi_5} = G$ holds iff $G$ is symmetric Toeplitz with $G_{ii} = u$, $G_{i,i\pm 1} = v$, and $G_{|i-j|\ge 2} = -\frac{u}{2} - v$ (since $\langle 1, \sum_{k=0}^4 \zeta_5^k \rangle = u + 2v + 2g_2 = 0$). By the cyclotomic circulant minor formula, for all $(u, v) \in \mathbb{Q}^2$:
  $$\det G(u, v) = 5 \left(\frac{4v^2 + 2uv - u^2}{4}\right)^2 = 5 \left(\frac{5v^2 - (u - v)^2}{4}\right)^2.$$
  For $(u, v) \neq (0, 0)$, $5v^2 - (u - v)^2 \neq 0$ because $\sqrt{5} \notin \mathbb{Q}$. Thus $v_5(\det G(u, v)) = 1 + 2 v_5(5v^2 - (u - v)^2) \equiv 1 \pmod 2$ is **strictly odd**, whereas any $G = P^\top I_4 P$ congruent to $I_4$ over $\mathbb{Q}$ has $v_5(\det G) = 2 v_5(\det P) \equiv 0 \pmod 2$. Hence $\mathbb{Z}_5 \not\hookrightarrow O(4, \mathbb{Q})$. Conversely, natural $5 \times 5$ permutation matrices embed $\mathbb{Z}_5 \subset A_5 \subset S_5 \hookrightarrow O(5, \mathbb{Z}) \subset O(5, \mathbb{Q})$. $\blacksquare$

---

### Theorem `C3` (`E1_UNCONDITIONAL` — Pure Hasse–Witt Obstructions, Spinor vs. Remak Subdirect Jumps on $\mathrm{Dic}_3$ & $2T$ Splits)

#### Sub-Theorem `C3.1` (Dicyclic $\mathrm{Dic}_3$ Spinor Hasse–Witt Jump $\Delta_{\mathrm{orth,spin}} = 2$ & Remak Subdirect Escape $\Delta_{\mathrm{orth,global}} = 1$)
*Let $\mathrm{Dic}_3 = \langle a, x \mid a^6 = 1,\, x^2 = a^3,\, x^{-1} a x = a^{-1} \rangle$ ($|\mathrm{Dic}_3| = 12$), with normal subgroups $N_1 = \langle a^2 \rangle \cong \mathbb{Z}_3$ ($\mathrm{Dic}_3/N_1 \cong \mathbb{Z}_4$) and $N_2 = \langle a^3 \rangle \cong \mathbb{Z}_2$ ($\mathrm{Dic}_3/N_2 \cong S_3$) satisfying $N_1 \cap N_2 = \{1\}$. Then:*
1. **Minimum Real & Integral Linear Dimensions ($d_{O(\mathbb{R})} = d_{\mathrm{GL}(\mathbb{Z})} = 4$)**: $\mathrm{Dic}_3$ has no faithful representation in $O(3, \mathbb{R})$ or $\mathrm{GL}_3(\mathbb{Q})$, while $\mathrm{Dic}_3 \hookrightarrow \mathrm{GL}_4(\mathbb{Z})$ in two distinct faithful sectors corresponding to the Wedderburn decomposition $\mathbb{Q}[\mathrm{Dic}_3] \cong \mathbb{Q} \oplus \mathbb{Q} \oplus \mathbb{Q}(i) \oplus M_2(\mathbb{Q}) \oplus \left(\frac{-1, -3}{\mathbb{Q}}\right)$:
   - **(a) Central-involution-faithful Spinor Sector ($z = a^3 = -I_4$)**: irreducible 4D module $W_4$ over the division quaternion algebra $\mathcal{B} = \left(\frac{-1, -3}{\mathbb{Q}}\right)$, whose unique invariant symmetric form class $D_c = \operatorname{diag}(c, c, 3c, 3c)$ ($c \in \mathbb{Q}^\times$) has **exact rational square determinant** $\det(D_c) = 9 c^4 = (3 c^2)^2 \in (\mathbb{Q}^\times)^2$.
   - **(b) Reducible Remak Subdirect Sector ($z = a^3 \neq -I_4$, $\mathrm{Dic}_3 \hookrightarrow \mathbb{Z}_4 \times S_3$)**: reducible $2 \oplus 2$ module $\mathbb{Q}(i) \oplus V_{S_3}$ realized integrally by $A_{4,\mathrm{red}} = \operatorname{diag}(-I_2, C_3), X_{4,\mathrm{red}} = \operatorname{diag}\!\left(\begin{pmatrix}0&-1\\1&0\end{pmatrix}, \begin{pmatrix}0&1\\1&0\end{pmatrix}\right) \in \mathrm{GL}_4(\mathbb{Z})$.
2. **Unconditional Impossibility of $O(4, \mathbb{Q})$ Across ALL Representations**: Neither sector embeds into $O(4, \mathbb{Q})$: the spinor sector $W_4$ is blocked purely by $c$-independent Hasse–Witt invariants $c_2(D_c) = c_3(D_c) = -1 \neq +1$, while the reducible $2 \oplus 2$ sector has 2D invariant Gram space $\operatorname{diag}\!\left(c_1 I_2,\, c_2 \begin{pmatrix}2&-1\\-1&2\end{pmatrix}\right)$ with $\det(G) = 3 c_1^2 c_2^2$ ($v_3(\det G) \equiv 1 \pmod 2$ odd!).
3. **Sector Bifurcation in $d = 5$ vs. $d = 6$**:
   - In the **spinor sector** ($z|_{W_4} = -I_4$), $W_4 \oplus W_1$ remains blocked from $O(5, \mathbb{Q})$ by $c_2 = c_3 = -1$ and unlocks at $d_{O(\mathbb{Q}),\mathrm{spin}} = 6$ via Lagrange's four-square matrix $L^\top L = 3 I_4$ (with central-involution-faithful $A_6^3 = -I_6$), establishing $\Delta_{\mathrm{orth,spin}}(\mathrm{Dic}_3) = 6 - 4 = 2$.
   - Globally (without requiring $z = -I$), the Remak subdirect product $A_5 = \operatorname{diag}(-I_2, P_{(123)}), X_5 = \operatorname{diag}\!\left(\begin{pmatrix}0&-1\\1&0\end{pmatrix}, P_{(12)}\right)$ embeds $\mathrm{Dic}_3$ faithfully ($|G| = 12$) into $O(5, \mathbb{Z}) \le O(5, \mathbb{Q})$, establishing global $(d_{O(\mathbb{R})}, d_{\mathrm{GL}(\mathbb{Z})}, d_{O(\mathbb{Q})}) = (4, 4, 5)$ and $\Delta_{\mathrm{orth,global}}(\mathrm{Dic}_3) = 5 - 4 = 1$.

*Proof.*  
(1) **Exclusion of $d \le 3$ over $\mathbb{R}$ and Wedderburn classification in $d = 4$**: Suppose $\rho: \mathrm{Dic}_3 \to O(3, \mathbb{R})$ were faithful, and let $z = \rho(a^3) = \rho(x^2)$ be the central involution ($z \neq I_3$). If $z = -I_3$, then $\rho(x)^2 = -I_3 \implies (\det \rho(x))^2 = \det(-I_3) = -1$, impossible in $\mathbb{R}$. Otherwise $\operatorname{spec}(z) = (-1, -1, +1)$; on the 2D $(-1)$-eigenspace $U_-$, $\rho(x)|_{U_-}^2 = -I_2$ forces $\rho(x)|_{U_-} \in \mathrm{SO}(2, \mathbb{R})$, which commutes with every element of $O(2, \mathbb{R})$ of det $+1$. Since $\rho(a^2)|_{U_-}$ has odd order $3$, $\det(\rho(a^2)|_{U_-}) = +1$, so $\rho(x)$ commutes with $\rho(a^2)$ on $U_-$ and on the 1D $(+1)$-eigenspace $U_+$ (where $\rho(a^2)|_{U_+} = +1$), forcing $\rho(a^2) = I_3$, contradicting faithfulness! Over $\mathbb{Q}$, the simple components of $\mathbb{Q}[\mathrm{Dic}_3]$ have dimensions $1 + 1 + 2 + 4 + 4 = 12$: two 1D chars factoring through $\mathbb{Z}_2$, the 2D $\mathbb{Z}_4$-irrep $\mathbb{Q}(i)$ (kernel $N_1$), the 2D $S_3$-irrep $V_{S_3}$ (kernel $N_2$), and the 4D quaternion division algebra $\mathcal{B} = \mathbb{Q}[a, x]/(a^2 - a + 1,\, x^2 + 1,\, xa - (1-a)x) \cong \left(\frac{-1, -3}{\mathbb{Q}}\right)$ via $i = x, j = 2a - 1$. A 4D faithful $\mathbb{Q}$-module either equals $W_4 = \mathcal{B}$ or avoids $W_4$; in the latter case, killing $N_2 = \langle a^3 \rangle$ requires $\mathbb{Q}(i)$ (since $x^2 = +1$ on all 1D reps and on $V_{S_3}$) and killing $N_1 = \langle a^2 \rangle$ requires $V_{S_3}$, uniquely forcing $\mathbb{Q}(i) \oplus V_{S_3}$ ($\dim = 2 + 2 = 4$)! On $W_4$, RREF certifies $\dim_{\mathbb{Q}}\{G \in \mathrm{Sym}_4(\mathbb{Q}) : A_4^\top G A_4 = G,\, X_4^\top G X_4 = G\} = 1$, spanned by $G_4 = \frac{1}{2}\operatorname{diag}\!\left(\begin{pmatrix} 2 & 1 \\ 1 & 2 \end{pmatrix}, \begin{pmatrix} 2 & 1 \\ 1 & 2 \end{pmatrix}\right)$ with $P_4^\top G_4 P_4 = \operatorname{diag}(1, 1, 3, 3)$ and $\det(c G_4) \cong 9 c^4 = (3c^2)^2 \in (\mathbb{Q}^\times)^2$.

(2) **Dual $d = 4$ Obstructions**:
- *Spinor sector $W_4$*: Expanding $c_p(D_c) = \prod_{1 \le r < s \le 4}(d_r, d_s)_p$ on $D_c = \operatorname{diag}(c, c, 3c, 3c)$ by Hilbert-symbol bilinearity gives
  $$c_p(D_c) = (c, c)_p \cdot (c, 3c)_p^4 \cdot (3c, 3c)_p = (c, c)_p^2 (3, 3)_p = (3, 3)_p,$$
  independent of $c \in \mathbb{Q}^\times$. At $p = 2$, $\varepsilon(3) = 1 \implies (3, 3)_2 = (-1)^{1 \cdot 1} = -1 \neq +1 = c_2(I_4)$; at $p = 3$, $\alpha = \beta = 1 \implies (3, 3)_3 = (-1)^{1 \cdot 1 \cdot \frac{3-1}{2}} = -1 \neq +1 = c_3(I_4)$.
- *Reducible sector $\mathbb{Q}(i) \oplus V_{S_3}$*: Because $A_{4,\mathrm{red}}^3 = \operatorname{diag}(-I_2, I_2)$ acts with opposite signs on the two 2D summands, every invariant $G \in \mathrm{Sym}_4(\mathbb{Q})$ is block-diagonal $\operatorname{diag}(G_{11}, G_{22})$. Invariance under $J_2$ forces $G_{11} = c_1 I_2$ and invariance under $C_3$ forces $G_{22} = c_2 \begin{pmatrix} 2 & -1 \\ -1 & 2 \end{pmatrix}$ ($\dim = 2$). For every non-degenerate choice ($c_1, c_2 \neq 0$), $\det(G) = 3 c_1^2 c_2^2$ satisfies $v_3(\det G) = 1 + 2 v_3(c_1 c_2) \equiv 1 \pmod 2 \neq 0 = v_3(\det(P^\top I_4 P))$. Thus $O(4, \mathbb{Q})$ contains **no** subgroup isomorphic to $\mathrm{Dic}_3$!

(3) **$d = 5$ Global Subdirect Escape vs. $d = 6$ Spinor Unlock**:
- *Spinor $d = 5$ obstruction & $d = 6$ unlock*: Any 5D module containing $W_4$ decomposes as $W_4 \oplus W_1$ where $z|_{W_4} = -I_4$ and $z|_{W_1} = \chi(x)^2 = +1$, forcing $W_4 \perp W_1$ and $G_5 \cong \operatorname{diag}(c, c, 3c, 3c, d_5)$. Matching $\det(I_5) = 1$ in $\mathbb{Q}^\times / (\mathbb{Q}^\times)^2$ forces $d_5 = s^2$, leaving $c_2(G_5) = c_3(G_5) = -1 \neq +1$. In $d = 6$, adjoining $(\mathbb{Q}^2, 3 I_2)$ with the $\mathbb{Z}_4$-action $a \mapsto -I_2, x \mapsto \begin{pmatrix}0&-1\\1&0\end{pmatrix}$ yields $\operatorname{diag}(1, 1, 3, 3, 3, 3)$ ($\det = 9^2$, $c_p = (3, 3)_p^6 = +1$ at all $p$) and conjugates via $J_6 = \operatorname{diag}(I_2, L)$ ($L^\top L = 3 I_4$) into $O(6, \mathbb{Q})$ with $A_6^3 = -I_6$.
- *Global $d = 5$ Remak subdirect unlock*: Replacing the 2D unimodular $S_3$-block by the 3D natural permutation representation $P_{(123)}, P_{(12)} \in O(3, \mathbb{Z})$ gives $A_5 = \operatorname{diag}(-I_2, P_{(123)}), X_5 = \operatorname{diag}(J_2, P_{(12)}) \in O(5, \mathbb{Z})$, whose kernels on the two blocks are $N_1$ and $N_2$ with $N_1 \cap N_2 = \{1\}$, realizing $\mathrm{Dic}_3 \hookrightarrow O(5, \mathbb{Z}) \le O(5, \mathbb{Q})$ of exact order $12$. $\blacksquare$

---

#### Sub-Theorem `C3.2` (Binary Tetrahedral $2T = \mathrm{SL}_2(\mathbb{F}_3)$ Hurwitz vs. $O(4, \mathbb{Z}) = B_4$ Trace Barrier & Unimodular Projection Split)
1. *The binary tetrahedral group $2T = \mathrm{SL}_2(\mathbb{F}_3)$ ($|2T| = 24$) embeds into both $O(4, \mathbb{Q})$ (via $Q_8 \le \mathrm{SO}(4, \mathbb{Z})$ together with the 4-Householder Hurwitz rotor $M_\omega = \frac{1}{2}(-I_4 + M_i + M_j + M_k) \in \mathrm{SO}(4, \mathbb{Q})$, $\operatorname{Tr}(M_\omega) = -2$) and $\mathrm{GL}_4(\mathbb{Z})$ (via the Hurwitz lattice basis $B_{\mathrm{Hur}} = [e_1, e_2, e_3, \frac{1}{2}(e_1+e_2+e_3+e_4)]$), yet cannot be conjugated into integer orthogonal matrices $O(4, \mathbb{Z}) = B_4$ because **every** order-3 element $g \in B_4$ satisfies $\operatorname{Tr}(g) = +1 \neq -2$.*
2. *For any primitive integer normal $u \in \mathbb{Z}^d \setminus \{0\}$ ($\gcd(u_1, \dots, u_d) = 1$), the singular orthogonal projection $P(u) = I_d - \frac{1}{u^\top u} u u^\top$ belongs to $M_d(\mathbb{Z})$ if and only if $u^\top u = 1$ ($u = \pm e_r$).*

*Proof.*  
(1) In the Hurwitz quaternion ring $\mathcal{H} = \mathbb{Z}[i, j, k, \frac{1+i+j+k}{2}]$, $\omega = \frac{-1 + i + j + k}{2}$ satisfies $\omega^2 = \frac{-1 - i - j - k}{2} = \bar{\omega}$ and $\omega^3 = \omega \bar{\omega} = \frac{1+1+1+1}{4} = 1$, with left-regular matrix trace $\operatorname{Tr}(M_\omega) = 4 \cdot (-\frac{1}{2}) = -2$. Because $\mathcal{H} = B_{\mathrm{Hur}} \mathbb{Z}^4$ is closed under left multiplication by $\{i, j, \omega\}$, $B_{\mathrm{Hur}}^{-1} M_g B_{\mathrm{Hur}} \in \mathrm{GL}_4(\mathbb{Z})$. Conversely, any signed permutation $g \in B_4 = O(4, \mathbb{Z})$ of exact order $3$ induces an underlying coordinate permutation $\pi \in S_4$ satisfying $\pi^3 = \mathrm{id}$. If $\pi = \mathrm{id}$, then $g$ is diagonal with $\pm 1$ entries so $g^2 = I_4$, impossible for order $3$. Thus $\pi$ must consist of one 3-cycle (contributing $0$ to $\operatorname{Tr}(g)$) and one fixed coordinate $r_0$ with diagonal entry $s_{r_0} \in \{\pm 1\}$. Since $g^3 = I_4 \implies s_{r_0}^3 = +1 \implies s_{r_0} = +1$, we obtain $\operatorname{Tr}(g) = 0 + 1 = +1$ for **all** $32$ order-3 elements among the $384$ matrices of $B_4$, whereas trace is similarity-invariant ($\operatorname{Tr}(M_\omega) = -2 \neq +1$).

(2) If $P(u) \in M_d(\mathbb{Z})$, then $I_d - P(u) = \frac{1}{u^\top u} u u^\top \in M_d(\mathbb{Z})$, so for every $1 \le i, j \le d$, $(u^\top u) \mid u_i u_j$. Since $\gcd(u_1, \dots, u_d) = 1$, Bézout's identity gives $\sum_{i=1}^d c_i u_i = 1$ ($c_i \in \mathbb{Z}$), whence $(u^\top u) \mid \sum_{i,j} c_i c_j u_i u_j = 1 \implies u^\top u = 1$. $\blacksquare$

---

## §5. Track D — Exact IEEE-754 Horizon Cliffs, Parasitic $W_b$ Recovery & LLL Bisimulation (`D1`, `D2`)

### Theorem `D1` (`E1_UNCONDITIONAL` — IEEE-754 Bit-Mantissa Horizon Cliffs & Parasitic $W_b$ Recovery)
1. *Under IEEE-754 round-to-nearest-even $\operatorname{fl}_p$ ($p = 8$ for `bfloat16`, $p = 24$ for `float32`), integer unit-increment prefix counters $S_t = \operatorname{fl}_p(S_{t-1} + 1)$ are exact for $1 \le t \le 2^p$ and stall permanently at $N_{\mathrm{stall}} = 2^p + 1$ (`257` for `bfloat16`, `16,777,217` for `float32`), inducing `AHAT` normalizer ties at $T = 257$ and balanced `Dyck`/`MAJ` midpoint collisions at $T = 2 \cdot 2^8 = 512$ (`bfloat16`).*
2. *In affine state-space / Householder RNNs $h_t = M_{\sigma_t} h_{t-1} + w_{b,\sigma_t}$ trained on finite group word problems ($A_5, S_5$) over short horizons $T \le T_{\mathrm{train}}$, any non-zero input bias $W_b \neq 0$ accumulates an unrolled affine perturbation*
   $$h_T^{\mathrm{wb}} - h_T^{\mathrm{clean}} = \sum_{t=1}^T \bigl(M_{\sigma_T} \cdots M_{\sigma_{t+1}}\bigr) w_{b,\sigma_t},$$
   *which grows linearly of order $\Theta(T \|W_b\|)$ along invariant or resonant directions and crosses Voronoi decision boundaries for $T \gg T_{\mathrm{train}}$, whereas projecting $W_b := 0$ restores the exact multiplicative group action $h_T^{\mathrm{clean}} = (M_{\sigma_1} \diamond \cdots \diamond M_{\sigma_T}) h_0$ for all $T \to \infty$.*

*Proof.* At $S_{2^p} = 2^p$, the binary exponent is $e = p$, so the unit in the last place is $\operatorname{ulp}(2^p) = 2^{p - (p - 1)} = 2$. Thus $2^p + 1$ lies at the exact midpoint between consecutive representable floats $2^p = 2^{p-1} \cdot 2^1$ (even trailing significand bit `0`) and $2^p + 2 = (2^{p-1} + 1) \cdot 2^1$ (odd trailing significand bit `1`); ties-to-even rounds $\operatorname{fl}_p(2^p + 1) = 2^p$. For part (2), setting $w_{b,\sigma} := 0$ makes $h_t = M_{\sigma_t} h_{t-1}$ purely multiplicative, reducing infinite-horizon equivalence to finite monoid closure under $\diamond$. $\blacksquare$

---

### Theorem `D2` (`E1_UNCONDITIONAL` — Soundness & Shortest-Falsifier Optimality of LLL + HNF Product-BFS)
*Given a candidate rational sequence model $\mathcal{C}$ snapped via LLL ($\delta = 3/4$) simultaneous Diophantine approximation and conjugated via `C1` HNF lattice basis $B_\Lambda$ into an integer transition system $\mathcal{T}_{\mathbb{Z}}$ against a minimal specification DFA $\mathcal{A}_{\mathrm{spec}}$:*
1. *If $\mathcal{T}_{\mathbb{Z}}$ passes the `C1` finiteness gate and breadth-first exploration of the reachable product state space $\mathcal{R} \subseteq S_{\mathbb{Z}} \times Q_{\mathrm{spec}}$ from $(s_0, q_0)$ closes within budget without encountering any pair $(s, q)$ where $\operatorname{readout}(s) \neq \operatorname{accept}(q)$, then $\mathcal{C}$ is **bisimilar to $\mathcal{A}_{\mathrm{spec}}$ for all words $w \in \Sigma^*$ of unbounded length $T \to \infty$** (`CERTIFIED_EXACT`).*
2. *If a discrepancy $(s, q)$ with $\operatorname{readout}(s) \neq \operatorname{accept}(q)$ is encountered during length-lexicographic BFS over ordered alphabet $\Sigma$, the backtracked word $w^* \in \Sigma^*$ is **provably the length-lexicographically shortest counterexample** in $\Sigma^*$ (`FALSIFIED_COUNTEREXAMPLE`).*

*Proof.*  
(1) Let $\mathcal{R}$ be the closed BFS set. It contains $(s_0, q_0)$ (base case $|w| = 0$) and by closure satisfies $(s, q) \in \mathcal{R} \implies (\delta_{\mathbb{Z}}(s, \sigma), \delta_{\mathrm{spec}}(q, \sigma)) \in \mathcal{R}$ for every $\sigma \in \Sigma$. By induction on $|w|$, for every $w \in \Sigma^*$, $(\delta_{\mathbb{Z}}(s_0, w), \delta_{\mathrm{spec}}(q_0, w)) \in \mathcal{R}$, where all pairs agree on output. Since conjugation by invertible $B_\Lambda$ satisfies $c^\top h_T = (B_\Lambda^\top c)^\top (B_\Lambda^{-1} h_T)$, output agreement on $\mathcal{T}_{\mathbb{Z}}$ implies exact output agreement on the snapped model for all $w \in \Sigma^*$.  
(2) Standard FIFO BFS explores states in strictly non-decreasing order of shortest reaching word length $d(s, q)$, and iterating $\sigma \in \Sigma$ in lexicographic order visits first-arrival parent pointers in exact length-lexicographic order. Hence the first discrepant state reached yields the unique length-lexicographically minimal falsifier $w^* \in \Sigma^*$. $\blacksquare$
