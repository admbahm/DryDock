"""Targeted Q03 R8 regression unit tests for R7-01 (Helper Registration Reconciliation), R7-03 (Immediate First-Stop), and Exceptional Preservation."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
R8_DIR = TESTS_DIR.parent
for p in (str(R8_DIR), str(TESTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import checks  # noqa: E402
import reconcile  # noqa: E402
import runner  # noqa: E402
import synthetic_builder as sb  # noqa: E402
from test_d_e_h_runner_preservation_processes import (  # noqa: E402
    FakeProc,
    PASS_LOG,
    TWO_CMDS,
    killpg_all_gone,
    make_runner_fixture,
    pass_log_for_cmd,
)


def mutate_helper_groups(ev_dir: Path, outer_dir: Path, mutator) -> dict:
    hg_path = ev_dir / "helper-groups.jsonl"
    regs = [json.loads(l) for l in hg_path.read_text().splitlines() if l.strip()]
    regs = mutator(regs)
    hg_path.write_text("\n".join(json.dumps(r, sort_keys=True) for r in regs) + ("\n" if regs else ""))
    sb.reseal_evidence_dir(ev_dir, outer_dir)
    return reconcile.reconcile(sb.CASES_PATH, sb.MATRIX_PATH, ev_dir, outer_dir)


class TestR8AHelperRegistrationReconciliation(unittest.TestCase):
    """R8 Section 7A: Complete Helper Registration Reconciliation (17 behavioral cases; R7-01)."""

    def test_UT_R8_A01_valid_complete_registration_ledger_passes(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            res = reconcile.reconcile(sb.CASES_PATH, sb.MATRIX_PATH, ev, out)
            self.assertTrue(res["ok"], f"unexpected errors: {res['errors']}")
            self.assertEqual(res["helper_registrations_verified"], 44)
            self.assertEqual(res["total_helpers_verified"], 44)

    def test_UT_R8_A02_missing_helper_groups_ledger_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            (ev / "helper-groups.jsonl").unlink()
            sb.reseal_evidence_dir(ev, out)
            res = reconcile.reconcile(sb.CASES_PATH, sb.MATRIX_PATH, ev, out)
            self.assertFalse(res["ok"])
            self.assertTrue(any("missing required evidence file: helper-groups.jsonl" in e for e in res["errors"]))

    def test_UT_R8_A03_empty_required_helper_groups_ledger_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            (ev / "helper-groups.jsonl").write_text("")
            sb.reseal_evidence_dir(ev, out)
            res = reconcile.reconcile(sb.CASES_PATH, sb.MATRIX_PATH, ev, out)
            self.assertFalse(res["ok"])
            self.assertTrue(any("empty required evidence file: helper-groups.jsonl" in e for e in res["errors"]))

    def test_UT_R8_A04_missing_single_registration_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            res = mutate_helper_groups(ev, out, lambda regs: regs[:-1])
            self.assertFalse(res["ok"])
            self.assertTrue(any("helper registration set mismatch" in e for e in res["errors"]))

    def test_UT_R8_A05_duplicate_registration_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            res = mutate_helper_groups(ev, out, lambda regs: regs + [dict(regs[0])])
            self.assertFalse(res["ok"])
            self.assertTrue(any("duplicate helper registration" in e for e in res["errors"]))

    def test_UT_R8_A06_unexpected_extra_registration_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            extra = {"cmd_id": "ROW_A", "case": "A/absent/Open", "role": "bogus", "pid": 9999, "pgid": 9999}
            res = mutate_helper_groups(ev, out, lambda regs: regs + [extra])
            self.assertFalse(res["ok"])
            self.assertTrue(any("helper registration set mismatch" in e for e in res["errors"]))

    def test_UT_R8_A07_incorrect_command_on_registration_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(regs):
                regs[0]["cmd_id"] = "ROW_B"
                return regs

            res = mutate_helper_groups(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("helper registration set mismatch" in e for e in res["errors"]))

    def test_UT_R8_A08_incorrect_case_on_registration_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(regs):
                regs[0]["case"] = "A/absent/Open"
                return regs

            res = mutate_helper_groups(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("helper registration set mismatch" in e for e in res["errors"]))

    def test_UT_R8_A09_incorrect_helper_role_on_registration_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(regs):
                regs[0]["role"] = "wrong_helper_role"
                return regs

            res = mutate_helper_groups(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("helper registration set mismatch" in e for e in res["errors"]))

    def test_UT_R8_A10_inconsistent_pid_between_registration_and_completion_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(regs):
                regs[0]["pid"] = 88888
                regs[0]["pgid"] = 88888
                return regs

            res = mutate_helper_groups(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("registration vs completion PID mismatch" in e for e in res["errors"]))

    def test_UT_R8_A11_inconsistent_pgid_not_equal_pid_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(regs):
                regs[0]["pgid"] = regs[0]["pid"] + 1
                return regs

            res = mutate_helper_groups(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("invalid helper registration" in e for e in res["errors"]))

    def test_UT_R8_A12_missing_mandatory_registration_field_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(regs):
                del regs[0]["role"]
                return regs

            res = mutate_helper_groups(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("invalid helper registration" in e for e in res["errors"]))

    def test_UT_R8_A13_malformed_json_in_registration_ledger_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            hg = ev / "helper-groups.jsonl"
            hg.write_text(hg.read_text() + "{not-valid-json\n")
            sb.reseal_evidence_dir(ev, out)
            res = reconcile.reconcile(sb.CASES_PATH, sb.MATRIX_PATH, ev, out)
            self.assertFalse(res["ok"])
            self.assertTrue(any("malformed JSON in helper-groups.jsonl" in e for e in res["errors"]))

    def test_UT_R8_A14_registration_without_completion_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            tf = ev / "trace-synthetic.jsonl"
            evts = [json.loads(l) for l in tf.read_text().splitlines() if l.strip()]
            for i, e in enumerate(evts):
                if e["kind"] == "helper-wait":
                    del evts[i]
                    break
            tf.write_text("\n".join(json.dumps(e, sort_keys=True) for e in evts) + "\n")
            sb.reseal_evidence_dir(ev, out)
            res = reconcile.reconcile(sb.CASES_PATH, sb.MATRIX_PATH, ev, out)
            self.assertFalse(res["ok"])
            self.assertTrue(any("registration/completion missing pair" in e for e in res["errors"]))

    def test_UT_R8_A15_completion_without_registration_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            res = mutate_helper_groups(ev, out, lambda regs: regs[1:])
            self.assertFalse(res["ok"])
            self.assertTrue(any("registration/completion missing pair" in e for e in res["errors"]))

    def test_UT_R8_A16_inconsistent_cleanup_helper_groups_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            cl = json.loads((ev / "cleanup.json").read_text())
            cl["helper_groups"] = cl["helper_groups"][:-1]
            (ev / "cleanup.json").write_text(json.dumps(cl, indent=2) + "\n")
            sb.reseal_evidence_dir(ev, out)
            res = reconcile.reconcile(sb.CASES_PATH, sb.MATRIX_PATH, ev, out)
            self.assertFalse(res["ok"])
            self.assertTrue(any("cleanup.json helper_groups does not match registered PGIDs" in e for e in res["errors"]))

    def test_UT_R8_A17_correct_total_44_with_swapped_individual_pids_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(regs):
                # Swap PIDs between two registrations (total stays 44, PGID set stays identical, but 1:1 mapping breaks!)
                regs[0]["pid"], regs[1]["pid"] = regs[1]["pid"], regs[0]["pid"]
                regs[0]["pgid"], regs[1]["pgid"] = regs[0]["pid"], regs[1]["pid"]
                return regs

            res = mutate_helper_groups(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("registration vs completion PID mismatch" in e for e in res["errors"]))


class TestR8BImmediateFirstStop(unittest.TestCase):
    """R8 Section 7B: Immediate First-Stop Enforcement (9 behavioral cases; R7-03)."""

    def test_UT_R8_B01_zero_exit_with_skipped_test_stops_before_cmd2(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)
            dispatched = []

            def fake_popen(argv, **kw):
                dispatched.append(kw["env"]["DD_Q03_CMD_ID"])
                return FakeProc(1001, b"--- SKIP: TestOne (0.00s)\nPASS\n", 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])
            self.assertEqual(json.loads((ev / "STOP.json").read_text())["verdict"], "INCONCLUSIVE")

    def test_UT_R8_B02_zero_exit_with_no_tests_run_stops_before_cmd2(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)
            dispatched = []

            def fake_popen(argv, **kw):
                dispatched.append(kw["env"]["DD_Q03_CMD_ID"])
                return FakeProc(1001, b"testing: warning: no tests to run\nPASS\n", 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])
            self.assertEqual(json.loads((ev / "STOP.json").read_text())["verdict"], "INCONCLUSIVE")

    def test_UT_R8_B03_empty_required_command_log_stops_before_cmd2(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)
            dispatched = []

            def fake_popen(argv, **kw):
                dispatched.append(kw["env"]["DD_Q03_CMD_ID"])
                return FakeProc(1001, b"", 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])
            self.assertEqual(json.loads((ev / "STOP.json").read_text())["verdict"], "INCONCLUSIVE")

    def test_UT_R8_B04_malformed_helper_ledger_during_command_stops_before_cmd2(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)
            dispatched = []

            def fake_popen(argv, **kw):
                dispatched.append(kw["env"]["DD_Q03_CMD_ID"])
                Path(kw["env"]["DD_Q03_HELPER_GROUPS"]).write_text("{corrupt\n")
                return FakeProc(1001, PASS_LOG, 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])

    def test_UT_R8_B05_missing_applicable_helper_registration_stops_before_cmd2(self):
        with tempfile.TemporaryDirectory() as td:
            cmds = [{**TWO_CMDS[0], "expected_helpers": 1}, TWO_CMDS[1]]
            ap, ev, _, _, _ = make_runner_fixture(Path(td), cmds)
            dispatched = []

            def fake_popen(argv, **kw):
                dispatched.append(kw["env"]["DD_Q03_CMD_ID"])
                return FakeProc(1001, PASS_LOG, 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])

    def test_UT_R8_B06_missing_applicable_completion_record_stops_before_cmd2(self):
        with tempfile.TemporaryDirectory() as td:
            cmds = [{**TWO_CMDS[0], "expected_helpers": 1}, TWO_CMDS[1]]
            ap, ev, _, _, _ = make_runner_fixture(Path(td), cmds)
            dispatched = []

            def fake_popen(argv, **kw):
                dispatched.append(kw["env"]["DD_Q03_CMD_ID"])
                Path(kw["env"]["DD_Q03_HELPER_GROUPS"]).write_text(
                    json.dumps({"cmd_id": "CMD1", "case": "C1", "role": "r", "pid": 5001, "pgid": 5001}) + "\n"
                )
                return FakeProc(1001, PASS_LOG, 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])

    def test_UT_R8_B07_unexpected_helper_on_non_helper_command_stops_before_cmd2(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)
            dispatched = []

            def fake_popen(argv, **kw):
                dispatched.append(kw["env"]["DD_Q03_CMD_ID"])
                Path(kw["env"]["DD_Q03_HELPER_GROUPS"]).write_text(
                    json.dumps({"cmd_id": "CMD1", "case": "C1", "role": "r", "pid": 5001, "pgid": 5001}) + "\n"
                )
                return FakeProc(1001, PASS_LOG, 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])

    def test_UT_R8_B08_earlier_fail_followed_by_admin_error_preserves_fail_and_stops(self):
        with tempfile.TemporaryDirectory() as td:
            cmds = [{**TWO_CMDS[0], "expected_helpers": 1}, TWO_CMDS[1]]
            ap, ev, _, _, _ = make_runner_fixture(Path(td), cmds)
            dispatched = []

            def fake_popen(argv, **kw):
                dispatched.append(kw["env"]["DD_Q03_CMD_ID"])
                return FakeProc(1001, b"Q03_VERDICT=FAIL mutated ledger\n", 1)

            rc = runner.run_matrix(
                ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None,
                write_cleanup_fn=lambda _p, _r: (_ for _ in ()).throw(OSError("cleanup err")),
            )
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])
            self.assertEqual(json.loads((ev / "STOP.json").read_text())["verdict"], "FAIL")

    def test_UT_R8_B09_legitimate_non_helper_command_with_absent_ledger_passes_and_advances(self):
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


class TestR8CExceptionalPreservation(unittest.TestCase):
    """R8 Section 7C: Exceptional Preservation (5 additional focused cases; R7-01..R7-03)."""

    def test_UT_R8_C01_registration_evidence_unavailable_cannot_pass(self):
        with tempfile.TemporaryDirectory() as td:
            cmds = [{**TWO_CMDS[0], "expected_helpers": 2}]
            ap, ev, _, _, _ = make_runner_fixture(Path(td), cmds)
            rc = runner.run_matrix(
                ap, popen_fn=lambda argv, **kw: FakeProc(1001, PASS_LOG, 0),
                killpg_fn=killpg_all_gone, sleep_fn=lambda _: None,
            )
            self.assertEqual(rc, 1)
            self.assertEqual(json.loads((ev / "STOP.json").read_text())["verdict"], "INCONCLUSIVE")
            self.assertEqual(checks.verify_directory_manifest(ev), [])

    def test_UT_R8_C02_partial_registration_count_cannot_pass(self):
        with tempfile.TemporaryDirectory() as td:
            cmds = [{**TWO_CMDS[0], "expected_helpers": 2}]
            ap, ev, _, _, _ = make_runner_fixture(Path(td), cmds)

            def fake_popen(argv, **kw):
                Path(kw["env"]["DD_Q03_HELPER_GROUPS"]).write_text(
                    json.dumps({"cmd_id": "CMD1", "case": "C1", "role": "r", "pid": 5001, "pgid": 5001}) + "\n"
                )
                return FakeProc(1001, PASS_LOG, 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(checks.verify_directory_manifest(ev), [])

    def test_UT_R8_C03_incomplete_helper_accounting_marks_cleanup_incomplete(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), [TWO_CMDS[0]])

            def fake_popen(argv, **kw):
                Path(kw["env"]["DD_Q03_HELPER_GROUPS"]).write_text('{"cmd_id":"CMD1","case":"C1","role":"r","pid":0,"pgid":0}\n')
                return FakeProc(1001, PASS_LOG, 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            cl = json.loads((ev / "cleanup.json").read_text())
            self.assertFalse(cl["completed"])
            self.assertTrue(cl["helper_accounting_errors"])


if __name__ == "__main__":
    unittest.main()
