"""Master Zero-Trust End-to-End Verification Harness (`verify_all.py`).

Executes all 8 constitutional verification gates in sequence:
1. Gate 1: Repo-Wide Zero-Float / Stdlib / Anti-Spoof AST, JSON & SVG Firewall
2. Gate 2: 10-SVG Pure-Integer 1400x900 Geometry & Zero-Overlap Audit
3. Gate 3: Epistemic Separation of Powers AST Check on `formalist/`
4. Gate 4: Constructive 18-Claim Ledger & Independent Zero-Trust Proof Kernel
5. Gate 5: Adversarial Tamper Rejection Suite (`formalist/proof_pack.py`)
6. Gate 6: Red-Team Adversarial Torture Suite (`inquisitor/torture_suite.py`)
7. Gate 7: Wave 0/1 Unit Tests, 7-Subcommand CLI & 520-Instance Tournament Audit
8. Gate 8: Clean-Room `/tmp` Standalone Execution & Zero-Disk-Write Check

Constitutional guarantees:
- 100% Python 3.9+ stdlib + local repo modules (`python3 -I verify_all.py` safe).
- ZERO float/complex literals, calls, or annotations; ZERO `isinstance` calls.
- `signal.alarm(20)` armed per stage and cleared on completion.
"""

import argparse
import ast
from dataclasses import dataclass
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from typing import Callable, FrozenSet, List, Optional, Sequence, Set, Tuple

_REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from formalist.cert_kernel import loads_ledger_json, verify_ledger_file
from inquisitor.ast_scanner import run_self_test as run_ast_self_test, scan_directory
from inquisitor.svg_auditor import audit_svg_directory, run_self_test as run_svg_self_test
from inquisitor.torture_suite import ALL_PROBES, run_torture_suite

STAGE_ALARM_SECONDS = 20

EXPECTED_CLAIM_IDS: Tuple[str, ...] = (
    "TRAP_1",
    "TRAP_2",
    "TRAP_3",
    "TRAP_4",
    "TRAP_5",
    "TRAP_6",
    "TRAP_7",
    "TRAP_8",
    "TRAP_9",
    "A1",
    "A2",
    "B1",
    "B2",
    "C1",
    "C2",
    "C3",
    "D1",
    "D2",
)

EXPECTED_SVG_FILENAMES: Tuple[str, ...] = (
    "fig01_six_tier_krohn_rhodes_hierarchy.svg",
    "fig02_ahat_lcm_swell_vs_tropical_rasp_ivp.svg",
    "fig03_three_tier_staircase_and_hasse_witt_dic3.svg",
    "fig04_cartan_dieudonne_q8_d4_and_2t_hurwitz.svg",
    "fig05_singular_semigroup_hnf_lattice_conjugation.svg",
    "fig06_greens_eggbox_and_holonomy_cascades.svg",
    "fig07_bf16_horizon_cliffs_and_a5_voronoi_exit.svg",
    "fig08_parasitic_wb_attractor_and_recency_falsifier.svg",
    "fig09_lll_snapping_and_mortality_budget_guards.svg",
    "fig10_grand_sequence_tournament_scorecard.svg",
)

FORBIDDEN_IN_FORMALIST: FrozenSet[str] = frozenset({
    "krohn_rhodes_decompiler",
    "architect",
    "simulator",
})

FORBIDDEN_IN_STANDALONE: FrozenSet[str] = frozenset({
    "krohn_rhodes_decompiler",
    "architect",
    "formalist",
    "simulator",
    "inquisitor",
    "tests",
    "verify_all",
})


def _arm_stage_alarm(seconds: int = STAGE_ALARM_SECONDS) -> None:
    if hasattr(signal, "SIGALRM"):
        signal.alarm(seconds)


def _disarm_stage_alarm() -> None:
    if hasattr(signal, "SIGALRM"):
        signal.alarm(0)


@dataclass(frozen=True)
class GateResult:
    gate_num: int
    name: str
    passed: bool
    elapsed_ms: int
    summary: str


def _scan_file_forbidden_imports(py_path: str, forbidden_roots: FrozenSet[str]) -> List[str]:
    with open(py_path, "r", encoding="utf-8") as handle:
        src = handle.read()
    tree = ast.parse(src, filename=py_path)
    bad: List[str] = []
    for node in ast.walk(tree):
        nt = type(node)
        if nt is ast.Import:
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top in forbidden_roots:
                    bad.append(f"{py_path}:{node.lineno}: import {alias.name}")
        elif nt is ast.ImportFrom:
            if node.level > 1:
                bad.append(f"{py_path}:{node.lineno}: parent relative import level={node.level}")
            elif node.level == 0 and node.module:
                top = node.module.split(".")[0]
                if top in forbidden_roots:
                    bad.append(f"{py_path}:{node.lineno}: from {node.module} import ...")
    return bad


