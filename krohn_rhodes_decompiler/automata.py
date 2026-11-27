"""White-Box DFA Minimization, Syntactic Monoids, Green's Relations & Holonomy KR Cascades.

Implements Track B core algorithms:
- Deterministic Finite Automata (DFA) + Hopcroft/Moore canonical minimization
- Canonical right-action Myhill-Nerode syntactic monoid extraction (max_monoid_size=250 guard)
- Tarjan SCC Green's relations (R, L, H, J, D), idempotents E(M), omega-powers x^omega,
  maximal subgroups H_e, and exact commutator derived-series solvability test
- Iterative rational counter-potential solver separating wpc(Dy) (Tier 2) from R^omega (Tier 3)
- Six-Tier Krohn-Rhodes pseudovariety classifier
- Holonomy / Zeiger Krohn-Rhodes wreath cascade strictly over reachable image subsets
  {Q_min . m : m in M} (<= |M| subsets, never 2^|Q_min|)
- Canonical 13-monoid separation benchmark registry.
"""

from __future__ import annotations

from collections import deque
from typing import Dict, FrozenSet, List, Optional, Sequence, Set, Tuple, Union

from .exact_ring import RAT_ONE, RAT_ZERO, Rat, to_exact_int, to_int_or_rat
from .linalg import nullspace_rat

TIER_NAMES: Dict[int, str] = {
    1: "TIER_1_R_TRIVIAL",
    2: "TIER_2_NOPE_CRASP_DYCK_WPC",
    3: "TIER_3_R_OMEGA",
    4: "TIER_4_APERIODIC_STAR_FREE",
    5: "TIER_5_SOLVABLE_GROUP_CASCADE",
    6: "TIER_6_NON_SOLVABLE_NC1_COMPLETE",
}


class DFA:
    """Deterministic finite automaton with right-action transitions q -> transitions[sigma][q]."""

    def __init__(
        self,
        num_states: int,
        alphabet: Sequence[str],
        transitions: Dict[str, Sequence[int]],
        start_state: int = 0,
        accept_states: Optional[Sequence[object]] = None,
        state_outputs: Optional[Sequence[object]] = None,
        name: str = "dfa",
    ) -> None:
        if num_states < 1:
            raise ValueError("DFA requires num_states >= 1")
        self.num_states = to_exact_int(num_states)
        self.alphabet = list(alphabet)
        self.transitions: Dict[str, List[int]] = {
            sym: [to_exact_int(x) for x in transitions[sym]] for sym in self.alphabet
        }
        for sym, table in self.transitions.items():
            if len(table) != self.num_states:
                raise ValueError(f"Transition table for {sym!r} has wrong length {len(table)}")
            if any(q < 0 or q >= self.num_states for q in table):
                raise ValueError(f"Transition target out of range in {sym!r}")
        self.start_state = to_exact_int(start_state)
        if accept_states is not None:
            acc_set = set(to_exact_int(x) for x in accept_states)
        else:
            acc_set = set()
        self.accept_states: FrozenSet[int] = frozenset(acc_set)
        if state_outputs is not None:
            if len(state_outputs) != self.num_states:
                raise ValueError("state_outputs length must equal num_states")
            self.state_outputs: List[Union[int, Rat]] = [to_int_or_rat(x) for x in state_outputs]
        else:
            self.state_outputs = [1 if q in self.accept_states else 0 for q in range(self.num_states)]
        self.name = name

    def step(self, state: int, sym: str) -> int:
        return self.transitions[sym][state]

    def run_state(self, word: Sequence[str], start: Optional[int] = None) -> int:
        q = self.start_state if start is None else start
        for sym in word:
            q = self.transitions[sym][q]
        return q

    def eval_output(self, word: Sequence[str]) -> Union[int, Rat]:
        return self.state_outputs[self.run_state(word)]

    def accepts(self, word: Sequence[str]) -> bool:
        return self.run_state(word) in self.accept_states

    def to_dict(self) -> Dict[str, object]:
        return {
            "model_type": "dfa",
            "name": self.name,
            "num_states": self.num_states,
            "alphabet": list(self.alphabet),
            "start_state": self.start_state,
            "accept_states": sorted(self.accept_states),
            "state_outputs": [
                o.to_pair() if type(o) is Rat else int(o) for o in self.state_outputs
            ],
            "transitions": {k: list(v) for k, v in self.transitions.items()},
        }


