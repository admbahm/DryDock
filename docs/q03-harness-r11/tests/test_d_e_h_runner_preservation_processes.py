"""Isolated Python unit tests for Q03 R7 Categories D (Verdict & First-Stop), E (Evidence Preservation), and H (Exceptional Process Accounting)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

R7_DIR = Path(__file__).resolve().parent.parent
if str(R7_DIR) not in sys.path:
    sys.path.insert(0, str(R7_DIR))

import checks  # noqa: E402
import launch  # noqa: E402
import runner  # noqa: E402

POLICY = json.loads((R7_DIR / "cases.json").read_text())["obligations"]["calibration_policy"]


class FakeProc:
    def __init__(self, pid: int, stdout: bytes, returncode: int = 0, timeout_once: bool = False):
        self.pid = pid
        self._stdout = stdout
        self.returncode = returncode
        self._timeout_once = timeout_once

    def communicate(self, timeout=None):
        if self._timeout_once and timeout is not None:
            self._timeout_once = False
            raise subprocess.TimeoutExpired(cmd="fake", timeout=timeout)
        return self._stdout, b""


def make_runner_fixture(root: Path, commands: list):
    ev_dir = root / "evidence"
    fix_dir = root / "fixtures"
    bin_u = root / "uninst.bin"
    bin_i = root / "inst.bin"
    bin_u.write_bytes(b"synthetic-uninstrumented-binary")
    bin_i.write_bytes(b"synthetic-instrumented-binary")
    matrix_path = root / "matrix.json"
    matrix_path.write_text(json.dumps({
        "deadlines_sec": {"go_test_internal": 180, "outer_command": 195},
        "calibration_policy": POLICY,
        "commands": commands,
    }))
    approval_path = root / "approval.json"
    approval_path.write_text(json.dumps({
        "execution_authorized": True,
        "attempt_id": "synthetic-test",
        "evidence_dir": str(ev_dir),
        "fixtures_dir": str(fix_dir),
        "matrix_path": str(matrix_path),
        "binaries": {"uninstrumented": str(bin_u), "instrumented": str(bin_i)},
        "approved_binary_sha256": {
            "uninstrumented": checks.sha256_file(bin_u),
            "instrumented": checks.sha256_file(bin_i),
        },
    }))
    return approval_path, ev_dir, fix_dir, bin_u, bin_i


PASS_LOG = b"--- PASS: TestOne (0.00s)\nPASS\n"


def pass_log_for_cmd(cmd_id: str) -> bytes:
    name = "TestTwo" if cmd_id == "CMD2" else "TestOne"
    return f"--- PASS: {name} (0.00s)\nPASS\n".encode("utf-8")

TWO_CMDS = [
    {"id": "CMD1", "binary": "uninstrumented", "instrumented": False, "hooks_nil": False, "expected_helpers": 0, "run": "^TestOne$"},
    {"id": "CMD2", "binary": "instrumented", "instrumented": True, "hooks_nil": False, "expected_helpers": 0, "run": "^TestTwo$"},
]


def killpg_all_gone(_pgid: int, _sig: int) -> None:
    raise ProcessLookupError()


class TestCategoryDVerdictAndFirstStop(unittest.TestCase):
    """Category D: Verdict & First-Stop Logic (14 behavioral cases; R5-03, R6-03)."""

    def test_UT_D01_successful_commands_dispatch_all_and_pass(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)
            dispatched = []

            def fake_popen(argv, **kw):
                cid = kw["env"]["DD_Q03_CMD_ID"]
                dispatched.append(cid)
                return FakeProc(1000 + len(dispatched), pass_log_for_cmd(cid), 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 0)
            self.assertEqual(dispatched, ["CMD1", "CMD2"])
            self.assertFalse((ev / "STOP.json").exists())

    def test_UT_D02_explicit_fail_stops_immediately_before_cmd2(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)
            dispatched = []

            def fake_popen(argv, **kw):
                dispatched.append(kw["env"]["DD_Q03_CMD_ID"])
                return FakeProc(1001, b"Q03_VERDICT=FAIL mutated source\n", 1)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])
            stop = json.loads((ev / "STOP.json").read_text())
            self.assertEqual(stop["verdict"], "FAIL")

    def test_UT_D03_explicit_inconclusive_stops_immediately(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)
            dispatched = []

            def fake_popen(argv, **kw):
                dispatched.append(kw["env"]["DD_Q03_CMD_ID"])
                return FakeProc(1001, b"Q03_VERDICT=INCONCLUSIVE missing env\n", 1)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])
            self.assertEqual(json.loads((ev / "STOP.json").read_text())["verdict"], "INCONCLUSIVE")

    def test_UT_D04_unexpected_nonzero_exit_classified_inconclusive(self):
        self.assertEqual(runner.classify_verdict("no marker", 2, False, True, True), "INCONCLUSIVE")

    def test_UT_D05_timeout_stops_and_records_interrupted(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)
            dispatched = []

            def fake_popen(argv, **kw):
                dispatched.append(kw["env"]["DD_Q03_CMD_ID"])
                return FakeProc(1001, b"partial output\n", -9, timeout_once=True)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])
            stop = json.loads((ev / "STOP.json").read_text())
            self.assertEqual(stop["verdict"], "INCONCLUSIVE")
            self.assertTrue(stop["interrupted"])

    def test_UT_D06_panic_or_data_race_classified_fail(self):
        self.assertEqual(runner.classify_verdict("panic: runtime error", 2, False, True, True), "FAIL")
        self.assertEqual(runner.classify_verdict("WARNING: DATA RACE", 1, False, True, True), "FAIL")

    def test_UT_D07_conflicting_markers_fail_wins_over_inconclusive(self):
        self.assertEqual(
            runner.classify_verdict("Q03_VERDICT=INCONCLUSIVE\nQ03_VERDICT=FAIL\n", 1, False, True, True),
            "FAIL",
        )

    def test_UT_D08_prelaunch_binary_mismatch_dispatches_zero_commands(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, bin_u, _ = make_runner_fixture(Path(td), TWO_CMDS)
            bin_u.write_bytes(b"tampered-before-launch")
            dispatched = []
            rc = runner.run_matrix(
                ap, popen_fn=lambda *a, **kw: dispatched.append(1), killpg_fn=killpg_all_gone, sleep_fn=lambda _: None
            )
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, [])
            self.assertEqual(json.loads((ev / "STOP.json").read_text())["verdict"], "INCONCLUSIVE")

    def test_UT_D09_identical_binary_hashes_refused_before_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, bin_u, bin_i = make_runner_fixture(Path(td), TWO_CMDS)
            ap_obj = json.loads(ap.read_text())
            ap_obj["approved_binary_sha256"]["instrumented"] = ap_obj["approved_binary_sha256"]["uninstrumented"]
            ap.write_text(json.dumps(ap_obj))
            dispatched = []
            rc = runner.run_matrix(
                ap, popen_fn=lambda *a, **kw: dispatched.append(1), killpg_fn=killpg_all_gone, sleep_fn=lambda _: None
            )
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, [])

    def test_UT_D10_earlier_fail_preserved_when_cleanup_fails(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)

            def fake_popen(argv, **kw):
                return FakeProc(1001, b"Q03_VERDICT=FAIL substantive\n", 1)

            def bad_cleanup(_p, _rec):
                raise OSError("disk full writing cleanup.json")

            rc = runner.run_matrix(
                ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None,
                write_cleanup_fn=bad_cleanup,
            )
            self.assertEqual(rc, 1)
            # STOP.json must still show FAIL, never overwritten with INCONCLUSIVE!
            self.assertEqual(json.loads((ev / "STOP.json").read_text())["verdict"], "FAIL")

    def test_UT_D11_earlier_inconclusive_preserved_when_cleanup_fails(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)

            def fake_popen(argv, **kw):
                return FakeProc(1001, b"Q03_VERDICT=INCONCLUSIVE barrier miss\n", 1)

            rc = runner.run_matrix(
                ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None,
                write_cleanup_fn=lambda _p, _r: (_ for _ in ()).throw(OSError("write err")),
            )
            self.assertEqual(rc, 1)
            self.assertEqual(json.loads((ev / "STOP.json").read_text())["id"], "CMD1")

    def test_UT_D12_successful_commands_followed_by_seal_failure_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)

            def fake_popen(argv, **kw):
                return FakeProc(1001, pass_log_for_cmd(kw["env"]["DD_Q03_CMD_ID"]), 0)

            rc = runner.run_matrix(
                ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None,
                seal_fn=lambda _d: (_ for _ in ()).throw(OSError("manifest write failed")),
            )
            self.assertEqual(rc, 1)
            self.assertEqual(json.loads((ev / "STOP.json").read_text())["verdict"], "INCONCLUSIVE")

    def test_UT_D13_unauthorized_approval_refused_with_exit_2(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)
            ap_obj = json.loads(ap.read_text())
            ap_obj["execution_authorized"] = False
            ap.write_text(json.dumps(ap_obj))
            rc = runner.run_matrix(ap, popen_fn=lambda *a, **kw: None)
            self.assertEqual(rc, 2)
            self.assertFalse(ev.exists())

    def test_UT_D14_prohibited_serial_recalibration_refused_with_exit_2(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)
            ap_obj = json.loads(ap.read_text())
            ap_obj["serial_recalibration"] = True
            ap.write_text(json.dumps(ap_obj))
            rc = runner.run_matrix(ap, popen_fn=lambda *a, **kw: None)
            self.assertEqual(rc, 2)
            self.assertFalse(ev.exists())


class TestCategoryEEvidencePreservation(unittest.TestCase):
    """Category E: Evidence Preservation (14 behavioral cases; R6-03)."""

    def test_UT_E01_cleanup_write_failure_returns_nonzero_on_passing_commands(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), [TWO_CMDS[0]])
            rc = runner.run_matrix(
                ap,
                popen_fn=lambda argv, **kw: FakeProc(1001, PASS_LOG, 0),
                killpg_fn=killpg_all_gone,
                sleep_fn=lambda _: None,
                write_cleanup_fn=lambda _p, _r: (_ for _ in ()).throw(OSError("cleanup write fail")),
            )
            self.assertEqual(rc, 1)
            self.assertTrue((ev / "manifest.sha256").exists())

    def test_UT_E02_stop_json_write_failure_still_returns_nonzero_and_seals(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), [TWO_CMDS[0]])
            rc = runner.run_matrix(
                ap,
                popen_fn=lambda argv, **kw: FakeProc(1001, b"Q03_VERDICT=FAIL\n", 1),
                killpg_fn=killpg_all_gone,
                sleep_fn=lambda _: None,
                write_stop_fn=lambda _p, _o: (_ for _ in ()).throw(OSError("STOP write fail")),
            )
            self.assertEqual(rc, 1)
            self.assertTrue((ev / "manifest.sha256").exists())

    def test_UT_E03_manifest_readback_failure_caught_by_seal_directory(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "a.txt").write_text("hello")
            orig = checks.verify_directory_manifest
            try:
                checks.verify_directory_manifest = lambda _d, _m="manifest.sha256": ["simulated readback mismatch"]
                with self.assertRaisesRegex(RuntimeError, "readback verification failed"):
                    runner.seal_directory(d)
            finally:
                checks.verify_directory_manifest = orig

    def test_UT_E04_external_launch_rejects_missing_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ev = root / "ev"
            ev.mkdir()
            res = launch.verify_external_evidence(ev, 0, f"q03 {'a'*64}\n".encode())
            self.assertFalse(res["ok"])
            self.assertTrue(any("missing manifest.sha256" in e for e in res["errors"]))

    def test_UT_E05_external_launch_rejects_stdout_manifest_digest_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            ev = Path(td)
            (ev / "a.txt").write_text("ok")
            runner.seal_directory(ev)
            res = launch.verify_external_evidence(ev, 0, f"q03 {'0'*64}\n".encode())
            self.assertFalse(res["ok"])
            self.assertTrue(any("!= actual" in e for e in res["errors"]))

    def test_UT_E06_external_launch_rejects_nonzero_runner_exit_even_if_manifest_valid(self):
        with tempfile.TemporaryDirectory() as td:
            ev = Path(td)
            (ev / "a.txt").write_text("ok")
            dig = runner.seal_directory(ev)
            res = launch.verify_external_evidence(ev, 1, f"q03 {dig}\n".encode())
            self.assertFalse(res["ok"])
            self.assertTrue(any("exited nonzero" in e for e in res["errors"]))

    def test_UT_E07_external_launch_accepts_valid_manifest_and_exit_0(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ev = root / "ev"
            ev.mkdir()
            (ev / "a.txt").write_text("ok")
            dig = runner.seal_directory(ev)
            rc = launch.run_external(
                root / "q03", 10.0, ["fake"], evidence_dir=ev,
                popen_fn=lambda argv, **kw: FakeProc(7001, f"q03 {dig}\n".encode(), 0),
                killpg_fn=killpg_all_gone,
                sleep_fn=lambda _: None,
            )
            self.assertEqual(rc, 0)
            ex = json.loads((root / "q03-exit.json").read_text())
            self.assertTrue(ex["external_evidence_check"]["ok"])

    def test_UT_E08_manifest_rejects_missing_extra_duplicate_and_tampered_entries(self):
        with tempfile.TemporaryDirectory() as td:
            ev = Path(td)
            (ev / "a.txt").write_text("alpha")
            dig = checks.sha256_file(ev / "a.txt")
            # Tampered
            (ev / "manifest.sha256").write_text(f"{'0'*64}  a.txt\n")
            self.assertTrue(any("digest mismatch" in e for e in checks.verify_directory_manifest(ev)))
            # Extra file on disk
            (ev / "b.txt").write_text("beta")
            (ev / "manifest.sha256").write_text(f"{dig}  a.txt\n")
            self.assertTrue(any("membership mismatch" in e for e in checks.verify_directory_manifest(ev)))
            # Duplicate entry
            (ev / "manifest.sha256").write_text(f"{dig}  a.txt\n{dig}  a.txt\n")
            self.assertTrue(any("duplicate" in e for e in checks.verify_directory_manifest(ev)))

    def test_UT_E09_empty_required_evidence_file_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev = Path(td)
            (ev / "manifest.sha256").write_text("")
            errs = checks.verify_directory_manifest(ev)
            self.assertTrue(any("empty manifest.sha256" in e for e in errs))

    def test_UT_E10_partial_evidence_after_interruption_is_preserved_and_sealed(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)
            rc = runner.run_matrix(
                ap,
                popen_fn=lambda argv, **kw: FakeProc(1001, b"partial-before-timeout\n", -9, timeout_once=True),
                killpg_fn=killpg_all_gone,
                sleep_fn=lambda _: None,
            )
            self.assertEqual(rc, 1)
            self.assertTrue((ev / "CMD1.log").exists())
            self.assertTrue((ev / "STOP.json").exists())
            self.assertTrue((ev / "cleanup.json").exists())
            self.assertEqual(checks.verify_directory_manifest(ev), [])


class TestCategoryHExceptionalProcessAccounting(unittest.TestCase):
    """Category H: Exceptional Process Accounting (8 behavioral cases; R6-05)."""

    def test_UT_H01_normal_completion_all_outer_and_helper_groups_absent(self):
        with tempfile.TemporaryDirectory() as td:
            cmd1_helper = {**TWO_CMDS[0], "expected_helpers": 1}
            ap, ev, _, _, _ = make_runner_fixture(Path(td), [cmd1_helper])

            def fake_popen(argv, **kw):
                Path(kw["env"]["DD_Q03_HELPER_GROUPS"]).write_text(
                    json.dumps({"cmd_id": "CMD1", "case": "C1", "role": "r", "pid": 5001, "pgid": 5001}) + "\n"
                )
                (Path(kw["env"]["DD_Q03_TRACE"]) / "trace-1001.jsonl").write_text(
                    json.dumps({"cmd_id": "CMD1", "kind": "helper-wait", "pid": 1001, "elapsed_ns": 1, "data": {"case": "C1", "role": "r", "pid": 5001, "exit": 0, "gone": True, "err": ""}}) + "\n"
                )
                return FakeProc(1001, PASS_LOG, 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 0)
            cl = json.loads((ev / "cleanup.json").read_text())
            self.assertEqual(cl["helper_groups"], [5001])
            self.assertEqual(cl["surviving_helper_groups"], [])
            self.assertTrue(cl["completed"])

    def test_UT_H02_outer_timeout_terminates_both_outer_and_helper_groups(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), [TWO_CMDS[0]])
            killed = []

            def fake_killpg(pgid: int, sig: int):
                killed.append((pgid, sig))
                if sig == 0:
                    raise ProcessLookupError()

            def fake_popen(argv, **kw):
                Path(kw["env"]["DD_Q03_HELPER_GROUPS"]).write_text(
                    json.dumps({"cmd_id": "CMD1", "case": "C1", "role": "row_e_opener", "pid": 6001, "pgid": 6001}) + "\n"
                )
                return FakeProc(1001, b"timed out\n", -9, timeout_once=True)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=fake_killpg, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertTrue(any(pg == 1001 and sg != 0 for pg, sg in killed))
            self.assertTrue(any(pg == 6001 and sg != 0 for pg, sg in killed))

    def test_UT_H03_outer_group_absent_but_helper_survives_fails_cleanup(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), [TWO_CMDS[0]])

            def killpg_helper_alive(pgid: int, sig: int):
                if pgid == 7001 and sig == 0:
                    return None  # Helper still alive!
                raise ProcessLookupError()

            def fake_popen(argv, **kw):
                Path(kw["env"]["DD_Q03_HELPER_GROUPS"]).write_text(
                    json.dumps({"cmd_id": "CMD1", "case": "C1", "role": "row_d_owner_hold", "pid": 7001, "pgid": 7001}) + "\n"
                )
                return FakeProc(1001, PASS_LOG, 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_helper_alive, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            cl = json.loads((ev / "cleanup.json").read_text())
            self.assertEqual(cl["surviving_groups"], [])
            self.assertEqual(cl["surviving_helper_groups"], [7001])
            self.assertFalse(cl["completed"])

    def test_UT_H04_malformed_helper_groups_ledger_flagged(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "helper-groups.jsonl"
            p.write_text("{not-json}\n{\"pid\": 1}\n")
            res = runner.read_helper_groups(p)
            self.assertEqual(len(res["errors"]), 2)

    def test_UT_H05_helper_killpg_permission_error_recorded(self):
        def killpg_perm(_pgid: int, _sig: int):
            raise PermissionError("EPERM")

        errs = runner.terminate_group(8001, killpg_fn=killpg_perm, sleep_fn=lambda _: None)
        self.assertTrue(any("EPERM" in e for e in errs))
        self.assertFalse(runner.group_absent(8001, killpg_fn=killpg_perm))

    def test_UT_H06_outer_group_surviving_after_termination_flagged(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), [TWO_CMDS[0]])

            def killpg_outer_alive(pgid: int, sig: int):
                if pgid == 1001 and sig == 0:
                    return None
                raise ProcessLookupError()

            rc = runner.run_matrix(
                ap, popen_fn=lambda argv, **kw: FakeProc(1001, PASS_LOG, 0),
                killpg_fn=killpg_outer_alive, sleep_fn=lambda _: None,
            )
            self.assertEqual(rc, 1)
            cl = json.loads((ev / "cleanup.json").read_text())
            self.assertEqual(cl["surviving_groups"], [1001])


if __name__ == "__main__":
    unittest.main()
