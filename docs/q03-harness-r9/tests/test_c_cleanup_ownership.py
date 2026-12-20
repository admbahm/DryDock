"""Isolated Python unit tests for Q03 R7 Category C (Cleanup Ownership; R5-02, R6-05)."""
import errno
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

R7_DIR = Path(__file__).resolve().parent.parent
if str(R7_DIR) not in sys.path:
    sys.path.insert(0, str(R7_DIR))

import checks  # noqa: E402


def make_stat(dev: int) -> SimpleNamespace:
    return SimpleNamespace(st_dev=dev)


def make_statvfs(total_bytes: int, avail_bytes: int, frsize: int = 4096) -> SimpleNamespace:
    return SimpleNamespace(
        f_blocks=total_bytes // frsize,
        f_bavail=avail_bytes // frsize,
        f_frsize=frsize,
        f_bsize=frsize,
    )


class TestCategoryCCleanupOwnership(unittest.TestCase):
    """Category C: Cleanup Ownership (16 behavioral cases; R5-02, R6-05)."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self.host = self.root / "host"
        self.mount = self.root / "stage1"
        self.host.mkdir()
        self.mount.mkdir()
        self.stat_fn = lambda p: make_stat(201 if Path(p) == self.mount else 10)

    def tearDown(self):
        self._td.cleanup()

    def test_UT_C01_empty_eligible_directory_calibrates_and_cleans_up(self):
        calls = [0]

        def fake_statvfs(_p):
            calls[0] += 1
            # dev check + block_size + avail_before (small write) + avail_after (0)
            if calls[0] <= 3:
                return make_statvfs(8388608, 4096)
            return make_statvfs(8388608, 0)

        def fail_enospc(_probe):
            raise OSError(errno.ENOSPC, "no space")

        rec = checks.calibrate_stage_dir(
            self.mount, "stage1_scratch_mkdir", "att-c01", 327680, 327680, [self.host],
            stat_fn=self.stat_fn, statvfs_fn=fake_statvfs, stage1_probe_fn=fail_enospc,
        )
        owned = [Path(p) for p in rec["created_paths"]]
        self.assertEqual(len(owned), 2)
        res = checks.cleanup_and_verify_scratch([self.mount], owned)
        self.assertTrue(res["scratch_absent"])
        self.assertEqual(res["remaining"], [])
        self.assertEqual(res["unresolved_ownership"], [])

    def test_UT_C02_preexisting_ownership_marker_refused_and_preserved(self):
        marker = self.mount / "q03-attempt-att-c02.owner"
        marker.write_text('{"attempt_id":"att-c02"}\n')
        orig = marker.read_bytes()
        with self.assertRaisesRegex(ValueError, "not empty"):
            checks.calibrate_stage_dir(
                self.mount, "stage1_scratch_mkdir", "att-c02", 327680, 327680, [self.host],
                stat_fn=self.stat_fn, statvfs_fn=lambda _p: make_statvfs(8388608, 4096),
            )
        self.assertEqual(marker.read_bytes(), orig)
        # Cleanup with empty owned_resources must NOT delete marker
        res = checks.cleanup_and_verify_scratch([self.mount], [])
        self.assertFalse(res["scratch_absent"])
        self.assertEqual(marker.read_bytes(), orig)

    def test_UT_C03_preexisting_unrelated_file_refused_and_preserved(self):
        unrelated = self.mount / "operator-notes.txt"
        unrelated.write_text("keep-me")
        with self.assertRaisesRegex(ValueError, "not empty"):
            checks.calibrate_stage_dir(
                self.mount, "stage2_partial_main_copy", "att-c03", 327680, 327680, [self.host],
                stat_fn=self.stat_fn, statvfs_fn=lambda _p: make_statvfs(8388608, 327680),
            )
        self.assertEqual(unrelated.read_text(), "keep-me")

    def test_UT_C04_preexisting_unrelated_directory_refused_and_preserved(self):
        d = self.mount / "unrelated-dir"
        d.mkdir()
        (d / "f.txt").write_text("precious")
        with self.assertRaisesRegex(ValueError, "not empty"):
            checks.calibrate_stage_dir(
                self.mount, "stage2_partial_main_copy", "att-c04", 327680, 327680, [self.host],
                stat_fn=self.stat_fn, statvfs_fn=lambda _p: make_statvfs(8388608, 327680),
            )
        self.assertEqual((d / "f.txt").read_text(), "precious")

    def test_UT_C05_refused_mount_untouched_when_cleaning_other_owned_mount(self):
        mount2 = self.root / "stage2"
        mount2.mkdir()
        refused_file = mount2 / "preexisting.bin"
        refused_file.write_bytes(b"untouched")
        owned_file = self.mount / "q03-filler.bin"
        owned_file.write_bytes(b"owned")
        res = checks.cleanup_and_verify_scratch([self.mount, mount2], [owned_file])
        self.assertFalse(owned_file.exists())
        self.assertEqual(refused_file.read_bytes(), b"untouched")
        self.assertFalse(res["scratch_absent"])
        self.assertIn(str(refused_file), res["unresolved_ownership"])

    def test_UT_C06_successful_resource_registration_exact_paths(self):
        calls = [0]

        def fake_statvfs(_p):
            calls[0] += 1
            if calls[0] <= 3:
                return make_statvfs(8388608, 163840)
            return make_statvfs(8388608, 163840)

        rec = checks.calibrate_stage_dir(
            self.mount, "stage2_partial_main_copy", "att-c06", 327680, 327680, [self.host],
            stat_fn=self.stat_fn, statvfs_fn=fake_statvfs,
        )
        self.assertEqual(
            set(rec["created_paths"]),
            {str(self.mount / "q03-attempt-att-c06.meta.json"), str(self.mount / "q03-filler.bin")},
        )

    def test_UT_C07_partial_calibration_failure_rolls_back_created_files(self):
        # Bound violation after creating meta + filler rolls back both
        with self.assertRaises(checks.CalibrationError) as ctx:
            checks.calibrate_stage_dir(
                self.mount, "stage2_partial_main_copy", "att-c07", 327680, 327680, [self.host],
                stat_fn=self.stat_fn,
                statvfs_fn=lambda _p: make_statvfs(8388608, 400000),  # > 327680 - 4096
            )
        self.assertEqual(len(ctx.exception.created_paths), 2)
        self.assertEqual(ctx.exception.remaining_paths, [])
        self.assertEqual(list(self.mount.iterdir()), [])

    def test_UT_C08_failure_after_metadata_creation_rolls_back_metadata(self):
        calls = [0]

        def fail_on_pre_statvfs(_p):
            calls[0] += 1
            if calls[0] == 3:
                raise OSError(errno.EIO, "simulated statvfs failure after meta")
            return make_statvfs(8388608, 4096)

        with self.assertRaises(checks.CalibrationError) as ctx:
            checks.calibrate_stage_dir(
                self.mount, "stage1_scratch_mkdir", "att-c08", 327680, 327680, [self.host],
                stat_fn=self.stat_fn, statvfs_fn=fail_on_pre_statvfs,
            )
        self.assertEqual(len(ctx.exception.created_paths), 1)
        self.assertEqual(ctx.exception.remaining_paths, [])
        self.assertEqual(list(self.mount.iterdir()), [])

    def test_UT_C09_failure_after_filler_registration_rolls_back_all(self):
        def bad_probe(_p):
            raise OSError(errno.EACCES, "unexpected permission error")

        with self.assertRaises(checks.CalibrationError) as ctx:
            checks.calibrate_stage_dir(
                self.mount, "stage1_scratch_mkdir", "att-c09", 327680, 327680, [self.host],
                stat_fn=self.stat_fn, statvfs_fn=lambda _p: make_statvfs(8388608, 4096),
                stage1_probe_fn=bad_probe,
            )
        self.assertEqual(len(ctx.exception.created_paths), 2)
        self.assertEqual(ctx.exception.remaining_paths, [])
        self.assertEqual(list(self.mount.iterdir()), [])

    def test_UT_C10_stage1_control_mkdir_succeeding_rolls_back_and_fails(self):
        def probe_succeeds(p: Path):
            p.mkdir()
            p.rmdir()

        with self.assertRaises(checks.CalibrationError) as ctx:
            checks.calibrate_stage_dir(
                self.mount, "stage1_scratch_mkdir", "att-c10", 327680, 327680, [self.host],
                stat_fn=self.stat_fn, statvfs_fn=lambda _p: make_statvfs(8388608, 4096),
                stage1_probe_fn=probe_succeeds,
            )
        self.assertIn("control mkdir succeeded", str(ctx.exception))
        self.assertEqual(ctx.exception.remaining_paths, [])
        self.assertEqual(list(self.mount.iterdir()), [])

    def test_UT_C11_unattributed_drydock_schema_dir_preserved_and_flagged(self):
        surv = self.mount / "drydock-schema-12345"
        surv.mkdir()
        (surv / "check.db").write_bytes(b"partial")
        res = checks.cleanup_and_verify_scratch([self.mount], [])
        self.assertFalse(res["scratch_absent"])
        self.assertTrue(surv.exists())
        self.assertEqual((surv / "check.db").read_bytes(), b"partial")
        self.assertIn(str(surv), res["unresolved_ownership"])

    def test_UT_C12_already_absent_owned_resource_handled_cleanly(self):
        ghost = self.mount / "already-gone.bin"
        res = checks.cleanup_and_verify_scratch([self.mount], [ghost])
        self.assertTrue(res["scratch_absent"])
        self.assertEqual(res["errors"], [])

    def test_UT_C13_unexpected_directory_in_owned_resources_refused(self):
        d = self.mount / "unexpected-dir"
        d.mkdir()
        res = checks.cleanup_and_verify_scratch([self.mount], [d])
        self.assertFalse(res["scratch_absent"])
        self.assertTrue(d.exists())
        self.assertTrue(any("unexpected type" in e for e in res["errors"]))

    def test_UT_C14_cleanup_unlink_exception_recorded(self):
        f = self.mount / "q03-filler.bin"
        f.write_bytes(b"data")
        with patch.object(Path, "unlink", side_effect=PermissionError("denied")):
            res = checks.cleanup_and_verify_scratch([self.mount], [f])
        self.assertFalse(res["scratch_absent"])
        self.assertTrue(any("denied" in e for e in res["errors"]))
        self.assertIn(str(f), res["remaining"])

    def test_UT_C15_residual_resource_after_cleanup_fails_scratch_absent(self):
        owned = self.mount / "q03-filler.bin"
        owned.write_bytes(b"ok")
        leftover = self.mount / "leftover.tmp"
        leftover.write_bytes(b"stay")
        res = checks.cleanup_and_verify_scratch([self.mount], [owned])
        self.assertFalse(owned.exists())
        self.assertTrue(leftover.exists())
        self.assertFalse(res["scratch_absent"])
        self.assertIn(str(leftover), res["remaining"])

    def test_UT_C16_invalid_attempt_id_rejected_before_touching_mount(self):
        with self.assertRaisesRegex(ValueError, "invalid attempt_id"):
            checks.calibrate_stage_dir(
                self.mount, "stage1_scratch_mkdir", "../escape", 327680, 327680, [self.host],
                stat_fn=self.stat_fn, statvfs_fn=lambda _p: make_statvfs(8388608, 4096),
            )
        self.assertEqual(list(self.mount.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