def minimize_dfa(dfa: DFA) -> DFA:
    """Canonical Moore/Hopcroft partition-refinement minimization with BFS state numbering."""
    alpha = list(dfa.alphabet)
    # 1. Reachable states in canonical BFS order from start_state
    reach: List[int] = []
    seen: Set[int] = {dfa.start_state}
    queue: deque[int] = deque([dfa.start_state])
    while queue:
        q = queue.popleft()
        reach.append(q)
        for sym in alpha:
            nq = dfa.transitions[sym][q]
            if nq not in seen:
                seen.add(nq)
                queue.append(nq)

    # 2. Initial partition by state_outputs (handles both boolean acceptors and Moore transducers)
    init_classes: Dict[int, int] = {}
    part: Dict[int, int] = {}
    for q in reach:
        out_label = dfa.state_outputs[q]
        if out_label not in init_classes:
            init_classes[out_label] = len(init_classes)
        part[q] = init_classes[out_label]

    while True:
        sigs: Dict[Tuple[int, Tuple[int, ...]], int] = {}
        new_part: Dict[int, int] = {}
        for q in reach:
            sig = (part[q], tuple(part[dfa.transitions[sym][q]] for sym in alpha))
            if sig not in sigs:
                sigs[sig] = len(sigs)
            new_part[q] = sigs[sig]
        if len(sigs) == len(set(part.values())):
            part = new_part
            break
        part = new_part

    # 3. Canonicalize block IDs by BFS traversal from start_state
    block_remap: Dict[int, int] = {}
    reps: Dict[int, int] = {}
    bfs_q: deque[int] = deque([dfa.start_state])
    block_remap[part[dfa.start_state]] = 0
    reps[0] = dfa.start_state
    while bfs_q:
        q = bfs_q.popleft()
        for sym in alpha:
            nq = dfa.transitions[sym][q]
            nb = part[nq]
            if nb not in block_remap:
                nid = len(block_remap)
                block_remap[nb] = nid
                reps[nid] = nq
                bfs_q.append(nq)

    k = len(block_remap)
    min_trans: Dict[str, List[int]] = {
        sym: [block_remap[part[dfa.transitions[sym][reps[i]]]] for i in range(k)]
        for sym in alpha
    }
    min_outputs = [dfa.state_outputs[reps[i]] for i in range(k)]
    min_accepts = [i for i in range(k) if reps[i] in dfa.accept_states]
    return DFA(
        num_states=k,
        alphabet=alpha,
        transitions=min_trans,
        start_state=0,
        accept_states=min_accepts,
        state_outputs=min_outputs,
        name=dfa.name,
    )


def dfa_bisimulation_bfs(dfa_a: DFA, dfa_b: DFA) -> Optional[List[str]]:
    """Return shortest length-lexicographic word separating dfa_a and dfa_b, or None if equivalent."""
    if dfa_a.alphabet != dfa_b.alphabet:
        raise ValueError("DFA alphabets must match for bisimulation")
    alpha = dfa_a.alphabet
    start_pair = (dfa_a.start_state, dfa_b.start_state)
    if dfa_a.state_outputs[start_pair[0]] != dfa_b.state_outputs[start_pair[1]]:
        return []
    seen: Set[Tuple[int, int]] = {start_pair}
    queue: deque[Tuple[int, int, List[str]]] = deque([(start_pair[0], start_pair[1], [])])
    while queue:
        qa, qb, word = queue.popleft()
        for sym in alpha:
            nqa = dfa_a.transitions[sym][qa]
            nqb = dfa_b.transitions[sym][qb]
            nxt_word = word + [sym]
            if dfa_a.state_outputs[nqa] != dfa_b.state_outputs[nqb]:
                return nxt_word
            pair = (nqa, nqb)
            if pair not in seen:
                seen.add(pair)
                queue.append((nqa, nqb, nxt_word))
    return None


# ---------------------------------------------------------------------------
# Tarjan Strongly Connected Components & Group Solvability Helpers
# ---------------------------------------------------------------------------


def tarjan_scc(adj: Sequence[Sequence[int]]) -> List[List[int]]:
    """Iterative/recursive Tarjan SCC on vertices 0 .. n-1."""
    n = len(adj)
    index_counter = 0
    indices = [-1] * n
    lowlink = [-1] * n
    on_stack = [False] * n
    stack: List[int] = []
    sccs: List[List[int]] = []

    for start_v in range(n):
        if indices[start_v] != -1:
            continue
        # Explicit call stack: (v, next_neighbor_idx)
        call_stack: List[Tuple[int, int]] = [(start_v, 0)]
        indices[start_v] = index_counter
        lowlink[start_v] = index_counter
        index_counter += 1
        stack.append(start_v)
        on_stack[start_v] = True

        while call_stack:
            v, nb_idx = call_stack[-1]
            neighbors = adj[v]
            if nb_idx < len(neighbors):
                call_stack[-1] = (v, nb_idx + 1)
                w = neighbors[nb_idx]
                if indices[w] == -1:
                    indices[w] = index_counter
                    lowlink[w] = index_counter
                    index_counter += 1
                    stack.append(w)
                    on_stack[w] = True
                    call_stack.append((w, 0))
                elif on_stack[w]:
                    if indices[w] < lowlink[v]:
                        lowlink[v] = indices[w]
            else:
                call_stack.pop()
                if call_stack:
                    parent = call_stack[-1][0]
                    if lowlink[v] < lowlink[parent]:
                        lowlink[parent] = lowlink[v]
                if lowlink[v] == indices[v]:
                    comp: List[int] = []
                    while True:
                        w = stack.pop()
                        on_stack[w] = False
                        comp.append(w)
                        if w == v:
                            break
                    comp.sort()
                    sccs.append(comp)
    sccs.sort(key=lambda c: c[0])
    return sccs


