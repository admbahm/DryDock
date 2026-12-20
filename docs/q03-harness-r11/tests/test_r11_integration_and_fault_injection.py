"""Q03 Harness Revision 011 End-to-End Synthetic Integration (Scenarios A-X) & Fault-Injection Suite (R10-01..R10-06).

Uses Python standard library, synthetic fixtures, and mocked external handlers exclusively.
No live diskutil, hdiutil, Go compilation, real launcher dispatch, or operational schedule execution.
"""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

R11_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = R11_DIR.parent.parent
if str(R11_DIR) not in sys.path:
    sys.path.insert(0, str(R11_DIR))

import apfs_lifecycle as apfs  # noqa: E402
import attempt_ledger as ledger  # noqa: E402
import checks  # noqa: E402
import coordinator as coord_mod  # noqa: E402
import preflight  # noqa: E402

PRESERVE_BYTES = subprocess.check_output(
    ["git", "show", "37ccbc10780270beb38ca3d45d57a69fd0fbe2d4:docs/q02-macos-harness-r2/preserve.sha256"],
    cwd=REPO_ROOT,
)


def _inert_launch_consumer_parse(argv: list) -> dict:
    """Inert consumer-boundary mirror of launch.py:main() + runner.py:main() CLI contract (no execution)."""
    # Expects: [py, -B, launch.py, prefix, timeout, --evidence-dir, ev_dir, --, py, -B, runner.py, run, approval]
    if len(argv) < 9:
        return {"ok": False, "reason": "too_few_args"}
    if not argv[2].endswith("launch.py"):
        return {"ok": False, "reason": "wrong_launcher_script"}
    try:
        float(argv[4])
    except ValueError:
        return {"ok": False, "reason": "invalid_timeout"}
    idx = 5
    ev_dir = None
    if idx + 1 < len(argv) and argv[idx] == "--evidence-dir":
        ev_dir = argv[idx + 1]
        idx += 2
    if ev_dir is None:
        return {"ok": False, "reason": "missing_evidence_dir_flag"}
    if idx >= len(argv) or argv[idx] != "--":
        return {"ok": False, "reason": "missing_separator"}
    child = argv[idx + 1 :]
    # runner.py:main() requires: len(runner_sys_argv) == 3 and runner_sys_argv[1] == "run"
    # i.e. child == [py, -B, runner.py, "run", approval_path]
    if len(child) != 5 or not child[2].endswith("runner.py") or child[3] != "run":
        return {"ok": False, "reason": "runner_contract_rejected_missing_run"}
    return {"ok": True, "evidence_dir": ev_dir, "approval_path": child[4]}