# ---------------------------------------------------------------------------
# Gate Implementations (1 .. 8)
# ---------------------------------------------------------------------------


def gate_1_ast_json_svg_firewall() -> str:
    ok_self, self_logs = run_ast_self_test()
    _arm_stage_alarm(STAGE_ALARM_SECONDS)
    if not ok_self:
        raise RuntimeError("ast_scanner --self-test failed")

    report = scan_directory(_REPO_ROOT)
    _arm_stage_alarm(STAGE_ALARM_SECONDS)
    if not report.ok:
        details = "; ".join(v.format_line() for v in report.violations[:5])
        raise RuntimeError(
            f"ast_scanner found {len(report.violations)} violation(s): {details}"
        )
    if report.scanned_py < 30 or report.scanned_json < 12 or report.scanned_svg < 10:
        raise RuntimeError(
            f"Unexpectedly low file count scanned: py={report.scanned_py}, "
            f"json={report.scanned_json}, svg={report.scanned_svg}"
        )
    return (
        f"0 violations ({report.scanned_py} .py, {report.scanned_json} .json, "
        f"{report.scanned_svg} .svg; {len(self_logs)} self-tests)"
    )


def gate_2_svg_geometry_and_overlap_audit() -> str:
    ok_self, self_logs = run_svg_self_test()
    _arm_stage_alarm(STAGE_ALARM_SECONDS)
    if not ok_self:
        raise RuntimeError("svg_auditor --self-test failed")

    plots_dir = os.path.join(_REPO_ROOT, "plots")
    ok_dir, results, errors = audit_svg_directory(plots_dir, require_count=10)
    _arm_stage_alarm(STAGE_ALARM_SECONDS)
    if not ok_dir:
        raise RuntimeError(f"svg_auditor failed on plots/: {errors[:3]}")

    present_names = tuple(sorted(os.path.basename(r.file_path) for r in results))
    if present_names != EXPECTED_SVG_FILENAMES:
        raise RuntimeError(f"SVG filenames mismatch SPEC.md: got {present_names}")

    tot_texts = sum(r.text_count for r in results)
    tot_geoms = sum(r.geom_count for r in results)
    return (
        f"10/10 1400x900 SVGs passed (texts={tot_texts}, geoms={tot_geoms}, "
        f"OOB=0, overlaps=0; {len(self_logs)} self-tests)"
    )


def gate_3_epistemic_separation_check() -> str:
    formalist_dir = os.path.join(_REPO_ROOT, "formalist")
    checked_files: List[str] = []
    violations: List[str] = []
    for fname in sorted(os.listdir(formalist_dir)):
        if fname.endswith(".py"):
            fpath = os.path.join(formalist_dir, fname)
            checked_files.append(fname)
            violations.extend(_scan_file_forbidden_imports(fpath, FORBIDDEN_IN_FORMALIST))

    if violations:
        raise RuntimeError(f"Epistemic separation violated in formalist/: {violations}")
    if "cert_kernel.py" not in checked_files or "proof_pack.py" not in checked_files:
        raise RuntimeError(f"Missing formalist kernel modules: found {checked_files}")

    for doc_name in ("PROOF_DOSSIER.md", "FAILURE_LOG.md", "SPEC.md", "SCHEMA_CONTRACT.md"):
        doc_path = os.path.join(_REPO_ROOT, doc_name)
        if not os.path.isfile(doc_path) or os.path.getsize(doc_path) == 0:
            raise RuntimeError(f"Missing or empty required dossier/log file: {doc_name}")

    return f"0 cross-imports in formalist/ ({', '.join(checked_files)}); dossiers present"


def gate_4_constructive_ledger_and_cert_kernel() -> str:
    ledger_path = os.path.join(_REPO_ROOT, "artifacts", "theorem_ledger.json")
    with open(ledger_path, "r", encoding="utf-8") as handle:
        raw = handle.read()
    parsed = loads_ledger_json(raw)
    claims = parsed.get("claims", {})
    if type(claims) is not dict:
        raise RuntimeError("theorem_ledger.json claims must be a dict")

    missing = [cid for cid in EXPECTED_CLAIM_IDS if cid not in claims]
    if missing or len(claims) != len(EXPECTED_CLAIM_IDS):
        raise RuntimeError(
            f"Ledger claim set mismatch: missing={missing}, count={len(claims)}"
        )

    verified_ids = verify_ledger_file(ledger_path)
    _arm_stage_alarm(STAGE_ALARM_SECONDS)
    if set(verified_ids) != set(EXPECTED_CLAIM_IDS):
        raise RuntimeError(f"cert_kernel verified {verified_ids}, expected {EXPECTED_CLAIM_IDS}")
    return f"{len(verified_ids)}/{len(EXPECTED_CLAIM_IDS)} claims independently certified by cert_kernel"