def _perm_compose(p: Tuple[int, ...], q: Tuple[int, ...]) -> Tuple[int, ...]:
    """Right-action permutation product (p <> q)[x] = q[p[x]]."""
    return tuple(q[p[x]] for x in range(len(p)))


def _perm_inv(p: Tuple[int, ...]) -> Tuple[int, ...]:
    out = [0] * len(p)
    for i, v in enumerate(p):
        out[v] = i
    return tuple(out)


def _close_perm_group(gens: Sequence[Tuple[int, ...]], degree: int) -> List[Tuple[int, ...]]:
    id_p = tuple(range(degree))
    seen: Set[Tuple[int, ...]] = {id_p}
    queue: deque[Tuple[int, ...]] = deque([id_p])
    for g in gens:
        if g not in seen:
            seen.add(g)
            queue.append(g)
    all_gens = list(gens)
    while queue:
        cur = queue.popleft()
        for g in all_gens:
            nxt = _perm_compose(cur, g)
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return sorted(seen)


def permutation_group_derived_series(
    elements: Sequence[Tuple[int, ...]], degree: int
) -> Tuple[bool, List[int]]:
    """Compute exact commutator derived series orders [|G^(0)|, |G^(1)|, ...] and solvability."""
    cur = sorted(set(elements))
    orders = [len(cur)]
    while len(cur) > 1:
        invs = {g: _perm_inv(g) for g in cur}
        comm_gens: Set[Tuple[int, ...]] = set()
        for g in cur:
            gi = invs[g]
            for h in cur:
                hi = invs[h]
                comm = _perm_compose(_perm_compose(gi, hi), _perm_compose(g, h))
                comm_gens.add(comm)
        derived = _close_perm_group(list(comm_gens), degree)
        if len(derived) == len(cur):
            return (False, orders)
        cur = derived
        orders.append(len(cur))
    return (True, orders)


def is_abstract_group_table_solvable(
    group_elems: Sequence[int], mul_table: Sequence[Sequence[int]], identity_elem: int
) -> bool:
    """Test solvability of a finite maximal subgroup H_e given ambient Cayley table."""
    cur = sorted(set(group_elems))
    while len(cur) > 1:
        # Build inverse map inside cur
        inv_map: Dict[int, int] = {}
        for x in cur:
            for y in cur:
                if mul_table[x][y] == identity_elem and mul_table[y][x] == identity_elem:
                    inv_map[x] = y
                    break
        comm_set: Set[int] = {identity_elem}
        for x in cur:
            xi = inv_map[x]
            for y in cur:
                yi = inv_map[y]
                c = mul_table[mul_table[xi][yi]][mul_table[x][y]]
                comm_set.add(c)
        # Close subgroup generated by comm_set
        sub: Set[int] = set(comm_set)
        q: deque[int] = deque(comm_set)
        gens = list(comm_set)
        while q:
            u = q.popleft()
            for g in gens:
                v = mul_table[u][g]
                if v not in sub:
                    sub.add(v)
                    q.append(v)
        if len(sub) == len(cur):
            return False
        cur = sorted(sub)
    return True


# ---------------------------------------------------------------------------
# Iterative Counter-Potential Solver for Pure NoPE C-RASP (wpc(Dy))
# ---------------------------------------------------------------------------