def _make_full_synthetic_env(tmp: Path, execution_authorized: bool = True) -> dict:
    """Create a complete synthetic R11 operational environment including immutable original & staging record."""
    hdir = tmp / "r11-synth"
    hdir.mkdir()
    for fname in ("cases.json", "matrix.json", "overlay.go.txt", "hooks_uninstrumented.go.txt", "hooks_instrumented.go.txt", "launch.py", "runner.py"):
        shutil.copyfile(R11_DIR / fname, hdir / fname)
    entries = sorted(p for p in hdir.rglob("*") if p.is_file())
    mf = hdir / "frozen.sha256"
    mf.write_text("\n".join(f"{preflight.sha256_file(p)}  {p.relative_to(hdir)}" for p in entries) + "\n")
    h_sha = preflight.sha256_file(mf)

    # Immutable synthetic original measurement artifact
    orig_dir = tmp / "immutable-c1a3-orig"
    orig_dir.mkdir()
    orig_sizes_p = orig_dir / "fixture-sizes.json"
    orig_sizes_p.write_text(json.dumps({"measured_main_size": 458752, "measured_wal_size": 356412, "block_size": 4096}) + "\n")
    orig_sha = preflight.sha256_file(orig_sizes_p)

    op_root = tmp / "opval-root"
    op_root.mkdir()
    ev_dir = op_root / "evidence"
    outer_dir = op_root / "outer"
    fix_dir = op_root / "fixtures"
    cap_dir = op_root / "cap-mounts"
    meas_dir = op_root / "measurement"
    bin_dir = op_root / "bin"
    ledger_dir = op_root / "attempt-ledger"
    meas_dir.mkdir()
    bin_dir.mkdir()

    # Staged byte-for-byte copy inside measurement_dir
    staged_sizes_p = meas_dir / "fixture-sizes.json"
    shutil.copyfile(orig_sizes_p, staged_sizes_p)

    attempt_id = "opval-macos-c1b-r11-synth"
    staging_p = meas_dir / "measurement-staging.json"
    staging_obj = {
        "original_path": str(orig_sizes_p),
        "original_sha256": orig_sha,
        "staged_path": str(staged_sizes_p),
        "staged_sha256": orig_sha,
        "candidate_commit": preflight.APPROVED_CANDIDATE_COMMIT,
        "adapter_sha256": preflight.APPROVED_C1A3_ADAPTER_SHA256,
        "overlay_sha256": preflight.APPROVED_OVERLAY_SHA256,
        "uninstrumented_shim_sha256": preflight.APPROVED_UNINST_SHIM_SHA256,
        "attempt_id": attempt_id,
    }
    staging_p.write_text(json.dumps(staging_obj, indent=2) + "\n")

    meas_prov_p = meas_dir / "measurement-provenance.json"
    meas_prov = {
        "provenance_kind": "measurement_only",
        "fixture_sizes_sha256": orig_sha,
        "fixture_sizes_path": str(staged_sizes_p),
        "adapter_sha256": preflight.APPROVED_C1A3_ADAPTER_SHA256,
        "overlay_sha256": preflight.APPROVED_OVERLAY_SHA256,
        "uninstrumented_shim_sha256": preflight.APPROVED_UNINST_SHIM_SHA256,
        "open_go_sha256": preflight.APPROVED_OPEN_GO_SHA256,
        "candidate_commit": preflight.APPROVED_CANDIDATE_COMMIT,
        "executable_sha256": "e" * 64,
    }
    meas_prov_p.write_text(json.dumps(meas_prov, indent=2) + "\n")
    meas_prov_sha = preflight.sha256_file(meas_prov_p)

    bin_u = bin_dir / "storage.uninstrumented.test"
    bin_i = bin_dir / "storage.instrumented.test"
    bin_u.write_bytes(b"synth-uninst")
    bin_i.write_bytes(b"synth-inst")
    sha_u = preflight.sha256_file(bin_u)
    sha_i = preflight.sha256_file(bin_i)

    build_prov_p = bin_dir / "build-provenance.json"
    build_prov = {
        "provenance_kind": "operational_binaries",
        "uninstrumented": sha_u,
        "instrumented": sha_i,
        "candidate_commit": preflight.APPROVED_CANDIDATE_COMMIT,
        "admin_head": preflight.APPROVED_ADMIN_HEAD,
        "harness_manifest_sha256": h_sha,
        "overlay_sha256": preflight.APPROVED_OVERLAY_SHA256,
        "open_go_sha256": preflight.APPROVED_OPEN_GO_SHA256,
    }
    build_prov_p.write_text(json.dumps(build_prov, indent=2) + "\n")
    build_prov_sha = preflight.sha256_file(build_prov_p)

    approval_path = op_root / "approval.json"
    approval = {
        "execution_authorized": execution_authorized,
        "serial_recalibration": False,
        "attempt_id": attempt_id,
        "candidate_commit": preflight.APPROVED_CANDIDATE_COMMIT,
        "admin_head": preflight.APPROVED_ADMIN_HEAD,
        "approved_harness_manifest_sha256": h_sha,
        "evidence_dir": str(ev_dir),
        "fixtures_dir": str(fix_dir),
        "capped_scratch_mount": str(cap_dir),
        "measurement_dir": str(meas_dir),
        "binaries_dir": str(bin_dir),
        "matrix_path": str(hdir / "matrix.json"),
        "cases_path": str(hdir / "cases.json"),
        "fixture_sizes_path": str(staged_sizes_p),
        "measurement_provenance_path": str(meas_prov_p),
        "build_provenance_path": str(build_prov_p),
        "binaries": {"uninstrumented": str(bin_u), "instrumented": str(bin_i)},
        "approved_binary_sha256": {"uninstrumented": sha_u, "instrumented": sha_i},
        "approved_fixture_sizes_sha256": orig_sha,
        "approved_measurement_provenance_sha256": meas_prov_sha,
        "approved_build_provenance_sha256": build_prov_sha,
    }
    approval_path.write_text(json.dumps(approval, indent=2) + "\n")
    return {
        "hdir": hdir, "h_sha": h_sha, "op_root": op_root, "approval_path": approval_path,
        "approval": approval, "outer_dir": outer_dir, "ev_dir": ev_dir, "fix_dir": fix_dir,
        "cap_dir": cap_dir, "meas_dir": meas_dir, "bin_dir": bin_dir, "ledger_dir": ledger_dir,
        "orig_sizes_p": orig_sizes_p, "orig_sha": orig_sha, "staged_sizes_p": staged_sizes_p,
        "staging_p": staging_p, "staging_obj": staging_obj, "meas_prov_p": meas_prov_p,
        "build_prov_p": build_prov_p, "bin_u": bin_u, "bin_i": bin_i, "attempt_id": attempt_id,
    }


