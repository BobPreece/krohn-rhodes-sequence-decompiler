"""White-Box Sequence Decompiler, LLL Lattice-Snapping & Product-BFS Bisimulation.

Implements Tracks C & D core pipelines:
- Exact LLL simultaneous rational checkpoint snapping + parasitic W_b stripping
- Finiteness gate (cyclotomic + full zero-stripped square-free min_poly) + HNF Z-conjugation
- Reachable state-space extraction -> Hopcroft/Moore minimal DFA -> Syntactic Monoid & KR Cascade
- Length-lexicographic Product-BFS bisimulation emitting CERTIFIED_EXACT Z-automata
  (with exec-verified standalone Python transducers), FALSIFIED_COUNTEREXAMPLE shortest
  falsifiers w*, or OPEN_BUDGET_EXCEEDED guards
- Exact integer IEEE-754 bfloat16 (p=8) and float32 (p=24) horizon cliff verifier.
"""

from __future__ import annotations

from collections import deque
from itertools import product
from typing import Dict, List, Optional, Sequence, Set, Tuple, Union

from .automata import (
    DFA,
    analyze_transformation_monoid,
    dfa_bisimulation_bfs,
    get_canonical_dfa,
    minimize_dfa,
)
from .exact_ring import (
    RAT_ONE,
    RAT_ZERO,
    Rat,
    derive_bf16_pentagonal_normal,
    fl_bf16,
    fl_fp32,
    fl_p_add,
    to_int_or_rat,
    to_rat,
)
from .io_schema import SequenceModelSpec
from .linalg import (
    check_single_matrix_finiteness_gate,
    conjugate_semigroup_to_Z,
    householder_reflection,
    lll_snap_matrix,
    lll_snap_vector,
    mat_mul,
    mat_scale,
    mat_vec_mul_int,
    rat_mat_to_json,
    to_int_mat,
)


# ---------------------------------------------------------------------------
# Standalone Zero-Float Python Transducer Codegen & Exec Verification
# ---------------------------------------------------------------------------


def compile_to_python_transducer(
    dfa: DFA,
    monoid_info: Optional[Dict[str, object]] = None,
) -> str:
    """Emit standalone, zero-dependency, zero-float Python code for a certified DFA."""
    tier_str = str(monoid_info.get("tier_name", "UNKNOWN")) if monoid_info else "UNKNOWN"
    m_size = int(monoid_info.get("monoid_size", -1)) if monoid_info else -1

    serialized_outputs = [
        (o.num, o.den) if type(o) is Rat else int(o) for o in dfa.state_outputs
    ]

    lines: List[str] = [
        '"""Auto-generated Certified Exact-Z Sequence Transducer (Zero-Float)."""',
        "",
        f"MODEL_NAME = {dfa.name!r}",
        f"KROHN_RHODES_TIER = {tier_str!r}",
        f"SYNTACTIC_MONOID_SIZE = {m_size}",
        f"NUM_STATES = {dfa.num_states}",
        f"ALPHABET = {list(dfa.alphabet)!r}",
        f"START_STATE = {dfa.start_state}",
        f"ACCEPT_STATES = frozenset({sorted(dfa.accept_states)!r})",
        f"STATE_OUTPUTS = {serialized_outputs!r}",
        "TRANSITIONS = {",
    ]
    for sym in dfa.alphabet:
        lines.append(f"    {sym!r}: {list(dfa.transitions[sym])!r},")
    lines.extend([
        "}",
        "",
        "",
        "def transduce_state(word):",
        "    state = START_STATE",
        "    for token in word:",
        "        state = TRANSITIONS[token][state]",
        "    return state",
        "",
        "",
        "def transduce_output(word):",
        "    return STATE_OUTPUTS[transduce_state(word)]",
        "",
        "",
        "def accepts(word):",
        "    return transduce_state(word) in ACCEPT_STATES",
        "",
    ])
    return "\n".join(lines)