def is_wpc_dyck_transform_monoid(generator_transforms: Dict[str, Sequence[int]]) -> bool:
    """Exact algebraic test for pure NoPE C-RASP / wpc(Dy) inside R^omega \\ Rtrv.

    Tests whether iterative causal prefix-counter potentials h(next(q, a)) - h(q) = delta(a, label)
    over Q (excluding absorbing dead sink states) separate all live states.
    """
    alpha = sorted(generator_transforms.keys())
    if not alpha:
        return True
    k = len(generator_transforms[alpha[0]])
    if k <= 1:
        return True

    sinks = {
        s
        for s in range(k)
        if all(generator_transforms[a][s] == s for a in alpha)
        and any(generator_transforms[a][q] == s for q in range(k) if q != s for a in alpha)
    }
    live = [q for q in range(k) if q not in sinks]
    if len(live) <= 1:
        return True
    live_idx = {q: i for i, q in enumerate(live)}

    state_labels: Dict[int, Tuple[Rat, ...]] = {q: () for q in live}
    while True:
        if len(set(state_labels.values())) == len(live):
            return True
        events: List[Tuple[str, Tuple[Rat, ...]]] = []
        ev_idx: Dict[Tuple[str, Tuple[Rat, ...]], int] = {}
        edges: List[Tuple[int, int, int]] = []
        for q in live:
            for a in alpha:
                nq = generator_transforms[a][q]
                if nq in live_idx:
                    ev = (a, state_labels[nq])
                    if ev not in ev_idx:
                        ev_idx[ev] = len(events)
                        events.append(ev)
                    edges.append((live_idx[q], live_idx[nq], ev_idx[ev]))
        if not edges:
            return False
        L = len(live)
        E = len(events)
        nvars = (L - 1) + E
        rows: List[List[Rat]] = []
        for qi, nqi, ei in edges:
            row = [RAT_ZERO for _ in range(nvars)]
            if nqi > 0:
                row[nqi - 1] = row[nqi - 1] + RAT_ONE
            if qi > 0:
                row[qi - 1] = row[qi - 1] - RAT_ONE
            row[(L - 1) + ei] = row[(L - 1) + ei] - RAT_ONE
            rows.append(row)
        ns = nullspace_rat(rows)
        new_labels: Dict[int, Tuple[Rat, ...]] = {}
        for q in live:
            qi = live_idx[q]
            coords = tuple(RAT_ZERO if qi == 0 else vec[qi - 1] for vec in ns)
            new_labels[q] = state_labels[q] + coords
        if len(set(new_labels.values())) == len(set(state_labels.values())):
            return len(set(new_labels.values())) == len(live)
        state_labels = new_labels


# ---------------------------------------------------------------------------
# Holonomy / Zeiger Krohn-Rhodes Wreath Cascade (Reachable Image Subsets ONLY)
# ---------------------------------------------------------------------------


def compute_holonomy_cascade(
    num_states: int,
    elements: Sequence[Tuple[int, ...]],
) -> Dict[str, object]:
    """Compute Holonomy Krohn-Rhodes wreath cascade strictly over {Q . m : m in M}.

    Anti-blowup guarantee: NEVER allocates 2^|Q| power sets; enumerates only
    reachable image subsets {frozenset(m) for m in M}, which has size <= |M|.
    """
    reach_sets: List[FrozenSet[int]] = sorted(
        {frozenset(m) for m in elements}, key=lambda s: (len(s), sorted(s))
    )
    reachable_count = len(reach_sets)
    power_set_avoided = 1 << num_states

    multi_sets = [s for s in reach_sets if len(s) >= 2]
    if not multi_sets:
        return {
            "reachable_image_subsets_count": reachable_count,
            "power_set_size_avoided": power_set_avoided,
            "cascade_levels": [],
        }

    # Candidate proper subsets are multi_sets plus singletons {q} (base height 0)
    def tiles_of(X: FrozenSet[int]) -> List[FrozenSet[int]]:
        proper_multi = [Y for Y in multi_sets if Y < X]
        cands = proper_multi + [frozenset([x]) for x in sorted(X)]
        maximal: List[FrozenSet[int]] = []
        for c in cands:
            if not any(c < other for other in cands):
                maximal.append(c)
        maximal.sort(key=lambda s: (len(s), sorted(s)))
        return maximal

    tiles_map: Dict[FrozenSet[int], List[FrozenSet[int]]] = {X: tiles_of(X) for X in multi_sets}

    # Subset height h(X) = 1 + max_{T in tiles(X)} h(T), with h({x}) = 0
    heights: Dict[FrozenSet[int], int] = {}
    for X in multi_sets:
        max_child = 0
        for T in tiles_map[X]:
            if len(T) >= 2:
                max_child = max(max_child, heights[T])
        heights[X] = 1 + max_child

    # Bijective mutual-image equivalence on multi_sets via Tarjan SCC
    idx_of = {X: i for i, X in enumerate(multi_sets)}
    bij_adj: List[List[int]] = [[] for _ in range(len(multi_sets))]
    for i, X in enumerate(multi_sets):
        sx = len(X)
        seen_nb: Set[int] = set()
        for m in elements:
            img = frozenset(m[x] for x in X)
            if len(img) == sx and img in idx_of:
                j = idx_of[img]
                if j not in seen_nb:
                    seen_nb.add(j)
                    bij_adj[i].append(j)
    equiv_classes = tarjan_scc(bij_adj)
    reps_by_height: Dict[int, List[FrozenSet[int]]] = {}
    for comp in equiv_classes:
        rep = multi_sets[comp[0]]
        h_val = heights[rep]
        reps_by_height.setdefault(h_val, []).append(rep)

    # Build top-down holonomy cascade levels from highest subset height down to 1
    cascade_levels: List[Dict[str, object]] = []
    lvl_counter = 1
    for h_val in sorted(reps_by_height.keys(), reverse=True):
        reps = reps_by_height[h_val]
        max_order = 1
        max_tiles = 2
        any_non_solvable = False
        has_collapse = False

        for X in reps:
            ts = tiles_map[X]
            t_count = len(ts)
            if t_count > max_tiles:
                max_tiles = t_count
            t_index = {T: idx for idx, T in enumerate(ts)}
            perm_gens: Set[Tuple[int, ...]] = set()

            for m in elements:
                img_X = frozenset(m[x] for x in X)
                if len(img_X) < len(X):
                    has_collapse = True
                if img_X == X:
                    # m permutes X bijectively, hence permutes maximal tiles(X)
                    perm: List[int] = []
                    valid_perm = True
                    for T in ts:
                        img_T = frozenset(m[x] for x in T)
                        if img_T not in t_index:
                            valid_perm = False
                            break
                        perm.append(t_index[img_T])
                    if valid_perm and len(set(perm)) == t_count:
                        perm_gens.add(tuple(perm))

            hol_group = _close_perm_group(list(perm_gens), t_count)
            if len(hol_group) > max_order:
                max_order = len(hol_group)
            solv, _ = permutation_group_derived_series(hol_group, t_count)
            if not solv:
                any_non_solvable = True

        if max_order == 1:
            cascade_levels.append({
                "level": lvl_counter,
                "kind": "a_flipflop",
                "max_group_order": 1,
                "tiles_count": max_tiles,
            })
            lvl_counter += 1
        else:
            kind = "non_solvable_group" if any_non_solvable else "solvable_group"
            cascade_levels.append({
                "level": lvl_counter,
                "kind": kind,
                "max_group_order": max_order,
                "tiles_count": max_tiles,
            })
            lvl_counter += 1
            if has_collapse:
                cascade_levels.append({
                    "level": lvl_counter,
                    "kind": "a_flipflop",
                    "max_group_order": 1,
                    "tiles_count": max_tiles,
                })
                lvl_counter += 1

    return {
        "reachable_image_subsets_count": reachable_count,
        "power_set_size_avoided": power_set_avoided,
        "cascade_levels": cascade_levels,
    }


