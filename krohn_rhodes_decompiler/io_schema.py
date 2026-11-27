"""Zero-Float External JSON/PyTorch Sequence Model Ingestion & Schema Normalization.

Parses external JSON checkpoints via json.loads(raw, parse_float=parse_decimal_to_rat_pair)
so raw decimal/scientific-notation floats in user exports are converted directly into
exact reduced (num, den) rational pairs without ever instantiating a Python float.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple, Union

from .automata import DFA, get_canonical_dfa
from .exact_ring import (
    RAT_ZERO,
    Rat,
    parse_decimal_to_rat_pair,
    to_exact_int,
    to_int_or_rat,
    to_rat,
)
from .linalg import (
    eye_rat,
    householder_reflection,
    mat_mul,
    mat_vec_mul,
    metric_householder_reflection,
    to_rat_mat,
    to_rat_vec,
    vec_add,
    vec_dot,
    vec_sub,
)
from .primitives import (
    ahat_step,
    eval_nope_crasp_dyck_2_1,
    eval_nope_crasp_dyck_2_2,
    eval_separable_prefix_max_ab_bba,
    eval_separable_prefix_max_u2,
    eval_tropical_solvable_circuit,
    uhat_step,
)

SUPPORTED_MODEL_TYPES: Tuple[str, ...] = (
    "linear_rnn",
    "affine_rnn",
    "householder_rnn",
    "deltaproduct",
    "uhat",
    "ahat",
    "nope_crasp",
    "separable_prefix_max",
    "tropical_rasp",
    "dfa",
)


def _coerce_scalar(val: object) -> Rat:
    if type(val) is Rat:
        return val
    if type(val) is int:
        return Rat(val, 1)
    if type(val) is str:
        n, d = parse_decimal_to_rat_pair(val)
        return Rat(n, d)
    if type(val) is tuple or type(val) is list:
        seq = val  # type: ignore[assignment]
        if len(seq) == 2 and type(seq[0]) is int and type(seq[1]) is int:
            return Rat(seq[0], seq[1])
    raise ValueError(f"Cannot coerce scalar value {val!r} to Rat")


def _coerce_vec(vec: Sequence[object]) -> List[Rat]:
    return [_coerce_scalar(x) for x in vec]


def _coerce_mat(mat: Sequence[Sequence[object]]) -> List[List[Rat]]:
    return [[_coerce_scalar(x) for x in row] for row in mat]


class SequenceModelSpec:
    """Normalized exact-Q representation of an ingested sequence circuit or RNN."""

    def __init__(
        self,
        model_type: str,
        name: str,
        alphabet: Sequence[str],
        raw_dict: Dict[str, object],
        dim: int = 0,
        h0: Optional[List[Rat]] = None,
        generators_M: Optional[Dict[str, List[List[Rat]]]] = None,
        biases_b: Optional[Dict[str, List[Rat]]] = None,
        metric_G: Optional[List[List[Rat]]] = None,
        readout: Optional[Dict[str, object]] = None,
        dfa: Optional[DFA] = None,
    ) -> None:
        if model_type not in SUPPORTED_MODEL_TYPES:
            raise ValueError(f"Unsupported model_type: {model_type!r}")
        self.model_type = model_type
        self.name = name
        self.alphabet = list(alphabet)
        self.raw_dict = raw_dict
        self.dim = dim
        self.h0 = h0 if h0 is not None else []
        self.generators_M = generators_M if generators_M is not None else {}
        self.biases_b = biases_b if biases_b is not None else {}
        self.metric_G = metric_G
        self.readout = readout if readout is not None else {"mode": "state_id"}
        self.dfa = dfa

    def is_recurrent_matrix_model(self) -> bool:
        return self.model_type in ("linear_rnn", "affine_rnn", "householder_rnn", "deltaproduct")

    def has_nonzero_bias(self) -> bool:
        for bvec in self.biases_b.values():
            if any(x.num != 0 for x in bvec):
                return True
        return False

    def with_stripped_wb(self) -> "SequenceModelSpec":
        zero_b = {sym: [RAT_ZERO for _ in range(self.dim)] for sym in self.alphabet}
        return SequenceModelSpec(
            model_type=self.model_type,
            name=self.name,
            alphabet=self.alphabet,
            raw_dict=self.raw_dict,
            dim=self.dim,
            h0=list(self.h0),
            generators_M={k: [list(r) for r in m] for k, m in self.generators_M.items()},
            biases_b=zero_b,
            metric_G=[list(r) for r in self.metric_G] if self.metric_G is not None else None,
            readout=dict(self.readout),
            dfa=self.dfa,
        )

    def step_hidden(self, h: Sequence[Rat], sym: str) -> List[Rat]:
        m = self.generators_M[sym]
        mh = mat_vec_mul(m, h)
        b = self.biases_b.get(sym)
        if b is not None:
            return vec_add(mh, b)
        return mh

    def eval_readout_from_hidden(self, h: Sequence[Rat]) -> Union[int, Rat]:
        mode = str(self.readout.get("mode", "argmax"))
        if mode == "argmax":
            C_raw = self.readout.get("C")
            vals = mat_vec_mul(_coerce_mat(C_raw), h) if C_raw is not None else list(h)  # type: ignore[arg-type]
            cb_raw = self.readout.get("bias_vec")
            if cb_raw is not None:
                vals = vec_add(vals, _coerce_vec(cb_raw))  # type: ignore[arg-type]
            best_idx = 0
            best_val = vals[0]
            for idx in range(1, len(vals)):
                if vals[idx] > best_val:
                    best_val = vals[idx]
                    best_idx = idx
            out_labels = self.readout.get("labels")
            if type(out_labels) is list or type(out_labels) is tuple:
                return to_int_or_rat(out_labels[best_idx])
            return best_idx

        if mode == "threshold":
            w_vec = _coerce_vec(self.readout["w"])  # type: ignore[arg-type]
            bias = _coerce_scalar(self.readout.get("bias", 0))
            strict = bool(self.readout.get("strict_gt", True))
            val = vec_dot(w_vec, h) + bias
            if strict:
                return 1 if val > RAT_ZERO else 0
            return 1 if val >= RAT_ZERO else 0

        if mode == "nearest_prototype":
            protos = [_coerce_vec(p) for p in self.readout["prototypes"]]  # type: ignore[index]
            G = _coerce_mat(self.readout["G"]) if "G" in self.readout else eye_rat(len(h))  # type: ignore[arg-type]
            best_idx = 0
            diff0 = vec_sub(h, protos[0])
            best_dist = vec_dot(diff0, mat_vec_mul(G, diff0))
            for idx in range(1, len(protos)):
                diff = vec_sub(h, protos[idx])
                dist = vec_dot(diff, mat_vec_mul(G, diff))
                if dist < best_dist:
                    best_dist = dist
                    best_idx = idx
            return best_idx

        if mode == "exact_vector_match":
            target = _coerce_vec(self.readout["target"])  # type: ignore[arg-type]
            return 1 if list(h) == target else 0

        # Default fallback: argmax on non-empty h
        if h:
            best_idx = 0
            for idx in range(1, len(h)):
                if h[idx] > h[best_idx]:
                    best_idx = idx
            return best_idx
        return 0

    def eval_word(self, word: Sequence[str]) -> Union[int, Rat]:
        if self.is_recurrent_matrix_model():
            h = list(self.h0)
            for sym in word:
                h = self.step_hidden(h, sym)
            return self.eval_readout_from_hidden(h)

        if self.model_type == "dfa" and self.dfa is not None:
            return self.dfa.eval_output(word)

        if self.model_type == "nope_crasp":
            circuit = str(self.raw_dict.get("circuit", "Dyck_2_2"))
            if circuit in ("Dyck_2_1", "Dyck_{2,1}"):
                return 1 if eval_nope_crasp_dyck_2_1(word) else 0
            if circuit in ("Dyck_2_2", "Dyck_{2,2}"):
                return 1 if bool(eval_nope_crasp_dyck_2_2(word)["accepted"]) else 0
            raise ValueError(f"Unsupported nope_crasp circuit: {circuit!r}")

        if self.model_type == "separable_prefix_max":
            circuit = str(self.raw_dict.get("circuit", "U_2"))
            w_str = "".join(word)
            if circuit == "U_2":
                return int(eval_separable_prefix_max_u2(w_str)["pred_ends_a"])  # type: ignore[arg-type]
            if circuit in ("M_ab_bba", "ab_bba_star"):
                return 1 if eval_separable_prefix_max_ab_bba(w_str) else 0
            raise ValueError(f"Unsupported separable_prefix_max circuit: {circuit!r}")

        if self.model_type == "tropical_rasp":
            target = str(self.raw_dict.get("target_group", "T_3"))
            return eval_tropical_solvable_circuit(target, word)

        if self.model_type == "uhat":
            tie = str(self.raw_dict.get("tie_break", "rightmost"))
            tok_scores = {
                k: _coerce_scalar(v) for k, v in self.raw_dict.get("token_scores", {}).items()  # type: ignore[union-attr]
            }
            tok_vals = {
                k: _coerce_scalar(v) for k, v in self.raw_dict.get("token_values", {}).items()  # type: ignore[union-attr]
            }
            if not word:
                return to_int_or_rat(self.raw_dict.get("empty_output", 0))
            scores = [tok_scores.get(s, RAT_ZERO) for s in word]
            vals = [tok_vals.get(s, RAT_ZERO) for s in word]
            res = uhat_step(scores, vals, tie_break=tie)
            return res.num if res.den == 1 else res

        if self.model_type == "ahat":
            tok_scores = {
                k: _coerce_scalar(v) for k, v in self.raw_dict.get("token_scores", {}).items()  # type: ignore[union-attr]
            }
            tok_vals = {
                k: _coerce_scalar(v) for k, v in self.raw_dict.get("token_values", {}).items()  # type: ignore[union-attr]
            }
            if not word:
                return RAT_ZERO
            scores = [tok_scores.get(s, RAT_ZERO) for s in word]
            vals = [tok_vals.get(s, RAT_ZERO) for s in word]
            return ahat_step(scores, vals)

        raise ValueError(f"Unsupported evaluation for {self.model_type!r}")


def parse_sequence_model_raw_json(raw: str) -> SequenceModelSpec:
    """Parse raw JSON string with zero-float decimal interception into SequenceModelSpec."""
    data = json.loads(raw, parse_float=parse_decimal_to_rat_pair)
    if type(data) is not dict:
        raise ValueError("Top-level sequence model JSON must be an object")

    mtype = str(data.get("model_type", "linear_rnn"))
    name = str(data.get("name", mtype))
    alphabet = [str(s) for s in data.get("alphabet", [])]

    if mtype in ("linear_rnn", "affine_rnn"):
        gens_raw = data["generators_M"]
        gens_M = {str(k): _coerce_mat(v) for k, v in gens_raw.items()}  # type: ignore[union-attr]
        if not alphabet:
            alphabet = list(gens_M.keys())
        dim = len(gens_M[alphabet[0]])
        h0 = _coerce_vec(data["h0"]) if "h0" in data else [Rat(1 if i == 0 else 0, 1) for i in range(dim)]  # type: ignore[arg-type]
        raw_b = data.get("biases_b") or data.get("parasitic_wb") or data.get("W_b") or {}
        biases_b = {
            sym: (_coerce_vec(raw_b[sym]) if sym in raw_b else [RAT_ZERO for _ in range(dim)])  # type: ignore[index]
            for sym in alphabet
        }
        G = _coerce_mat(data["metric_G"]) if "metric_G" in data else None  # type: ignore[arg-type]
        readout = dict(data.get("readout", {"mode": "argmax"}))  # type: ignore[arg-type]
        return SequenceModelSpec(
            model_type=mtype,
            name=name,
            alphabet=alphabet,
            raw_dict=data,
            dim=dim,
            h0=h0,
            generators_M=gens_M,
            biases_b=biases_b,
            metric_G=G,
            readout=readout,
        )

    if mtype in ("householder_rnn", "deltaproduct"):
        norms_raw = data["generator_normals"]
        if not alphabet:
            alphabet = [str(k) for k in norms_raw.keys()]  # type: ignore[union-attr]
        dim = to_exact_int(data["dim"]) if "dim" in data else len(next(iter(norms_raw.values()))[0])  # type: ignore[union-attr]
        G = _coerce_mat(data["metric_G"]) if "metric_G" in data else None  # type: ignore[arg-type]
        gens_M: Dict[str, List[List[Rat]]] = {}
        for sym in alphabet:
            u_list = [_coerce_vec(u) for u in norms_raw[sym]]  # type: ignore[index]
            prod = eye_rat(dim)
            for u in u_list:
                refl = (
                    metric_householder_reflection(u, G)
                    if G is not None
                    else householder_reflection(u)
                )
                prod = mat_mul(prod, refl)
            gens_M[sym] = prod
        h0 = _coerce_vec(data["h0"]) if "h0" in data else [Rat(1 if i == 0 else 0, 1) for i in range(dim)]  # type: ignore[arg-type]
        raw_b = data.get("biases_b") or data.get("parasitic_wb") or data.get("W_b") or {}
        biases_b = {
            sym: (_coerce_vec(raw_b[sym]) if sym in raw_b else [RAT_ZERO for _ in range(dim)])  # type: ignore[index]
            for sym in alphabet
        }
        readout = dict(data.get("readout", {"mode": "argmax"}))  # type: ignore[arg-type]
        return SequenceModelSpec(
            model_type=mtype,
            name=name,
            alphabet=alphabet,
            raw_dict=data,
            dim=dim,
            h0=h0,
            generators_M=gens_M,
            biases_b=biases_b,
            metric_G=G,
            readout=readout,
        )

    if mtype == "dfa":
        if "canonical_name" in data and "transitions" not in data:
            dfa = get_canonical_dfa(str(data["canonical_name"]))
        else:
            dfa = DFA(
                num_states=to_exact_int(data["num_states"]),
                alphabet=alphabet,
                transitions=data["transitions"],  # type: ignore[arg-type]
                start_state=to_exact_int(data.get("start_state", 0)),
                accept_states=data.get("accept_states"),  # type: ignore[arg-type]
                state_outputs=data.get("state_outputs"),  # type: ignore[arg-type]
                name=name,
            )
        return SequenceModelSpec(
            model_type="dfa",
            name=name,
            alphabet=dfa.alphabet,
            raw_dict=data,
            dfa=dfa,
        )

    if mtype in ("nope_crasp", "separable_prefix_max", "tropical_rasp", "uhat", "ahat"):
        if not alphabet:
            if mtype == "nope_crasp":
                alphabet = ["(", ")", "[", "]"]
            elif mtype == "separable_prefix_max":
                alphabet = ["a", "b"]
            elif mtype == "tropical_rasp":
                tname = str(data.get("target_group", "T_3"))
                alphabet = get_canonical_dfa(tname).alphabet
            else:
                alphabet = ["a", "b"]
        return SequenceModelSpec(
            model_type=mtype,
            name=name,
            alphabet=alphabet,
            raw_dict=data,
        )

    raise ValueError(f"Unknown model_type: {mtype!r}")


def load_sequence_model_json(path: Union[str, Path]) -> SequenceModelSpec:
    p = Path(path)
    raw = p.read_text(encoding="utf-8")
    return parse_sequence_model_raw_json(raw)
