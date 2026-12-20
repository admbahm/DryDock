"""Targeted Q03 R9 regression unit tests for R8-01 (Exact Selected-Test Identity) and R8-02 (Immediate Per-Command Helper Identity Agreement)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
R9_DIR = TESTS_DIR.parent
for p in (str(R9_DIR), str(TESTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import checks  # noqa: E402
import runner  # noqa: E402
from test_d_e_h_runner_preservation_processes import (  # noqa: E402
    FakeProc,
    TWO_CMDS,
    killpg_all_gone,
    make_runner_fixture,
    pass_log_for_cmd,
)

MATRIX = json.loads((R9_DIR / "matrix.json").read_text())
CASES = json.loads((R9_DIR / "cases.json").read_text())


def write_jsonl(path: Path, records: list) -> None:
    path.write_text("\n".join(json.dumps(r, sort_keys=True) for r in records) + ("\n" if records else ""))


class TestR9ASelectedTestIdentity(unittest.TestCase):
    """R9 Section 6A: Exact Selected-Test Identity (13 methods / 22 behavioral cases; R8-01)."""

    def _eval(self, cmd_spec: dict, log_text: str, required_selections=None, exit_code: int = 0) -> dict:
        with tempfile.TemporaryDirectory() as td:
            ev = Path(td)
            return runner.evaluate_command_evidence(
                cmd_spec["id"], cmd_spec, log_text, exit_code, False, True, True, [],
                ev / "helper-groups.jsonl", ev,
                expected_helper_specs=[],
                required_selections=required_selections,
            )

    def test_UT_R9_A01_exact_expected_top_level_test_passes(self):
        res = self._eval(TWO_CMDS[0], "=== RUN   TestOne\n--- PASS: TestOne (0.01s)\nPASS\n")
        self.assertEqual(res["verdict"], "PASS")

    def test_UT_R9_A02_expected_test_with_nested_subtests_passes(self):
        log = "=== RUN   TestOne\n=== RUN   TestOne/sub1\n    --- PASS: TestOne/sub1 (0.00s)\n--- PASS: TestOne (0.01s)\nPASS\n"
        res = self._eval(TWO_CMDS[0], log)
        self.assertEqual(res["verdict"], "PASS")

    def test_UT_R9_A03_all_ten_approved_matrix_command_patterns_accepted(self):
        reg_sels = CASES["obligations"]["required_regression_tests"]
        for spec in MATRIX["commands"]:
            with self.subTest(cmd_id=spec["id"]):
                top = runner.expected_top_level_test(spec["run"])
                lines = [f"=== RUN   {top}"]
                for sel in reg_sels:
                    if sel.startswith(top + "/"):
                        lines.append(f"    --- PASS: {sel} (0.00s)")
                lines.append(f"--- PASS: {top} (0.01s)")
                lines.append("PASS")
                res = self._eval({**spec, "expected_helpers": 0}, "\n".join(lines) + "\n", required_selections=reg_sels)
                self.assertEqual(res["verdict"], "PASS", f"failed on {spec['id']}: {res['reasons']}")

    def test_UT_R9_A04_unrelated_successful_test_marker_rejected(self):
        res = self._eval(TWO_CMDS[0], "--- PASS: TestSynthetic (0.00s)\nPASS\n")
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("TestOne" in r for r in res["reasons"]))

    def test_UT_R9_A05_similarly_named_unrelated_test_rejected(self):
        res = self._eval(TWO_CMDS[0], "--- PASS: TestOneExtra (0.00s)\nPASS\n")
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("TestOne" in r for r in res["reasons"]))

    def test_UT_R9_A06_required_top_level_test_absent_rejected(self):
        res = self._eval(TWO_CMDS[0], "PASS\n")
        self.assertEqual(res["verdict"], "INCONCLUSIVE")

    def test_UT_R9_A07_subtest_only_pass_without_top_level_rejected(self):
        res = self._eval(TWO_CMDS[0], "    --- PASS: TestOne/sub1 (0.00s)\nPASS\n")
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("top-level test" in r for r in res["reasons"]))

    def test_UT_R9_A08_empty_required_output_rejected(self):
        res = self._eval(TWO_CMDS[0], "")
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("empty required command log" in r for r in res["reasons"]))

    def test_UT_R9_A09_zero_exit_no_tests_to_run_rejected(self):
        res = self._eval(TWO_CMDS[0], "testing: warning: no tests to run\nPASS\n")
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("no tests executed" in r for r in res["reasons"]))

    def test_UT_R9_A10_skipped_top_level_test_rejected(self):
        res = self._eval(TWO_CMDS[0], "--- SKIP: TestOne (0.00s)\nPASS\n")
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("skipped" in r for r in res["reasons"]))

    def test_UT_R9_A11_skipped_mandatory_subtest_rejected(self):
        log = "    --- SKIP: TestOne/sub1 (0.00s)\n--- PASS: TestOne (0.01s)\nPASS\n"
        res = self._eval(TWO_CMDS[0], log)
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("skipped" in r for r in res["reasons"]))

    def test_UT_R9_A12_missing_mandatory_regression_selection_rejected(self):
        reg1 = MATRIX["commands"][0]
        reg_sels = CASES["obligations"]["required_regression_tests"]
        # Omit one required subtest of Test002UnsupportedEvidence
        log = "    --- PASS: Test002UnsupportedEvidence/schema_v1_rejected (0.00s)\n--- PASS: Test002UnsupportedEvidence (0.01s)\nPASS\n"
        res = self._eval(reg1, log, required_selections=reg_sels)
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("required regression selection" in r for r in res["reasons"]))

    def test_UT_R9_A13_earlier_substantive_fail_preserved_over_admin_discrepancies(self):
        res = self._eval(TWO_CMDS[0], "Q03_VERDICT=FAIL mutated source\n", exit_code=1)
        self.assertEqual(res["verdict"], "FAIL")


class TestR9BHelperIdentityAgreement(unittest.TestCase):
    """R9 Section 6B: Immediate Per-Command Helper Identity Agreement (16 behavioral cases; R8-02)."""

    SPECS = [{"case": "C1", "role": "r1"}, {"case": "C2", "role": "r2"}]
    CMD = {"id": "CMD1", "run": "^TestOne$", "expected_helpers": 2}
    GOOD_LOG = "--- PASS: TestOne (0.01s)\nPASS\n"

    def _eval_helpers(self, regs, waits, specs=None, cleanup_errors=None, cmd_override=None) -> dict:
        with tempfile.TemporaryDirectory() as td:
            ev = Path(td)
            hg = ev / "helper-groups.jsonl"
            if regs is not None:
                write_jsonl(hg, regs)
            if waits is not None:
                write_jsonl(ev / "trace-1001.jsonl", waits)
            cmd = cmd_override or self.CMD
            return runner.evaluate_command_evidence(
                cmd["id"], cmd, self.GOOD_LOG, 0, False, True, True,
                cleanup_errors or [], hg, ev,
                expected_helper_specs=self.SPECS if specs is None else specs,
            )

    def _good_regs(self):
        return [
            {"cmd_id": "CMD1", "case": "C1", "role": "r1", "pid": 5001, "pgid": 5001},
            {"cmd_id": "CMD1", "case": "C2", "role": "r2", "pid": 5002, "pgid": 5002},
        ]

    def _good_waits(self):
        return [
            {"cmd_id": "CMD1", "kind": "helper-wait", "pid": 1001, "elapsed_ns": 1, "data": {"case": "C1", "role": "r1", "pid": 5001, "exit": 0, "gone": True, "err": ""}},
            {"cmd_id": "CMD1", "kind": "helper-wait", "pid": 1001, "elapsed_ns": 2, "data": {"case": "C2", "role": "r2", "pid": 5002, "exit": 0, "gone": True, "err": ""}},
        ]

    def test_UT_R9_B01_complete_correct_registrations_and_completions_pass(self):
        res = self._eval_helpers(self._good_regs(), self._good_waits())
        self.assertEqual(res["verdict"], "PASS", res["reasons"])

    def test_UT_R9_B02_correct_reg_count_wrong_case_rejected(self):
        regs = self._good_regs()
        regs[1]["case"] = "C_WRONG"
        res = self._eval_helpers(regs, self._good_waits())
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("registration identity mismatch" in r for r in res["reasons"]))

    def test_UT_R9_B03_correct_wait_count_wrong_case_rejected(self):
        waits = self._good_waits()
        waits[1]["data"]["case"] = "C_WRONG"
        res = self._eval_helpers(self._good_regs(), waits)
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("completion identity mismatch" in r for r in res["reasons"]))

    def test_UT_R9_B04_correct_counts_wrong_role_rejected(self):
        regs = self._good_regs()
        waits = self._good_waits()
        regs[1]["role"] = "wrong_role"
        waits[1]["data"]["role"] = "wrong_role"
        res = self._eval_helpers(regs, waits)
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("identity mismatch" in r for r in res["reasons"]))

    def test_UT_R9_B05_correct_counts_swapped_pids_rejected(self):
        waits = self._good_waits()
        waits[0]["data"]["pid"], waits[1]["data"]["pid"] = 5002, 5001
        res = self._eval_helpers(self._good_regs(), waits)
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("PID mismatch" in r for r in res["reasons"]))

    def test_UT_R9_B06_record_from_different_cmd_id_cannot_satisfy_obligation(self):
        regs = self._good_regs()
        regs[1]["cmd_id"] = "OTHER_CMD"
        res = self._eval_helpers(regs, self._good_waits())
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("registration count mismatch" in r for r in res["reasons"]))

    def test_UT_R9_B07_duplicate_registration_replacing_required_rejected(self):
        regs = [self._good_regs()[0], dict(self._good_regs()[0])]
        res = self._eval_helpers(regs, self._good_waits())
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("duplicate helper registration" in r for r in res["reasons"]))

    def test_UT_R9_B08_duplicate_completion_replacing_required_rejected(self):
        waits = [self._good_waits()[0], dict(self._good_waits()[0])]
        res = self._eval_helpers(self._good_regs(), waits)
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("duplicate helper-wait completion" in r for r in res["reasons"]))

    def test_UT_R9_B09_reg_and_wait_key_mismatch_rejected(self):
        regs = [{"cmd_id": "CMD1", "case": "C1", "role": "r1", "pid": 5001, "pgid": 5001}]
        waits = [{"cmd_id": "CMD1", "kind": "helper-wait", "pid": 1001, "elapsed_ns": 1, "data": {"case": "C2", "role": "r2", "pid": 5001, "exit": 0, "gone": True, "err": ""}}]
        res = self._eval_helpers(regs, waits, specs=[{"case": "C1", "role": "r1"}], cmd_override={**self.CMD, "expected_helpers": 1})
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("key mismatch" in r for r in res["reasons"]))

    def test_UT_R9_B10_missing_required_completion_rejected(self):
        res = self._eval_helpers(self._good_regs(), [self._good_waits()[0]])
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("completion count mismatch" in r for r in res["reasons"]))

    def test_UT_R9_B11_malformed_registration_rejected(self):
        regs = self._good_regs()
        regs[0]["pgid"] = 9999  # pgid != pid
        res = self._eval_helpers(regs, self._good_waits())
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("malformed helper-groups.jsonl" in r for r in res["reasons"]))

    def test_UT_R9_B12_malformed_completion_nonzero_exit_rejected(self):
        waits = self._good_waits()
        waits[0]["data"]["exit"] = 1
        res = self._eval_helpers(self._good_regs(), waits)
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("malformed or failed helper-wait" in r for r in res["reasons"]))

    def test_UT_R9_B13_incomplete_helper_gone_false_rejected(self):
        waits = self._good_waits()
        waits[0]["data"]["gone"] = False
        res = self._eval_helpers(self._good_regs(), waits)
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("malformed or failed helper-wait" in r for r in res["reasons"]))

    def test_UT_R9_B14_unresolved_cleanup_error_rejected(self):
        res = self._eval_helpers(self._good_regs(), self._good_waits(), cleanup_errors=["helper pgid 5001 survived"])
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("unresolved command cleanup" in r for r in res["reasons"]))

    def test_UT_R9_B15_legitimate_zero_helper_command_passes(self):
        res = self._eval_helpers(None, None, specs=[], cmd_override={**self.CMD, "expected_helpers": 0})
        self.assertEqual(res["verdict"], "PASS")

    def test_UT_R9_B16_unexpected_helper_wait_on_zero_helper_command_rejected(self):
        res = self._eval_helpers(None, [self._good_waits()[0]], specs=[], cmd_override={**self.CMD, "expected_helpers": 0})
        self.assertEqual(res["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("unexpected helper-wait" in r for r in res["reasons"]))


class TestR9CFirstStopIntegration(unittest.TestCase):
    """R9 Section 6C: Mocked-Dispatch First-Stop Integration (6 behavioral cases; R8-01, R8-02)."""

    def test_UT_R9_C01_valid_first_command_permits_second_command(self):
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

    def test_UT_R9_C02_test_identity_mismatch_prevents_second_command(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)
            dispatched = []

            def fake_popen(argv, **kw):
                dispatched.append(kw["env"]["DD_Q03_CMD_ID"])
                return FakeProc(1001, b"--- PASS: TestSynthetic (0.00s)\nPASS\n", 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])
            self.assertEqual(json.loads((ev / "STOP.json").read_text())["verdict"], "INCONCLUSIVE")

    def test_UT_R9_C03_count_preserving_helper_pid_swap_prevents_second_command(self):
        with tempfile.TemporaryDirectory() as td:
            cmds = [
                {**TWO_CMDS[0], "expected_helpers": 2, "expected_helper_specs": [{"case": "C1", "role": "r1"}, {"case": "C2", "role": "r2"}]},
                TWO_CMDS[1],
            ]
            ap, ev, _, _, _ = make_runner_fixture(Path(td), cmds)
            dispatched = []

            def fake_popen(argv, **kw):
                cid = kw["env"]["DD_Q03_CMD_ID"]
                dispatched.append(cid)
                write_jsonl(Path(kw["env"]["DD_Q03_HELPER_GROUPS"]), [
                    {"cmd_id": "CMD1", "case": "C1", "role": "r1", "pid": 5001, "pgid": 5001},
                    {"cmd_id": "CMD1", "case": "C2", "role": "r2", "pid": 5002, "pgid": 5002},
                ])
                # Swapped PIDs in helper-wait (counts match 2==2, but 1:1 identity fails!)
                write_jsonl(Path(kw["env"]["DD_Q03_TRACE"]) / "trace-1001.jsonl", [
                    {"cmd_id": "CMD1", "kind": "helper-wait", "pid": 1001, "elapsed_ns": 1, "data": {"case": "C1", "role": "r1", "pid": 5002, "exit": 0, "gone": True, "err": ""}},
                    {"cmd_id": "CMD1", "kind": "helper-wait", "pid": 1001, "elapsed_ns": 2, "data": {"case": "C2", "role": "r2", "pid": 5001, "exit": 0, "gone": True, "err": ""}},
                ])
                return FakeProc(1001, pass_log_for_cmd(cid), 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])

    def test_UT_R9_C04_missing_mandatory_helper_evidence_prevents_second_command(self):
        with tempfile.TemporaryDirectory() as td:
            cmds = [{**TWO_CMDS[0], "expected_helpers": 1, "expected_helper_specs": [{"case": "C1", "role": "r1"}]}, TWO_CMDS[1]]
            ap, ev, _, _, _ = make_runner_fixture(Path(td), cmds)
            dispatched = []

            def fake_popen(argv, **kw):
                cid = kw["env"]["DD_Q03_CMD_ID"]
                dispatched.append(cid)
                return FakeProc(1001, pass_log_for_cmd(cid), 0)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])

    def test_UT_R9_C05_earlier_fail_preserved_and_prevents_second_command(self):
        with tempfile.TemporaryDirectory() as td:
            cmds = [{**TWO_CMDS[0], "expected_helpers": 1, "expected_helper_specs": [{"case": "C1", "role": "r1"}]}, TWO_CMDS[1]]
            ap, ev, _, _, _ = make_runner_fixture(Path(td), cmds)
            dispatched = []

            def fake_popen(argv, **kw):
                dispatched.append(kw["env"]["DD_Q03_CMD_ID"])
                return FakeProc(1001, b"Q03_VERDICT=FAIL mutated source\n", 1)

            rc = runner.run_matrix(ap, popen_fn=fake_popen, killpg_fn=killpg_all_gone, sleep_fn=lambda _: None)
            self.assertEqual(rc, 1)
            self.assertEqual(dispatched, ["CMD1"])
            self.assertEqual(json.loads((ev / "STOP.json").read_text())["verdict"], "FAIL")

    def test_UT_R9_C06_partial_evidence_preserved_and_sealed_on_first_stop(self):
        with tempfile.TemporaryDirectory() as td:
            ap, ev, _, _, _ = make_runner_fixture(Path(td), TWO_CMDS)
            rc = runner.run_matrix(
                ap,
                popen_fn=lambda argv, **kw: FakeProc(1001, b"--- PASS: TestWrong (0.00s)\nPASS\n", 0),
                killpg_fn=killpg_all_gone,
                sleep_fn=lambda _: None,
            )
            self.assertEqual(rc, 1)
            self.assertTrue((ev / "CMD1.log").exists())
            self.assertTrue((ev / "STOP.json").exists())
            self.assertEqual(checks.verify_directory_manifest(ev), [])


if __name__ == "__main__":
    unittest.main()
