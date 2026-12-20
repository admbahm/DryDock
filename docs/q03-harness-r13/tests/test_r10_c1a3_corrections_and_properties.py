"""Section 9 Expanded Unit and Deterministic Property Tests for Q03 Harness Revision 010 (C1A3-02..C1A3-06).

Uses Python standard library and synthetic inputs exclusively. No live diskutil, hdiutil,
Go compilation, or real launcher execution.
"""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

R10_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = R10_DIR.parent.parent
if str(R10_DIR) not in sys.path:
    sys.path.insert(0, str(R10_DIR))
if str(R10_DIR / "tests") not in sys.path:
    sys.path.insert(0, str(R10_DIR / "tests"))

import checks  # noqa: E402
import reconcile  # noqa: E402
import preflight  # noqa: E402
import apfs_lifecycle as apfs  # noqa: E402
import synthetic_builder as sb  # noqa: E402

PRESERVE_BYTES = subprocess.check_output(
    ["git", "show", "37ccbc10780270beb38ca3d45d57a69fd0fbe2d4:docs/q02-macos-harness-r2/preserve.sha256"],
    cwd=REPO_ROOT,
)

# Preserved C1-A3 measured synthetic regression constants (Section 8)
C1A3_VALID_MAIN = 458752
C1A3_VALID_WAL = 362592
C1A3_FUTURE_MAIN = 458752
C1A3_FUTURE_WAL = 350232
C1A3_REP_MAIN = 458752
C1A3_REP_WAL = 356412
C1A3_ALLOC_BLOCK = 4096
C1A3_TOLERANCE = 16384
C1A3_APFS_PREF_IO = 2097152
C1A3_APFS_AVAIL = 16359424


def _make_fake_harness_dir(tmp: Path) -> tuple:
    """Create a synthetic self-contained frozen harness copy in tmp for preflight tests."""
    hdir = tmp / "r10-synthetic"
    hdir.mkdir()
    for fname in ("cases.json", "matrix.json", "overlay.go.txt", "hooks_uninstrumented.go.txt", "hooks_instrumented.go.txt", "launch.py", "runner.py"):
        shutil.copyfile(R10_DIR / fname, hdir / fname)
    entries = sorted(p for p in hdir.rglob("*") if p.is_file())
    mf = hdir / "frozen.sha256"
    mf.write_text("\n".join(f"{preflight.sha256_file(p)}  {p.relative_to(hdir)}" for p in entries) + "\n")
    return hdir, preflight.sha256_file(mf)


def _make_preflight_fixture(tmp: Path, execution_authorized: bool = True) -> dict:
    hdir, h_sha = _make_fake_harness_dir(tmp)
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
    sizes_p.write_text(json.dumps({"measured_main_size": C1A3_REP_MAIN, "measured_wal_size": C1A3_REP_WAL}) + "\n")
    sizes_sha = preflight.sha256_file(sizes_p)

    meas_prov_p = meas_dir / "measurement-provenance.json"
    meas_prov = {
        "provenance_kind": "measurement_only",
        "fixture_sizes_sha256": sizes_sha,
        "fixture_sizes_path": str(sizes_p),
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
    bin_u.write_bytes(b"synthetic-operational-uninst")
    bin_i.write_bytes(b"synthetic-operational-inst")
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
        "attempt_id": "opval-macos-c1b-r10-synthetic",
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
        "hdir": hdir, "h_sha": h_sha, "op_root": op_root, "approval_path": approval_path,
        "approval": approval, "outer_dir": outer_dir, "ev_dir": ev_dir, "fix_dir": fix_dir,
        "cap_dir": cap_dir, "meas_dir": meas_dir, "bin_dir": bin_dir, "sizes_p": sizes_p,
        "meas_prov_p": meas_prov_p, "meas_prov": meas_prov, "build_prov_p": build_prov_p,
        "build_prov": build_prov, "preserve_path": preserve_path, "bin_u": bin_u, "bin_i": bin_i,
        "sha_u": sha_u, "sha_i": sha_i, "sizes_sha": sizes_sha,
        "meas_prov_sha": meas_prov_sha, "build_prov_sha": build_prov_sha,
    }


