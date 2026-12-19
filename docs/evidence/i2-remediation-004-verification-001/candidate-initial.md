## Initial candidate identity

- Repository: `admbahm/DryDock`
- Branch: `feat/i2-persistent-control-plane`
- HEAD: `5102d99b7a88d806c5bd24af25f88aacdfae3c22`
- Parent: `db741204176f5ef0f8bdec17152531152bf897b5`
- Initial binary diff identity: SHA-256
  `4a7a23cfdf0558e6ef90b895d1582a2b6639c30d5aaabafd857df68173d9c9b5`
- Index: clean; no staged changes.
- Tracked working changes: exactly the six authorized pre-existing candidate
  paths listed below; the initial diff is 916 insertions and 89 deletions.
- Existing Remediation 004 evidence manifest SHA-256:
  `012e1478b112724259050a9e3d3fd9eb038b01815b50a72a9f76ac375557ea6d`;
  the packet manifest verified before this follow-up.
- New evidence identity `i2-remediation-004-verification-001` was unused before
  this record was created.

Initial tracked modifications, preserved as the candidate under review:

- `internal/storage/correctness_test.go`
- `internal/storage/open.go`
- `internal/storage/ownership.go`
- `internal/storage/ownership_test.go`
- `internal/storage/review002_test.go`
- `internal/storage/store_test.go`

The two approved production files were SHA-256 verified at baseline:

| File | SHA-256 |
| --- | --- |
| `internal/storage/open.go` | `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8` |
| `internal/storage/ownership.go` | `3362d0cd07ee635d58a314de22ab39238b256b22c0248d7768d4b067a331a23d` |

The pre-existing unrelated untracked files were present and are to remain
untouched:

- `docs/investigations/issue-1/independent-local-pipe.json`
- `docs/investigations/issue-1/local-pipe.json`
- `docs/investigations/issue-1/local-pipe.py`
- `tools/m0probe/reproduce_backpressure.py`

The standalone complete Antigravity Review 001 report was not found in the
repository evidence or `~/drydock-review`. The report details available to this
record are the task-provided F-01 through F-05 findings and limitation summaries.