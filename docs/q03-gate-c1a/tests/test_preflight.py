"""Isolated Python standard-library unit tests for Gate C1-A mandatory operational preflight (R9-01)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

C1A_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = C1A_DIR.parent.parent
R9_DIR = REPO_ROOT / "docs/q03-harness-r9"

for p in (str(C1A_DIR), str(R9_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import preflight  # noqa: E402
import runner as r9_runner  # noqa: E402

PRESERVE_BYTES = subprocess.check_output(
    ["git", "show", "37ccbc10780270beb38ca3d45d57a69fd0fbe2d4:docs/q02-macos-harness-r2/preserve.sha256"],
    cwd=REPO_ROOT,
)


def make_valid_approval(tmp: Path, r9_dir: Path) -> tuple:
    ev_dir = tmp / "opval-evidence"
    fix_dir = tmp / "opval-fixtures"
    cap_dir = tmp / "opval-cap"
    outer_dir = tmp / "opval-outer"
    approval_path = tmp / "approval.json"
    approval = {
        "execution_authorized": False,
        "attempt_id": "opval-macos-c1b-synthetic",
        "evidence_dir": str(ev_dir),
        "fixtures_dir": str(fix_dir),
        "capped_scratch_mount": str(cap_dir),
        "matrix_path": str(r9_dir / "matrix.json"),
        "cases_path": str(r9_dir / "cases.json"),
        "fixture_sizes_path": str(tmp / "fixture-sizes.json"),
        "binaries": {
            "uninstrumented": str(tmp / "storage.uninstrumented.test"),
            "instrumented": str(tmp / "storage.instrumented.test"),
        },
        "approved_binary_sha256": {
            "uninstrumented": "a" * 64,
            "instrumented": "b" * 64,
        },
    }
    approval_path.write_text(json.dumps(approval, indent=2) + "\n")
    return approval_path, outer_dir


def clone_r9_and_reseal(tmp: Path) -> tuple:
    """Create a disposable synthetic copy of R9 so negative mutations can test spec validation."""
    dst = tmp / "r9-copy"
    shutil.copytree(R9_DIR, dst)
    return dst, preflight.sha256_file(dst / "frozen.sha256")


def reseal_dir(d: Path) -> str:
    entries = []
    for p in sorted(d.rglob("*")):
        if p.is_file() and p.name != "frozen.sha256":
            entries.append(f"{preflight.sha256_file(p)}  {p.relative_to(d)}")
    mf = d / "frozen.sha256"
    mf.write_text("\n".join(entries) + "\n")
    return preflight.sha256_file(mf)


class TestGateC1APreflight(unittest.TestCase):
    """Gate C1-A Mandatory Operational Preflight Unit Tests (20 behavioral cases; R9-01)."""

    def test_PF_UT01_valid_complete_frozen_r9_input_passes_and_dispatches(self):
        with tempfile.TemporaryDirectory() as td:
            ap, out_dir = make_valid_approval(Path(td), R9_DIR)
            called = []
            res = preflight.run_preflight(
                r9_dir=R9_DIR,
                approval_path=ap,
                outer_dir=out_dir,
                preserve_manifest_bytes=PRESERVE_BYTES,
                dispatch_fn=lambda info: (called.append(info) or 0),
            )
            self.assertTrue(res["ok"], res["errors"])
            self.assertEqual(res["verdict"], "PASS")
            self.assertTrue(res["dispatched"])
            self.assertEqual(len(called), 1)
            self.assertEqual(res["verified_inputs"]["total_helpers"], 44)
            self.assertEqual(res["verified_inputs"]["regression_count"], 6)

    def test_PF_UT02_missing_cases_json_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            r9_copy, orig_sha = clone_r9_and_reseal(Path(td))
            (r9_copy / "cases.json").unlink()
            ap, out_dir = make_valid_approval(Path(td), r9_copy)
            called = []
            res = preflight.run_preflight(
                r9_dir=r9_copy, approval_path=ap, outer_dir=out_dir,
                preserve_manifest_bytes=PRESERVE_BYTES, expected_r9_manifest_sha256=orig_sha,
                dispatch_fn=lambda _: called.append(1),
            )
            self.assertFalse(res["ok"])
            self.assertEqual(res["verdict"], "INCONCLUSIVE")
            self.assertEqual(called, [])

    def test_PF_UT03_missing_matrix_json_blocks_dispatch(self):
        with tempfile.TemporaryDirectory() as td:
            r9_copy, orig_sha = clone_r9_and_reseal(Path(td))
            (r9_copy / "matrix.json").unlink()
            ap, out_dir = make_valid_approval(Path(td), r9_copy)
            res = preflight.run_preflight(
                r9_dir=r9_copy, approval_path=ap, outer_dir=out_dir,
                preserve_manifest_bytes=PRESERVE_BYTES, expected_r9_manifest_sha256=orig_sha,
            )
            self.assertFalse(res["ok"])
            self.assertFalse(res["dispatched"])

    def test_PF_UT04_inaccessible_mandatory_input_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            r9_copy, _ = clone_r9_and_reseal(Path(td))
            p = r9_copy / "cases.json"
            p.unlink()
            p.mkdir()  # directory where file expected -> OSError on open
            res = preflight.validate_specifications(p, r9_copy / "matrix.json", {"cases.json": "a" * 64, "matrix.json": "b" * 64})
            self.assertFalse(res["ok"])
            self.assertTrue(any("inaccessible" in e for e in res["errors"]))

    def test_PF_UT05_malformed_json_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            r9_copy, _ = clone_r9_and_reseal(Path(td))
            (r9_copy / "cases.json").write_text("{corrupt")
            new_sha = reseal_dir(r9_copy)
            ap, out_dir = make_valid_approval(Path(td), r9_copy)
            res = preflight.run_preflight(
                r9_dir=r9_copy, approval_path=ap, outer_dir=out_dir,
                preserve_manifest_bytes=PRESERVE_BYTES, expected_r9_manifest_sha256=new_sha,
            )
            self.assertFalse(res["ok"])
            self.assertTrue(any("malformed cases.json" in e for e in res["errors"]))

    def test_PF_UT06_incorrect_file_identity_against_r9_freeze_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            r9_copy, orig_sha = clone_r9_and_reseal(Path(td))
            (r9_copy / "runner.py").write_text("# tampered\n")
            ap, out_dir = make_valid_approval(Path(td), r9_copy)
            res = preflight.run_preflight(
                r9_dir=r9_copy, approval_path=ap, outer_dir=out_dir,
                preserve_manifest_bytes=PRESERVE_BYTES, expected_r9_manifest_sha256=orig_sha,
            )
            self.assertFalse(res["ok"])
            self.assertTrue(any("digest mismatch on runner.py" in e for e in res["errors"]))

    def test_PF_UT07_missing_obligations_object_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            r9_copy, _ = clone_r9_and_reseal(Path(td))
            c = json.loads((r9_copy / "cases.json").read_text())
            del c["obligations"]
            (r9_copy / "cases.json").write_text(json.dumps(c))
            new_sha = reseal_dir(r9_copy)
            ap, out_dir = make_valid_approval(Path(td), r9_copy)
            res = preflight.run_preflight(
                r9_dir=r9_copy, approval_path=ap, outer_dir=out_dir,
                preserve_manifest_bytes=PRESERVE_BYTES, expected_r9_manifest_sha256=new_sha,
            )
            self.assertFalse(res["ok"])
            self.assertTrue(any("missing mandatory 'obligations'" in e for e in res["errors"]))

    def test_PF_UT08_missing_required_regression_selections_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            r9_copy, _ = clone_r9_and_reseal(Path(td))
            c = json.loads((r9_copy / "cases.json").read_text())
            c["obligations"]["required_regression_tests"] = c["obligations"]["required_regression_tests"][:-1]
            (r9_copy / "cases.json").write_text(json.dumps(c))
            new_sha = reseal_dir(r9_copy)
            ap, out_dir = make_valid_approval(Path(td), r9_copy)
            res = preflight.run_preflight(
                r9_dir=r9_copy, approval_path=ap, outer_dir=out_dir,
                preserve_manifest_bytes=PRESERVE_BYTES, expected_r9_manifest_sha256=new_sha,
            )
            self.assertFalse(res["ok"])
            self.assertTrue(any("required_regression_tests" in e for e in res["errors"]))

    def test_PF_UT09_incorrect_helper_total_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            r9_copy, _ = clone_r9_and_reseal(Path(td))
            c = json.loads((r9_copy / "cases.json").read_text())
            first_k = next(iter(c["obligations"]["per_cell_helpers"]))
            del c["obligations"]["per_cell_helpers"][first_k]
            (r9_copy / "cases.json").write_text(json.dumps(c))
            new_sha = reseal_dir(r9_copy)
            ap, out_dir = make_valid_approval(Path(td), r9_copy)
            res = preflight.run_preflight(
                r9_dir=r9_copy, approval_path=ap, outer_dir=out_dir,
                preserve_manifest_bytes=PRESERVE_BYTES, expected_r9_manifest_sha256=new_sha,
            )
            self.assertFalse(res["ok"])
            self.assertTrue(any("total helper obligation count 43 != 44" in e for e in res["errors"]))

    def test_PF_UT10_correct_aggregate_44_with_wrong_per_command_distribution_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            r9_copy, _ = clone_r9_and_reseal(Path(td))
            c = json.loads((r9_copy / "cases.json").read_text())
            # Move one ROW_D_OBS helper to ROW_A -> total stays 44, distribution breaks!
            d_obs_cell = next(k for k in c["obligations"]["per_cell_helpers"] if c["obligations"]["per_cell_cmd_id"][k] == "ROW_D_OBS")
            role = c["obligations"]["per_cell_helpers"].pop(d_obs_cell)
            c["obligations"]["per_cell_helpers"]["A/absent/Open"] = role
            (r9_copy / "cases.json").write_text(json.dumps(c))
            new_sha = reseal_dir(r9_copy)
            ap, out_dir = make_valid_approval(Path(td), r9_copy)
            res = preflight.run_preflight(
                r9_dir=r9_copy, approval_path=ap, outer_dir=out_dir,
                preserve_manifest_bytes=PRESERVE_BYTES, expected_r9_manifest_sha256=new_sha,
            )
            self.assertFalse(res["ok"])
            self.assertTrue(any("per-command helper count mismatch" in e for e in res["errors"]))

    def test_PF_UT11_duplicate_helper_relationship_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            r9_copy, _ = clone_r9_and_reseal(Path(td))
            c = json.loads((r9_copy / "cases.json").read_text())
            # Duplicate same (cmd, case, role) in both per_cell_helpers and per_cell_ctrl_helpers
            k, role = next(iter(c["obligations"]["per_cell_helpers"].items()))
            c["obligations"]["per_cell_ctrl_helpers"][k] = role
            (r9_copy / "cases.json").write_text(json.dumps(c))
            new_sha = reseal_dir(r9_copy)
            ap, out_dir = make_valid_approval(Path(td), r9_copy)
            res = preflight.run_preflight(
                r9_dir=r9_copy, approval_path=ap, outer_dir=out_dir,
                preserve_manifest_bytes=PRESERVE_BYTES, expected_r9_manifest_sha256=new_sha,
            )
            self.assertFalse(res["ok"])
            self.assertTrue(any("duplicate helper relationship" in e for e in res["errors"]))

    def test_PF_UT12_invalid_helper_role_identity_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            r9_copy, _ = clone_r9_and_reseal(Path(td))
            c = json.loads((r9_copy / "cases.json").read_text())
            k = next(iter(c["obligations"]["per_cell_helpers"]))
            c["obligations"]["per_cell_helpers"][k] = ""
            (r9_copy / "cases.json").write_text(json.dumps(c))
            new_sha = reseal_dir(r9_copy)
            ap, out_dir = make_valid_approval(Path(td), r9_copy)
            res = preflight.run_preflight(
                r9_dir=r9_copy, approval_path=ap, outer_dir=out_dir,
                preserve_manifest_bytes=PRESERVE_BYTES, expected_r9_manifest_sha256=new_sha,
            )
            self.assertFalse(res["ok"])
            self.assertTrue(any("invalid helper role" in e for e in res["errors"]))

    def test_PF_UT13_inconsistent_case_inventory_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            r9_copy, _ = clone_r9_and_reseal(Path(td))
            c = json.loads((r9_copy / "cases.json").read_text())
            del c["obligations"]["per_cell_expected_outcome"]["A/absent/Open"]
            (r9_copy / "cases.json").write_text(json.dumps(c))
            new_sha = reseal_dir(r9_copy)
            ap, out_dir = make_valid_approval(Path(td), r9_copy)
            res = preflight.run_preflight(
                r9_dir=r9_copy, approval_path=ap, outer_dir=out_dir,
                preserve_manifest_bytes=PRESERVE_BYTES, expected_r9_manifest_sha256=new_sha,
            )
            self.assertFalse(res["ok"])
            self.assertTrue(any("173-cell case inventory" in e for e in res["errors"]))

    def test_PF_UT14_missing_mandatory_approval_field_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ap, out_dir = make_valid_approval(Path(td), R9_DIR)
            obj = json.loads(ap.read_text())
            del obj["cases_path"]
            ap.write_text(json.dumps(obj))
            res = preflight.run_preflight(r9_dir=R9_DIR, approval_path=ap, outer_dir=out_dir, preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("missing mandatory approval.json field: cases_path" in e for e in res["errors"]))

    def test_PF_UT15_overlapping_evidence_and_outer_paths_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ap, _ = make_valid_approval(Path(td), R9_DIR)
            ev_dir = Path(json.loads(ap.read_text())["evidence_dir"])
            res = preflight.run_preflight(r9_dir=R9_DIR, approval_path=ap, outer_dir=ev_dir, preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("4 distinct paths" in e for e in res["errors"]))

    def test_PF_UT16_formal_q03_attempt_id_forbidden_in_operational_validation(self):
        with tempfile.TemporaryDirectory() as td:
            ap, out_dir = make_valid_approval(Path(td), R9_DIR)
            obj = json.loads(ap.read_text())
            obj["attempt_id"] = "i2-macos-q03-001"
            ap.write_text(json.dumps(obj))
            res = preflight.run_preflight(r9_dir=R9_DIR, approval_path=ap, outer_dir=out_dir, preserve_manifest_bytes=PRESERVE_BYTES)
            self.assertFalse(res["ok"])
            self.assertTrue(any("formal Q03 qualification ID" in e for e in res["errors"]))

    def test_PF_UT17_incorrect_preservation_provenance_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ap, out_dir = make_valid_approval(Path(td), R9_DIR)
            res = preflight.run_preflight(r9_dir=R9_DIR, approval_path=ap, outer_dir=out_dir, preserve_manifest_bytes=b"tampered")
            self.assertFalse(res["ok"])
            self.assertTrue(any("preserve.sha256 mismatch" in e for e in res["errors"]))

    def test_PF_UT18_integration_with_actual_r9_runner_obligation_loader(self):
        cases_obj = json.loads((R9_DIR / "cases.json").read_text())
        derived = r9_runner.derive_command_obligations(cases_obj)
        counts = {k: len(v) for k, v in derived["per_cmd_helpers"].items()}
        self.assertEqual(counts, {"ROW_D_OBS": 4, "ROW_D_OWN": 4, "ROW_E": 18, "ROW_E_COPY_OBS": 18})
        self.assertEqual(sum(counts.values()), 44)
        self.assertEqual(len(derived["required_regression_tests"]), 6)


if __name__ == "__main__":
    unittest.main()