def _cli_args(fx: dict, mode: str, include_prov: bool = True, extra: list = None) -> list:
    argv = [
        "--mode", mode,
        "--harness-dir", str(fx["hdir"]),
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
    if extra:
        argv += extra
    return argv


class TestGroupAAllocationUnitValidation(unittest.TestCase):
    """Section 9A: Allocation-unit validation (11 cases)."""

    def test_A01_observed_apfs_4096_2097152(self):
        out = checks.validate_allocation_block_size(4096, 2097152)
        self.assertEqual(out, {"allocation_block_size": 4096, "preferred_io_size": 2097152})

    def test_A02_equal_and_larger_preferred_io_and_upper_boundary(self):
        self.assertEqual(checks.validate_allocation_block_size(4096, 4096)["allocation_block_size"], 4096)
        self.assertEqual(checks.validate_allocation_block_size(4096, 1048576)["allocation_block_size"], 4096)
        self.assertEqual(checks.validate_allocation_block_size(65536, 65536)["allocation_block_size"], 65536)

    def test_A03_invalid_allocation_units_rejected(self):
        bad_cases = [
            ("zero", 0, 4096),
            ("negative", -4096, 4096),
            ("missing_none", None, 4096),
            ("bool_true", True, 4096),
            ("bool_false", False, 4096),
            ("float", 4096.0, 2097152),
            ("oversized", 65537, 2097152),
            ("contradictory_io_lt_alloc", 8192, 4096),
            ("invalid_io_zero", 4096, 0),
        ]
        for label, fr, bs in bad_cases:
            with self.subTest(label=label):
                with self.assertRaises(ValueError):
                    checks.validate_allocation_block_size(fr, bs)


class TestGroupBCalibrationArithmeticAndCrossVariant(unittest.TestCase):
    """Section 9B & Section 8: Calibration arithmetic and C1-A3 cross-variant verification."""

    def test_B01_original_r9_formula_impossible_on_c1a3_observations(self):
        r9_b = max(C1A3_ALLOC_BLOCK, C1A3_APFS_PREF_IO, 4096)
        self.assertEqual(r9_b, 2097152)
        # Stage 2: [2097152, 458752 - 2097152] = [2097152, -1638400] -> empty
        self.assertGreater(r9_b, C1A3_REP_MAIN - r9_b)
        # Stage 3: [458752 + 2097152, 458752 + 356412 - 2097152] = [2555904, -1281988] -> empty
        self.assertGreater(C1A3_REP_MAIN + r9_b, C1A3_REP_MAIN + C1A3_REP_WAL - r9_b)
        # R10 stage_capacity_bounds rejects oversized B=2097152 immediately
        with self.assertRaises(ValueError):
            checks.stage_capacity_bounds("stage2_partial_main_copy", C1A3_REP_MAIN, C1A3_REP_WAL, r9_b)

    def test_B02_r10_c1a3_cross_variant_and_representative_feasibility(self):
        # Compute R10 bounds & aligned targets from representative measurements
        b1 = checks.stage_capacity_bounds("stage1_scratch_mkdir", C1A3_REP_MAIN, C1A3_REP_WAL, C1A3_ALLOC_BLOCK)
        b2 = checks.stage_capacity_bounds("stage2_partial_main_copy", C1A3_REP_MAIN, C1A3_REP_WAL, C1A3_ALLOC_BLOCK)
        b3 = checks.stage_capacity_bounds("stage3_partial_wal_copy", C1A3_REP_MAIN, C1A3_REP_WAL, C1A3_ALLOC_BLOCK)
        self.assertEqual((b1["bound_min"], b1["bound_max"]), (0, 4096))
        self.assertEqual((b2["bound_min"], b2["bound_max"]), (4096, 454656))
        self.assertEqual((b3["bound_min"], b3["bound_max"]), (462848, 811068))

        t2 = checks.aligned_target_in_interval(b2["bound_min"], b2["bound_max"], C1A3_REP_MAIN // 2, C1A3_ALLOC_BLOCK)
        t3 = checks.aligned_target_in_interval(b3["bound_min"], b3["bound_max"], C1A3_REP_MAIN + C1A3_REP_WAL // 2, C1A3_ALLOC_BLOCK)
        self.assertEqual(t2 % C1A3_ALLOC_BLOCK, 0)
        self.assertEqual(t3 % C1A3_ALLOC_BLOCK, 0)
        self.assertLessEqual(t3, C1A3_APFS_AVAIL)

        # Verify targets lie strictly inside BOTH individual C1-A3 variants' bounds (Section 8)
        for label, vm, vw in (("valid_v2_wal", C1A3_VALID_MAIN, C1A3_VALID_WAL), ("wal_dependent_future_v99", C1A3_FUTURE_MAIN, C1A3_FUTURE_WAL)):
            with self.subTest(variant=label):
                vb2 = checks.stage_capacity_bounds("stage2_partial_main_copy", vm, vw, C1A3_ALLOC_BLOCK)
                vb3 = checks.stage_capacity_bounds("stage3_partial_wal_copy", vm, vw, C1A3_ALLOC_BLOCK)
                self.assertTrue(vb2["bound_min"] <= t2 <= vb2["bound_max"])
                self.assertTrue(vb3["bound_min"] <= t3 <= vb3["bound_max"])
                # Also verify drift within approved 16384 B tolerance
                drift = checks.check_fixture_size_drift(vm, vw, C1A3_REP_MAIN, C1A3_REP_WAL, C1A3_TOLERANCE)
                self.assertTrue(drift["within_tolerance"])

    def test_B03_exact_minimum_one_below_equal_endpoints_and_no_aligned_value(self):
        # Exact minimum feasible size (262144) with B=65536 -> [65536, 196608]
        b = checks.stage_capacity_bounds("stage2_partial_main_copy", 262144, 262144, 65536)
        self.assertEqual((b["bound_min"], b["bound_max"]), (65536, 196608))
        # One byte below minimum fixture size -> rejected
        with self.assertRaises(ValueError):
            checks.stage_capacity_bounds("stage2_partial_main_copy", 262143, 262144, 4096)
        # No aligned value inside an otherwise nonempty interval: [4097, 8191] with B=4096
        self.assertIsNone(checks.first_aligned_in_interval(4097, 8191, 4096))
        with self.assertRaises(ValueError):
            checks.aligned_target_in_interval(4097, 8191, 6000, 4096)
        # Equal endpoints that ARE aligned: [8192, 8192] with B=4096 -> 8192
        self.assertEqual(checks.first_aligned_in_interval(8192, 8192, 4096), 8192)
        # Equal endpoints NOT aligned: [8193, 8193] with B=4096 -> None
        self.assertIsNone(checks.first_aligned_in_interval(8193, 8193, 4096))

    def test_B04_insufficient_or_negative_capacity_prevents_filesystem_mutation(self):
        with tempfile.TemporaryDirectory() as td:
            mnt = Path(td) / "stage2"
            mnt.mkdir()
            host = Path(td) / "host"
            host.mkdir()

            def fake_stat(p):
                return SimpleNamespace(st_dev=202 if Path(p) == mnt else 10)

            for label, bavail in (("insufficient_for_stage2", 0), ("negative_bavail", -1)):
                with self.subTest(label=label):
                    def fake_vfs(_p):
                        return SimpleNamespace(f_frsize=4096, f_bsize=2097152, f_blocks=4000, f_bavail=bavail)
                    with self.assertRaises(ValueError):
                        checks.calibrate_stage_dir(
                            mnt, "stage2_partial_main_copy", "opval-test",
                            C1A3_REP_MAIN, C1A3_REP_WAL, [host],
                            stat_fn=fake_stat, statvfs_fn=fake_vfs,
                        )
                    # Failed validation MUST NOT mutate the synthetic filesystem
                    self.assertEqual(list(mnt.iterdir()), [])


class TestGroupCIndependentReconciliation(unittest.TestCase):
    """Section 9C: Strengthened independent reconciliation (12 defect classes)."""

    def _valid_cal_and_sizes(self):
        cases = json.loads((R10_DIR / "cases.json").read_text())
        policy = cases["obligations"]["calibration_policy"]
        sizes = {
            "measured_main_size": C1A3_REP_MAIN,
            "measured_wal_size": C1A3_REP_WAL,
            "block_size": 4096,
            "tolerance_bytes": 16384,
            "measurement_policy": policy["approved_measurement_policy"],
            "fixture_recipe": policy["approved_fixture_recipe"],
            "measured_utc": "2026-12-20T12:23:57Z",
            "source_sha256": policy["approved_measurement_source_sha256"],
        }
        cal = {
            "host_reserve": {
                "min_free_bytes": policy["min_host_free_bytes"],
                "paths": [
                    {"path": "/f", "dev": 10, "avail_bytes": policy["min_host_free_bytes"] + 4096},
                    {"path": "/e", "dev": 10, "avail_bytes": policy["min_host_free_bytes"] + 4096},
                ],
            },
            "stage_isolation": {
                "distinct_devices": True,
                "stage_devs": [201, 202, 203],
                "mounts": [
                    {"cap_path": "/m1", "cap_dev": 201, "total_bytes": 16736256, "frsize": 4096, "bsize": 2097152},
                    {"cap_path": "/m2", "cap_dev": 202, "total_bytes": 16736256, "frsize": 4096, "bsize": 2097152},
                    {"cap_path": "/m3", "cap_dev": 203, "total_bytes": 16736256, "frsize": 4096, "bsize": 2097152},
                ],
            },
            "stages": [
                {"stage": "stage1_scratch_mkdir", "cap_dev": 201, "f_frsize": 4096, "f_bsize": 2097152, "allocation_block_size": 4096, "preferred_io_size": 2097152, "block_size": 4096, "measured_main_size": C1A3_REP_MAIN, "measured_wal_size": C1A3_REP_WAL, "avail_before": C1A3_APFS_AVAIL, "avail_after": 0, "bound_min": 0, "bound_max": 4096, "stage1_mkdir_errno": "ENOSPC"},
                {"stage": "stage2_partial_main_copy", "cap_dev": 202, "f_frsize": 4096, "f_bsize": 2097152, "allocation_block_size": 4096, "preferred_io_size": 2097152, "block_size": 4096, "measured_main_size": C1A3_REP_MAIN, "measured_wal_size": C1A3_REP_WAL, "avail_before": C1A3_APFS_AVAIL, "avail_after": 229376, "bound_min": 4096, "bound_max": 454656, "stage1_mkdir_errno": ""},
                {"stage": "stage3_partial_wal_copy", "cap_dev": 203, "f_frsize": 4096, "f_bsize": 2097152, "allocation_block_size": 4096, "preferred_io_size": 2097152, "block_size": 4096, "measured_main_size": C1A3_REP_MAIN, "measured_wal_size": C1A3_REP_WAL, "avail_before": C1A3_APFS_AVAIL, "avail_after": 634880, "bound_min": 462848, "bound_max": 811068, "stage1_mkdir_errno": ""},
            ],
            "owned_resources": ["/m1/q03-filler.bin"],
        }
        return sizes, cal, policy

    def test_C01_valid_apfs_calibration_passes_reconciliation(self):
        sizes, cal, policy = self._valid_cal_and_sizes()
        errs = reconcile.verify_calibration_and_sizes(sizes, cal, policy)
        self.assertEqual(errs, [])

    def test_C02_all_reconciliation_defect_classes_rejected(self):
        mutations = [
            ("wrong_block_size_uses_f_bsize", lambda c: c["stages"][1].update({"block_size": 2097152})),
            ("incorrect_bounds", lambda c: c["stages"][1].update({"bound_max": 454655})),
            ("incorrect_fixture_size", lambda c: c["stages"][1].update({"measured_main_size": 500000})),
            ("invalid_stage_order", lambda c: c["stages"].reverse()),
            ("duplicate_stage", lambda c: c["stages"][2].update({"stage": "stage2_partial_main_copy"})),
            ("missing_stage", lambda c: c["stages"].pop()),
            ("unknown_stage", lambda c: c["stages"][2].update({"stage": "stage9_unknown"})),
            ("negative_avail_after", lambda c: c["stages"][0].update({"avail_after": -1})),
            ("avail_after_gt_avail_before", lambda c: c["stages"][1].update({"avail_before": 100000, "avail_after": 229376})),
            ("missing_raw_obs", lambda c: c["stages"][1].pop("f_frsize")),
            ("inconsistent_device_id", lambda c: c["stages"][1].update({"cap_dev": 999})),
            ("missing_ownership_inventory", lambda c: c.update({"owned_resources": []})),
        ]
        for label, mutate in mutations:
            with self.subTest(defect=label):
                sizes, cal, policy = self._valid_cal_and_sizes()
                mutate(cal)
                errs = reconcile.verify_calibration_and_sizes(sizes, cal, policy)
                self.assertTrue(len(errs) > 0, f"expected defect {label} to be rejected")

    def test_C03_outstanding_cleanup_obligation_prevents_pass_in_full_reconcile(self):
        with tempfile.TemporaryDirectory() as td:
            ev_dir, outer_dir = sb.build_valid_synthetic_dataset(Path(td))
            cl = json.loads((ev_dir / "cleanup.json").read_text())
            cl["outstanding_obligations"] = [{"stage": 1, "reason": "unconfirmed detach"}]
            (ev_dir / "cleanup.json").write_text(json.dumps(cl, indent=2) + "\n")
            sb.reseal_evidence_dir(ev_dir, outer_dir)
            res = reconcile.reconcile(R10_DIR / "cases.json", R10_DIR / "matrix.json", ev_dir, outer_dir)
            self.assertFalse(res["ok"])
            self.assertTrue(any("cleanup verification failed" in e for e in res["errors"]))


class TestGroupDCLIAndOperationalHandoff(unittest.TestCase):
    """Section 9D: CLI, provenance consistency, and single-use operational handoff (C1A3-03, C1A3-04)."""

    def test_D01_validate_only_never_dispatches(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_preflight_fixture(Path(td), execution_authorized=False)
            called = []
            handoff = preflight.OperationalHandoff(launcher_fn=lambda argv, vi: (called.append(argv) or 0))
            res = preflight.run_cli(_cli_args(fx, "validate_only", include_prov=False), handoff=handoff)
            self.assertTrue(res["ok"], res["errors"])
            self.assertEqual(res["status"], "STRUCTURAL_VALIDATION_PASS")
            self.assertFalse(res["dispatched"])
            self.assertEqual(called, [])

    def test_D02_authorized_handoff_once_and_repeated_invocation_refused(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_preflight_fixture(Path(td), execution_authorized=True)
            called = []
            handoff = preflight.OperationalHandoff(launcher_fn=lambda argv, vi: (called.append(argv) or 0))
            res1 = preflight.run_cli(_cli_args(fx, "execute"), handoff=handoff)
            self.assertTrue(res1["ok"], res1["errors"])
            self.assertEqual(res1["status"], "DISPATCH_PASS")
            self.assertTrue(res1["dispatched"])
            self.assertEqual(len(called), 1)
            self.assertIn("launch.py", called[0][2])
            # Repeated invocation on same attempt_id MUST be refused
            res2 = preflight.run_cli(_cli_args(fx, "execute"), handoff=handoff)
            self.assertFalse(res2["ok"])
            self.assertEqual(res2["status"], "REPEATED_HANDOFF_REFUSED")
            self.assertEqual(len(called), 1)

    def test_D03_missing_handler_missing_prov_and_conflicting_expected_digests(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_preflight_fixture(Path(td), execution_authorized=True)
            # Missing handler
            r_no_h = preflight.run_cli(_cli_args(fx, "execute"), handoff=None)
            self.assertFalse(r_no_h["ok"])
            self.assertEqual(r_no_h["status"], "NO_DISPATCH_HANDLER")
            # Missing provenance
            r_no_p = preflight.run_cli(_cli_args(fx, "execute", include_prov=False), handoff=preflight.OperationalHandoff(lambda a, v: 0))
            self.assertFalse(r_no_p["ok"])
            self.assertEqual(r_no_p["status"], "CLI_MISSING_PROVENANCE")
            # Conflicting CLI expected digest vs authoritative approval record (C1A3-04)
            bad_hex = "f" * 64
            r_conf = preflight.run_cli(
                _cli_args(fx, "execute", extra=["--expected-build-provenance-sha256", bad_hex]),
                handoff=preflight.OperationalHandoff(lambda a, v: 0),
            )
            self.assertFalse(r_conf["ok"])
            self.assertTrue(any("conflicting expected digest" in e for e in r_conf["errors"]))

    def test_D04_tampered_records_adapter_mismatch_and_measurement_binary_substitution(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_preflight_fixture(Path(td), execution_authorized=True)
            # Wrong adapter digest in measurement_provenance
            mp = copy.deepcopy(fx["meas_prov"])
            mp["adapter_sha256"] = "1" * 64
            fx["meas_prov_p"].write_text(json.dumps(mp) + "\n")
            fx["approval"]["approved_measurement_provenance_sha256"] = preflight.sha256_file(fx["meas_prov_p"])
            fx["approval_path"].write_text(json.dumps(fx["approval"]) + "\n")
            r1 = preflight.run_cli(_cli_args(fx, "execute"), handoff=preflight.OperationalHandoff(lambda a, v: 0))
            self.assertFalse(r1["ok"])
            self.assertTrue(any("adapter_sha256 mismatch" in e for e in r1["errors"]))

        with tempfile.TemporaryDirectory() as td:
            fx = _make_preflight_fixture(Path(td), execution_authorized=True)
            # Changed harness manifest after validation
            r2 = preflight.run_cli(
                _cli_args(fx, "execute"),
                pre_dispatch_hook=lambda: (fx["hdir"] / "frozen.sha256").write_text("tampered\n"),
                handoff=preflight.OperationalHandoff(lambda a, v: 0),
            )
            self.assertFalse(r2["ok"])
            self.assertTrue(any("continuity drift on harness_manifest_sha256" in e for e in r2["errors"]))

        with tempfile.TemporaryDirectory() as td:
            fx = _make_preflight_fixture(Path(td), execution_authorized=True)
            # Nonzero mocked launcher status & exception during handoff
            r_nz = preflight.run_cli(_cli_args(fx, "execute"), handoff=preflight.OperationalHandoff(lambda a, v: 3))
            self.assertFalse(r_nz["ok"])
            self.assertEqual(r_nz["status"], "DISPATCH_NONZERO")
            self.assertEqual(r_nz["exit_code"], 3)

            def boom(a, v):
                raise RuntimeError("mock launcher crash")

            r_exc = preflight.run_cli(_cli_args(fx, "execute"), handoff=preflight.OperationalHandoff(boom))
            self.assertFalse(r_exc["ok"])
            self.assertEqual(r_exc["status"], "DISPATCH_EXCEPTION")


class TestGroupEAPFSLifecycleAndCleanup(unittest.TestCase):
    """Section 9E: Explicit 7-state APFS lifecycle and mocked cleanup (C1A3-05)."""

    def _mk(self, root: Path, stage: int):
        img = root / f"r10-stage{stage}.dmg"
        mnt = root / f"mnt-stage{stage}"
        img.write_bytes(b"mock-dmg")
        mnt.mkdir()
        return apfs.new_owned_resource(stage, img, mnt)

    def test_E01_three_device_lifecycle_reverse_cleanup_order(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "scratch"
            root.mkdir()
            resources = [self._mk(root, i) for i in (1, 2, 3)]
            for r in resources:
                self.assertEqual(apfs.record_attach_outcome(r, 0), apfs.STATE_CONFIRMED_ATTACHED)

            def fake_cmd(step, argv):
                if step.startswith("EJECT_"):
                    return 0, "ejected", ""
                if "MOUNT" in step:
                    return 0, "/dev/disk3s1 on / (apfs, local)\n", ""
                return 0, "hdi-clean\n", ""

            cl = apfs.cleanup_owned_resources(
                owned_resources=resources, scratch_root=root,
                mounts_before_rc=0, mounts_before_stdout="/dev/disk3s1 on / (apfs, local)\n",
                hdi_before_rc=0, hdi_before_stdout="hdi-clean\n",
                run_cmd_fn=fake_cmd,
            )
            self.assertTrue(cl["ok"], cl["errors"])
            self.assertEqual(cl["overall_verdict"], "PASS")
            self.assertEqual(cl["cleanup_order"], [3, 2, 1])
            self.assertEqual(len(cl["unlinked_images"]), 3)
            self.assertTrue(cl["scratch_root_absent"])

    def test_E02_attach_failure_confirmed_absent_vs_unknown_state(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "scratch1"
            root.mkdir()
            r1 = self._mk(root, 1)
            self.assertEqual(apfs.record_attach_outcome(r1, 1), apfs.STATE_UNKNOWN_ATTACHMENT_STATE)

            # Confirmed absent in BOTH /sbin/mount and hdiutil info -> safe disposal
            cl1 = apfs.cleanup_owned_resources(
                owned_resources=[r1], scratch_root=root,
                mounts_before_rc=0, mounts_before_stdout="m-clean\n",
                hdi_before_rc=0, hdi_before_stdout="h-clean\n",
                run_cmd_fn=lambda step, argv: (0, "m-clean\n" if "MOUNT" in step else "h-clean\n", ""),
                substantive_failure="attach stage 1 rc=1",
            )
            self.assertTrue(cl1["ok"], cl1["errors"])
            self.assertEqual(r1["state"], apfs.STATE_CONFIRMED_UNATTACHED)
            self.assertEqual(cl1["overall_verdict"], "INCONCLUSIVE")
            self.assertEqual(cl1["substantive_failure"], "attach stage 1 rc=1")
            self.assertFalse(Path(r1["image_path"]).exists())

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "scratch2"
            root.mkdir()
            r2 = self._mk(root, 1)
            self.assertEqual(apfs.record_attach_outcome(r2, 1), apfs.STATE_UNKNOWN_ATTACHMENT_STATE)

            # Inventory command fails while probing unknown attachment state -> image MUST be preserved!
            cl2 = apfs.cleanup_owned_resources(
                owned_resources=[r2], scratch_root=root,
                mounts_before_rc=0, mounts_before_stdout="m-clean\n",
                hdi_before_rc=0, hdi_before_stdout="h-clean\n",
                run_cmd_fn=lambda step, argv: (1, "", "inventory unavailable") if "PROBE_UNKNOWN" in step else (0, "m-clean\n" if "MOUNT" in step else "h-clean\n", ""),
                substantive_failure="attach stage 1 rc=1",
            )
            self.assertFalse(cl2["ok"])
            self.assertEqual(r2["state"], apfs.STATE_OUTSTANDING_CLEANUP_OBLIGATION)
            self.assertTrue(Path(r2["image_path"]).exists())
            self.assertEqual(cl2["preserved_images"], [r2["image_path"]])
            self.assertEqual(cl2["substantive_failure"], "attach stage 1 rc=1")
            self.assertEqual(cl2["overall_verdict"], "INCONCLUSIVE")

    def test_E03_unowned_resource_refused_and_unresolved_detach_preserves_image(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "scratch"
            root.mkdir()
            r_unowned = self._mk(root, 1)
            r_unowned["owned"] = False
            r_stuck = self._mk(root, 2)
            apfs.record_attach_outcome(r_stuck, 0)
            still = f"/dev/disk9s1 on {r_stuck['canonical_mount_path']} (apfs, local)\n"

            def fake_cmd(step, argv):
                if step.startswith("EJECT_"):
                    return 0, "ok", ""
                if "MOUNT" in step:
                    return 0, still, ""
                return 0, "h-clean\n", ""

            cl = apfs.cleanup_owned_resources(
                owned_resources=[r_unowned, r_stuck], scratch_root=root,
                mounts_before_rc=0, mounts_before_stdout="m-clean\n",
                hdi_before_rc=0, hdi_before_stdout="h-clean\n",
                run_cmd_fn=fake_cmd,
            )
            self.assertFalse(cl["ok"])
            self.assertEqual(cl["overall_verdict"], "INCONCLUSIVE")
            self.assertTrue(Path(r_unowned["image_path"]).exists())
            self.assertTrue(Path(r_stuck["image_path"]).exists())
            self.assertEqual(r_stuck["state"], apfs.STATE_OUTSTANDING_CLEANUP_OBLIGATION)


class TestGroupFDeterministicPropertyOracle(unittest.TestCase):
    """Section 9F: Deterministic property testing against an independent arithmetic oracle."""

    @staticmethod
    def _oracle_bounds(stage: str, main_sz: int, wal_sz: int, alloc_b: int):
        """Independent arithmetic oracle (does not call checks.py helpers)."""
        if stage == "stage1_scratch_mkdir":
            lo, hi = 0, alloc_b
        elif stage == "stage2_partial_main_copy":
            lo, hi = alloc_b, main_sz - alloc_b
        else:
            lo, hi = main_sz + alloc_b, main_sz + wal_sz - alloc_b
        # Smallest multiple of alloc_b >= lo
        q = lo // alloc_b if lo % alloc_b == 0 else (lo // alloc_b) + 1
        first_mult = q * alloc_b
        feasible = (lo <= hi) and (first_mult <= hi)
        return lo, hi, feasible

    def test_F01_property_grid_bounds_alignment_and_preferred_io_invariance(self):
        alloc_units = (512, 1024, 4096, 8192, 16384, 32768, 65536)
        pref_ios = (65536, 1048576, 2097152, 4194304)
        main_sizes = (262144, 327680, 458752, 524288)
        wal_sizes = (262144, 350232, 356412, 362592)
        stages = ("stage1_scratch_mkdir", "stage2_partial_main_copy", "stage3_partial_wal_copy")

        checked = 0
        for alloc_b in alloc_units:
            for ms in main_sizes:
                for ws in wal_sizes:
                    for st_name in stages:
                        lo, hi, feasible = self._oracle_bounds(st_name, ms, ws, alloc_b)
                        if feasible:
                            got = checks.stage_capacity_bounds(st_name, ms, ws, alloc_b)
                            self.assertEqual((got["bound_min"], got["bound_max"]), (lo, hi))
                            self.assertLessEqual(got["bound_min"], got["bound_max"])
                            desired = 0 if st_name == "stage1_scratch_mkdir" else (ms // 2 if st_name == "stage2_partial_main_copy" else ms + ws // 2)
                            tgt = checks.aligned_target_in_interval(lo, hi, desired, alloc_b)
                            self.assertTrue(lo <= tgt <= hi)
                            self.assertEqual(tgt % alloc_b, 0)
                            # Invariant: increasing preferred_io_size alone does NOT change allocation-based bounds
                            for pio in pref_ios:
                                if pio >= alloc_b:
                                    norm = checks.validate_allocation_block_size(alloc_b, pio)
                                    got2 = checks.stage_capacity_bounds(st_name, ms, ws, norm["allocation_block_size"])
                                    self.assertEqual(got2, got)
                                    checked += 1
                        else:
                            with self.assertRaises(ValueError):
                                checks.stage_capacity_bounds(st_name, ms, ws, alloc_b)
                            checked += 1
        # Confirm substantial deterministic grid coverage (>= 1000 property combinations)
        self.assertGreaterEqual(checked, 1000)


if __name__ == "__main__":
    unittest.main()