# ---------------------------------------------------------------------------
# Full Syntactic Monoid, Green's Relations & Six-Tier Classifier
# ---------------------------------------------------------------------------


def analyze_transformation_monoid(
    generator_transforms: Dict[str, Sequence[int]],
    name: str = "M",
    max_monoid_size: int = 250,
) -> Dict[str, object]:
    """Extract canonical right-action syntactic monoid, Green's relations, 6-tier & Holonomy."""
    alpha = list(generator_transforms.keys())
    if not alpha:
        raise ValueError("generator_transforms must be non-empty")
    num_states = len(generator_transforms[alpha[0]])
    gens = {sym: tuple(int(x) for x in generator_transforms[sym]) for sym in alpha}
    for sym, g in gens.items():
        if len(g) != num_states:
            raise ValueError(f"Transform {sym!r} length mismatch")

    id_elem = tuple(range(num_states))
    elements: List[Tuple[int, ...]] = [id_elem]
    elem_idx: Dict[Tuple[int, ...], int] = {id_elem: 0}
    words: List[List[str]] = [[]]
    queue: deque[int] = deque([0])

    while queue:
        cur_i = queue.popleft()
        cur_t = elements[cur_i]
        cur_w = words[cur_i]
        for sym in alpha:
            g = gens[sym]
            # Canonical right-action word-order composition: (cur_t <> g)[q] = g[cur_t[q]]
            nxt = tuple(g[cur_t[q]] for q in range(num_states))
            if nxt not in elem_idx:
                if len(elements) >= max_monoid_size:
                    return {
                        "status": "OPEN_BUDGET_EXCEEDED",
                        "verdict": "OPEN_BUDGET_EXCEEDED",
                        "complexity_regime": "E3_BUDGET_GUARDED",
                        "name": name,
                        "num_states": num_states,
                        "alphabet": alpha,
                        "generator_transforms": {k: list(v) for k, v in gens.items()},
                        "budget_cap": max_monoid_size,
                    }
                nid = len(elements)
                elem_idx[nxt] = nid
                elements.append(nxt)
                words.append(cur_w + [sym])
                queue.append(nid)

    m_size = len(elements)
    gen_indices = [elem_idx[gens[sym]] for sym in alpha]

    # Full Cayley multiplication table under right-action word order
    mul_table: List[List[int]] = [[0] * m_size for _ in range(m_size)]
    for i in range(m_size):
        ei = elements[i]
        row = mul_table[i]
        for j in range(m_size):
            ej = elements[j]
            row[j] = elem_idx[tuple(ej[ei[q]] for q in range(num_states))]

    # Green's R, L, J via Tarjan SCC on right, left, and two-sided generator graphs
    r_adj: List[List[int]] = [
        sorted({mul_table[i][gi] for gi in gen_indices}) for i in range(m_size)
    ]
    l_adj: List[List[int]] = [
        sorted({mul_table[gi][i] for gi in gen_indices}) for i in range(m_size)
    ]
    j_adj: List[List[int]] = [
        sorted(set(r_adj[i]) | set(l_adj[i])) for i in range(m_size)
    ]

    r_classes = tarjan_scc(r_adj)
    l_classes = tarjan_scc(l_adj)
    j_classes = tarjan_scc(j_adj)

    r_of = [0] * m_size
    for cid, cls in enumerate(r_classes):
        for x in cls:
            r_of[x] = cid
    l_of = [0] * m_size
    for cid, cls in enumerate(l_classes):
        for x in cls:
            l_of[x] = cid

    h_map: Dict[Tuple[int, int], List[int]] = {}
    for x in range(m_size):
        h_map.setdefault((r_of[x], l_of[x]), []).append(x)
    h_classes = sorted(h_map.values(), key=lambda c: c[0])

    idempotents = [x for x in range(m_size) if mul_table[x][x] == x]
    idem_set = set(idempotents)

    # Omega power x^omega for each x in 0 .. m_size-1
    omega_of = [0] * m_size
    for x in range(m_size):
        cur = x
        for _ in range(m_size + 2):
            if mul_table[cur][cur] == cur:
                omega_of[x] = cur
                break
            cur = mul_table[cur][x]

    is_r_trivial = len(r_classes) == m_size
    is_aperiodic = len(h_classes) == m_size
    max_idem_per_r = max(sum(1 for x in cls if x in idem_set) for cls in r_classes)

    # Verify BOTH characterizations of R^omega:
    # (1) aperiodic and <= 1 idempotent per R-class
    # (2) universal identity (x <> y^omega)^omega <> x == (x <> y^omega)^omega
    r_omega_identity_holds = True
    for x in range(m_size):
        for y in range(m_size):
            xyw = mul_table[x][omega_of[y]]
            xyw_om = omega_of[xyw]
            if mul_table[xyw_om][x] != xyw_om:
                r_omega_identity_holds = False
                break
        if not r_omega_identity_holds:
            break

    is_r_omega = is_aperiodic and (max_idem_per_r <= 1)
    if is_r_omega != r_omega_identity_holds:
        raise AssertionError("Algebraic mismatch between R-idempotent count and R^omega identity")

    # Check solvability of all maximal subgroups H_e (for each idempotent e in E(M))
    h_by_key = {(r_of[c[0]], l_of[c[0]]): c for c in h_classes}
    is_solvable = True
    max_subgroup_size = 1
    for e in idempotents:
        he = h_by_key[(r_of[e], l_of[e])]
        if len(he) > max_subgroup_size:
            max_subgroup_size = len(he)
        if len(he) > 1 and not is_abstract_group_table_solvable(he, mul_table, e):
            is_solvable = False

    # Six-Tier Classification
    if is_r_trivial:
        tier_index = 1
    elif is_r_omega:
        if is_wpc_dyck_transform_monoid(gens):
            tier_index = 2
        else:
            tier_index = 3
    elif is_aperiodic:
        tier_index = 4
    elif is_solvable:
        tier_index = 5
    else:
        tier_index = 6

    tier_name = TIER_NAMES[tier_index]
    holonomy = compute_holonomy_cascade(num_states, elements)

    return {
        "status": "CERTIFIED_EXACT",
        "verdict": "CERTIFIED_EXACT",
        "complexity_regime": (
            "E1_UNCONDITIONAL" if tier_index <= 5 else "E2_CONDITIONAL_TC0_NEQ_NC1"
        ),
        "name": name,
        "num_states": num_states,
        "alphabet": alpha,
        "generator_transforms": {k: list(v) for k, v in gens.items()},
        "monoid_size": m_size,
        "elements": [list(e) for e in elements],
        "element_words": words,
        "mul_table": mul_table,
        "r_classes": r_classes,
        "l_classes": l_classes,
        "h_classes": h_classes,
        "j_classes": j_classes,
        "d_classes": j_classes,
        "idempotents": idempotents,
        "omega_powers": omega_of,
        "num_r_classes": len(r_classes),
        "num_l_classes": len(l_classes),
        "num_h_classes": len(h_classes),
        "num_j_classes": len(j_classes),
        "num_idempotents": len(idempotents),
        "max_subgroup_size": max_subgroup_size,
        "is_r_trivial": is_r_trivial,
        "is_r_omega": is_r_omega,
        "is_aperiodic": is_aperiodic,
        "is_solvable": is_solvable,
        "tier_index": tier_index,
        "tier_name": tier_name,
        "reachable_image_subsets_count": holonomy["reachable_image_subsets_count"],
        "power_set_size_avoided": holonomy["power_set_size_avoided"],
        "cascade_levels": holonomy["cascade_levels"],
    }