def _make_mock_handlers(calls: list, overrides: dict = None) -> dict:
    ov = overrides or {}

    def apfs_prep(approval):
        calls.append("apfs_prepare")
        if "apfs_prepare" in ov:
            return ov["apfs_prepare"](approval)
        return {
            "ok": True,
            "owned_resources": [
                {"stage": i, "owned": True, "state": apfs.STATE_CONFIRMED_ATTACHED, "image_path": f"/mock/s{i}.dmg", "mount_path": f"/mock/m{i}", "canonical_mount_path": f"/mock/m{i}"}
                for i in (1, 2, 3)
            ],
            "errors": [],
        }

    def apfs_clean(owned, subst_fail):
        calls.append("apfs_cleanup")
        if "apfs_cleanup" in ov:
            return ov["apfs_cleanup"](owned, subst_fail)
        return {"ok": True, "outstanding_obligations": [], "errors": []}

    def launcher_exec(argv, vi):
        calls.append("launcher_exec")
        if "launcher_exec" in ov:
            return ov["launcher_exec"](argv, vi)
        return {"launcher_exit": 0, "runner_exit": 0, "runner_verdict": "PASS"}

    def ext_verify(ev_dir, outer_dir, att_id):
        calls.append("external_verify")
        if "external_verify" in ov:
            return ov["external_verify"](ev_dir, outer_dir, att_id)
        return {"ok": True, "runner_exit": 0, "errors": []}

    def rec_fn(hdir, ev_dir, outer_dir):
        calls.append("reconcile")
        if "reconcile" in ov:
            return ov["reconcile"](hdir, ev_dir, outer_dir)
        return {"ok": True, "errors": []}

    def seal_fn(ev_dir, summary):
        calls.append("final_seal")
        if "final_seal" in ov:
            return ov["final_seal"](ev_dir, summary)
        return {"ok": True, "errors": []}

    return dict(
        apfs_prepare_fn=apfs_prep,
        apfs_cleanup_fn=apfs_clean,
        launcher_exec_fn=launcher_exec,
        external_verify_fn=ext_verify,
        reconcile_fn=rec_fn,
        final_seal_fn=seal_fn,
    )


def _run_coord(fx: dict, coord: coord_mod.OperationalCoordinator, mode: str = "execute", **kw) -> dict:
    args = dict(
        mode=mode,
        harness_dir=fx["hdir"],
        approval_path=fx["approval_path"],
        outer_dir=fx["outer_dir"],
        op_root=fx["op_root"],
        ledger_dir=fx["ledger_dir"],
        preserve_manifest_bytes=PRESERVE_BYTES,
        build_provenance_path=fx["build_prov_p"],
        measurement_provenance_path=fx["meas_prov_p"],
        measurement_staging_path=fx["staging_p"],
        expected_immutable_measurement_sha256=fx["orig_sha"],
        expected_original_measurement_path=fx["orig_sizes_p"],
    )
    args.update(kw)
    return coord.run(**args)


