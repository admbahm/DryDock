"""Isolated Python stdlib unit tests for Gate C1-A2 administrative preflight (C1A-02, C1A-03, C1A-04)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

C1A2_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = C1A2_DIR.parent.parent
R9_DIR = REPO_ROOT / "docs/q03-harness-r9"

for p in (str(C1A2_DIR), str(R9_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import preflight  # noqa: E402
import runner as r9_runner  # noqa: E402

PRESERVE_BYTES = subprocess.check_output(
    ["git", "show", "37ccbc10780270beb38ca3d45d57a69fd0fbe2d4:docs/q02-macos-harness-r2/preserve.sha256"],
    cwd=REPO_ROOT,
)


def make_env_fixture(tmp: Path, r9_dir: Path, execution_authorized=False) -> dict:
    op_root = tmp / "opval-root"
    op_root.mkdir()
    ev_dir = op_root / "evidence"
    outer_dir = op_root / "outer"
    fix_dir = op_root / "fixtures"
    cap_dir = op_root / "cap-mounts"
    meas_dir = op_root / "measurement"
    bin_dir = op_root / "bin"
    meas_dir.mkdir()
    bin_dir.mkdir()
    sizes_p = meas_dir / "fixture-sizes.json"
    sizes_p.write_text('{"synthetic": true}\n')
    bin_u = bin_dir / "storage.uninstrumented.test"
    bin_i = bin_dir / "storage.instrumented.test"
    bin_u.write_bytes(b"synthetic-uninst-bin")
    bin_i.write_bytes(b"synthetic-inst-bin")
    sha_u = preflight.sha256_file(bin_u)
    sha_i = preflight.sha256_file(bin_i)

    approval_path = op_root / "approval.json"
    approval = {
        "execution_authorized": execution_authorized,
        "serial_recalibration": False,
        "attempt_id": "opval-macos-c1b-synthetic",
        "evidence_dir": str(ev_dir),
        "fixtures_dir": str(fix_dir),
        "capped_scratch_mount": str(cap_dir),
        "measurement_dir": str(meas_dir),
        "matrix_path": str(r9_dir / "matrix.json"),
        "cases_path": str(r9_dir / "cases.json"),
        "fixture_sizes_path": str(sizes_p),
        "binaries": {"uninstrumented": str(bin_u), "instrumented": str(bin_i)},
        "approved_binary_sha256": {"uninstrumented": sha_u, "instrumented": sha_i},
    }
    approval_path.write_text(json.dumps(approval, indent=2) + "\n")
    return {
        "op_root": op_root,
        "approval_path": approval_path,
        "approval": approval,
        "outer_dir": outer_dir,
        "ev_dir": ev_dir,
        "fix_dir": fix_dir,
        "cap_dir": cap_dir,
        "meas_dir": meas_dir,
        "bin_dir": bin_dir,
        "sizes_p": sizes_p,
        "bin_u": bin_u,
        "bin_i": bin_i,
        "build_prov": {"uninstrumented": sha_u, "instrumented": sha_i},
    }


def write_approval(fx: dict, obj: dict) -> None:
    fx["approval_path"].write_text(json.dumps(obj, indent=2) + "\n")


class TestSection6AAuthorizationSemantics(unittest.TestCase):
    """Section 6A: Authorization Semantics (10 behavioral cases; C1A-02, documented PF-UT01 correction)."""

    def test_PF_UT01a_validate_only_with_auth_false_passes_and_never_dispatches(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            called = []
            res = preflight.run_preflight(
                mode="validate_only", r9_dir=R9_DIR, approval_path=fx["approval_path"],
                outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES,
                build_provenance=fx["build_prov"], dispatch_fn=lambda info: (called.append(info) or 0),
            )
            self.assertTrue(res["ok"], res["errors"])
            self.assertFalse(res["dispatched"])
            self.assertEqual(called, [])
            self.assertEqual(res["verified_inputs"]["total_helpers"], 44)

    def test_PF_UT01b_execute_mode_with_auth_true_permits_mocked_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            called = []
            res = preflight.run_preflight(
                mode="execute", r9_dir=R9_DIR, approval_path=fx["approval_path"],
                outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES,
                build_provenance=fx["build_prov"], dispatch_fn=lambda info: (called.append(info) or 0),
            )
            self.assertTrue(res["ok"], res["errors"])
            self.assertTrue(res["dispatched"])
            self.assertEqual(len(called), 1)

    def test_C1A2_A03_execute_mode_with_auth_false_prevents_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            called = []
            res = preflight.run_preflight(
                mode="execute", r9_dir=R9_DIR, approval_path=fx["approval_path"],
                outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES,
                build_provenance=fx["build_prov"], dispatch_fn=lambda _: called.append(1),
            )
            self.assertFalse(res["ok"])
            self.assertEqual(res["verdict"], "INCONCLUSIVE")
            self.assertEqual(called, [])

    def test_C1A2_A04_missing_authorization_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            del fx["approval"]["execution_authorized"]
            write_approval(fx, fx["approval"])
            res = preflight.run_preflight(mode="execute", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("missing mandatory approval.json field: execution_authorized" in e for e in res["errors"]))

    def test_C1A2_A05_null_and_non_bool_authorization_rejected(self):
        for bad_val in (None, "true", 1, 0):
            with self.subTest(bad_val=bad_val), tempfile.TemporaryDirectory() as td:
                fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=bad_val)
                res = preflight.run_preflight(mode="execute", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
                self.assertFalse(res["ok"])
                self.assertTrue(any("JSON boolean" in e for e in res["errors"]))

    def test_C1A2_A06_missing_serial_recalibration_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            del fx["approval"]["serial_recalibration"]
            write_approval(fx, fx["approval"])
            res = preflight.run_preflight(mode="execute", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("serial_recalibration" in e for e in res["errors"]))

    def test_C1A2_A07_prohibited_serial_recalibration_true_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            fx["approval"]["serial_recalibration"] = True
            write_approval(fx, fx["approval"])
            res = preflight.run_preflight(mode="execute", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("serial_recalibration must be boolean false" in e for e in res["errors"]))

    def test_C1A2_A08_invalid_or_formal_namespace_rejected(self):
        for bad_id in ("i2-macos-q03-001", "i2-linux-q03-001", "random-attempt"):
            with self.subTest(bad_id=bad_id), tempfile.TemporaryDirectory() as td:
                fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
                fx["approval"]["attempt_id"] = bad_id
                write_approval(fx, fx["approval"])
                res = preflight.run_preflight(mode="execute", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
                self.assertFalse(res["ok"])
                self.assertTrue(any("outside approved operational namespace" in e for e in res["errors"]))


class TestSection6BPathIsolation(unittest.TestCase):
    """Section 6B: Path Isolation & Ownership (10 behavioral cases; C1A-03)."""

    def test_C1A2_B01_valid_sibling_directories_pass(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            res = preflight.run_preflight(mode="validate_only", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertTrue(res["ok"], res["errors"])

    def test_C1A2_B02_identical_paths_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            res = preflight.run_preflight(mode="validate_only", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["ev_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("overlapping operational paths" in e for e in res["errors"]))

    def test_C1A2_B03_evidence_nested_beneath_fixtures_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            fx["approval"]["evidence_dir"] = str(fx["fix_dir"] / "nested-ev")
            write_approval(fx, fx["approval"])
            res = preflight.run_preflight(mode="validate_only", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("overlapping operational paths" in e for e in res["errors"]))

    def test_C1A2_B04_fixtures_nested_beneath_evidence_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            fx["approval"]["fixtures_dir"] = str(fx["ev_dir"] / "nested-fix")
            write_approval(fx, fx["approval"])
            res = preflight.run_preflight(mode="validate_only", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("overlapping operational paths" in e for e in res["errors"]))

    def test_C1A2_B05_launcher_evidence_nested_beneath_fixtures_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            res = preflight.run_preflight(mode="validate_only", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["fix_dir"] / "outer", op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("overlapping operational paths" in e for e in res["errors"]))

    def test_C1A2_B06_measurement_dir_nested_inside_fixtures_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            fx["approval"]["measurement_dir"] = str(fx["fix_dir"] / "meas")
            write_approval(fx, fx["approval"])
            res = preflight.run_preflight(mode="validate_only", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("overlapping operational paths" in e for e in res["errors"]))

    def test_C1A2_B07_overlapping_scratch_and_fixtures_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            fx["approval"]["capped_scratch_mount"] = str(fx["fix_dir"] / "cap")
            write_approval(fx, fx["approval"])
            res = preflight.run_preflight(mode="validate_only", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("overlapping operational paths" in e for e in res["errors"]))

    def test_C1A2_B08_unexpected_symlink_in_evidence_dir_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            real_tgt = fx["op_root"] / "real-target"
            real_tgt.mkdir()
            sym = fx["op_root"] / "sym-ev"
            sym.symlink_to(real_tgt)
            fx["approval"]["evidence_dir"] = str(sym)
            write_approval(fx, fx["approval"])
            res = preflight.run_preflight(mode="validate_only", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("unexpected symlink" in e for e in res["errors"]))

    def test_C1A2_B09_existing_unrelated_material_in_evidence_dir_rejected_and_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            fx["ev_dir"].mkdir()
            unrelated = fx["ev_dir"] / "keep.txt"
            unrelated.write_text("precious")
            res = preflight.run_preflight(mode="validate_only", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("existing unrelated material" in e for e in res["errors"]))
            self.assertEqual(unrelated.read_text(), "precious")

    def test_C1A2_B10_path_outside_op_root_or_relative_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            fx["approval"]["evidence_dir"] = "relative/ev"
            write_approval(fx, fx["approval"])
            res = preflight.run_preflight(mode="validate_only", r9_dir=R9_DIR, approval_path=fx["approval_path"], outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("invalid path value" in e for e in res["errors"]))


class TestSection6CVerifiedInputContinuity(unittest.TestCase):
    """Section 6C: Verified Input Continuity (8 behavioral cases; C1A-04)."""

    def test_C1A2_C01_changed_approval_after_validation_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            called = []

            def tamper_approval():
                fx["approval_path"].write_text(fx["approval_path"].read_text() + " ")

            res = preflight.run_preflight(
                mode="execute", r9_dir=R9_DIR, approval_path=fx["approval_path"],
                outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES,
                build_provenance=fx["build_prov"], pre_dispatch_hook=tamper_approval,
                dispatch_fn=lambda _: called.append(1),
            )
            self.assertFalse(res["ok"])
            self.assertEqual(called, [])
            self.assertTrue(any("continuity drift on approval_sha256" in e for e in res["errors"]))

    def test_C1A2_C02_changed_cases_json_after_validation_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            r9_copy = Path(td) / "r9-copy"
            shutil.copytree(R9_DIR, r9_copy)
            fx = make_env_fixture(Path(td), r9_copy, execution_authorized=True)
            called = []

            def tamper_cases():
                (r9_copy / "cases.json").write_text((r9_copy / "cases.json").read_text() + " ")

            res = preflight.run_preflight(
                mode="execute", r9_dir=r9_copy, approval_path=fx["approval_path"],
                outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES,
                build_provenance=fx["build_prov"], pre_dispatch_hook=tamper_cases,
                dispatch_fn=lambda _: called.append(1),
            )
            self.assertFalse(res["ok"])
            self.assertEqual(called, [])
            self.assertTrue(any("continuity drift on cases_sha256" in e for e in res["errors"]))

    def test_C1A2_C03_changed_measurement_record_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            called = []
            res = preflight.run_preflight(
                mode="execute", r9_dir=R9_DIR, approval_path=fx["approval_path"],
                outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES,
                build_provenance=fx["build_prov"],
                pre_dispatch_hook=lambda: fx["sizes_p"].write_text('{"tampered": true}\n'),
                dispatch_fn=lambda _: called.append(1),
            )
            self.assertFalse(res["ok"])
            self.assertEqual(called, [])
            self.assertTrue(any("measurement record drift" in e for e in res["errors"]))

    def test_C1A2_C04_missing_mandatory_measurement_record_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            fx["sizes_p"].unlink()
            called = []
            res = preflight.run_preflight(
                mode="execute", r9_dir=R9_DIR, approval_path=fx["approval_path"],
                outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES,
                build_provenance=fx["build_prov"], dispatch_fn=lambda _: called.append(1),
            )
            self.assertFalse(res["ok"])
            self.assertEqual(called, [])
            self.assertTrue(any("missing mandatory measurement record" in e for e in res["errors"]))

    def test_C1A2_C05_incorrect_actual_binary_identity_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            fx["bin_u"].write_bytes(b"tampered-binary")
            called = []
            res = preflight.run_preflight(
                mode="execute", r9_dir=R9_DIR, approval_path=fx["approval_path"],
                outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES,
                build_provenance=fx["build_prov"], dispatch_fn=lambda _: called.append(1),
            )
            self.assertFalse(res["ok"])
            self.assertEqual(called, [])
            self.assertTrue(any("actual executable digest mismatch" in e for e in res["errors"]))

    def test_C1A2_C06_missing_binary_provenance_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            called = []
            res = preflight.run_preflight(
                mode="execute", r9_dir=R9_DIR, approval_path=fx["approval_path"],
                outer_dir=fx["outer_dir"], op_root=fx["op_root"], preserve_manifest_bytes=PRESERVE_BYTES,
                build_provenance=None, dispatch_fn=lambda _: called.append(1),
            )
            self.assertFalse(res["ok"])
            self.assertEqual(called, [])
            self.assertTrue(any("missing independent build_provenance" in e for e in res["errors"]))

    def test_C1A2_C07_r9_runner_obligation_integration_check(self):
        cases_obj = json.loads((R9_DIR / "cases.json").read_text())
        derived = r9_runner.derive_command_obligations(cases_obj)
        self.assertEqual({k: len(v) for k, v in derived["per_cmd_helpers"].items()}, {"ROW_D_OBS": 4, "ROW_D_OWN": 4, "ROW_E": 18, "ROW_E_COPY_OBS": 18})
        self.assertEqual(len(derived["required_regression_tests"]), 6)


class TestSection6DOutcomeInterpretation(unittest.TestCase):
    """Section 6D: Operational Outcome Classification (6 behavioral cases; C1A-04)."""

    def test_C1A2_D01_outcome_classifications(self):
        cases = [
            ("preflight_refusal", dict(preflight_ok=False, launcher_exit=None, child_exit=None, stop_verdict=None, launcher_interrupted=False, cleanup_ok=True, manifest_ok=True, reconcile_ok=True), "PREFLIGHT_REFUSAL", "INCONCLUSIVE"),
            ("nonzero_child_exit", dict(preflight_ok=True, launcher_exit=1, child_exit=1, stop_verdict=None, launcher_interrupted=False, cleanup_ok=True, manifest_ok=True, reconcile_ok=True), "NONZERO_EXIT", "INCONCLUSIVE"),
            ("preserved_fail", dict(preflight_ok=True, launcher_exit=1, child_exit=1, stop_verdict="FAIL", launcher_interrupted=False, cleanup_ok=False, manifest_ok=False, reconcile_ok=False), "COMMAND_FAIL", "FAIL"),
            ("cleanup_uncertainty", dict(preflight_ok=True, launcher_exit=1, child_exit=1, stop_verdict=None, launcher_interrupted=False, cleanup_ok=False, manifest_ok=True, reconcile_ok=True), "CLEANUP_FAILURE", "INCONCLUSIVE"),
            ("missing_seal", dict(preflight_ok=True, launcher_exit=1, child_exit=1, stop_verdict=None, launcher_interrupted=False, cleanup_ok=True, manifest_ok=False, reconcile_ok=True), "SEALING_FAILURE", "INCONCLUSIVE"),
            ("reconcile_fail", dict(preflight_ok=True, launcher_exit=0, child_exit=0, stop_verdict=None, launcher_interrupted=False, cleanup_ok=True, manifest_ok=True, reconcile_ok=False), "RECONCILIATION_FAILURE", "FAIL"),
            ("clean_pass", dict(preflight_ok=True, launcher_exit=0, child_exit=0, stop_verdict=None, launcher_interrupted=False, cleanup_ok=True, manifest_ok=True, reconcile_ok=True), "OPERATIONAL_VALIDATION_PASS", "PASS"),
        ]
        for label, kw, want_cls, want_verd in cases:
            with self.subTest(label=label):
                out = preflight.classify_operational_outcome(**kw)
                self.assertEqual((out["classification"], out["verdict"]), (want_cls, want_verd))


if __name__ == "__main__":
    unittest.main()