_PROOF_PACK_RE = re.compile(
    r"\[PROOF_PACK PASS\]\s+18/18\s+valid claims certified;\s+(\d+)/(\d+)\s+adversarial tamper attacks rejected"
)


def gate_5_tamper_rejection_proof_pack() -> str:
    proof_pack_path = os.path.join(_REPO_ROOT, "formalist", "proof_pack.py")
    proc = subprocess.run(
        [sys.executable, "-I", proof_pack_path],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=STAGE_ALARM_SECONDS,
        check=True,
    )
    out = proc.stdout.strip()
    match = _PROOF_PACK_RE.search(out)
    if match is None:
        raise RuntimeError(f"Unexpected proof_pack output: {out!r}")
    rej_got = int(match.group(1))
    rej_tot = int(match.group(2))
    if rej_got != rej_tot or rej_tot < 44:
        raise RuntimeError(f"Incomplete proof_pack tamper coverage: {rej_got}/{rej_tot}")
    return f"18/18 golden claims accepted; {rej_got}/{rej_tot} adversarial tamper attacks rejected"


def gate_6_red_team_torture_suite() -> str:
    all_ok, outcomes = run_torture_suite()
    _arm_stage_alarm(STAGE_ALARM_SECONDS)
    passed_cnt = sum(1 for o in outcomes if o.passed)
    if not all_ok or len(outcomes) < 34:
        failed_msgs = [f"{o.probe_id}: {o.detail}" for o in outcomes if not o.passed]
        raise RuntimeError(
            f"torture_suite failed ({passed_cnt}/{len(outcomes)}): {failed_msgs}"
        )
    return f"{passed_cnt}/{len(outcomes)} red-team adversarial probes passed (0 defects)"


def gate_7_unit_tests_cli_and_tournament() -> str:
    test_files = (
        os.path.join(_REPO_ROOT, "tests", "test_wave0_exact_linalg.py"),
        os.path.join(_REPO_ROOT, "tests", "test_wave1_tracks_and_cli.py"),
    )
    for tpath in test_files:
        _arm_stage_alarm(STAGE_ALARM_SECONDS)
        subprocess.run(
            [sys.executable, "-I", tpath],
            cwd=_REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=STAGE_ALARM_SECONDS,
            check=True,
        )

    _arm_stage_alarm(STAGE_ALARM_SECONDS)
    tourn_path = os.path.join(_REPO_ROOT, "artifacts", "grand_tournament_summary.json")
    with open(tourn_path, "r", encoding="utf-8") as handle:
        tourn_raw = handle.read()
    tsum = loads_ledger_json(tourn_raw)
    tot = int(tsum["total_instances"])  # type: ignore[arg-type]
    ce = int(tsum["certified_exact_count"])  # type: ignore[arg-type]
    fc = int(tsum["falsified_counterexample_count"])  # type: ignore[arg-type]
    ob = int(tsum["open_budget_exceeded_count"])  # type: ignore[arg-type]
    if (
        tsum.get("seed") != 20261126
        or tot < 500
        or (ce + fc + ob) != tot
        or tsum.get("all_certificates_verified") is not True
    ):
        raise RuntimeError(f"Tournament artifact audit failed: {tsum}")

    return f"Wave 0/1 tests & 7 CLI cmds OK; tournament {tot}/{tot} verified (CE={ce}, FC={fc}, OB={ob})"