# ---------------------------------------------------------------------------
# Canonical 13-Monoid Benchmark Registry
# ---------------------------------------------------------------------------


def _build_regex_block_star_dfa(blocks: Sequence[str], name: str) -> DFA:
    """Construct canonical minimal DFA for (block_1 + block_2 + ...)* over {'a', 'b'}."""
    nfa: Dict[int, Dict[str, Set[int]]] = {0: {"a": set(), "b": set()}}
    nxt_id = 1
    for blk in blocks:
        cur = 0
        for idx, ch in enumerate(blk):
            if idx == len(blk) - 1:
                nfa[cur][ch].add(0)
            else:
                nid = nxt_id
                nxt_id += 1
                nfa[nid] = {"a": set(), "b": set()}
                nfa[cur][ch].add(nid)
                cur = nid

    start_set = frozenset([0])
    sub_map: Dict[FrozenSet[int], int] = {start_set: 0}
    sub_list: List[FrozenSet[int]] = [start_set]
    q: deque[FrozenSet[int]] = deque([start_set])
    while q:
        S = q.popleft()
        for ch in ("a", "b"):
            T = frozenset(ns for s in S for ns in nfa[s][ch])
            if T not in sub_map:
                sub_map[T] = len(sub_list)
                sub_list.append(T)
                q.append(T)

    n_s = len(sub_list)
    trans = {
        ch: [sub_map[frozenset(ns for s in sub_list[i] for ns in nfa[s][ch])] for i in range(n_s)]
        for ch in ("a", "b")
    }
    accepts = [i for i, S in enumerate(sub_list) if 0 in S]
    raw_dfa = DFA(
        num_states=n_s,
        alphabet=["a", "b"],
        transitions=trans,
        start_state=0,
        accept_states=accepts,
        name=name,
    )
    return minimize_dfa(raw_dfa)


