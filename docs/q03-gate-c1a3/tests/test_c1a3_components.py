"""Isolated Python stdlib component unit tests for Gate C1-A3 (Section 7 A-D; C1A2-01..C1A2-05).

Preserves all applicable C1-A and C1-A2 behavioral assertions (with documented fixture updates for
C1A2-02 independent provenance records and C1A2-05 explicit binaries_dir and artifact digests)
and adds comprehensive coverage of:
  - Section 7A: CLI argument parsing, provenance loading, continuity, and nonzero dispatch
  - Section 7B: Individual artifact-path isolation and symlink/preservation checks
  - Section 7C: Synthetic APFS mount/eligibility and R9 calibration interval math
  - Section 7D: Mocked exceptional APFS cleanup and inventory verification
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

C1A3_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = C1A3_DIR.parent.parent
R9_DIR = REPO_ROOT / "docs/q03-harness-r9"

for p in (str(C1A3_DIR), str(R9_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import preflight  # noqa: E402
import apfs_capability_procedure as apfs_proc  # noqa: E402
import runner as r9_runner  # noqa: E402

PRESERVE_BYTES = subprocess.check_output(
    ["git", "show", "37ccbc10780270beb38ca3d45d57a69fd0fbe2d4:docs/q02-macos-harness-r2/preserve.sha256"],
    cwd=REPO_ROOT,
)
SYNTHETIC_ADAPTER_SHA = "a" * 64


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

    preserve_path = tmp / "preserve.sha256"
    preserve_path.write_bytes(PRESERVE_BYTES)

    sizes_p = meas_dir / "fixture-sizes.json"
    sizes_p.write_text('{"synthetic": true}\n')
    sizes_sha = preflight.sha256_file(sizes_p)

    meas_prov_p = meas_dir / "measurement-provenance.json"
    meas_prov = {
        "fixture_sizes_sha256": sizes_sha,
        "fixture_sizes_path": str(sizes_p),
        "adapter_sha256": SYNTHETIC_ADAPTER_SHA,
        "overlay_sha256": preflight.APPROVED_OVERLAY_SHA256,
        "uninstrumented_shim_sha256": preflight.APPROVED_UNINST_SHIM_SHA256,
        "candidate_commit": preflight.APPROVED_CANDIDATE_COMMIT,
    }
    meas_prov_p.write_text(json.dumps(meas_prov, indent=2) + "\n")
    meas_prov_sha = preflight.sha256_file(meas_prov_p)

    bin_u = bin_dir / "storage.uninstrumented.test"
    bin_i = bin_dir / "storage.instrumented.test"
    bin_u.write_bytes(b"synthetic-uninst-bin")
    bin_i.write_bytes(b"synthetic-inst-bin")
    sha_u = preflight.sha256_file(bin_u)
    sha_i = preflight.sha256_file(bin_i)

    build_prov_p = bin_dir / "build-provenance.json"
    build_prov = {
        "uninstrumented": sha_u,
        "instrumented": sha_i,
        "candidate_commit": preflight.APPROVED_CANDIDATE_COMMIT,
        "r9_manifest_sha256": preflight.APPROVED_R9_MANIFEST_SHA256,
    }
    build_prov_p.write_text(json.dumps(build_prov, indent=2) + "\n")
    build_prov_sha = preflight.sha256_file(build_prov_p)

    approval_path = op_root / "approval.json"
    approval = {
        "execution_authorized": execution_authorized,
        "serial_recalibration": False,
        "attempt_id": "opval-macos-c1b-synthetic",
        "evidence_dir": str(ev_dir),
        "fixtures_dir": str(fix_dir),
        "capped_scratch_mount": str(cap_dir),
        "measurement_dir": str(meas_dir),
        "binaries_dir": str(bin_dir),
        "matrix_path": str(r9_dir / "matrix.json"),
        "cases_path": str(r9_dir / "cases.json"),
        "fixture_sizes_path": str(sizes_p),
        "measurement_provenance_path": str(meas_prov_p),
        "build_provenance_path": str(build_prov_p),
        "binaries": {"uninstrumented": str(bin_u), "instrumented": str(bin_i)},
        "approved_binary_sha256": {"uninstrumented": sha_u, "instrumented": sha_i},
        "approved_fixture_sizes_sha256": sizes_sha,
        "approved_measurement_provenance_sha256": meas_prov_sha,
        "approved_build_provenance_sha256": build_prov_sha,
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
        "meas_prov_p": meas_prov_p,
        "build_prov_p": build_prov_p,
        "preserve_path": preserve_path,
        "bin_u": bin_u,
        "bin_i": bin_i,
        "sha_u": sha_u,
        "sha_i": sha_i,
        "sizes_sha": sizes_sha,
        "meas_prov_sha": meas_prov_sha,
        "build_prov_sha": build_prov_sha,
    }


def write_approval(fx: dict, obj: dict) -> None:
    fx["approval_path"].write_text(json.dumps(obj, indent=2) + "\n")


def cli_args(fx: dict, mode: str, r9_dir: Path = R9_DIR, include_prov: bool = True) -> list:
    argv = [
        "--mode", mode,
        "--r9-dir", str(r9_dir),
        "--approval", str(fx["approval_path"]),
        "--outer-dir", str(fx["outer_dir"]),
        "--op-root", str(fx["op_root"]),
        "--preserve-manifest", str(fx["preserve_path"]),
    ]
    if include_prov:
        argv += [
            "--build-provenance", str(fx["build_prov_p"]),
            "--measurement-provenance", str(fx["meas_prov_p"]),
        ]
    return argv


class TestSection7ACLIAndProvenance(unittest.TestCase):
    """Section 7A: CLI argument parsing, authorization semantics, provenance loading, and dispatch outcomes."""

    def test_7A_01_valid_complete_execute_cli_with_mocked_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            called = []
            res = preflight.run_cli(cli_args(fx, "execute"), dispatch_fn=lambda info: (called.append(info) or 0))
            self.assertTrue(res["ok"], res["errors"])
            self.assertEqual(res["status"], "DISPATCH_PASS")
            self.assertEqual(res["verdict"], "PASS")
            self.assertTrue(res["dispatched"])
            self.assertEqual(res["dispatch_rc"], 0)
            self.assertTrue(res["execution_authorized_result"])
            self.assertEqual(res["exit_code"], 0)
            self.assertEqual(len(called), 1)
            self.assertEqual(called[0]["total_helpers"], 44)

    def test_7A_02_validate_only_cli_never_dispatches_and_is_distinct_from_execute(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            called = []
            res = preflight.run_cli(
                cli_args(fx, "validate_only", include_prov=False),
                dispatch_fn=lambda info: (called.append(info) or 0),
            )
            self.assertTrue(res["ok"], res["errors"])
            self.assertEqual(res["status"], "STRUCTURAL_VALIDATION_PASS")
            self.assertEqual(res["verdict"], "STRUCTURAL_VALIDATION_ONLY")
            self.assertFalse(res["dispatched"])
            self.assertFalse(res["execution_authorized_result"])
            self.assertEqual(called, [])

    def test_7A_03_nonzero_mocked_dispatch_distinct_from_preflight_pass(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            called = []
            res = preflight.run_cli(cli_args(fx, "execute"), dispatch_fn=lambda info: (called.append(info) or 7))
            self.assertFalse(res["ok"])
            self.assertEqual(res["status"], "DISPATCH_NONZERO")
            self.assertEqual(res["verdict"], "INCONCLUSIVE")
            self.assertTrue(res["dispatched"])
            self.assertEqual(res["dispatch_rc"], 7)
            self.assertEqual(res["exit_code"], 7)
            self.assertFalse(res["execution_authorized_result"])
            self.assertEqual(len(called), 1)

    def test_7A_04_missing_mandatory_cli_arguments_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            # Missing --build-provenance and --measurement-provenance in execute mode
            res = preflight.run_cli(cli_args(fx, "execute", include_prov=False), dispatch_fn=lambda _: 0)
            self.assertFalse(res["ok"])
            self.assertEqual(res["status"], "CLI_MISSING_PROVENANCE")
            self.assertFalse(res["dispatched"])
            self.assertEqual(res["exit_code"], 2)
            # Missing --approval completely
            res2 = preflight.run_cli(["--mode", "validate_only"])
            self.assertFalse(res2["ok"])
            self.assertEqual(res2["status"], "CLI_ARGUMENT_ERROR")
            self.assertFalse(res2["dispatched"])

    def test_7A_05_missing_build_provenance_file_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            fx["build_prov_p"].unlink()
            called = []
            res = preflight.run_cli(cli_args(fx, "execute"), dispatch_fn=lambda _: (called.append(1) or 0))
            self.assertFalse(res["ok"])
            self.assertEqual(called, [])
            self.assertTrue(any("missing build_provenance record" in e for e in res["errors"]))

    def test_7A_06_incorrect_build_provenance_identity_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            fx["build_prov_p"].write_text(fx["build_prov_p"].read_text() + " ")
            called = []
            res = preflight.run_cli(cli_args(fx, "execute"), dispatch_fn=lambda _: (called.append(1) or 0))
            self.assertFalse(res["ok"])
            self.assertEqual(called, [])
            self.assertTrue(any("build_provenance digest mismatch" in e for e in res["errors"]))

    def test_7A_07_missing_measurement_provenance_file_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            fx["meas_prov_p"].unlink()
            called = []
            res = preflight.run_cli(cli_args(fx, "execute"), dispatch_fn=lambda _: (called.append(1) or 0))
            self.assertFalse(res["ok"])
            self.assertEqual(called, [])
            self.assertTrue(any("missing measurement_provenance record" in e for e in res["errors"]))

    def test_7A_08_incorrect_measurement_identity_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            fx["sizes_p"].write_text('{"unverified": true}\n')
            called = []
            res = preflight.run_cli(cli_args(fx, "execute"), dispatch_fn=lambda _: (called.append(1) or 0))
            self.assertFalse(res["ok"])
            self.assertEqual(called, [])
            self.assertTrue(any("measurement record digest mismatch" in e for e in res["errors"]))

    def test_7A_09_changed_approval_after_validation_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            called = []
            res = preflight.run_cli(
                cli_args(fx, "execute"),
                pre_dispatch_hook=lambda: fx["approval_path"].write_text(fx["approval_path"].read_text() + " "),
                dispatch_fn=lambda _: (called.append(1) or 0),
            )
            self.assertFalse(res["ok"])
            self.assertEqual(called, [])
            self.assertTrue(any("continuity drift on approval_sha256" in e for e in res["errors"]))

    def test_7A_10_changed_measurement_record_after_validation_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            called = []
            res = preflight.run_cli(
                cli_args(fx, "execute"),
                pre_dispatch_hook=lambda: fx["sizes_p"].write_text('{"tampered": true}\n'),
                dispatch_fn=lambda _: (called.append(1) or 0),
            )
            self.assertFalse(res["ok"])
            self.assertEqual(called, [])
            self.assertTrue(any("measurement record digest mismatch" in e for e in res["errors"]))

    def test_7A_11_changed_binary_identity_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            fx["bin_u"].write_bytes(b"tampered-binary")
            called = []
            res = preflight.run_cli(cli_args(fx, "execute"), dispatch_fn=lambda _: (called.append(1) or 0))
            self.assertFalse(res["ok"])
            self.assertEqual(called, [])
            self.assertTrue(any("actual executable digest mismatch" in e for e in res["errors"]))

    def test_7A_12_preserved_c1a2_authorization_and_namespace_checks(self):
        for bad_auth in (False, None, "true", 1, 0):
            with self.subTest(bad_auth=bad_auth), tempfile.TemporaryDirectory() as td:
                fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=bad_auth)
                called = []
                res = preflight.run_cli(cli_args(fx, "execute"), dispatch_fn=lambda _: (called.append(1) or 0))
                self.assertFalse(res["ok"])
                self.assertEqual(called, [])
        for bad_id in ("i2-macos-q03-001", "i2-linux-q03-001", "random-attempt"):
            with self.subTest(bad_id=bad_id), tempfile.TemporaryDirectory() as td:
                fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
                fx["approval"]["attempt_id"] = bad_id
                write_approval(fx, fx["approval"])
                res = preflight.run_cli(cli_args(fx, "execute"), dispatch_fn=lambda _: 0)
                self.assertFalse(res["ok"])
                self.assertTrue(any("outside approved operational namespace" in e for e in res["errors"]))

    def test_7A_13_serial_recalibration_prohibited_and_r9_obligations_intact(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=True)
            fx["approval"]["serial_recalibration"] = True
            write_approval(fx, fx["approval"])
            res = preflight.run_cli(cli_args(fx, "execute"), dispatch_fn=lambda _: 0)
            self.assertFalse(res["ok"])
            self.assertTrue(any("serial_recalibration must be boolean false" in e for e in res["errors"]))
        cases_obj = json.loads((R9_DIR / "cases.json").read_text())
        derived = r9_runner.derive_command_obligations(cases_obj)
        self.assertEqual(
            {k: len(v) for k, v in derived["per_cmd_helpers"].items()},
            {"ROW_D_OBS": 4, "ROW_D_OWN": 4, "ROW_E": 18, "ROW_E_COPY_OBS": 18},
        )
        self.assertEqual(len(derived["required_regression_tests"]), 6)

    def test_7A_14_outcome_classifications(self):
        cases = [
            ("preflight_refusal", dict(preflight_ok=False, launcher_exit=None, child_exit=None, stop_verdict=None, launcher_interrupted=False, cleanup_ok=True, manifest_ok=True, reconcile_ok=True), "PREFLIGHT_REFUSAL", "INCONCLUSIVE"),
            ("nonzero_child_exit", dict(preflight_ok=True, launcher_exit=1, child_exit=1, stop_verdict=None, launcher_interrupted=False, cleanup_ok=True, manifest_ok=True, reconcile_ok=True), "NONZERO_EXIT", "INCONCLUSIVE"),
            ("preserved_fail", dict(preflight_ok=True, launcher_exit=1, child_exit=1, stop_verdict="FAIL", launcher_interrupted=False, cleanup_ok=False, manifest_ok=False, reconcile_ok=False), "COMMAND_FAIL", "FAIL"),
            ("cleanup_uncertainty", dict(preflight_ok=True, launcher_exit=1, child_exit=1, stop_verdict=None, launcher_interrupted=False, cleanup_ok=False, manifest_ok=True, reconcile_ok=True), "CLEANUP_FAILURE", "INCONCLUSIVE"),
            ("clean_pass", dict(preflight_ok=True, launcher_exit=0, child_exit=0, stop_verdict=None, launcher_interrupted=False, cleanup_ok=True, manifest_ok=True, reconcile_ok=True), "OPERATIONAL_VALIDATION_PASS", "PASS"),
        ]
        for label, kw, want_cls, want_verd in cases:
            with self.subTest(label=label):
                out = preflight.classify_operational_outcome(**kw)
                self.assertEqual((out["classification"], out["verdict"]), (want_cls, want_verd))


class TestSection7BArtifactIsolation(unittest.TestCase):
    """Section 7B: Individual artifact-path isolation, symlinks, and preservation (C1A2-05)."""

    def test_7B_01_valid_approved_sibling_locations_pass(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            res = preflight.run_cli(cli_args(fx, "validate_only", include_prov=False))
            self.assertTrue(res["ok"], res["errors"])

    def test_7B_02_measurement_record_outside_measurement_dir_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            stray = fx["op_root"] / "stray-sizes.json"
            stray.write_text('{"synthetic": true}\n')
            fx["approval"]["fixture_sizes_path"] = str(stray)
            write_approval(fx, fx["approval"])
            res = preflight.run_cli(cli_args(fx, "validate_only", include_prov=False))
            self.assertFalse(res["ok"])
            self.assertTrue(any("fixture_sizes_path" in e and "measurement_dir" in e for e in res["errors"]))

    def test_7B_03_measurement_record_inside_fixtures_cleanup_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            fx["approval"]["fixture_sizes_path"] = str(fx["fix_dir"] / "fixture-sizes.json")
            write_approval(fx, fx["approval"])
            res = preflight.run_cli(cli_args(fx, "validate_only", include_prov=False))
            self.assertFalse(res["ok"])
            self.assertTrue(any("disposable fixtures_dir" in e for e in res["errors"]))

    def test_7B_04_binary_outside_approved_binaries_dir_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            other_bin = fx["op_root"] / "other-bin" / "storage.uninstrumented.test"
            other_bin.parent.mkdir()
            other_bin.write_bytes(b"synthetic-uninst-bin")
            fx["approval"]["binaries"]["uninstrumented"] = str(other_bin)
            write_approval(fx, fx["approval"])
            res = preflight.run_cli(cli_args(fx, "validate_only", include_prov=False))
            self.assertFalse(res["ok"])
            self.assertTrue(any("binaries.uninstrumented" in e and "binaries_dir" in e for e in res["errors"]))

    def test_7B_05_approval_record_outside_intended_operational_scope_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            outside_app = Path(td) / "outside-approval.json"
            shutil.copy2(fx["approval_path"], outside_app)
            fx["approval_path"] = outside_app
            res = preflight.run_cli(cli_args(fx, "validate_only", include_prov=False))
            self.assertFalse(res["ok"])
            self.assertTrue(any("approval_path" in e and "outside approved operational scope" in e for e in res["errors"]))

    def test_7B_06_unexpected_symlink_resolution_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            real_sizes = fx["meas_dir"] / "real-sizes.json"
            real_sizes.write_text('{"synthetic": true}\n')
            sym_sizes = fx["meas_dir"] / "sym-sizes.json"
            sym_sizes.symlink_to(real_sizes)
            fx["approval"]["fixture_sizes_path"] = str(sym_sizes)
            write_approval(fx, fx["approval"])
            res = preflight.run_cli(cli_args(fx, "validate_only", include_prov=False))
            self.assertFalse(res["ok"])
            self.assertTrue(any("unexpected symlink" in e for e in res["errors"]))

    def test_7B_07_unrelated_existing_material_rejected_and_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            fx = make_env_fixture(Path(td), R9_DIR, execution_authorized=False)
            fx["ev_dir"].mkdir()
            unrelated = fx["ev_dir"] / "keep.txt"
            unrelated.write_text("precious")
            res = preflight.run_cli(cli_args(fx, "validate_only", include_prov=False))
            self.assertFalse(res["ok"])
            self.assertTrue(any("existing unrelated material" in e for e in res["errors"]))
            self.assertEqual(unrelated.read_text(), "precious")


class TestSection7CAPFSAndCalibrationLogic(unittest.TestCase):
    """Section 7C: Synthetic APFS mount eligibility & R9 calibration math (C1A2-01, C1A2-04)."""

    MOUNT_OK = "/dev/disk9s1 on /private/tmp/drydock-c1a3-apfs-scratch/mnt-stage1 (apfs, local, nodev, nosuid, nobrowse)\n"

    def test_7C_01_literal_tmp_and_canonical_private_tmp_paths(self):
        lit = Path("/tmp/drydock-c1a3-apfs-scratch/mnt-stage1")
        canon = Path("/private/tmp/drydock-c1a3-apfs-scratch/mnt-stage1")
        res = apfs_proc.evaluate_stage_eligibility(
            stage=1, mount_path=lit, canonical_mount_path=canon,
            mount_cmd_rc=0, mount_stdout=self.MOUNT_OK,
            st_dev=9991, host_st_dev=100, prior_stage_devs=[],
            total_bytes=16736256, avail_bytes=16359424,
            f_frsize=4096, f_bsize=2097152, host_avail_bytes=10 * 1024**3,
            directory_entries=[],
        )
        self.assertTrue(res["ok"], res["errors"])
        self.assertTrue(res["fs_is_apfs"])
        self.assertEqual(res["mount_record"]["fstype"], "apfs")

    def test_7C_02_incorrect_mount_identity_missing_record_and_failed_mount_cmd(self):
        canon = Path("/private/tmp/drydock-c1a3-apfs-scratch/mnt-stage1")
        # Wrong fstype (hfs)
        bad_fs = "/dev/disk9s1 on /private/tmp/drydock-c1a3-apfs-scratch/mnt-stage1 (hfs, local)\n"
        r1 = apfs_proc.evaluate_stage_eligibility(
            stage=1, mount_path=canon, canonical_mount_path=canon,
            mount_cmd_rc=0, mount_stdout=bad_fs,
            st_dev=9991, host_st_dev=100, prior_stage_devs=[],
            total_bytes=16736256, avail_bytes=16359424,
            f_frsize=4096, f_bsize=2097152, host_avail_bytes=10 * 1024**3,
            directory_entries=[],
        )
        self.assertFalse(r1["ok"])
        self.assertTrue(any("expected 'apfs'" in e for e in r1["errors"]))

        # Missing mount record
        r2 = apfs_proc.evaluate_stage_eligibility(
            stage=1, mount_path=canon, canonical_mount_path=canon,
            mount_cmd_rc=0, mount_stdout="/dev/disk3s1 on / (apfs, local)\n",
            st_dev=9991, host_st_dev=100, prior_stage_devs=[],
            total_bytes=16736256, avail_bytes=16359424,
            f_frsize=4096, f_bsize=2097152, host_avail_bytes=10 * 1024**3,
            directory_entries=[],
        )
        self.assertFalse(r2["ok"])
        self.assertTrue(any("not present in /sbin/mount" in e for e in r2["errors"]))

        # Failed mount command
        r3 = apfs_proc.evaluate_stage_eligibility(
            stage=1, mount_path=canon, canonical_mount_path=canon,
            mount_cmd_rc=1, mount_stdout="",
            st_dev=9991, host_st_dev=100, prior_stage_devs=[],
            total_bytes=16736256, avail_bytes=16359424,
            f_frsize=4096, f_bsize=2097152, host_avail_bytes=10 * 1024**3,
            directory_entries=[],
        )
        self.assertFalse(r3["ok"])
        self.assertTrue(any("mount inventory command failed" in e for e in r3["errors"]))

    def test_7C_03_device_distinctness_emptiness_capacity_and_host_reserve(self):
        canon = Path("/private/tmp/drydock-c1a3-apfs-scratch/mnt-stage1")
        base = dict(
            stage=2, mount_path=canon, canonical_mount_path=canon,
            mount_cmd_rc=0, mount_stdout=self.MOUNT_OK,
            st_dev=9992, host_st_dev=100, prior_stage_devs=[9991],
            total_bytes=16736256, avail_bytes=16359424,
            f_frsize=4096, f_bsize=2097152, host_avail_bytes=10 * 1024**3,
            directory_entries=[],
        )
        self.assertTrue(apfs_proc.evaluate_stage_eligibility(**base)["ok"])

        # Repeated device
        r_rep = apfs_proc.evaluate_stage_eligibility(**{**base, "st_dev": 9991})
        self.assertFalse(r_rep["ok"])
        self.assertTrue(any("repeats prior stage device" in e for e in r_rep["errors"]))

        # Nonempty directory (e.g. .fseventsd)
        r_nonempty = apfs_proc.evaluate_stage_eligibility(**{**base, "directory_entries": [".fseventsd"]})
        self.assertFalse(r_nonempty["ok"])
        self.assertFalse(r_nonempty["directory_empty"])
        self.assertEqual(r_nonempty["directory_entries_before_write"], [".fseventsd"])

        # Capacity above 16 MiB maximum
        r_cap = apfs_proc.evaluate_stage_eligibility(**{**base, "total_bytes": 16777217})
        self.assertFalse(r_cap["ok"])
        self.assertTrue(any("outside (0, 16777216]" in e for e in r_cap["errors"]))

        # Insufficient host reserve
        r_res = apfs_proc.evaluate_stage_eligibility(**{**base, "host_avail_bytes": 2147483647})
        self.assertFalse(r_res["ok"])
        self.assertTrue(any("reserve" in e for e in r_res["errors"]))

    def test_7C_04_r9_calibration_math_apfs_block_size_and_boundaries(self):
        # C1-A2 observed APFS values (f_frsize=4096, f_bsize=2097152) with synthetic 512 KiB fixtures -> EMPTY intervals!
        r_empty = apfs_proc.evaluate_r9_calibration_math(
            f_frsize=4096, f_bsize=2097152,
            measured_main_size=524288, measured_wal_size=524288,
            total_bytes=16736256, avail_bytes=16359424,
        )
        self.assertFalse(r_empty["ok"])
        self.assertEqual(r_empty["verdict"], "INCONCLUSIVE")
        self.assertEqual(r_empty["r9_block_size"], 2097152)
        self.assertEqual(r_empty["min_main_required_for_nonempty_stage2"], 4194304)
        self.assertEqual(r_empty["min_wal_required_for_nonempty_stage3"], 4194304)
        self.assertFalse(r_empty["stages"]["stage2_partial_main_copy"]["nonempty"])
        self.assertFalse(r_empty["stages"]["stage3_partial_wal_copy"]["nonempty"])

        # Exact mathematical boundary: main = 4194304, wal = 4194304 with B = 2097152 -> singleton nonempty intervals
        r_bound = apfs_proc.evaluate_r9_calibration_math(
            f_frsize=4096, f_bsize=2097152,
            measured_main_size=4194304, measured_wal_size=4194304,
            total_bytes=16736256, avail_bytes=16359424,
        )
        self.assertTrue(r_bound["ok"], r_bound["errors"])
        self.assertEqual(r_bound["stages"]["stage2_partial_main_copy"]["bound_min"], 2097152)
        self.assertEqual(r_bound["stages"]["stage2_partial_main_copy"]["bound_max"], 2097152)
        self.assertEqual(r_bound["stages"]["stage3_partial_wal_copy"]["bound_min"], 6291456)
        self.assertEqual(r_bound["stages"]["stage3_partial_wal_copy"]["bound_max"], 6291456)

        # Exact 1-byte below boundary -> empty
        r_below = apfs_proc.evaluate_r9_calibration_math(
            f_frsize=4096, f_bsize=2097152,
            measured_main_size=4194303, measured_wal_size=4194304,
            total_bytes=16736256, avail_bytes=16359424,
        )
        self.assertFalse(r_below["ok"])
        self.assertFalse(r_below["stages"]["stage2_partial_main_copy"]["nonempty"])

        # Nonempty interval with f_frsize=4096, f_bsize=4096 (e.g. ext4)
        r_ext4 = apfs_proc.evaluate_r9_calibration_math(
            f_frsize=4096, f_bsize=4096,
            measured_main_size=524288, measured_wal_size=524288,
            total_bytes=16777216, avail_bytes=16000000,
        )
        self.assertTrue(r_ext4["ok"], r_ext4["errors"])
        self.assertEqual(r_ext4["r9_block_size"], 4096)

        # Unsupported/unavailable block-size values
        for bad_fr, bad_b in ((0, 4096), (-1, 4096), (4096, 0), (None, 4096), (True, 4096)):
            with self.subTest(bad_fr=bad_fr, bad_b=bad_b):
                r_bad = apfs_proc.evaluate_r9_calibration_math(
                    f_frsize=bad_fr, f_bsize=bad_b,
                    measured_main_size=524288, measured_wal_size=524288,
                    total_bytes=16736256, avail_bytes=16359424,
                )
                self.assertFalse(r_bad["ok"])
                self.assertEqual(r_bad["verdict"], "INCONCLUSIVE")


class TestSection7DExceptionalCleanup(unittest.TestCase):
    """Section 7D: Mocked exceptional APFS cleanup, detachment confirmation, and inventory verification (C1A2-04)."""

    def _make_res(self, tmp: Path, stage: int, attached: bool = True):
        img = tmp / f"c1a3-stage{stage}.dmg"
        mnt = tmp / f"mnt-stage{stage}"
        img.write_bytes(b"fake-dmg")
        mnt.mkdir()
        return {
            "stage": stage,
            "image_path": str(img),
            "mount_path": str(mnt),
            "canonical_mount_path": str(mnt.resolve()),
            "attached": attached,
        }

    def test_7D_01_successful_attachment_and_detachment_cleans_all_owned(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "scratch"
            root.mkdir()
            r1 = self._make_res(root, 1, attached=True)

            def fake_cmd(step, argv):
                if step.startswith("EJECT_"):
                    return 0, "ejected", ""
                if step.startswith("VERIFY_DETACH_") or step == "MOUNT_AFTER":
                    return 0, "/dev/disk3s1 on / (apfs, local)\n", ""
                if step == "HDIUTIL_INFO_AFTER":
                    return 0, "hdi-clean\n", ""
                return 0, "", ""

            cl = apfs_proc.cleanup_owned_resources(
                owned_resources=[r1], scratch_root=root,
                mounts_before_rc=0, mounts_before_stdout="/dev/disk3s1 on / (apfs, local)\n",
                hdi_before_rc=0, hdi_before_stdout="hdi-clean\n",
                run_cmd_fn=fake_cmd,
            )
            self.assertTrue(cl["ok"], cl["errors"])
            self.assertEqual(len(cl["detached_mounts"]), 1)
            self.assertEqual(len(cl["unlinked_images"]), 1)
            self.assertEqual(cl["preserved_images"], [])
            self.assertTrue(cl["scratch_root_absent"])

    def test_7D_02_unsuccessful_attachment_unlinks_unattached_image_cleanly(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "scratch"
            root.mkdir()
            r1 = self._make_res(root, 1, attached=False)
            calls = []

            def fake_cmd(step, argv):
                calls.append(step)
                if step == "MOUNT_AFTER":
                    return 0, "m-before\n", ""
                if step == "HDIUTIL_INFO_AFTER":
                    return 0, "h-before\n", ""
                return 0, "", ""

            cl = apfs_proc.cleanup_owned_resources(
                owned_resources=[r1], scratch_root=root,
                mounts_before_rc=0, mounts_before_stdout="m-before\n",
                hdi_before_rc=0, hdi_before_stdout="h-before\n",
                run_cmd_fn=fake_cmd,
            )
            self.assertTrue(cl["ok"], cl["errors"])
            self.assertFalse(any(c.startswith("EJECT_") for c in calls))
            self.assertEqual(len(cl["unlinked_images"]), 1)
            self.assertTrue(cl["scratch_root_absent"])

    def test_7D_03_failed_ejection_retains_image_and_mount_dir_and_prevents_pass(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "scratch"
            root.mkdir()
            r1 = self._make_res(root, 1, attached=True)

            def fake_cmd(step, argv):
                if step.startswith("EJECT_"):
                    return 1, "", "Resource busy"
                if step == "MOUNT_AFTER":
                    return 0, "m-before\n", ""
                if step == "HDIUTIL_INFO_AFTER":
                    return 0, "h-before\n", ""
                return 0, "", ""

            cl = apfs_proc.cleanup_owned_resources(
                owned_resources=[r1], scratch_root=root,
                mounts_before_rc=0, mounts_before_stdout="m-before\n",
                hdi_before_rc=0, hdi_before_stdout="h-before\n",
                run_cmd_fn=fake_cmd,
            )
            self.assertFalse(cl["ok"])
            self.assertTrue(Path(r1["image_path"]).exists())
            self.assertTrue(Path(r1["mount_path"]).exists())
            self.assertEqual(cl["preserved_images"], [r1["image_path"]])
            self.assertEqual(cl["unresolved_mounts"], [r1["canonical_mount_path"]])
            self.assertTrue(len(cl["outstanding_obligations"]) >= 1)

    def test_7D_04_unconfirmed_detachment_still_in_mount_table_retains_image(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "scratch"
            root.mkdir()
            r1 = self._make_res(root, 1, attached=True)
            still_mounted = f"/dev/disk9s1 on {r1['canonical_mount_path']} (apfs, local)\n"

            def fake_cmd(step, argv):
                if step.startswith("EJECT_"):
                    return 0, "claimed ok", ""
                if step.startswith("VERIFY_DETACH_") or step == "MOUNT_AFTER":
                    return 0, still_mounted, ""
                if step == "HDIUTIL_INFO_AFTER":
                    return 0, "h-before\n", ""
                return 0, "", ""

            cl = apfs_proc.cleanup_owned_resources(
                owned_resources=[r1], scratch_root=root,
                mounts_before_rc=0, mounts_before_stdout="m-before\n",
                hdi_before_rc=0, hdi_before_stdout="h-before\n",
                run_cmd_fn=fake_cmd,
            )
            self.assertFalse(cl["ok"])
            self.assertTrue(Path(r1["image_path"]).exists())
            self.assertEqual(cl["preserved_images"], [r1["image_path"]])
            self.assertTrue(any("still present in /sbin/mount" in e for e in cl["errors"]))

    def test_7D_05_partial_provisioning_and_inventory_disagreements_and_failed_inventory_cmds(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "scratch"
            root.mkdir()
            r1 = self._make_res(root, 1, attached=True)
            r2 = self._make_res(root, 2, attached=False)

            def fake_cmd(step, argv):
                if step.startswith("EJECT_"):
                    return 0, "", ""
                if step.startswith("VERIFY_DETACH_"):
                    return 0, "m-before\n", ""
                if step == "MOUNT_AFTER":
                    return 0, "m-different\n", ""
                if step == "HDIUTIL_INFO_AFTER":
                    return 1, "", "hdiutil failed"
                return 0, "", ""

            cl = apfs_proc.cleanup_owned_resources(
                owned_resources=[r1, r2], scratch_root=root,
                mounts_before_rc=0, mounts_before_stdout="m-before\n",
                hdi_before_rc=0, hdi_before_stdout="h-before\n",
                run_cmd_fn=fake_cmd,
            )
            self.assertFalse(cl["ok"])
            self.assertFalse(cl["mounts_restored_identical"])
            self.assertFalse(cl["attachments_commands_ok"])
            self.assertFalse(cl["attachments_restored_identical"])
            self.assertTrue(any("mount inventory differed" in e for e in cl["errors"]))
            self.assertTrue(any("hdiutil info command failed" in e for e in cl["errors"]))


if __name__ == "__main__":
    unittest.main()