def verify_transducer_exec(
    py_code: str,
    dfa: DFA,
    max_exhaustive_len: int = 4,
) -> int:
    """Execute generated Python transducer in an isolated dict and verify outputs."""
    ns: Dict[str, object] = {}
    exec(py_code, ns)
    fn_out = ns["transduce_output"]
    fn_state = ns["transduce_state"]
    alpha = dfa.alphabet
    verified = 0
    cap_len = max_exhaustive_len if len(alpha) <= 4 else 3
    for L in range(0, cap_len + 1):
        for tup in product(alpha, repeat=L):
            out_got = fn_out(tup)  # type: ignore[operator]
            st_got = fn_state(tup)  # type: ignore[operator]
            if to_rat(out_got) != to_rat(dfa.eval_output(tup)) or st_got != dfa.run_state(tup):
                raise AssertionError(f"Transducer exec mismatch on {tup!r}")
            verified += 1
    return verified


# ---------------------------------------------------------------------------
# LLL Snapping, White-Box Decompilation & Product-BFS Bisimulation
# ---------------------------------------------------------------------------


def snap_model_weights_lll(
    model: SequenceModelSpec,
    max_den: int = 10000,
    weight: Optional[int] = None,
) -> SequenceModelSpec:
    """Snap noisy recurrent rational matrices and initial vector via simultaneous LLL."""
    if not model.is_recurrent_matrix_model():
        return model
    snapped_M = {
        sym: lll_snap_matrix(m, max_den=max_den, weight=weight, simultaneous=True)
        for sym, m in model.generators_M.items()
    }
    snapped_h0 = lll_snap_vector(model.h0, max_den=max_den, weight=weight)
    snapped_b = {
        sym: (
            lll_snap_vector(bvec, max_den=max_den, weight=weight)
            if any(x.num != 0 for x in bvec)
            else list(bvec)
        )
        for sym, bvec in model.biases_b.items()
    }
    return SequenceModelSpec(
        model_type=model.model_type,
        name=model.name,
        alphabet=model.alphabet,
        raw_dict=model.raw_dict,
        dim=model.dim,
        h0=snapped_h0,
        generators_M=snapped_M,
        biases_b=snapped_b,
        metric_G=model.metric_G,
        readout=dict(model.readout),
        dfa=model.dfa,
    )


def _extract_non_matrix_dfa(model: SequenceModelSpec) -> Optional[DFA]:
    if model.model_type == "dfa" and model.dfa is not None:
        return minimize_dfa(model.dfa)
    if model.model_type == "nope_crasp":
        cname = str(model.raw_dict.get("circuit", "Dyck_2_2"))
        return minimize_dfa(get_canonical_dfa(cname))
    if model.model_type == "separable_prefix_max":
        cname = str(model.raw_dict.get("circuit", "U_2"))
        if cname == "U_2":
            return minimize_dfa(
                DFA(
                    num_states=3,
                    alphabet=["a", "b"],
                    transitions={"a": [1, 1, 1], "b": [2, 2, 2]},
                    start_state=0,
                    accept_states=[1],
                    state_outputs=[0, 1, 0],
                    name="U_2_ends_a",
                )
            )
        target = "M_ab_bba" if cname == "ab_bba_star" else cname
        return minimize_dfa(get_canonical_dfa(target))
    if model.model_type == "tropical_rasp":
        tname = str(model.raw_dict.get("target_group", "T_3"))
        return minimize_dfa(get_canonical_dfa(tname))
    if model.model_type == "uhat":
        # Construct exact finite-state automaton over bounded distinct token score levels
        tie = str(model.raw_dict.get("tie_break", "rightmost"))
        raw_scores = model.raw_dict.get("token_scores", {})
        raw_vals = model.raw_dict.get("token_values", {})
        empty_out = to_int_or_rat(model.raw_dict.get("empty_output", 0))
        # State is None (empty) or (best_score_pair, winning_output)
        score_map = {
            s: to_rat(raw_scores.get(s, 0))  # type: ignore[union-attr]
            for s in model.alphabet
        }
        val_map: Dict[str, Union[int, Rat]] = {
            s: to_int_or_rat(raw_vals.get(s, 0))  # type: ignore[union-attr]
            for s in model.alphabet
        }
        states_list: List[Optional[Tuple[Tuple[int, int], Union[int, Rat]]]] = [None]
        s_idx: Dict[Optional[Tuple[Tuple[int, int], Union[int, Rat]]], int] = {None: 0}
        q: deque[Optional[Tuple[Tuple[int, int], Union[int, Rat]]]] = deque([None])
        trans: Dict[str, List[int]] = {s: [] for s in model.alphabet}
        next_map: Dict[Tuple[int, str], int] = {}
        while q:
            cur = q.popleft()
            cid = s_idx[cur]
            for sym in model.alphabet:
                sc = score_map[sym]
                vl = val_map[sym]
                if cur is None:
                    nxt: Optional[Tuple[Tuple[int, int], Union[int, Rat]]] = (sc.as_tuple(), vl)
                else:
                    cur_sc = Rat(cur[0][0], cur[0][1])
                    if sc > cur_sc or (tie == "rightmost" and sc == cur_sc):
                        nxt = (sc.as_tuple(), vl)
                    else:
                        nxt = cur
                if nxt not in s_idx:
                    s_idx[nxt] = len(states_list)
                    states_list.append(nxt)
                    q.append(nxt)
                next_map[(cid, sym)] = s_idx[nxt]
        n_st = len(states_list)
        for sym in model.alphabet:
            trans[sym] = [next_map[(i, sym)] for i in range(n_st)]
        outs: List[Union[int, Rat]] = [empty_out if st is None else st[1] for st in states_list]
        acc = [i for i, o in enumerate(outs) if to_rat(o).num != 0]
        return minimize_dfa(
            DFA(
                num_states=n_st,
                alphabet=model.alphabet,
                transitions=trans,
                start_state=0,
                accept_states=acc,
                state_outputs=outs,
                name=model.name,
            )
        )
    return None