class TestR11ConsumerArgvContract(unittest.TestCase):
    """R10-01 & R10-03: exact argument-vector contract & frozen-R10 rejection proof."""

    def test_frozen_r10_argv_rejected_and_r11_argv_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            # Frozen R10 defective vector (omitted --evidence-dir and runner 'run')
            r10_defective_argv = [
                sys.executable, "-B", str(fx["hdir"] / "launch.py"),
                str(fx["outer_dir"] / fx["attempt_id"]), "900",
                "--", sys.executable, "-B", str(fx["hdir"] / "runner.py"), str(fx["approval_path"]),
            ]
            self.assertFalse(_inert_launch_consumer_parse(r10_defective_argv)["ok"])
            self.assertTrue(len(preflight.validate_launcher_argv_contract(
                r10_defective_argv, harness_dir=fx["hdir"], outer_dir=fx["outer_dir"],
                evidence_dir=fx["ev_dir"], approval_path=fx["approval_path"], attempt_id=fx["attempt_id"],
            )) > 0)

            # R11 corrected 13-element vector
            r11_argv = preflight.build_launcher_argv(
                harness_dir=fx["hdir"], outer_dir=fx["outer_dir"], evidence_dir=fx["ev_dir"],
                approval_path=fx["approval_path"], attempt_id=fx["attempt_id"],
            )
            self.assertEqual(len(r11_argv), 13)
            self.assertEqual(r11_argv[5:8], ["--evidence-dir", str(fx["ev_dir"]), "--"])
            self.assertEqual(r11_argv[11], "run")
            self.assertEqual(r11_argv[12], str(fx["approval_path"]))
            self.assertTrue(_inert_launch_consumer_parse(r11_argv)["ok"])
            self.assertEqual(preflight.validate_launcher_argv_contract(
                r11_argv, harness_dir=fx["hdir"], outer_dir=fx["outer_dir"],
                evidence_dir=fx["ev_dir"], approval_path=fx["approval_path"], attempt_id=fx["attempt_id"],
            ), [])


