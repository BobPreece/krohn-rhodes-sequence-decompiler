"""Comprehensive Wave 1 unit tests for Tracks A-D, examples/, io_schema, and 7-subcommand CLI.

Zero floats, zero isinstance, zero third-party packages, zero formalist imports.
"""

from __future__ import annotations

import copy
import json
import pickle
from pathlib import Path
import signal
import sys
import tempfile
import unittest

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from architect.build_ledger import build_complete_ledger
from krohn_rhodes_decompiler.automata import get_canonical_dfa
from krohn_rhodes_decompiler.cli import main as cli_main
from krohn_rhodes_decompiler.decompiler import (
    audit_checkpoint_against_spec,
    decompile_sequence_model,
)
from krohn_rhodes_decompiler.exact_ring import Rat
from krohn_rhodes_decompiler.io_schema import (
    load_sequence_model_json,
    parse_sequence_model_raw_json,
)


class TestWave1TracksAndExamples(unittest.TestCase):
    def setUp(self) -> None:
        if "alarm" in signal.__dict__:
            signal.alarm(20)

    def tearDown(self) -> None:
        if "alarm" in signal.__dict__:
            signal.alarm(0)

    def test_all_18_claims_and_zero_float_json(self) -> None:
        ledger_path = build_complete_ledger()
        raw = ledger_path.read_text(encoding="utf-8")

        float_tokens = []

        def catch_float(tok: str) -> object:
            float_tokens.append(tok)
            return tok

        data = json.loads(raw, parse_float=catch_float)
        self.assertEqual(float_tokens, [], f"Float tokens found in ledger: {float_tokens}")
        claims = data["claims"]
        expected_ids = [
            "TRAP_1", "TRAP_2", "TRAP_3", "TRAP_4", "TRAP_5",
            "TRAP_6", "TRAP_7", "TRAP_8", "TRAP_9",
            "A1", "A2", "B1", "B2", "C1", "C2", "C3", "D1", "D2",
        ]
        self.assertEqual(list(claims.keys()), expected_ids)

        # Spot-check key Wave 1 invariants
        self.assertEqual(claims["A1"]["witness"]["gl2_q_finite_orders"], [1, 2, 3, 4, 6])
        self.assertEqual(claims["A1"]["witness"]["so2_q_finite_orders"], [1, 2, 4])
        self.assertEqual(
            claims["A2"]["witness"]["part_1_separable_prefix_max"]["ab_bba_star_exhaustive_len_le_9"]["mismatches"],
            0,
        )
        self.assertEqual(
            [r["monoid_size"] for r in claims["B2"]["witness"]["master_table"]],
            [3, 6, 11, 60, 26, 21, 5, 8, 8, 12, 27, 60, 120],
        )
        dims_dic3 = claims["C3"]["witness"]["dic3_hasse_witt_jump"]["dims_glz_vs_oq"]
        self.assertEqual(dims_dic3["d_O_R"], 4)
        self.assertEqual(dims_dic3["d_GL_Z"], 4)
        self.assertEqual(dims_dic3["d_O_Q_global"], 5)
        self.assertEqual(dims_dic3["d_O_Q_spin"], 6)
        self.assertEqual(dims_dic3["delta_orth_global"], 1)
        self.assertEqual(dims_dic3["delta_orth_spin"], 2)
        esc = claims["C3"]["witness"]["dic3_hasse_witt_jump"]["reducible_subdirect_escape"]
        self.assertEqual(esc["reducible_det_gram"], [3, 1])
        self.assertEqual(esc["reducible_v3_det"], 1)
        self.assertEqual(len(esc["reducible_gram_basis"]), 2)

        # CATCH-W4-02 regression: T_3 Green's eggbox (5 R, 7 L, 13 H, 3 J)
        t3_row = next(r for r in claims["B2"]["witness"]["master_table"] if r["name"] == "T_3")
        self.assertEqual(t3_row["num_r_classes"], 5)
        self.assertEqual(t3_row["num_l_classes"], 7)
        self.assertEqual(t3_row["num_h_classes"], 13)
        self.assertEqual(t3_row["num_j_classes"], 3)
        self.assertEqual(
            claims["C3"]["witness"]["binary_tetrahedral_2T"]["b4_order3_trace_set"],
            [1],
        )
        self.assertEqual(
            claims["D1"]["witness"]["cliff_table"]["fp32_prefix_stall_N"],
            16777217,
        )
        self.assertGreaterEqual(
            claims["D2"]["witness"]["tournament_summary_check"]["total_instances"],
            500,
        )

    def test_io_schema_decimal_ingestion_and_all_model_types(self) -> None:
        # Raw external JSON with decimal floats (parsed into exact Rat pairs without Python float)
        raw_dec = """
        {
          "model_type": "affine_rnn",
          "name": "external_decimal_parity_impostor",
          "alphabet": ["0", "1"],
          "h0": [1.0],
          "generators_M": {"0": [[0.8]], "1": [[-0.8]]},
          "biases_b": {"0": [0.0], "1": [-0.125]},
          "readout": {"mode": "threshold", "w": [1.0], "bias": 0.0, "strict_gt": true}
        }
        """
        spec = parse_sequence_model_raw_json(raw_dec)
        self.assertEqual(spec.generators_M["0"][0][0], Rat(4, 5))
        self.assertEqual(spec.biases_b["1"][0], Rat(-1, 8))
        aud = audit_checkpoint_against_spec(spec, get_canonical_dfa("Z_2"), snap_lll=False)
        self.assertEqual(aud["verdict"], "FALSIFIED_COUNTEREXAMPLE")
        self.assertEqual(aud["shortest_falsifier"], "1000000001")

        # UHAT, AHAT, Tropical-RASP, SeparablePrefixMax, DFA ingestion
        uhat_spec = parse_sequence_model_raw_json(
            '{"model_type":"uhat","name":"uhat_u2","alphabet":["a","b"],'
            '"tie_break":"rightmost","token_scores":{"a":1,"b":1},"token_values":{"a":1,"b":0},"empty_output":1}'
        )
        uhat_dec = decompile_sequence_model(uhat_spec)
        self.assertEqual(uhat_dec["verdict"], "CERTIFIED_EXACT")
        self.assertEqual(uhat_dec["monoid"]["monoid_size"], 3)

        ahat_spec = parse_sequence_model_raw_json(
            '{"model_type":"ahat","name":"ahat_avg","alphabet":["a","b"],'
            '"token_scores":{"a":1,"b":1},"token_values":{"a":1,"b":0}}'
        )
        self.assertEqual(ahat_spec.eval_word(["a", "b", "b"]), Rat(1, 3))

        trop_spec = parse_sequence_model_raw_json(
            '{"model_type":"tropical_rasp","name":"trop_t3","target_group":"T_3"}'
        )
        trop_dec = decompile_sequence_model(trop_spec)
        self.assertEqual(trop_dec["monoid"]["monoid_size"], 27)

        spm_spec = parse_sequence_model_raw_json(
            '{"model_type":"separable_prefix_max","name":"spm_abbba","circuit":"M_ab_bba"}'
        )
        spm_dec = decompile_sequence_model(spm_spec)
        self.assertEqual(spm_dec["monoid"]["monoid_size"], 26)

        # Regression CATCH-W2-01: raw decimal tokens in uhat (scores, values, empty_output) & labels
        uhat_dec_raw = (
            '{"model_type":"uhat","name":"uhat_decimal","alphabet":["a","b"],'
            '"tie_break":"rightmost","token_scores":{"a":1.25,"b":1.25},'
            '"token_values":{"a":1.0,"b":0.5},"empty_output":0.0}'
        )
        uhat_dec_spec = parse_sequence_model_raw_json(uhat_dec_raw)
        self.assertEqual(uhat_dec_spec.eval_word([]), 0)
        self.assertEqual(uhat_dec_spec.eval_word(["a"]), 1)
        self.assertEqual(uhat_dec_spec.eval_word(["a", "b"]), Rat(1, 2))
        uhat_dec_res = decompile_sequence_model(uhat_dec_spec)
        self.assertEqual(uhat_dec_res["verdict"], "CERTIFIED_EXACT")

        rnn_dec_labels = parse_sequence_model_raw_json(
            '{"model_type":"linear_rnn","name":"u2_dec_labels","alphabet":["a","b"],'
            '"h0":[1.0,0.0],"generators_M":{"a":[[1.0,1.0],[0.0,0.0]],"b":[[0.0,0.0],[1.0,1.0]]},'
            '"readout":{"mode":"argmax","labels":[1.0,0.0]}}'
        )
        rnn_dec_res = decompile_sequence_model(rnn_dec_labels)
        self.assertEqual(rnn_dec_res["verdict"], "CERTIFIED_EXACT")
        self.assertEqual(rnn_dec_res["monoid"]["monoid_size"], 3)

        # Regression CATCH-W2-02: copy.copy, copy.deepcopy, and pickle on immutable Rat
        r_orig = Rat(-3, 7)
        self.assertEqual(copy.copy(r_orig), r_orig)
        nested = {"vec": [Rat(3, 5), Rat(-4, 5)]}
        self.assertEqual(copy.deepcopy(nested), nested)
        self.assertEqual(pickle.loads(pickle.dumps(r_orig)), r_orig)

        dfa_spec = parse_sequence_model_raw_json(
            '{"model_type":"dfa","name":"q8_dfa","canonical_name":"Q_8"}'
        )
        dfa_dec = decompile_sequence_model(dfa_spec)
        self.assertEqual(dfa_dec["monoid"]["monoid_size"], 8)

    def test_all_examples_on_disk(self) -> None:
        ex_dir = Path(_PROJECT_ROOT) / "examples"
        required_files = [
            "u2_flipflop.json",
            "dyck2_depth2.json",
            "d4_householder.json",
            "q8_householder.json",
            "a5_sl4z_cartan.json",
            "a5_cartan_model.json",
            "dic3_o6q_hasse_witt.json",
            "s5_noisy_parasitic_wb.json",
            "noisy_s5_wb_parasitic.json",
            "parity_recency_impostor.json",
        ]
        for fname in required_files:
            fpath = ex_dir / fname
            self.assertTrue(fpath.exists(), f"Missing example file: {fpath}")
            # Zero-float JSON check on disk
            ftoks = []
            json.loads(fpath.read_text(encoding="utf-8"), parse_float=ftoks.append)
            self.assertEqual(ftoks, [], f"Float token in {fpath}: {ftoks}")

        # Verify exact decompilation / bisimulation across examples
        for fname, spec_name, exp_m_size in [
            ("u2_flipflop.json", "U_2", 3),
            ("dyck2_depth2.json", "Dyck_2_2", 60),
            ("d4_householder.json", "D_4", 8),
            ("q8_householder.json", "Q_8", 8),
            ("a5_sl4z_cartan.json", "A_5", 60),
        ]:
            mspec = load_sequence_model_json(ex_dir / fname)
            res = audit_checkpoint_against_spec(mspec, get_canonical_dfa(spec_name), snap_lll=False)
            self.assertEqual(res["verdict"], "CERTIFIED_EXACT", f"Failed on {fname}: {res}")
            self.assertEqual(res["monoid_size"], exp_m_size)

        # Dic_3 O(6, Q) model decompiles to exact 12-element group
        dic3_res = decompile_sequence_model(load_sequence_model_json(ex_dir / "dic3_o6q_hasse_witt.json"))
        self.assertEqual(dic3_res["verdict"], "CERTIFIED_EXACT")
        self.assertEqual(dic3_res["monoid"]["monoid_size"], 12)

        # Noisy S_5 with parasitic W_b falsifies unstripped and certifies with strip_wb=True
        s5_spec = load_sequence_model_json(ex_dir / "noisy_s5_wb_parasitic.json")
        unstripped = audit_checkpoint_against_spec(s5_spec, get_canonical_dfa("S_5"), strip_wb=False, snap_lll=True)
        self.assertEqual(unstripped["verdict"], "FALSIFIED_COUNTEREXAMPLE")
        stripped = audit_checkpoint_against_spec(s5_spec, get_canonical_dfa("S_5"), strip_wb=True, snap_lll=True)
        self.assertEqual(stripped["verdict"], "CERTIFIED_EXACT")
        self.assertEqual(stripped["monoid_size"], 120)

    def test_cli_subcommands(self) -> None:
        root = Path(_PROJECT_ROOT)
        with tempfile.TemporaryDirectory() as tmpdir:
            out_py = Path(tmpdir) / "a5_transducer.py"
            rc1 = cli_main([
                "decompile",
                "--input", str(root / "examples" / "a5_cartan_model.json"),
                "--output-py", str(out_py),
            ])
            self.assertEqual(rc1, 0)
            self.assertTrue(out_py.exists())
            ns = {}
            exec(out_py.read_text(encoding="utf-8"), ns)
            self.assertEqual(ns["SYNTACTIC_MONOID_SIZE"], 60)

            rc2 = cli_main([
                "audit-checkpoint",
                "--input", str(root / "examples" / "noisy_s5_wb_parasitic.json"),
                "--spec", "S_5",
                "--strip-wb",
            ])
            self.assertEqual(rc2, 0)

            rc3 = cli_main(["classify-monoid", "--monoid", "T_3"])
            self.assertEqual(rc3, 0)

            rc4 = cli_main(["audit-float-cliffs"])
            self.assertEqual(rc4, 0)

            tmp_ledger = Path(tmpdir) / "traps_ledger.json"
            rc5 = cli_main(["audit-traps", "--output", str(tmp_ledger)])
            self.assertEqual(rc5, 0)
            self.assertTrue(tmp_ledger.exists())

            tmp_tourn = Path(tmpdir) / "tournament_summary.json"
            rc6 = cli_main(["tournament", "--output", str(tmp_tourn)])
            self.assertEqual(rc6, 0)
            self.assertTrue(tmp_tourn.exists())

            tmp_plots = Path(tmpdir) / "plots"
            rc7 = cli_main(["render-atlas", "--output-dir", str(tmp_plots)])
            self.assertEqual(rc7, 0)
            self.assertEqual(len(list(tmp_plots.glob("*.svg"))), 10)


if __name__ == "__main__":
    unittest.main()