def _build_dyck_2_2_dfa() -> DFA:
    stacks: List[Tuple[str, ...]] = [
        (),
        ("(",),
        ("[",),
        ("(", "("),
        ("(", "["),
        ("[", "("),
        ("[", "["),
    ]
    s_idx = {st: i for i, st in enumerate(stacks)}
    sink = len(stacks)
    alpha = ["(", ")", "[", "]"]
    trans: Dict[str, List[int]] = {c: [sink] * (sink + 1) for c in alpha}
    for st, i in s_idx.items():
        for op in ("(", "["):
            if len(st) < 2:
                trans[op][i] = s_idx[st + (op,)]
        if st and st[-1] == "(":
            trans[")"][i] = s_idx[st[:-1]]
        if st and st[-1] == "[":
            trans["]"][i] = s_idx[st[:-1]]
    return minimize_dfa(
        DFA(
            num_states=sink + 1,
            alphabet=alpha,
            transitions=trans,
            start_state=0,
            accept_states=[0],
            name="Dyck_2_2",
        )
    )


def _build_q8_cayley_dfa() -> DFA:
    """Right-regular action of Q_8 = {1,-1,i,-i,j,-j,k,-k} generated by i, j."""
    # Order: 0:1, 1:-1, 2:i, 3:-i, 4:j, 5:-j, 6:k, 7:-k
    # Right multiplication x * i:
    # 1*i=i(2), (-1)*i=-i(3), i*i=-1(1), (-i)*i=1(0), j*i=-k(7), (-j)*i=k(6), k*i=j(4), (-k)*i=-j(5)
    t_i = [2, 3, 1, 0, 7, 6, 4, 5]
    # Right multiplication x * j:
    # 1*j=j(4), (-1)*j=-j(5), i*j=k(6), (-i)*j=-k(7), j*j=-1(1), (-j)*j=1(0), k*j=-i(3), (-k)*j=i(2)
    t_j = [4, 5, 6, 7, 1, 0, 3, 2]
    return DFA(
        num_states=8,
        alphabet=["i", "j"],
        transitions={"i": t_i, "j": t_j},
        start_state=0,
        accept_states=[0],
        state_outputs=list(range(8)),
        name="Q_8",
    )


