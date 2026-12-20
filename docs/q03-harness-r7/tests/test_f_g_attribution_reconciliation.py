"""Isolated Python unit tests for Q03 R7 Categories F (Trace Attribution) and G (Complete Synthetic Evidence Reconciliation)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
R7_DIR = TESTS_DIR.parent
for p in (str(R7_DIR), str(TESTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import reconcile  # noqa: E402
import synthetic_builder as sb  # noqa: E402


def mutate_trace_events(ev_dir: Path, outer_dir: Path, mutator) -> dict:
    tf = ev_dir / "trace-synthetic.jsonl"
    events = [json.loads(l) for l in tf.read_text().splitlines() if l.strip()]
    events = mutator(events)
    tf.write_text("\n".join(json.dumps(e, sort_keys=True) for e in events) + "\n")
    sb.reseal_evidence_dir(ev_dir, outer_dir)
    return reconcile.reconcile(sb.CASES_PATH, sb.MATRIX_PATH, ev_dir, outer_dir)


class TestCategoryFGAttributionAndSyntheticReconciliation(unittest.TestCase):
    """Categories F & G: Complete valid synthetic positive control + 24 single-obligation negative variants (R6-02..R6-05)."""

    def test_UT_G01_complete_valid_synthetic_dataset_passes_reconciliation(self):
        with tempfile.TemporaryDirectory() as td:
            ev_dir, outer_dir = sb.build_valid_synthetic_dataset(Path(td))
            res = reconcile.reconcile(sb.CASES_PATH, sb.MATRIX_PATH, ev_dir, outer_dir)
            self.assertTrue(res["ok"], f"expected valid synthetic dataset to pass, got errors: {res['errors']}")
            self.assertEqual(res["commands_verified"], 10)
            self.assertEqual(res["cells_verified"], 173)
            self.assertEqual(res["denials_verified"], 102)
            self.assertEqual(res["parity_verified"], 15)
            self.assertEqual(res["ordinary_snapshots_verified"], 37)
            self.assertEqual(res["parity_snapshots_verified"], 9)
            self.assertEqual(res["total_snapshots_verified"], 46)
            self.assertEqual(res["total_helpers_verified"], 44)
            self.assertEqual(res["copy_obs_verified"], 18)

    def test_UT_F01_incorrect_cmd_id_on_cell_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for e in evts:
                    if e["kind"] == "cell-result" and e["cmd_id"] == "ROW_A":
                        e["cmd_id"] = "ROW_B"
                        e["pid"] = 1004
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("cmd_id mismatch" in x for x in res["errors"]))

    def test_UT_F02_unknown_cmd_id_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                evts[0]["cmd_id"] = "UNKNOWN_CMD"
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("unknown cmd_id" in x for x in res["errors"]))

    def test_UT_F03_unknown_event_kind_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            res = mutate_trace_events(ev, out, lambda evts: evts + [{**evts[0], "kind": "mystery-kind"}])
            self.assertFalse(res["ok"])
            self.assertTrue(any("unknown trace kind" in x for x in res["errors"]))

    def test_UT_F04_missing_event_kind_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            bad = dict(json.loads((ev / "trace-synthetic.jsonl").read_text().splitlines()[0]))
            del bad["kind"]
            res = mutate_trace_events(ev, out, lambda evts: evts + [bad])
            self.assertFalse(res["ok"])
            self.assertTrue(any("missing or unknown trace kind" in x for x in res["errors"]))

    def test_UT_F05_unknown_case_id_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                evts.append({**evts[0], "data": {"case": "Z/nonexistent/Open", "outcome": "opened"}})
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("unknown case ID" in x for x in res["errors"]))

    def test_UT_F06_null_copy_events_array_rejected_without_crash(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for e in evts:
                    if e["kind"] == "copy-obs":
                        e["data"]["copy_events"] = None
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("not a JSON array" in x for x in res["errors"]))

    def test_UT_F07_copy_obs_under_ROW_E_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for e in evts:
                    if e["kind"] == "copy-obs":
                        e["cmd_id"] = "ROW_E"
                        e["pid"] = 1008
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("copy-obs record forbidden outside ROW_E_COPY_OBS" in x for x in res["errors"]))

    def test_UT_F08_exhaustion_under_ROW_E_COPY_OBS_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for e in evts:
                    if e["kind"] == "exhaustion":
                        e["cmd_id"] = "ROW_E_COPY_OBS"
                        e["pid"] = 1009
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("exhaustion record forbidden outside ROW_E" in x for x in res["errors"]))

    def test_UT_F09_unattributed_pid_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                evts[0]["pid"] = 999999
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("unattributed trace pid" in x for x in res["errors"]))

    def test_UT_F10_missing_row_b_denial_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for i, e in enumerate(evts):
                    if e["kind"] == "denial":
                        del evts[i]
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("denial set mismatch" in x for x in res["errors"]))

    def test_UT_F11_duplicate_row_b_denial_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for e in evts:
                    if e["kind"] == "denial":
                        evts.append(dict(e))
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("denial multiplicity" in x for x in res["errors"]))

    def test_UT_F12_wrong_row_b_rejection_boundary_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for e in evts:
                    if e["kind"] == "denial":
                        e["data"]["err"] = "completely wrong error"
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("denial boundary mismatch" in x for x in res["errors"]))

    def test_UT_F13_incorrect_helper_role_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for e in evts:
                    if e["kind"] == "helper-wait" and e["data"]["role"] == "row_e_opener":
                        e["data"]["role"] = "wrong_role"
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("helper role/multiplicity mismatch" in x for x in res["errors"]))

    def test_UT_F14_duplicate_helper_completion_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for e in evts:
                    if e["kind"] == "helper-wait" and e["data"]["role"] == "row_e_copy_obs":
                        evts.append(dict(e))
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("copy-obs helper role/multiplicity" in x for x in res["errors"]))

    def test_UT_F15_invalid_copy_event_order_in_stage3_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for e in evts:
                    if e["kind"] == "copy-obs" and e["data"]["stage"] == "stage3_partial_wal_copy":
                        e["data"]["copy_events"] = list(reversed(e["data"]["copy_events"]))
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("Stage 3 full main + partial WAL copy invalid" in x for x in res["errors"]))

    def test_UT_F16_stage2_copied_bytes_boundary_zero_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for e in evts:
                    if e["kind"] == "copy-obs" and e["data"]["stage"] == "stage2_partial_main_copy":
                        e["data"]["copy_events"][0]["copied"] = 0
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("Stage 2 partial main-copy invalid" in x for x in res["errors"]))

    def test_UT_F17_paired_ROW_E_vs_copy_obs_errno_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for e in evts:
                    if e["kind"] == "copy-obs":
                        e["data"]["errno"] = "EDQUOT"
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("paired copy-obs vs uninstrumented ROW_E mismatch" in x for x in res["errors"]))

    def test_UT_F18_fixture_size_drift_beyond_tolerance_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for e in evts:
                    if e["kind"] == "exhaustion":
                        e["data"]["main_size"] += 8193  # tol = 8192
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("exceed tolerance" in x for x in res["errors"]))

    def test_UT_F19_missing_cleanup_json_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            (ev / "cleanup.json").unlink()
            sb.reseal_evidence_dir(ev, out)
            res = reconcile.reconcile(sb.CASES_PATH, sb.MATRIX_PATH, ev, out)
            self.assertFalse(res["ok"])
            self.assertTrue(any("missing required evidence file: cleanup.json" in x for x in res["errors"]))

    def test_UT_F20_surviving_helper_group_in_cleanup_json_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            cl = json.loads((ev / "cleanup.json").read_text())
            cl["surviving_helper_groups"] = [2005]
            (ev / "cleanup.json").write_text(json.dumps(cl, indent=2) + "\n")
            sb.reseal_evidence_dir(ev, out)
            res = reconcile.reconcile(sb.CASES_PATH, sb.MATRIX_PATH, ev, out)
            self.assertFalse(res["ok"])
            self.assertTrue(any("cleanup verification failed" in x for x in res["errors"]))

    def test_UT_F21_external_exit_status_disagreement_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            ex = json.loads((out / "q03-exit.json").read_text())
            ex["external_evidence_check"]["runner_exit"] = 1
            (out / "q03-exit.json").write_text(json.dumps(ex, indent=2) + "\n")
            res = reconcile.reconcile(sb.CASES_PATH, sb.MATRIX_PATH, ev, out)
            self.assertFalse(res["ok"])
            self.assertTrue(any("external_evidence_check failed" in x for x in res["errors"]))

    def test_UT_F22_parity_snapshot_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for e in evts:
                    if e["kind"] == "snapshot" and e["cmd_id"] == "ROW_A_PARITY":
                        e["data"]["tables"]["tasks"]["rows"] = [["999", "drift"]]
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("logical parity mismatch" in x for x in res["errors"]))

    def test_UT_F23_parity_observation_under_ordinary_command_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for e in evts:
                    if e["kind"] == "cell-result" and e["cmd_id"] == "ROW_A_PARITY":
                        e["cmd_id"] = "ROW_A"
                        e["pid"] = 1002
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("multiplicity" in x or "parity" in x for x in res["errors"]))

    def test_UT_H07_missing_helper_completion_record_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))

            def mut(evts):
                for i, e in enumerate(evts):
                    if e["kind"] == "helper-wait" and e["data"]["role"] == "row_e_opener":
                        del evts[i]
                        break
                return evts

            res = mutate_trace_events(ev, out, mut)
            self.assertFalse(res["ok"])
            self.assertTrue(any("helper" in x for x in res["errors"]))

    def test_UT_H08_empty_required_evidence_file_rejected_by_reconciler(self):
        with tempfile.TemporaryDirectory() as td:
            ev, out = sb.build_valid_synthetic_dataset(Path(td))
            (ev / "cleanup.json").write_text("")
            sb.reseal_evidence_dir(ev, out)
            res = reconcile.reconcile(sb.CASES_PATH, sb.MATRIX_PATH, ev, out)
            self.assertFalse(res["ok"])
            self.assertTrue(any("empty required evidence file: cleanup.json" in x for x in res["errors"]))


if __name__ == "__main__":
    unittest.main()