class TestR11EndToEndScenariosAX(unittest.TestCase):
    """Section 10: Complete 24 synthetic end-to-end operational lifecycle scenarios (A through X)."""

    def test_A_fully_successful_synthetic_lifecycle(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            calls = []
            coord = coord_mod.OperationalCoordinator(**_make_mock_handlers(calls))
            res = _run_coord(fx, coord)
            self.assertTrue(res["ok"], res["errors"])
            self.assertEqual(res["classification"], "OPERATIONAL_VALIDATION_PASS")
            self.assertEqual(res["verdict"], "PASS")
            self.assertEqual(calls, ["apfs_prepare", "launcher_exec", "external_verify", "reconcile", "apfs_cleanup", "final_seal"])
            self.assertEqual(res["attempt_state"], ledger.ATTEMPT_COMPLETED)

    def test_B_structural_validation_without_execution(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td), execution_authorized=False)
            calls = []
            coord = coord_mod.OperationalCoordinator(**_make_mock_handlers(calls))
            res = _run_coord(fx, coord, mode="validate_only")
            self.assertTrue(res["ok"], res["errors"])
            self.assertEqual(res["classification"], "STRUCTURAL_VALIDATION_PASS")
            self.assertFalse(res["dispatched"])
            self.assertEqual(calls, [])
            self.assertEqual(res["attempt_state"], ledger.ATTEMPT_UNUSED)

    def test_C_missing_authorization(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td), execution_authorized=False)
            calls = []
            coord = coord_mod.OperationalCoordinator(**_make_mock_handlers(calls))
            res = _run_coord(fx, coord)
            self.assertFalse(res["ok"])
            self.assertEqual(res["classification"], "PREFLIGHT_REFUSAL")
            self.assertEqual(calls, [])

    def test_D_invalid_harness_identity(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            calls = []
            coord = coord_mod.OperationalCoordinator(**_make_mock_handlers(calls))
            res = _run_coord(fx, coord, expected_harness_manifest_sha256="0" * 64)
            self.assertFalse(res["ok"])
            self.assertEqual(res["classification"], "PREFLIGHT_REFUSAL")
            self.assertEqual(calls, [])

    def test_E_invalid_measurement_staging_including_mutually_consistent_override(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            # Tamper staged copy AND staging record AND approval AND provenance to agree on a fake digest -> MUST STILL REFUSE against immutable original!
            fx["staged_sizes_p"].write_text('{"fake": 1}\n')
            fake_sha = preflight.sha256_file(fx["staged_sizes_p"])
            fx["staging_obj"]["staged_sha256"] = fake_sha
            fx["staging_p"].write_text(json.dumps(fx["staging_obj"]) + "\n")
            mp = json.loads(fx["meas_prov_p"].read_text())
            mp["fixture_sizes_sha256"] = fake_sha
            fx["meas_prov_p"].write_text(json.dumps(mp) + "\n")
            fx["approval"]["approved_fixture_sizes_sha256"] = fake_sha
            fx["approval"]["approved_measurement_provenance_sha256"] = preflight.sha256_file(fx["meas_prov_p"])
            fx["approval_path"].write_text(json.dumps(fx["approval"]) + "\n")
            calls = []
            coord = coord_mod.OperationalCoordinator(**_make_mock_handlers(calls))
            res = _run_coord(fx, coord)
            self.assertFalse(res["ok"])
            self.assertEqual(res["classification"], "MEASUREMENT_STAGING_REFUSAL")
            self.assertEqual(calls, [])

    def test_F_invalid_operational_provenance(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            bp = json.loads(fx["build_prov_p"].read_text())
            bp["provenance_kind"] = "measurement_only"
            fx["build_prov_p"].write_text(json.dumps(bp) + "\n")
            fx["approval"]["approved_build_provenance_sha256"] = preflight.sha256_file(fx["build_prov_p"])
            fx["approval_path"].write_text(json.dumps(fx["approval"]) + "\n")
            calls = []
            coord = coord_mod.OperationalCoordinator(**_make_mock_handlers(calls))
            res = _run_coord(fx, coord)
            self.assertFalse(res["ok"])
            self.assertEqual(res["classification"], "CONTINUITY_REFUSAL")
            self.assertEqual(calls, ["apfs_prepare", "apfs_cleanup"])
            self.assertFalse(res["dispatched"])

    def test_G_partial_apfs_resource_preparation_failure_triggers_cleanup(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            calls = []
            ov = {
                "apfs_prepare": lambda app: {
                    "ok": False,
                    "owned_resources": [{"stage": 1, "owned": True, "state": apfs.STATE_CONFIRMED_ATTACHED, "image_path": "/mock/s1.dmg", "mount_path": "/mock/m1", "canonical_mount_path": "/mock/m1"}],
                    "errors": ["stage 2 attach failed"],
                }
            }
            coord = coord_mod.OperationalCoordinator(**_make_mock_handlers(calls, ov))
            res = _run_coord(fx, coord)
            self.assertFalse(res["ok"])
            self.assertEqual(res["classification"], "APFS_PREPARATION_FAILURE")
            self.assertEqual(calls, ["apfs_prepare", "apfs_cleanup"])
            self.assertFalse(res["dispatched"])
            self.assertEqual(res["attempt_state"], ledger.ATTEMPT_UNUSED)

    def test_H_unknown_attachment_state_preserves_obligation(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            calls = []
            ov = {
                "apfs_prepare": lambda app: {
                    "ok": False,
                    "owned_resources": [{"stage": 1, "owned": True, "state": apfs.STATE_UNKNOWN_ATTACHMENT_STATE, "image_path": "/mock/s1.dmg", "mount_path": "/mock/m1", "canonical_mount_path": "/mock/m1"}],
                    "errors": ["stage 1 unknown attachment state"],
                },
                "apfs_cleanup": lambda owned, sf: {
                    "ok": False,
                    "outstanding_obligations": [{"stage": 1, "state": apfs.STATE_OUTSTANDING_CLEANUP_OBLIGATION}],
                    "errors": ["unresolved unknown attachment"],
                },
            }
            coord = coord_mod.OperationalCoordinator(**_make_mock_handlers(calls, ov))
            res = _run_coord(fx, coord)
            self.assertFalse(res["ok"])
            self.assertEqual(res["classification"], "APFS_PREPARATION_FAILURE")
            self.assertFalse(res["cleanup_ok"])
            self.assertEqual(len(res["outstanding_obligations"]), 1)

    def test_I_J_K_invalid_launcher_argv_missing_run_and_missing_evidence_dir(self):
        bad_builders = [
            ("I_bad_sep", lambda **kw: [sys.executable, "-B", str(kw["harness_dir"] / "launch.py"), str(kw["outer_dir"] / kw["attempt_id"]), "900", "--evidence-dir", str(kw["evidence_dir"]), "BADSEP", sys.executable, "-B", str(kw["harness_dir"] / "runner.py"), "run", str(kw["approval_path"])]),
            ("J_missing_run", lambda **kw: [sys.executable, "-B", str(kw["harness_dir"] / "launch.py"), str(kw["outer_dir"] / kw["attempt_id"]), "900", "--evidence-dir", str(kw["evidence_dir"]), "--", sys.executable, "-B", str(kw["harness_dir"] / "runner.py"), str(kw["approval_path"])]),
            ("K_missing_evdir", lambda **kw: [sys.executable, "-B", str(kw["harness_dir"] / "launch.py"), str(kw["outer_dir"] / kw["attempt_id"]), "900", "--", sys.executable, "-B", str(kw["harness_dir"] / "runner.py"), "run", str(kw["approval_path"])]),
        ]
        for label, bfn in bad_builders:
            with self.subTest(scenario=label), tempfile.TemporaryDirectory() as td:
                fx = _make_full_synthetic_env(Path(td))
                calls = []
                coord = coord_mod.OperationalCoordinator(argv_builder_fn=bfn, **_make_mock_handlers(calls))
                res = _run_coord(fx, coord)
                self.assertFalse(res["ok"])
                self.assertEqual(res["classification"], "INVALID_LAUNCHER_ARGV")
                self.assertFalse(res["dispatched"])
                self.assertEqual(calls, ["apfs_prepare", "apfs_cleanup"])

    def test_L_M_N_launcher_nonzero_runner_nonzero_and_exception(self):
        cases = [
            ("L_launcher_nz", {"launcher_exec": lambda a, v: {"launcher_exit": 1, "runner_exit": 0, "runner_verdict": "PASS"}}, "LAUNCHER_NONZERO_EXIT", "INCONCLUSIVE"),
            ("M_runner_nz", {"launcher_exec": lambda a, v: {"launcher_exit": 0, "runner_exit": 1, "runner_verdict": "FAIL"}}, "RUNNER_BEHAVIORAL_FAIL", "FAIL"),
            ("N_exception", {"launcher_exec": lambda a, v: (_ for _ in ()).throw(RuntimeError("boom"))}, "LAUNCHER_EXCEPTION", "INCONCLUSIVE"),
        ]
        for label, ov, want_cls, want_verd in cases:
            with self.subTest(scenario=label), tempfile.TemporaryDirectory() as td:
                fx = _make_full_synthetic_env(Path(td))
                calls = []
                coord = coord_mod.OperationalCoordinator(**_make_mock_handlers(calls, ov))
                res = _run_coord(fx, coord)
                self.assertFalse(res["ok"])
                self.assertEqual((res["classification"], res["verdict"]), (want_cls, want_verd))
                self.assertIn("apfs_cleanup", calls)

    def test_O_P_Q_R_S_T_post_launch_evidence_reconcile_cleanup_and_sealing_failures(self):
        cases = [
            ("O_missing_ev", {"external_verify": lambda e, o, a: {"ok": False, "errors": ["missing manifest.sha256"]}}, "EXTERNAL_EVIDENCE_FAILURE", "INCONCLUSIVE"),
            ("P_digest_mismatch", {"external_verify": lambda e, o, a: {"ok": False, "errors": ["manifest digest mismatch"]}}, "EXTERNAL_EVIDENCE_FAILURE", "INCONCLUSIVE"),
            ("Q_reconcile_fail", {"reconcile": lambda h, e, o: {"ok": False, "errors": ["reconciliation disagreement"]}}, "RECONCILIATION_FAILURE", "FAIL"),
            ("R_cleanup_after_pass", {"apfs_cleanup": lambda o, sf: {"ok": False, "outstanding_obligations": [{"stage": 1}], "errors": ["eject failed"]}}, "CLEANUP_FAILURE", "INCONCLUSIVE"),
            ("S_cleanup_after_fail", {"launcher_exec": lambda a, v: {"launcher_exit": 1, "runner_exit": 1, "runner_verdict": "FAIL"}, "apfs_cleanup": lambda o, sf: {"ok": False, "outstanding_obligations": [{"stage": 1}], "errors": ["eject failed"]}}, "RUNNER_BEHAVIORAL_FAIL", "FAIL"),
            ("T_seal_fail", {"final_seal": lambda e, s: {"ok": False, "errors": ["disk full sealing"]}}, "SEALING_FAILURE", "INCONCLUSIVE"),
        ]
        for label, ov, want_cls, want_verd in cases:
            with self.subTest(scenario=label), tempfile.TemporaryDirectory() as td:
                fx = _make_full_synthetic_env(Path(td))
                calls = []
                coord = coord_mod.OperationalCoordinator(**_make_mock_handlers(calls, ov))
                res = _run_coord(fx, coord)
                self.assertFalse(res["ok"])
                self.assertEqual((res["classification"], res["verdict"]), (want_cls, want_verd))
                self.assertIn("apfs_cleanup", calls)

    def test_U_V_W_X_persistent_reuse_interruption_drift_and_terminal_guard(self):
        # U: Repeated invocation through a brand-new coordinator instance MUST be refused
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            calls1, calls2 = [], []
            res1 = _run_coord(fx, coord_mod.OperationalCoordinator(**_make_mock_handlers(calls1)))
            self.assertTrue(res1["ok"])
            res2 = _run_coord(fx, coord_mod.OperationalCoordinator(**_make_mock_handlers(calls2)))
            self.assertFalse(res2["ok"])
            self.assertEqual(res2["classification"], "ATTEMPT_REUSE_REFUSED")
            self.assertEqual(calls2, [])

        # V: Interrupted between reservation and launcher-record creation -> subsequent coordinator refuses reuse
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            calls = []
            coord1 = coord_mod.OperationalCoordinator(
                post_reserve_hook=lambda: (_ for _ in ()).throw(RuntimeError("simulated crash before launch")),
                **_make_mock_handlers(calls),
            )
            r1 = _run_coord(fx, coord1)
            self.assertFalse(r1["ok"])
            self.assertEqual(r1["attempt_state"], ledger.ATTEMPT_INTERRUPTED)
            self.assertFalse(r1["dispatched"])
            calls2 = []
            r2 = _run_coord(fx, coord_mod.OperationalCoordinator(**_make_mock_handlers(calls2)))
            self.assertFalse(r2["ok"])
            self.assertEqual(r2["classification"], "ATTEMPT_REUSE_REFUSED")
            self.assertEqual(calls2, [])

        # W: Changed verified input before dispatch
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            calls = []
            coord = coord_mod.OperationalCoordinator(
                pre_dispatch_hook=lambda: fx["staged_sizes_p"].write_text('{"tampered": true}\n'),
                **_make_mock_handlers(calls),
            )
            rw = _run_coord(fx, coord)
            self.assertFalse(rw["ok"])
            self.assertEqual(rw["classification"], "CONTINUITY_REFUSAL")
            self.assertFalse(rw["dispatched"])

        # X: Invalid/premature terminal disposition guard (zero exits with external_evidence_ok=False MUST NOT be PASS)
        disp = coord_mod.determine_terminal_disposition(
            preflight_ok=True, staging_ok=True, attempt_available=True, apfs_prep_ok=True,
            continuity_ok=True, argv_ok=True, dispatched=True, launcher_exception=None,
            launcher_exit=0, runner_exit=0, runner_verdict="PASS", external_evidence_ok=False,
            reconcile_ok=True, cleanup_ok=True, outstanding_obligations=[], sealing_ok=True,
            first_substantive_failure="missing external evidence",
        )
        self.assertNotEqual(disp["verdict"], "PASS")
        self.assertEqual(disp["classification"], "EXTERNAL_EVIDENCE_FAILURE")


class TestR11FaultInjection(unittest.TestCase):
    """Section 11: 12 deliberate synthetic fault-injection detection checks."""

    def test_all_12_fault_injections_detected(self):
        # 1-4: Argv & external verification faults
        with tempfile.TemporaryDirectory() as td:
            fx = _make_full_synthetic_env(Path(td))
            good = preflight.build_launcher_argv(
                harness_dir=fx["hdir"], outer_dir=fx["outer_dir"], evidence_dir=fx["ev_dir"],
                approval_path=fx["approval_path"], attempt_id=fx["attempt_id"],
            )
            # F1: omitted 'run'
            f1 = good[:11] + good[12:]
            self.assertTrue(len(preflight.validate_launcher_argv_contract(f1, harness_dir=fx["hdir"], outer_dir=fx["outer_dir"], evidence_dir=fx["ev_dir"], approval_path=fx["approval_path"], attempt_id=fx["attempt_id"])) > 0)
            # F2: incorrect separator
            f2 = list(good); f2[7] = "--bad"
            self.assertTrue(len(preflight.validate_launcher_argv_contract(f2, harness_dir=fx["hdir"], outer_dir=fx["outer_dir"], evidence_dir=fx["ev_dir"], approval_path=fx["approval_path"], attempt_id=fx["attempt_id"])) > 0)
            # F3: incorrect evidence directory
            f3 = list(good); f3[6] = "/wrong/ev"
            self.assertTrue(len(preflight.validate_launcher_argv_contract(f3, harness_dir=fx["hdir"], outer_dir=fx["outer_dir"], evidence_dir=fx["ev_dir"], approval_path=fx["approval_path"], attempt_id=fx["attempt_id"])) > 0)
            # F4: missing external evidence verification flag
            f4 = good[:5] + good[7:]
            self.assertTrue(len(preflight.validate_launcher_argv_contract(f4, harness_dir=fx["hdir"], outer_dir=fx["outer_dir"], evidence_dir=fx["ev_dir"], approval_path=fx["approval_path"], attempt_id=fx["attempt_id"])) > 0)

            # F5 & F6: replaced fixture digest / disagreement between approved and staged
            fx["staged_sizes_p"].write_text('{"corrupt": true}\n')
            mp = json.loads(fx["meas_prov_p"].read_text())
            self.assertTrue(len(preflight.validate_measurement_staging(
                staging_record_path=fx["staging_p"], staged_fixture_sizes_path=fx["staged_sizes_p"],
                approval=fx["approval"], measurement_provenance=mp,
                expected_immutable_original_sha256=fx["orig_sha"], expected_original_path=fx["orig_sizes_p"],
            )) > 0)

            # F7: premature successful terminal classification blocked when sealing_ok=False
            d7 = coord_mod.determine_terminal_disposition(
                preflight_ok=True, staging_ok=True, attempt_available=True, apfs_prep_ok=True,
                continuity_ok=True, argv_ok=True, dispatched=True, launcher_exception=None,
                launcher_exit=0, runner_exit=0, runner_verdict="PASS", external_evidence_ok=True,
                reconcile_ok=True, cleanup_ok=True, outstanding_obligations=[], sealing_ok=False,
                first_substantive_failure="seal failed",
            )
            self.assertEqual(d7["classification"], "SEALING_FAILURE")

            # F8: missing cleanup transition / non-disposable state
            d8 = coord_mod.determine_terminal_disposition(
                preflight_ok=True, staging_ok=True, attempt_available=True, apfs_prep_ok=True,
                continuity_ok=True, argv_ok=True, dispatched=True, launcher_exception=None,
                launcher_exit=0, runner_exit=0, runner_verdict="PASS", external_evidence_ok=True,
                reconcile_ok=True, cleanup_ok=False, outstanding_obligations=[{"stage": 1}], sealing_ok=True,
                first_substantive_failure="cleanup missed",
            )
            self.assertEqual(d8["classification"], "CLEANUP_FAILURE")

            # F9 & F10: duplicate reservation & missing/malformed attempt record
            r_ok = ledger.reserve_attempt(fx["ledger_dir"], "synth-dup", "a" * 64, "b" * 64)
            self.assertTrue(r_ok["ok"])
            r_dup = ledger.reserve_attempt(fx["ledger_dir"], "synth-dup", "a" * 64, "b" * 64)
            self.assertFalse(r_dup["ok"])
            # Pre-existing outer launch record without attempt ledger -> refused
            fx["outer_dir"].mkdir(parents=True, exist_ok=True)
            (fx["outer_dir"] / "synth-orphan-launch.json").write_text("{}\n")
            r_orph = ledger.inspect_attempt(fx["ledger_dir"], "synth-orphan", outer_dir=fx["outer_dir"])
            self.assertFalse(r_orph["reusable"])

            # F11: ignored nonzero component result
            d11 = coord_mod.determine_terminal_disposition(
                preflight_ok=True, staging_ok=True, attempt_available=True, apfs_prep_ok=True,
                continuity_ok=True, argv_ok=True, dispatched=True, launcher_exception=None,
                launcher_exit=0, runner_exit=2, runner_verdict=None, external_evidence_ok=True,
                reconcile_ok=True, cleanup_ok=True, outstanding_obligations=[], sealing_ok=True,
                first_substantive_failure="runner exit 2",
            )
            self.assertEqual(d11["classification"], "RUNNER_NONZERO_EXIT")

            # F12: incorrect calibration block-size selection (2097152 > 65536)
            with self.assertRaises(ValueError):
                checks.stage_capacity_bounds("stage2_partial_main_copy", 458752, 356412, 2097152)


if __name__ == "__main__":
    unittest.main()
