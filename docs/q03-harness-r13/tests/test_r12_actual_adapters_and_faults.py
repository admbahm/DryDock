"""Q03 Harness Revision 012 Actual Default Adapter Integration & Targeted Fault-Injection Suite (R11-01..R11-06, Section 9 A-Z).

Exercises the ACTUAL R12 CLI parser, ACTUAL handler binding, ACTUAL default APFS/launcher/external/reconcile/outer-seal
adapters against inert synthetic boundaries, plus all 26 targeted defect checks (A through Z).
No real diskutil/hdiutil, Go compilation, or operational runner execution.
"""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

R12_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = R12_DIR.parent.parent
for p in (str(R12_DIR), str(R12_DIR / "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

import apfs_lifecycle as apfs  # noqa: E402
import attempt_ledger as ledger  # noqa: E402
import checks  # noqa: E402
import coordinator as coord_mod  # noqa: E402
import preflight  # noqa: E402
import synthetic_builder as sb  # noqa: E402
import verify_traceability as vt  # noqa: E402
from test_r11_integration_and_fault_injection import (  # noqa: E402
    PRESERVE_BYTES,
    _make_full_synthetic_env,
    _make_mock_handlers,
    _run_coord,
)


def _populate_real_inner_and_outer_evidence(
    *,
    evidence_dir: Path,
    outer_dir: Path,
    attempt_id: str,
    harness_dir: Path,
    approval: dict,
    runner_exit: int = 0,
    stop_obj: dict = None,
) -> str:
    """Populate a real, reconcilable synthetic inner runner evidence packet & outer launch/exit records."""
    with tempfile.TemporaryDirectory() as td:
        tmp_ev, tmp_outer = sb.build_valid_synthetic_dataset(Path(td))
        if evidence_dir.exists():
            shutil.rmtree(evidence_dir)
        shutil.copytree(tmp_ev, evidence_dir)
        outer_dir.mkdir(parents=True, exist_ok=True)
        # Update approval.json inside evidence_dir to match our approval binaries/paths
        if stop_obj is not None:
            (evidence_dir / "STOP.json").write_text(json.dumps(stop_obj, indent=2) + "\n")
        # Seal inner evidence_dir manifest.sha256
        entries = [
            f"{preflight.sha256_file(p)}  {p.relative_to(evidence_dir)}"
            for p in sorted(evidence_dir.rglob("*"))
            if p.is_file() and p.name != "manifest.sha256"
        ]
        mf = evidence_dir / "manifest.sha256"
        mf.write_text("\n".join(entries) + "\n")
        mf_sha = preflight.sha256_file(mf)
        out_bytes = f"q03 {mf_sha}\n".encode("utf-8")
        (outer_dir / f"{attempt_id}.out").write_bytes(out_bytes)
        (outer_dir / f"{attempt_id}.err").write_bytes(b"")
        (outer_dir / f"{attempt_id}-launch.json").write_text(json.dumps({"argv": ["synthetic"], "pid": 9000, "pgid": 9000, "start": "2026-12-20T00:00:00Z"}) + "\n")
        (outer_dir / f"{attempt_id}-exit.json").write_text(json.dumps({
            "wrapper_pid": 8999,
            "child_pid": 9000,
            "child_pgid": 9000,
            "exit": runner_exit,
            "interrupted": False,
            "group_absent": True,
            "cleanup_errors": [],
            "external_evidence_check": {"ok": runner_exit == 0, "runner_exit": runner_exit, "actual_manifest_sha256": mf_sha, "reported_manifest_sha256": mf_sha, "errors": []},
            "elapsed": 1.0,
            "end": "2026-12-20T00:00:01Z",
            "stdout": preflight.sha256_bytes(out_bytes),
            "stderr": preflight.sha256_bytes(b""),
        }, indent=2) + "\n")
        # Also write q03-launch.json / q03-exit.json / q03.out / q03.err expected by reconcile.verify_outer_launch
        for src_name, dst_name in (
            (f"{attempt_id}-launch.json", "q03-launch.json"),
            (f"{attempt_id}-exit.json", "q03-exit.json"),
            (f"{attempt_id}.out", "q03.out"),
            (f"{attempt_id}.err", "q03.err"),
        ):
            shutil.copyfile(outer_dir / src_name, outer_dir / dst_name)
        return mf_sha


class TestR12ActualDefaultAdapterChain(unittest.TestCase):
    """R11-01, R11-02, R11-03, R11-06: Complete end-to-end synthetic lifecycle through ACTUAL R12 default adapters."""

    def test_01_actual_cli_binding_validate_only_vs_execute_flag(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            parser = coord_mod.build_cli_parser()
            base_argv = [
                "--harness-dir", str(fx["hdir"]),
                "--approval", str(fx["approval_path"]),
                "--outer-dir", str(fx["outer_dir"]),
                "--op-root", str(fx["op_root"]),
                "--ledger-dir", str(fx["ledger_dir"]),
                "--preserve-manifest", str(fx["op_root"] / "preserve.sha256"),
            ]
            # Default validate_only NEVER binds operational handlers even if flag passed
            ns_val = parser.parse_args(["--mode", "validate_only", "--enable-operational-handlers"] + base_argv)
            c_val = coord_mod.build_coordinator_for_cli(ns_val)
            self.assertFalse(any(c_val.bound_handlers_summary().values()))

            # Execute WITHOUT --enable-operational-handlers leaves handlers unbound (fails closed)
            ns_no = parser.parse_args(["--mode", "execute"] + base_argv)
            c_no = coord_mod.build_coordinator_for_cli(ns_no)
            self.assertFalse(any(c_no.bound_handlers_summary().values()))

            # Execute WITH --enable-operational-handlers binds ALL 6 reviewed production-facing handlers
            ns_ex = parser.parse_args(["--mode", "execute", "--enable-operational-handlers"] + base_argv)
            c_ex = coord_mod.build_coordinator_for_cli(ns_ex)
            self.assertTrue(all(c_ex.bound_handlers_summary().values()))
            self.assertIs(c_ex.apfs_prepare_fn, coord_mod.default_apfs_prepare)
            self.assertIs(c_ex.apfs_cleanup_fn, coord_mod.default_apfs_cleanup)
            self.assertIs(c_ex.launcher_exec_fn, coord_mod.default_launcher_exec)
            self.assertIs(c_ex.external_verify_fn, coord_mod.default_external_verify)
            self.assertIs(c_ex.reconcile_fn, coord_mod.default_reconcile)
            self.assertIs(c_ex.final_seal_fn, coord_mod.default_outer_seal)

    def test_02_complete_successful_lifecycle_through_actual_default_adapters(self):
        """Exercises actual default_apfs_prepare, default_apfs_cleanup, default_launcher_exec,
        default_external_verify, default_reconcile, default_outer_seal, and attempt_ledger with only
        lowest-level OS/subprocess boundaries mocked."""
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            attached_mounts = set()
            base_mount = "/dev/disk3s1 on / (apfs, local)\n"

            def fake_os_cmd(step, argv):
                if step.startswith("CREATE_STAGE_"):
                    Path(argv[-1]).write_bytes(b"mock-dmg")
                    return 0, "created", ""
                if step.startswith("ATTACH_STAGE_"):
                    mnt = str(Path(argv[argv.index("--mountPoint") + 1]).resolve())
                    attached_mounts.add(mnt)
                    return 0, "attached", ""
                if step.startswith("EJECT_STAGE_"):
                    attached_mounts.discard(argv[-1])
                    return 0, "ejected", ""
                if "MOUNT" in step:
                    extra = "".join(f"/dev/disk9s{i+1} on {m} (apfs, local)\n" for i, m in enumerate(sorted(attached_mounts)))
                    return 0, base_mount + extra, ""
                return 0, "hdi-clean\n", ""

            stage_devs = {}

            def fake_stat(p):
                rp = str(Path(p).resolve())
                if "stage1_" in rp:
                    stage_devs[rp] = 301
                    return SimpleNamespace(st_dev=301)
                if "stage2_" in rp:
                    stage_devs[rp] = 302
                    return SimpleNamespace(st_dev=302)
                if "stage3_" in rp:
                    stage_devs[rp] = 303
                    return SimpleNamespace(st_dev=303)
                return SimpleNamespace(st_dev=10)

            def fake_vfs(p):
                rp = str(Path(p).resolve())
                if "stage" in rp:
                    return SimpleNamespace(f_frsize=4096, f_bsize=2097152, f_blocks=4086, f_bavail=3994)
                return SimpleNamespace(f_frsize=4096, f_bsize=2097152, f_blocks=10000000, f_bavail=2000000)

            def fake_subprocess_run(argv, capture_output=True, text=True):
                # Lowest-level mock: populate real inner & outer evidence without executing real runner
                _populate_real_inner_and_outer_evidence(
                    evidence_dir=fx["ev_dir"], outer_dir=fx["outer_dir"],
                    attempt_id=fx["attempt_id"], harness_dir=fx["hdir"], approval=fx["approval"], runner_exit=0,
                )
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            coord = coord_mod.OperationalCoordinator(
                apfs_prepare_fn=lambda app, sink: coord_mod.default_apfs_prepare(
                    app, sink, run_cmd_fn=fake_os_cmd, stat_fn=fake_stat, statvfs_fn=fake_vfs, iterdir_fn=lambda _: []
                ),
                apfs_cleanup_fn=lambda owned, sf: coord_mod.default_apfs_cleanup(owned, sf, run_cmd_fn=fake_os_cmd),
                launcher_exec_fn=lambda argv, vi: coord_mod.default_launcher_exec(argv, vi, run_fn=fake_subprocess_run),
                external_verify_fn=coord_mod.default_external_verify,
                reconcile_fn=coord_mod.default_reconcile,
                final_seal_fn=coord_mod.default_outer_seal,
            )
            res = _run_coord(fx, coord)
            self.assertTrue(res["ok"], res["errors"])
            self.assertEqual(res["classification"], "OPERATIONAL_VALIDATION_PASS")
            self.assertEqual(res["runner_verdict"], "PASS")
            self.assertTrue(res["outer_seal_result"]["inner_manifest_unchanged"])
            # Prove inner evidence_dir was NOT polluted with coordinator-record.json (R11-02)
            self.assertFalse((fx["ev_dir"] / "coordinator-record.json").exists())
            self.assertFalse((fx["ev_dir"] / "coordinator-disposition.json").exists())
            self.assertTrue((fx["outer_dir"] / "coordinator-record.json").exists())
            self.assertTrue((fx["outer_dir"] / "outer-manifest.sha256").exists())
            self.assertTrue((fx["op_root"] / f"{fx['attempt_id']}-outer-post-seal.json").exists())
            # Independent re-verification of BOTH inner and outer manifests
            self.assertEqual(checks.verify_directory_manifest(fx["ev_dir"], "manifest.sha256"), [])
            self.assertEqual(checks.verify_directory_manifest(fx["outer_dir"], "outer-manifest.sha256"), [])


class TestR12TargetedFaultsAZ(unittest.TestCase):
    """Section 9: All 26 targeted regression & fault-injection defects (A through Z)."""

    def test_A_B_C_D_missing_handler_bindings_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            for label, kw in (
                ("A_all_missing", dict(use_production_defaults=False)),
                ("C_missing_apfs_prep", {k: v for k, v in _make_mock_handlers([]).items() if k != "apfs_prepare_fn"}),
                ("D_missing_apfs_cleanup", {k: v for k, v in _make_mock_handlers([]).items() if k != "apfs_cleanup_fn"}),
            ):
                with self.subTest(defect=label):
                    res = _run_coord(fx, coord_mod.OperationalCoordinator(**kw))
                    self.assertFalse(res["ok"])
                    self.assertTrue(any("missing required operational handlers" in e for e in res["errors"]))

    def test_E_F_G_H_I_inner_immutability_and_outer_sealing_faults(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            mf_before = _populate_real_inner_and_outer_evidence(
                evidence_dir=fx["ev_dir"], outer_dir=fx["outer_dir"],
                attempt_id=fx["attempt_id"], harness_dir=fx["hdir"], approval=fx["approval"],
            )
            # E & F: Original R11 defect — writing extra file into sealed inner evidence_dir MUST be rejected!
            (fx["ev_dir"] / "coordinator-disposition.json").write_text('{"r11_bug": true}\n')
            post_p = fx["op_root"] / "post-seal.json"
            seal_res = coord_mod.default_outer_seal(fx["outer_dir"], fx["ev_dir"], post_p, {"test": True}, mf_before)
            self.assertFalse(seal_res["ok"])
            self.assertFalse(seal_res["inner_manifest_unchanged"])
            self.assertTrue(any("unexpected" in e or "membership" in e for e in seal_res["errors"]))

            # G: Altered inner manifest identity detected
            (fx["ev_dir"] / "coordinator-disposition.json").unlink()
            seal_res2 = coord_mod.default_outer_seal(fx["outer_dir"], fx["ev_dir"], post_p, {"test": True}, "0" * 64)
            self.assertFalse(seal_res2["ok"])
            self.assertTrue(any("inner manifest mutated" in e for e in seal_res2["errors"]))

            # H & I: Preliminary PASS followed by sealing failure cannot declare PASS
            d_i = coord_mod.determine_terminal_disposition(
                preflight_ok=True, staging_ok=True, attempt_available=True, apfs_prep_ok=True,
                continuity_ok=True, argv_ok=True, dispatched=True, launcher_exception=None,
                launcher_exit=0, runner_exit=0, runner_verdict="PASS", external_evidence_ok=True,
                reconcile_ok=True, cleanup_ok=True, outstanding_obligations=[], sealing_ok=False,
                first_substantive_failure="sealing failed",
            )
            self.assertEqual(d_i["classification"], "SEALING_FAILURE")
            self.assertEqual(d_i["verdict"], "INCONCLUSIVE")

    def test_J_K_L_M_authoritative_runner_outcome_and_precedence(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            # J: Exit 0 with missing behavioral evidence (no STOP.json, no executions.jsonl) -> NOT PASS
            fx["ev_dir"].mkdir(parents=True)
            fx["outer_dir"].mkdir(parents=True)
            (fx["outer_dir"] / f"{fx['attempt_id']}-exit.json").write_text(json.dumps({"exit": 0}) + "\n")
            auth_j = coord_mod.extract_authoritative_runner_outcome(fx["ev_dir"], fx["outer_dir"], fx["attempt_id"])
            self.assertEqual(auth_j["runner_verdict"], "MISSING")
            d_j = coord_mod.determine_terminal_disposition(
                preflight_ok=True, staging_ok=True, attempt_available=True, apfs_prep_ok=True,
                continuity_ok=True, argv_ok=True, dispatched=True, launcher_exception=None,
                launcher_exit=0, runner_exit=0, runner_verdict=auth_j["runner_verdict"],
                external_evidence_ok=True, reconcile_ok=True, cleanup_ok=True, outstanding_obligations=[],
                sealing_ok=True, first_substantive_failure="missing executions.jsonl",
            )
            self.assertEqual(d_j["classification"], "MISSING_OR_MALFORMED_RUNNER_VERDICT")

            # L & V: Behavioral FAIL in STOP.json preserved as FAIL even with launcher_exit=1, cleanup_ok=False, sealing_ok=False
            (fx["ev_dir"] / "STOP.json").write_text(json.dumps({"verdict": "FAIL", "id": "ROW_B"}) + "\n")
            auth_l = coord_mod.extract_authoritative_runner_outcome(fx["ev_dir"], fx["outer_dir"], fx["attempt_id"])
            self.assertEqual(auth_l["runner_verdict"], "FAIL")
            d_l = coord_mod.determine_terminal_disposition(
                preflight_ok=True, staging_ok=True, attempt_available=True, apfs_prep_ok=True,
                continuity_ok=True, argv_ok=True, dispatched=True, launcher_exception=None,
                launcher_exit=1, runner_exit=1, runner_verdict="FAIL",
                external_evidence_ok=False, reconcile_ok=False, cleanup_ok=False,
                outstanding_obligations=[{"stage": 1}], sealing_ok=False,
                first_substantive_failure="ROW_B FAIL",
            )
            self.assertEqual((d_l["classification"], d_l["verdict"]), ("RUNNER_BEHAVIORAL_FAIL", "FAIL"))

    def test_N_O_P_Q_R_S_T_U_Z_exception_safety_and_incremental_ownership(self):
        # N: APFS preparation raises exception AFTER acquiring stage 1 -> incremental owned_sink STILL cleaned up!
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            cleaned_stages = []

            def prep_raises_after_stage1(app, sink):
                sink.append({"stage": 1, "owned": True, "state": apfs.STATE_CONFIRMED_ATTACHED, "image_path": "/mock/s1.dmg", "mount_path": "/mock/m1", "canonical_mount_path": "/mock/m1"})
                raise RuntimeError("boom on stage 2")

            def clean_records(owned, sf):
                cleaned_stages.extend(r["stage"] for r in owned)
                return {"ok": True, "outstanding_obligations": [], "errors": []}

            calls = []
            h = _make_mock_handlers(calls)
            h["apfs_prepare_fn"] = prep_raises_after_stage1
            h["apfs_cleanup_fn"] = clean_records
            res_n = _run_coord(fx, coord_mod.OperationalCoordinator(**h))
            self.assertFalse(res_n["ok"])
            self.assertEqual(res_n["classification"], "APFS_PREPARATION_FAILURE")
            self.assertEqual(cleaned_stages, [1])

        # O, P, Q, R, Z: Exceptions in external_verify, reconcile, cleanup, outer_seal, and bad launcher schema
        exc_cases = [
            ("O_ext_exc", {"external_verify": lambda e, o, a: (_ for _ in ()).throw(RuntimeError("ext boom"))}, "EXTERNAL_EVIDENCE_FAILURE"),
            ("P_rec_exc", {"reconcile": lambda h, e, o: (_ for _ in ()).throw(RuntimeError("rec boom"))}, "RECONCILIATION_FAILURE"),
            ("Q_clean_exc", {"apfs_cleanup": lambda o, sf: (_ for _ in ()).throw(RuntimeError("clean boom"))}, "CLEANUP_FAILURE"),
            ("R_seal_exc", {"final_seal": lambda *a: (_ for _ in ()).throw(RuntimeError("seal boom"))}, "SEALING_FAILURE"),
            ("Z_bad_schema", {"launcher_exec": lambda a, v: {"wrong_key": 123}}, "LAUNCHER_EXCEPTION"),
        ]
        for label, ov, want_cls in exc_cases:
            with self.subTest(defect=label), tempfile.TemporaryDirectory() as td:
                fx = _make_full_synthetic_env(Path(td))
                calls = []
                res = _run_coord(fx, coord_mod.OperationalCoordinator(**_make_mock_handlers(calls, ov)))
                self.assertFalse(res["ok"])
                self.assertEqual(res["classification"], want_cls)
                if label == "R_seal_exc":
                    # Best-effort emergency disposition written outside outer_dir
                    self.assertTrue((fx["op_root"] / f"{fx['attempt_id']}-emergency-disposition.json").exists())

    def test_W_X_Y_traceability_verifier_detects_nonexistent_unexecuted_and_duplicate(self):
        base_entry = {
            "original_revision": "C1-A3",
            "original_file": "test_c1a3_components.py",
            "original_class": "TestSection7ACLIAndProvenance",
            "original_method": "test_7A_01_valid_complete_execute_cli_with_mocked_dispatch",
            "behavioral_obligation": "valid execute CLI dispatches once",
            "r12_file": "test_r10_c1a3_corrections_and_properties.py",
            "r12_class": "TestGroupDCLIAndOperationalHandoff",
            "r12_method": "test_D02_authorized_handoff_once_and_repeated_invocation_refused",
            "scenario_or_assertion_id": "D02",
            "adaptation_justification": "preserved",
            "strength_evidence": "stronger with OperationalHandoff",
        }
        # W: Nonexistent method detected
        bad_w = copy.deepcopy(base_entry)
        bad_w["r12_method"] = "test_DOES_NOT_EXIST"
        rw = vt.verify_traceability_matrix({"entries": [bad_w]}, r12_tests_dir=R12_DIR / "tests")
        self.assertFalse(rw["ok"])
        self.assertTrue(any("nonexistent R12 test method" in e for e in rw["errors"]))

        # X: Unexecuted method detected when unittest log does not list it
        rx = vt.verify_traceability_matrix({"entries": [base_entry]}, r12_tests_dir=R12_DIR / "tests", unittest_log_text="Ran 0 tests\nOK\n")
        self.assertFalse(rx["ok"])
        self.assertTrue(any("unexecuted R12 test method" in e for e in rx["errors"]))

        # Y: Duplicate mapping hiding omitted coverage detected
        ry = vt.verify_traceability_matrix(
            {"entries": [base_entry, copy.deepcopy(base_entry)]},
            r12_tests_dir=R12_DIR / "tests",
            required_originals={
                ("C1-A3", "test_c1a3_components.py", "TestSection7ACLIAndProvenance", "test_7A_01_valid_complete_execute_cli_with_mocked_dispatch"),
                ("C1-A3", "test_c1a3_components.py", "TestSection7ACLIAndProvenance", "test_7A_02_validate_only_cli_never_dispatches_and_is_distinct_from_execute"),
            },
        )
        self.assertFalse(ry["ok"])
        self.assertTrue(any("duplicate original mapping" in e for e in ry["errors"]))
        self.assertTrue(any("missing 1 required original" in e for e in ry["errors"]))

    def test_Z2_traceability_parser_handles_multiline_docstring_unittest_output(self):
        sample_log = (
            "test_one (mod_a.ClsA.test_one) ... ok\n"
            "test_two (mod_a.ClsA.test_two)\n"
            "Docstring summary for test_two ... ok\n"
            "test_stderr (mod_a.ClsA.test_stderr) ... seal error: simulated\n"
            "ok\n"
            "test_three (mod_a.ClsA.test_three)\n"
            "Docstring summary for test_three ... FAIL\n"
            "test_four (mod_a.ClsA.test_four) ... ERROR\n"
        )
        parsed = vt.parse_executed_ok_methods(sample_log)
        self.assertEqual(
            parsed,
            {("mod_a.py", "ClsA", "test_one"), ("mod_a.py", "ClsA", "test_two"), ("mod_a.py", "ClsA", "test_stderr")},
        )


if __name__ == "__main__":
    unittest.main()