def decompile_sequence_model(
    model: SequenceModelSpec,
    strip_wb: bool = False,
    snap_lll: bool = False,
    lll_max_den: int = 10000,
    max_states: int = 250,
    max_monoid_size: int = 250,
) -> Dict[str, object]:
    """Decompile a sequence model into a minimal Z-automaton, syntactic monoid & KR cascade."""
    work = model.with_stripped_wb() if strip_wb else model
    if snap_lll and work.is_recurrent_matrix_model():
        work = snap_model_weights_lll(work, max_den=lll_max_den)

    if not work.is_recurrent_matrix_model():
        dfa = _extract_non_matrix_dfa(work)
        if dfa is None:
            return {
                "verdict": "OPEN_BUDGET_EXCEEDED",
                "complexity_regime": "E3_BUDGET_GUARDED",
                "reason": f"Model type {work.model_type!r} has unbounded rational horizon",
            }
        monoid = analyze_transformation_monoid(
            dfa.transitions, name=work.name, max_monoid_size=max_monoid_size
        )
        if monoid["status"] != "CERTIFIED_EXACT":
            return monoid
        py_code = compile_to_python_transducer(dfa, monoid)
        exec_count = verify_transducer_exec(py_code, dfa)
        return {
            "verdict": "CERTIFIED_EXACT",
            "complexity_regime": monoid["complexity_regime"],
            "model_name": work.name,
            "dfa": dfa,
            "dfa_dict": dfa.to_dict(),
            "monoid": monoid,
            "python_transducer": py_code,
            "transducer_exec_verified_words": exec_count,
        }

    # Recurrent matrix model:
    has_bias = work.has_nonzero_bias()
    finiteness_gates: Dict[str, Dict[str, object]] = {}
    all_gens_pass_gate = not has_bias
    if not has_bias:
        for sym, m in work.generators_M.items():
            gate = check_single_matrix_finiteness_gate(m)
            finiteness_gates[sym] = gate
            if not bool(gate["passes_single_matrix_finiteness"]):
                all_gens_pass_gate = False

    hnf_conj: Optional[Dict[str, object]] = None
    if all_gens_pass_gate:
        hnf_conj = conjugate_semigroup_to_Z(work.generators_M, max_size=max_monoid_size)
        if hnf_conj["status"] != "CERTIFIED_EXACT":
            return {
                "verdict": "OPEN_BUDGET_EXCEEDED",
                "complexity_regime": "E3_BUDGET_GUARDED",
                "reason": "Matrix semigroup enumeration exceeded max_monoid_size",
                "details": hnf_conj,
            }
    else:
        return {
            "verdict": "OPEN_BUDGET_EXCEEDED",
            "complexity_regime": "E3_BUDGET_GUARDED",
            "reason": (
                "Non-zero additive input bias W_b != 0 prevents homogeneous semigroup finiteness"
                if has_bias
                else "Single-matrix spectral/Jordan finiteness gate failed"
            ),
            "has_nonzero_bias": has_bias,
            "finiteness_gates": {
                k: {
                    "zero_multiplicity": v["zero_multiplicity"],
                    "gcd_deg": v["gcd_deg"],
                    "passes": v["passes_single_matrix_finiteness"],
                }
                for k, v in finiteness_gates.items()
            },
        }

    # Extract exact reachable hidden-state orbit from h0
    def vec_key(v: Sequence[Rat]) -> Tuple[Tuple[int, int], ...]:
        return tuple(x.as_tuple() for x in v)

    h0_key = vec_key(work.h0)
    states_h: List[List[Rat]] = [list(work.h0)]
    state_map: Dict[Tuple[Tuple[int, int], ...], int] = {h0_key: 0}
    queue: deque[int] = deque([0])
    next_table: Dict[str, Dict[int, int]] = {sym: {} for sym in work.alphabet}

    while queue:
        sid = queue.popleft()
        cur_h = states_h[sid]
        for sym in work.alphabet:
            nxt_h = work.step_hidden(cur_h, sym)
            nk = vec_key(nxt_h)
            if nk not in state_map:
                if len(states_h) >= max_states:
                    return {
                        "verdict": "OPEN_BUDGET_EXCEEDED",
                        "complexity_regime": "E3_BUDGET_GUARDED",
                        "reason": f"Reachable orbit exceeded max_states={max_states}",
                    }
                state_map[nk] = len(states_h)
                states_h.append(nxt_h)
                queue.append(state_map[nk])
            next_table[sym][sid] = state_map[nk]

    n_reach = len(states_h)
    trans = {sym: [next_table[sym][i] for i in range(n_reach)] for sym in work.alphabet}
    readout_mode = str(work.readout.get("mode", "argmax"))
    if readout_mode == "state_id":
        outputs = list(range(n_reach))
    else:
        outputs = [work.eval_readout_from_hidden(h) for h in states_h]
    accepts = [i for i, o in enumerate(outputs) if o != 0]

    raw_dfa = DFA(
        num_states=n_reach,
        alphabet=work.alphabet,
        transitions=trans,
        start_state=0,
        accept_states=accepts,
        state_outputs=outputs,
        name=work.name,
    )
    min_dfa = minimize_dfa(raw_dfa)
    monoid = analyze_transformation_monoid(
        min_dfa.transitions, name=work.name, max_monoid_size=max_monoid_size
    )
    if monoid["status"] != "CERTIFIED_EXACT":
        return monoid

    py_code = compile_to_python_transducer(min_dfa, monoid)
    exec_count = verify_transducer_exec(py_code, min_dfa)

    return {
        "verdict": "CERTIFIED_EXACT",
        "complexity_regime": monoid["complexity_regime"],
        "model_name": work.name,
        "dfa": min_dfa,
        "dfa_dict": min_dfa.to_dict(),
        "monoid": monoid,
        "hnf_conjugation": {
            "semigroup_size": hnf_conj["semigroup_size"] if hnf_conj else 0,
            "B_lambda": rat_mat_to_json(hnf_conj["B_lambda"]) if hnf_conj else [],  # type: ignore[arg-type]
            "B_lambda_inv": rat_mat_to_json(hnf_conj["B_lambda_inv"]) if hnf_conj else [],  # type: ignore[arg-type]
            "Z_conjugated": hnf_conj["Z_conjugated"] if hnf_conj else {},
            "added_bits_per_step": 0,
        },
        "python_transducer": py_code,
        "transducer_exec_verified_words": exec_count,
    }


