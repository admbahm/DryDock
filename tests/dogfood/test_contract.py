"""Executable dogfood specification. Reference fixture only, not DryDock runtime."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def write_json(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(canonical(value))
    tmp.replace(path)


# This small deterministic stand-in is not an LLM, metadata resolver, or worker.
# Authority in this fixture is represented by a separate test-created record.
def reference_step(root):
    path = root / "checkpoint.json"
    if not path.exists():
        album = json.loads((root / "album.json").read_bytes())
        oracle = json.loads((root / "oracle.json").read_bytes())
        changes = [
            {"track": row["id"], "before": row["title"], "after": oracle[row["id"]],
             "source": "fixture:oracle.json#" + row["id"]}
            for row in album
            if oracle[row["id"]] is not None and oracle[row["id"]] != row["title"]
        ]
        proposal = {"changes": changes, "unresolved": [
            row["id"] for row in album if oracle[row["id"]] is None
        ]}
        write_json(path, {"version": 1, "status": "awaiting_review",
                          "proposal": proposal, "digest": digest(canonical(proposal))})
        return "proposed"
    state = json.loads(path.read_bytes())
    actual = digest(canonical(state["proposal"]))
    if state["version"] != 1 or state["status"] != "awaiting_review" or actual != state["digest"]:
        raise ValueError("invalid checkpoint")
    review = root / "review.json"
    if not review.exists():
        return "awaiting_review"
    if json.loads(review.read_bytes()) != {"decision": "approve", "digest": actual}:
        return "awaiting_review"
    return "approved_for_fixture_only"


class DogfoodContract(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        write_json(self.root / "album.json", [
            {"id": "01", "title": "Track 01"},
            {"id": "02", "title": "Allemande?"},
            {"id": "03", "title": "Courante"},
        ])
        write_json(self.root / "oracle.json", {"01": "Prélude", "02": None, "03": "Courante"})
        with wave.open(str(self.root / "synthetic.wav"), "wb") as f:
            f.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            f.writeframes(b"\0\0" * 80)
        self.original = self.source_snapshot()

    def source_snapshot(self):
        return {name: digest((self.root / name).read_bytes())
                for name in ("album.json", "oracle.json", "synthetic.wav")}

    def tearDown(self):
        self.assertEqual(self.source_snapshot(), self.original, "source fixture changed")

    def invoke(self, *, check=True):
        return subprocess.run(
            [sys.executable, "-B", __file__, "--fixture-step", str(self.root)],
            check=check, capture_output=True, text=True, timeout=10)

    def step(self):
        return self.invoke().stdout.strip()

    def checkpoint(self):
        return self.root / "checkpoint.json"

    def state(self):
        return json.loads(self.checkpoint().read_bytes())

    def approve(self, value):
        write_json(self.root / "review.json", {"decision": "approve", "digest": value})

    def test_expected_diff_and_ambiguous_track_abstention(self):
        self.assertEqual(self.step(), "proposed")
        self.assertEqual(self.state()["proposal"], {
            "changes": [{"track": "01", "before": "Track 01", "after": "Prélude",
                         "source": "fixture:oracle.json#01"}],
            "unresolved": ["02"],
        })
        self.assertEqual(self.state()["status"], "awaiting_review")

    def test_process_restart_reuses_pending_proposal(self):
        self.assertEqual(self.step(), "proposed")
        original = self.checkpoint().stat()
        expected = self.checkpoint().read_bytes()
        # A changed test oracle would produce a different proposal if consulted again.
        oracle = self.root / "oracle.json"
        oracle.rename(self.root / "oracle.hidden")
        try:
            self.assertEqual(self.step(), "awaiting_review")
        finally:
            (self.root / "oracle.hidden").rename(oracle)
        self.assertEqual(self.checkpoint().read_bytes(), expected)
        self.assertEqual(self.checkpoint().stat().st_ino, original.st_ino)

    def test_stale_approval_does_not_approve_replacement_proposal(self):
        self.step()
        state = self.state()
        self.approve(state["digest"])
        state["proposal"]["changes"][0]["after"] = "Different candidate"
        state["digest"] = digest(canonical(state["proposal"]))
        write_json(self.checkpoint(), state)
        self.assertEqual(self.step(), "awaiting_review")

    def test_only_separate_matching_review_is_recognized(self):
        self.step()
        self.assertEqual(self.step(), "awaiting_review")
        self.approve(self.state()["digest"])
        self.assertEqual(self.step(), "approved_for_fixture_only")

    def test_corrupt_checkpoint_is_rejected_without_replacing_it(self):
        self.step()
        self.checkpoint().write_bytes(b"{broken")
        result = self.invoke(check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.checkpoint().read_bytes(), b"{broken")

    def test_modified_proposal_with_original_digest_fails_closed(self):
        self.step()
        state = self.state()
        self.approve(state["digest"])
        state["proposal"]["changes"][0]["after"] = "Tampered candidate"
        write_json(self.checkpoint(), state)
        result = self.invoke(check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid checkpoint", result.stderr)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--fixture-step":
        print(reference_step(Path(sys.argv[2])))
    else:
        unittest.main()