CANONICAL_MASTER_ORDER: Tuple[str, ...] = (
    "U_2",
    "D_1",
    "Dyck_2_1",
    "Dyck_2_2",
    "M_ab_bba",
    "M_ab_aabb",
    "Z_5",
    "D_4",
    "Q_8",
    "A_4",
    "T_3",
    "A_5",
    "S_5",
)


def get_canonical_dfa(name: str) -> DFA:
    """Return canonical minimal DFA / state-transducer for benchmark monoids."""
    aliases = {
        "Dyck_{2,1}": "Dyck_2_1",
        "Dyck_{2,2}": "Dyck_2_2",
        "M((ab)^*)": "D_1",
        "M((ab+bba)^*)": "M_ab_bba",
        "M((ab+aabb)^*)": "M_ab_aabb",
    }
    cname = aliases.get(name, name)

    if cname == "Z_2":
        return DFA(
            num_states=2,
            alphabet=["0", "1"],
            transitions={"0": [0, 1], "1": [1, 0]},
            start_state=0,
            accept_states=[0],
            state_outputs=[1, 0],
            name="Z_2",
        )
    if cname == "U_2":
        return DFA(
            num_states=2,
            alphabet=["a", "b"],
            transitions={"a": [0, 0], "b": [1, 1]},
            start_state=0,
            accept_states=[0],
            state_outputs=[1, 0],
            name="U_2",
        )
    if cname == "D_1":
        return DFA(
            num_states=3,
            alphabet=["a", "b"],
            transitions={"a": [1, 2, 2], "b": [2, 0, 2]},
            start_state=0,
            accept_states=[0],
            name="D_1",
        )
    if cname == "Dyck_2_1":
        return DFA(
            num_states=4,
            alphabet=["(", ")", "[", "]"],
            transitions={
                "(": [1, 3, 3, 3],
                ")": [3, 0, 3, 3],
                "[": [2, 3, 3, 3],
                "]": [3, 3, 0, 3],
            },
            start_state=0,
            accept_states=[0],
            name="Dyck_2_1",
        )
    if cname == "Dyck_2_2":
        return _build_dyck_2_2_dfa()
    if cname == "M_ab_bba":
        return _build_regex_block_star_dfa(["ab", "bba"], "M_ab_bba")
    if cname == "M_ab_aabb":
        return _build_regex_block_star_dfa(["ab", "aabb"], "M_ab_aabb")
    if cname == "Z_5":
        return DFA(
            num_states=5,
            alphabet=["g", "e"],
            transitions={"g": [1, 2, 3, 4, 0], "e": [0, 1, 2, 3, 4]},
            start_state=0,
            accept_states=[0],
            state_outputs=[0, 1, 2, 3, 4],
            name="Z_5",
        )
    if cname == "D_4":
        return DFA(
            num_states=4,
            alphabet=["r", "s"],
            transitions={"r": [1, 2, 3, 0], "s": [0, 3, 2, 1]},
            start_state=0,
            accept_states=[0],
            state_outputs=[0, 1, 2, 3],
            name="D_4",
        )
    if cname == "Q_8":
        return _build_q8_cayley_dfa()
    if cname == "A_4":
        return DFA(
            num_states=4,
            alphabet=["a", "b"],
            transitions={"a": [1, 2, 0, 3], "b": [1, 0, 3, 2]},
            start_state=0,
            accept_states=[0],
            state_outputs=[0, 1, 2, 3],
            name="A_4",
        )
    if cname == "T_3":
        return DFA(
            num_states=3,
            alphabet=["c", "s", "e"],
            transitions={"c": [1, 2, 0], "s": [1, 0, 2], "e": [0, 0, 2]},
            start_state=0,
            accept_states=[0],
            state_outputs=[0, 1, 2],
            name="T_3",
        )
    if cname == "A_5":
        return DFA(
            num_states=5,
            alphabet=["a", "b"],
            transitions={"a": [1, 2, 3, 4, 0], "b": [1, 2, 0, 3, 4]},
            start_state=0,
            accept_states=[0],
            state_outputs=[0, 1, 2, 3, 4],
            name="A_5",
        )
    if cname == "S_5":
        return DFA(
            num_states=5,
            alphabet=["c", "t"],
            transitions={"c": [1, 2, 3, 4, 0], "t": [1, 0, 2, 3, 4]},
            start_state=0,
            accept_states=[0],
            state_outputs=[0, 1, 2, 3, 4],
            name="S_5",
        )
    raise KeyError(f"Unknown canonical monoid/DFA name: {name!r}")


def get_canonical_monoid(name: str, max_monoid_size: int = 250) -> Dict[str, object]:
    dfa = get_canonical_dfa(name)
    return analyze_transformation_monoid(
        dfa.transitions, name=dfa.name, max_monoid_size=max_monoid_size
    )