def audit_checkpoint_against_spec(
    model: SequenceModelSpec,
    target_dfa: DFA,
    strip_wb: bool = False,
    snap_lll: bool = True,
    lll_max_den: int = 10000,
    max_states: int = 250,
    max_monoid_size: int = 250,
    max_bfs_nodes: int = 4096,
) -> Dict[str, object]:
    """Audit a checkpoint against a target DFA via LLL + HNF + Product-BFS bisimulation."""
    work = model.with_stripped_wb() if strip_wb else model
    if snap_lll and work.is_recurrent_matrix_model():
        work = snap_model_weights_lll(work, max_den=lll_max_den)

    if work.alphabet != target_dfa.alphabet:
        raise ValueError(
            f"Model alphabet {work.alphabet} does not match spec alphabet {target_dfa.alphabet}"
        )

    decomp = decompile_sequence_model(
        work,
        strip_wb=False,
        snap_lll=False,
        max_states=max_states,
        max_monoid_size=max_monoid_size,
    )
    if decomp["verdict"] == "CERTIFIED_EXACT":
        cand_dfa: DFA = decomp["dfa"]  # type: ignore[assignment]
        sep_word = dfa_bisimulation_bfs(cand_dfa, target_dfa)
        if sep_word is None:
            return {
                "verdict": "CERTIFIED_EXACT",
                "complexity_regime": "E1_UNCONDITIONAL",
                "equivalent_for_all_T": True,
                "minimized_states": cand_dfa.num_states,
                "monoid_size": decomp["monoid"]["monoid_size"],  # type: ignore[index]
                "tier_name": decomp["monoid"]["tier_name"],  # type: ignore[index]
                "hnf_conjugation": decomp.get("hnf_conjugation"),
                "python_transducer": decomp["python_transducer"],
                "transducer_exec_verified_words": decomp["transducer_exec_verified_words"],
            }
        w_str = "".join(sep_word) if all(len(s) == 1 for s in sep_word) else ".".join(sep_word)
        return {
            "verdict": "FALSIFIED_COUNTEREXAMPLE",
            "complexity_regime": "E1_UNCONDITIONAL",
            "equivalent_for_all_T": False,
            "shortest_falsifier_tokens": sep_word,
            "shortest_falsifier": w_str,
            "falsifier_length": len(sep_word),
            "expected_output": target_dfa.eval_output(sep_word),
            "actual_output": cand_dfa.eval_output(sep_word),
        }

    # Infinite / non-homogeneous recurrent state space: run direct Product-BFS on (h, q_spec)
    if work.is_recurrent_matrix_model():
        def h_key(v: Sequence[Rat]) -> Tuple[Tuple[int, int], ...]:
            return tuple(x.as_tuple() for x in v)

        h0 = list(work.h0)
        q0 = target_dfa.start_state
        out0_m = work.eval_readout_from_hidden(h0)
        out0_s = target_dfa.state_outputs[q0]
        if out0_m != out0_s:
            return {
                "verdict": "FALSIFIED_COUNTEREXAMPLE",
                "complexity_regime": "E1_UNCONDITIONAL",
                "equivalent_for_all_T": False,
                "shortest_falsifier_tokens": [],
                "shortest_falsifier": "",
                "falsifier_length": 0,
                "expected_output": out0_s,
                "actual_output": out0_m,
            }

        seen_prod: Set[Tuple[Tuple[Tuple[int, int], ...], int]] = {(h_key(h0), q0)}
        queue: deque[Tuple[List[Rat], int, List[str]]] = deque([(h0, q0, [])])
        while queue:
            cur_h, cur_q, word = queue.popleft()
            for sym in work.alphabet:
                nxt_h = work.step_hidden(cur_h, sym)
                nxt_q = target_dfa.transitions[sym][cur_q]
                nxt_word = word + [sym]
                pred_m = work.eval_readout_from_hidden(nxt_h)
                pred_s = target_dfa.state_outputs[nxt_q]
                if pred_m != pred_s:
                    w_str = (
                        "".join(nxt_word)
                        if all(len(s) == 1 for s in nxt_word)
                        else ".".join(nxt_word)
                    )
                    return {
                        "verdict": "FALSIFIED_COUNTEREXAMPLE",
                        "complexity_regime": "E1_UNCONDITIONAL",
                        "equivalent_for_all_T": False,
                        "shortest_falsifier_tokens": nxt_word,
                        "shortest_falsifier": w_str,
                        "falsifier_length": len(nxt_word),
                        "expected_output": pred_s,
                        "actual_output": pred_m,
                        "final_hidden": [x.to_pair() for x in nxt_h],
                    }
                pk = (h_key(nxt_h), nxt_q)
                if pk not in seen_prod:
                    if len(seen_prod) >= max_bfs_nodes:
                        return {
                            "verdict": "OPEN_BUDGET_EXCEEDED",
                            "complexity_regime": "E3_BUDGET_GUARDED",
                            "reason": f"Product-BFS reached max_bfs_nodes={max_bfs_nodes} without falsifier",
                            "nodes_explored": len(seen_prod),
                        }
                    seen_prod.add(pk)
                    queue.append((nxt_h, nxt_q, nxt_word))

    return {
        "verdict": "OPEN_BUDGET_EXCEEDED",
        "complexity_regime": "E3_BUDGET_GUARDED",
        "reason": str(decomp.get("reason", "Decompilation budget exceeded")),
    }


