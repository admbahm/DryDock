"""Isolated Python unit tests for Q03 R7 Categories A (Baseline & Provenance) and B (Calibration & Capacity)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

R7_DIR = Path(__file__).resolve().parent.parent
if str(R7_DIR) not in sys.path:
    sys.path.insert(0, str(R7_DIR))

import checks  # noqa: E402

POLICY = json.loads((R7_DIR / "cases.json").read_text())["obligations"]["calibration_policy"]


def valid_sizes_obj() -> dict:
    return {
        "measured_main_size": 327680,
        "measured_wal_size": 327680,
        "block_size": 4096,
        "tolerance_bytes": 8192,
        "measurement_policy": POLICY["approved_measurement_policy"],
        "fixture_recipe": POLICY["approved_fixture_recipe"],
        "measured_utc": "2026-12-20T00:00:00Z",
        "source_sha256": POLICY["approved_measurement_source_sha256"],
    }


def make_stat(dev: int) -> SimpleNamespace:
    return SimpleNamespace(st_dev=dev)


def make_statvfs(total_bytes: int, avail_bytes: int, frsize: int = 4096) -> SimpleNamespace:
    return SimpleNamespace(
        f_blocks=total_bytes // frsize,
        f_bavail=avail_bytes // frsize,
        f_frsize=frsize,
        f_bsize=frsize,
    )


class TestCategoryABaselineAndProvenance(unittest.TestCase):
    """Category A: Baseline and Provenance (12 behavioral cases; R6-01, R6-02)."""

    def test_UT_A01_correct_implementation_source_identity(self):
        blobs = {"a.go": b"alpha", "b.go": b"beta"}
        mf = "\n".join(f"{checks.sha256_bytes(v)}  {k}" for k, v in blobs.items()) + "\n"
        errs = checks.verify_manifest_against_blob_reader(mf, 2, lambda rel: blobs[rel])
        self.assertEqual(errs, [])

    def test_UT_A02_correct_administrative_identity(self):
        blobs = {"docs/HANDOFF.md": b"handoff-v7", "README.md": b"readme-v7"}
        mf = "\n".join(f"{checks.sha256_bytes(v)}  {k}" for k, v in blobs.items()) + "\n"
        errs = checks.verify_manifest_against_blob_reader(mf, 2, lambda rel: blobs[rel])
        self.assertEqual(errs, [])

    def test_UT_A03_incorrect_source_digest(self):
        blobs = {"a.go": b"alpha"}
        mf = f"{'0' * 64}  a.go\n"
        errs = checks.verify_manifest_against_blob_reader(mf, 1, lambda rel: blobs[rel])
        self.assertTrue(any("digest mismatch" in e for e in errs))

    def test_UT_A04_valid_format_unexpected_measurement_source_digest(self):
        s = valid_sizes_obj()
        s["source_sha256"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "does not match approved"):
            checks.validate_fixture_sizes(s, policy=POLICY)

    def test_UT_A05_missing_required_record(self):
        s = valid_sizes_obj()
        del s["source_sha256"]
        with self.assertRaisesRegex(ValueError, "invalid source_sha256"):
            checks.validate_fixture_sizes(s, policy=POLICY)

    def test_UT_A06_incorrect_manifest_membership(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "a.txt").write_text("a")
            (d / "b.txt").write_text("b")
            (d / "manifest.sha256").write_text(f"{checks.sha256_file(d / 'a.txt')}  a.txt\n")
            errs = checks.verify_directory_manifest(d)
            self.assertTrue(any("membership mismatch" in e for e in errs))

    def test_UT_A07_duplicate_manifest_entries(self):
        dig = checks.sha256_bytes(b"x")
        mf = f"{dig}  a.txt\n{dig}  a.txt\n"
        parsed = checks.parse_manifest_lines(mf)
        self.assertTrue(any("duplicate manifest entry" in e for e in parsed["errors"]))

    def test_UT_A08_incorrect_measurement_recipe(self):
        s = valid_sizes_obj()
        s["fixture_recipe"] = "unapproved-recipe"
        with self.assertRaisesRegex(ValueError, "unapproved fixture_recipe"):
            checks.validate_fixture_sizes(s, policy=POLICY)

    def test_UT_A09_missing_measurement_timestamp(self):
        s = valid_sizes_obj()
        s["measured_utc"] = ""
        with self.assertRaisesRegex(ValueError, "measured_utc"):
            checks.validate_fixture_sizes(s, policy=POLICY)

    def test_UT_A10_malformed_measurement_timestamp(self):
        for bad_ts in ("2026/12/20 00:00:00", "2026-12-20T00:00:00-05:00", "2026-02-30T00:00:00Z"):
            with self.subTest(bad_ts=bad_ts):
                s = valid_sizes_obj()
                s["measured_utc"] = bad_ts
                with self.assertRaisesRegex(ValueError, "measured_utc"):
                    checks.validate_fixture_sizes(s, policy=POLICY)

    def test_UT_A11_unsupported_measurement_policy(self):
        s = valid_sizes_obj()
        s["measurement_policy"] = "legacy-serial-recalibration"
        with self.assertRaisesRegex(ValueError, "unsupported measurement_policy"):
            checks.validate_fixture_sizes(s, policy=POLICY)

    def test_UT_A12_incorrect_measurement_source_identity_via_override(self):
        s = valid_sizes_obj()
        with self.assertRaisesRegex(ValueError, "does not match approved"):
            checks.validate_fixture_sizes(s, policy=POLICY, expected_source_sha256="1" * 64)


class TestCategoryBCalibrationAndCapacity(unittest.TestCase):
    """Category B: Calibration and Capacity (22 behavioral cases; R5-01, R6-02)."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self.fix = self.root / "fix"
        self.ev = self.root / "ev"
        self.m1 = self.root / "s1"
        self.m2 = self.root / "s2"
        self.m3 = self.root / "s3"
        for p in (self.fix, self.ev, self.m1, self.m2, self.m3):
            p.mkdir()

    def tearDown(self):
        self._td.cleanup()

    def test_UT_B01_three_eligible_distinct_devices(self):
        dev_map = {self.fix: 10, self.ev: 10, self.m1: 101, self.m2: 102, self.m3: 103}
        res = checks.verify_three_distinct_mounts(
            [self.m1, self.m2, self.m3],
            [self.fix, self.ev],
            stat_fn=lambda p: make_stat(dev_map[Path(p)]),
            statvfs_fn=lambda p: make_statvfs(8388608, 8388608),
        )
        self.assertTrue(res["distinct_devices"])
        self.assertEqual(res["stage_devs"], [101, 102, 103])

    def test_UT_B02_shared_stage_devices_rejected(self):
        dev_map = {self.fix: 10, self.ev: 10, self.m1: 101, self.m2: 101, self.m3: 103}
        with self.assertRaisesRegex(ValueError, "3 distinct st_dev"):
            checks.verify_three_distinct_mounts(
                [self.m1, self.m2, self.m3],
                [self.fix, self.ev],
                stat_fn=lambda p: make_stat(dev_map[Path(p)]),
                statvfs_fn=lambda p: make_statvfs(8388608, 8388608),
            )

    def test_UT_B03_stage_sharing_fixture_device_rejected(self):
        dev_map = {self.fix: 10, self.ev: 11, self.m1: 10, self.m2: 102, self.m3: 103}
        with self.assertRaisesRegex(ValueError, "shares device"):
            checks.verify_three_distinct_mounts(
                [self.m1, self.m2, self.m3],
                [self.fix, self.ev],
                stat_fn=lambda p: make_stat(dev_map[Path(p)]),
                statvfs_fn=lambda p: make_statvfs(8388608, 8388608),
            )

    def test_UT_B04_stage_sharing_evidence_device_rejected(self):
        dev_map = {self.fix: 10, self.ev: 11, self.m1: 101, self.m2: 11, self.m3: 103}
        with self.assertRaisesRegex(ValueError, "shares device"):
            checks.verify_three_distinct_mounts(
                [self.m1, self.m2, self.m3],
                [self.fix, self.ev],
                stat_fn=lambda p: make_stat(dev_map[Path(p)]),
                statvfs_fn=lambda p: make_statvfs(8388608, 8388608),
            )

    def test_UT_B05_insufficient_host_reserve_rejected(self):
        with self.assertRaisesRegex(ValueError, "host reserve"):
            checks.check_host_reserve(
                [self.fix, self.ev],
                min_free_bytes=2147483648,
                stat_fn=lambda p: make_stat(10),
                statvfs_fn=lambda p: make_statvfs(4294967296, 2147483648 - 4096),
            )

    def test_UT_B06_exact_host_reserve_boundary_accepted(self):
        res = checks.check_host_reserve(
            [self.fix, self.ev],
            min_free_bytes=2147483648,
            stat_fn=lambda p: make_stat(10),
            statvfs_fn=lambda p: make_statvfs(4294967296, 2147483648),
        )
        self.assertEqual(len(res["paths"]), 2)

    def test_UT_B07_capacity_above_max_rejected(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            checks.verify_separate_device(
                self.m1,
                [self.fix],
                max_cap_bytes=16777216,
                stat_fn=lambda p: make_stat(101 if Path(p) == self.m1 else 10),
                statvfs_fn=lambda p: make_statvfs(16777216 + 4096, 8388608),
            )

    def test_UT_B08_exact_max_capacity_accepted(self):
        res = checks.verify_separate_device(
            self.m1,
            [self.fix],
            max_cap_bytes=16777216,
            stat_fn=lambda p: make_stat(101 if Path(p) == self.m1 else 10),
            statvfs_fn=lambda p: make_statvfs(16777216, 8388608),
        )
        self.assertEqual(res["total_bytes"], 16777216)

    def test_UT_B09_invalid_block_size_rejected(self):
        for bs in (0, -4096, 65537):
            with self.subTest(bs=bs):
                s = valid_sizes_obj()
                s["block_size"] = bs
                with self.assertRaisesRegex(ValueError, "block_size"):
                    checks.validate_fixture_sizes(s, policy=POLICY)

    def test_UT_B10_invalid_tolerance_rejected(self):
        for tol in (0, 2048, 65537):
            with self.subTest(tol=tol):
                s = valid_sizes_obj()
                s["tolerance_bytes"] = tol
                with self.assertRaisesRegex(ValueError, "tolerance_bytes"):
                    checks.validate_fixture_sizes(s, policy=POLICY)

    def test_UT_B11_minimum_valid_fixture_size_accepted(self):
        s = valid_sizes_obj()
        s["measured_main_size"] = 262144
        s["measured_wal_size"] = 262144
        out = checks.validate_fixture_sizes(s, policy=POLICY)
        self.assertEqual(out["measured_main_size"], 262144)

    def test_UT_B12_fixture_size_below_minimum_rejected(self):
        s = valid_sizes_obj()
        s["measured_main_size"] = 262143
        with self.assertRaisesRegex(ValueError, "measured_main_size"):
            checks.validate_fixture_sizes(s, policy=POLICY)

    def test_UT_B13_stage1_bounds_accept_and_reject(self):
        b = checks.stage_capacity_bounds("stage1_scratch_mkdir", 327680, 327680, 4096)
        self.assertEqual((b["bound_min"], b["bound_max"]), (0, 4096))
        self.assertTrue(b["bound_min"] <= 4096 <= b["bound_max"])
        self.assertFalse(b["bound_min"] <= 4097 <= b["bound_max"])

    def test_UT_B14_stage2_bounds_lower_upper_and_outside(self):
        b = checks.stage_capacity_bounds("stage2_partial_main_copy", 327680, 327680, 4096)
        self.assertEqual((b["bound_min"], b["bound_max"]), (4096, 323584))
        self.assertFalse(b["bound_min"] <= 4095 <= b["bound_max"])
        self.assertTrue(b["bound_min"] <= 4096 <= b["bound_max"])
        self.assertTrue(b["bound_min"] <= 323584 <= b["bound_max"])
        self.assertFalse(b["bound_min"] <= 323585 <= b["bound_max"])

    def test_UT_B15_stage3_bounds_lower_upper_and_outside(self):
        b = checks.stage_capacity_bounds("stage3_partial_wal_copy", 327680, 327680, 4096)
        self.assertEqual((b["bound_min"], b["bound_max"]), (331776, 651264))
        self.assertFalse(b["bound_min"] <= 331775 <= b["bound_max"])
        self.assertTrue(b["bound_min"] <= 331776 <= b["bound_max"])
        self.assertTrue(b["bound_min"] <= 651264 <= b["bound_max"])
        self.assertFalse(b["bound_min"] <= 651265 <= b["bound_max"])

    def test_UT_B16_exact_permitted_tolerance_accepted(self):
        res = checks.check_fixture_size_drift(327680 + 8192, 327680 - 8192, 327680, 327680, 8192)
        self.assertTrue(res["within_tolerance"])

    def test_UT_B17_main_drift_exceeded_by_one_byte_rejected(self):
        with self.assertRaisesRegex(ValueError, "main size drift"):
            checks.check_fixture_size_drift(327680 + 8193, 327680, 327680, 327680, 8192)

    def test_UT_B18_wal_drift_exceeded_by_one_byte_rejected(self):
        with self.assertRaisesRegex(ValueError, "WAL size drift"):
            checks.check_fixture_size_drift(327680, 327680 - 8193, 327680, 327680, 8192)


if __name__ == "__main__":
    unittest.main()