def gate_8_clean_room_tmp_standalone() -> str:
    standalone_name = "standalone_krohn_rhodes_decompiler.py"
    standalone_src = os.path.join(_REPO_ROOT, standalone_name)
    if not os.path.isfile(standalone_src):
        raise RuntimeError(f"Missing standalone script: {standalone_src}")

    bad_imports = _scan_file_forbidden_imports(standalone_src, FORBIDDEN_IN_STANDALONE)
    if bad_imports:
        raise RuntimeError(
            f"Standalone script contains workspace imports (not self-contained): {bad_imports}"
        )

    with tempfile.TemporaryDirectory() as tmpdir:
        dst_path = os.path.join(tmpdir, standalone_name)
        shutil.copyfile(standalone_src, dst_path)
        _arm_stage_alarm(25)
        proc = subprocess.run(
            [sys.executable, "-I", dst_path],
            cwd=tmpdir,
            capture_output=True,
            text=True,
            timeout=25,
            check=True,
        )
        _arm_stage_alarm(STAGE_ALARM_SECONDS)
        dir_entries = os.listdir(tmpdir)
        if dir_entries != [standalone_name]:
            raise RuntimeError(
                f"Standalone clean-room check wrote unexpected files in /tmp: {dir_entries}"
            )
        out_lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
        tail_msg = out_lines[-1] if out_lines else "exit 0"

    return f"Clean-room /tmp execution OK (0 disk writes; {tail_msg[:68]})"


def run_all_gates(skip_standalone: bool = False) -> Tuple[bool, List[GateResult], int]:
    gates: List[Tuple[int, str, Callable[[], str]]] = [
        (1, "AST / JSON / SVG Zero-Float Firewall", gate_1_ast_json_svg_firewall),
        (2, "10-SVG Integer Geometry & Overlap Audit", gate_2_svg_geometry_and_overlap_audit),
        (3, "Epistemic Separation Check (formalist/)", gate_3_epistemic_separation_check),
        (4, "18-Claim Ledger & Independent Cert Kernel", gate_4_constructive_ledger_and_cert_kernel),
        (5, "Adversarial Tamper Rejection Proof Pack", gate_5_tamper_rejection_proof_pack),
        (6, f"{len(ALL_PROBES)}-Probe Red-Team Torture Suite", gate_6_red_team_torture_suite),
        (7, "Unit Suites, 7-CLI & 520-Tournament Audit", gate_7_unit_tests_cli_and_tournament),
    ]
    if not skip_standalone:
        gates.append(
            (8, "Clean-Room /tmp Standalone Verification", gate_8_clean_room_tmp_standalone)
        )

    results: List[GateResult] = []
    suite_t0 = time.perf_counter_ns()
    for gate_num, gate_name, gate_fn in gates:
        g_t0 = time.perf_counter_ns()
        _arm_stage_alarm(STAGE_ALARM_SECONDS)
        try:
            summary = gate_fn()
            elapsed_ms = (time.perf_counter_ns() - g_t0) // 1000000
            results.append(
                GateResult(
                    gate_num=gate_num,
                    name=gate_name,
                    passed=True,
                    elapsed_ms=elapsed_ms,
                    summary=summary,
                )
            )
        except Exception as exc:
            elapsed_ms = (time.perf_counter_ns() - g_t0) // 1000000
            results.append(
                GateResult(
                    gate_num=gate_num,
                    name=gate_name,
                    passed=False,
                    elapsed_ms=elapsed_ms,
                    summary=f"{type(exc).__name__}: {exc}",
                )
            )
            _disarm_stage_alarm()
            total_ms = (time.perf_counter_ns() - suite_t0) // 1000000
            return False, results, total_ms
        finally:
            _disarm_stage_alarm()

    total_ms = (time.perf_counter_ns() - suite_t0) // 1000000
    return True, results, total_ms


def _print_gate_table(results: Sequence[GateResult], total_ms: int, all_ok: bool) -> None:
    sep = "=" * 116
    print(sep)
    print(
        f"{'GATE':<6} | {'STATUS':<6} | {'TIME (ms)':>9} | {'GATE NAME':<41} | SUMMARY"
    )
    print("-" * 116)
    for res in results:
        st = "PASS" if res.passed else "FAIL"
        print(
            f"G{res.gate_num:<5} | {st:<6} | {res.elapsed_ms:>9} | {res.name:<41} | {res.summary}"
        )
    print(sep)
    verdict_banner = "VERIFY_ALL PASSED" if all_ok else "VERIFY_ALL FAILED"
    passed_cnt = sum(1 for r in results if r.passed)
    print(
        f"{verdict_banner}: {passed_cnt}/{len(results)} gates passed | total_elapsed_ms={total_ms}"
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Master End-to-End Constitutional Verification Harness (Gates 1..8)"
    )
    parser.add_argument(
        "--skip-standalone",
        action="store_true",
        help="Run Gates 1..7 only (diagnostic mode while standalone script is being built)",
    )
    args = parser.parse_args(argv)

    all_ok, results, total_ms = run_all_gates(skip_standalone=bool(args.skip_standalone))
    _print_gate_table(results, total_ms, all_ok)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