# ---------------------------------------------------------------------------
# Exact Integer IEEE-754 Horizon Cliffs Verifier (Claim D1)
# ---------------------------------------------------------------------------


def audit_ieee754_horizon_cliffs() -> Dict[str, object]:
    """Compute and verify exact integer bfloat16 (p=8) and float32 (p=24) horizon cliffs."""
    # 1. bfloat16 prefix counter stall at N = 257 (2^8 + 1)
    bf16_acc = RAT_ZERO
    bf16_stall_n = -1
    for n in range(1, 300):
        bf16_acc = fl_p_add(bf16_acc, RAT_ONE, p=8, emin=-126)
        if bf16_acc != n:
            bf16_stall_n = n
            break

    # 2. bfloat16 AHAT causal normalizer tie at N = 257:
    # Accumulating N uniform attention weights exp(0) = 1 in bfloat16 gives normalizer
    # Z_256 == 256 and Z_257 == fl_8(256 + 1) == 256, tying Z_257 == Z_256 at N = 257!
    ahat_z = RAT_ZERO
    ahat_tie_n = -1
    prev_z = RAT_ZERO
    for n in range(1, 300):
        ahat_z = fl_p_add(ahat_z, RAT_ONE, p=8, emin=-126)
        if n > 1 and ahat_z == prev_z:
            ahat_tie_n = n
            break
        prev_z = ahat_z

    # 3. bfloat16 balanced Dyck / MAJ midpoint collision at T = 512:
    # A sequence of length T = 512 with 257 opens (+1) and 255 closes (-1) is unbalanced
    # (exact balance +2 != 0), yet counting #open in bf16 stalls at 257 -> 256, colliding
    # with #open == 256 == T/2 (or 257 opens followed by 255 closes -> 256 - 255 = 1, while
    # 257 opens vs 256 opens collide at midpoint 256 + 256 = 512)!
    # Specifically, for MAJ / balanced check (#open == #close) on even length T = 2*m:
    # smallest even T where an off-by-one unbalanced input (m+1 opens, m-1 closes, or m+1 vs m)
    # has fl_8(m + 1) == fl_8(m) is m = 256 => T = 2 * 256 = 512!
    dyck_midpoint_T = -1
    for m in range(1, 300):
        if fl_bf16(m + 1) == fl_bf16(m):
            dyck_midpoint_T = 2 * m
            break

    # 4. bfloat16 d=3 A_5 Householder Voronoi exit T* = 252
    bf16_info = derive_bf16_pentagonal_normal()
    u1 = [0, 1, 0]
    u2: List[int] = bf16_info["primitive_u2"]  # type: ignore[assignment]
    norm_sq: int = bf16_info["u2_norm_sq"]  # type: ignore[assignment]
    R_scaled = to_int_mat(
        mat_scale(norm_sq, mat_mul(householder_reflection(u2), householder_reflection(u1)))
    )
    st = [1, 0, 0]
    householder_t_star = -1
    for t in range(1, 300):
        st = mat_vec_mul_int(R_scaled, st)
        x, y = st[0], st[1]
        x2, y2 = x * x, y * y
        s5 = y * (5 * x2 * x2 - 10 * x2 * y2 + y2 * y2)
        if s5 > 0:
            householder_t_star = t
            break

    # 5. float32 (p = 24) prefix counter stall at N = 16,777,217 (2^24 + 1)
    fp32_base = 1 << 24
    if fl_fp32(fp32_base) != fp32_base or fl_fp32(fp32_base + 1) != fp32_base:
        raise AssertionError("Unexpected float32 rounding behavior at 2^24 + 1")
    fp32_stall_n = fp32_base + 1

    return {
        "bf16_prefix_stall_N": bf16_stall_n,
        "bf16_ahat_tie_N": ahat_tie_n,
        "bf16_dyck_midpoint_T": dyck_midpoint_T,
        "bf16_a5_householder_T_star": householder_t_star,
        "fp32_prefix_stall_N": fp32_stall_n,
    }
