# Q03 · Gate B Harness Proposal (`r1`)

**Dormant. Independent static review only.** No execution authority, host access, build output, scratch provisioning, or formal qualification evidence identifier is included.

- **Status preserved:** `Q01` ACCEPTED · `Q02` ACCEPTED · `I2` UNACCEPTED · `M0` UNQUALIFIED.
- **Governing requirements:** Issue `#9`, P0 `#12`, `docs/requirements-2026-12-08.md` (DD-E05, DD-E09, DD-E10), `docs/decisions.md` (current-schema-only decision, Alternative 3 ownership), `docs/work-package-i2.md` (schema/open portion of B8), and the approved Q03 proposal (`cd774f3e867587caac195f2f6267d1a2c3800a3694b23de5c93918b3715ac378`) as refined by [plan-addendum.md](plan-addendum.md).
- **Boundaries:** Separate from `#13` (Q04A), `#14` (Q04B), `#17` (Q07), and I1/M0. No automatic credit across gates.

## Baseline Pins

| Artifact | Identity / SHA-256 |
|---|---|
| Implementation candidate | `ecfc0e5004d780156f4c25be1798c59a1641cd08` |
| Administrative child (Q02 macOS) | `1d986c5019a88cc60b31a583e6fc3b72ca669e85` |
| Q02 administrative closeout (`HEAD`) | `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` |
| External `q02-final/records.sha256` | `9ea59f9e95b286cfe39371d715dc2d101edbce12ce9de8ab3614ba3d99c3685d` |
| External `q03-proposal/manifest.sha256` | `cd774f3e867587caac195f2f6267d1a2c3800a3694b23de5c93918b3715ac378` |
| External `q03-handoff/manifest.sha256` | `4563b0c297f1e83a3b4b6eefb0dd729b79658462e6f858975345e86badf3392a` |
| `internal/storage/open.go` (unmodified) | `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8` |
| `open.go.patch` (Option 2 overlay diff) | `d6ad354a173e504fccef926bd192c06624d510cf25b23c4e3892573500288423` |
| `internal/storage/open.go` (expected patched) | `59fc53e1e6c9f46307cc176b9359e1d60c4664edb2fece5724e00259caf00c1c` |

## QP-01 through QP-06 Dispositions

1. **QP-01 (Option 2 instrumentation overlay):** Production `internal/storage/open.go` remains untouched in the repository. [open.go.patch](open.go.patch) adds three nil-default package-internal synchronization hooks (`q03HookAfterMainCopy`, `q03HookAfterOwnerPreflight`, `q03HookAfterOwnerAcquire`) applied only in a later authorized disposable build clone. Uninstrumented binary (`storage.uninstrumented.test`) runs preserved regressions, Rows A, B, observer Row D, and Row E; instrumented binary (`storage.instrumented.test`) runs Row C, owner Row D, and Row A disabled-hook parity. See [instrumentation.md](instrumentation.md).
2. **QP-02 (Isolated capped scratch):** Opener child `TMPDIR` is isolated onto a bounded private APFS disk image (macOS Gate C) or bounded local ext4/tmpfs volume (Linux Gate D); fixtures, Go `t.TempDir()`, evidence, binaries, and controls remain outside the cap. Requires actual `ENOSPC`/`EDQUOT` at Stage 1 (mkdir), Stage 2 (partial main copy), and Stage 3 (partial WAL copy). Optional Stage 4 (post-copy WAL replay) is specified separately for owner disposition with zero Q04B credit. See [operations.md](operations.md).
3. **QP-03 (Exhaustive negative fixtures):** Row B isolates all 11 required tables, 1 required index, 8 immutability triggers, 3 v2 columns (`operation_intents.state_version`, `operation_intents.candidate_digest`, `operation_completions.inspection_json`), directory, FIFO, and dangling symlink, alongside all 8 original negative fixtures (34 fixtures × 3 APIs = 102 cells).
4. **QP-04 (Explicit API outcomes):** Row A specifies exact predicted error classes and permitted file changes for `absent`, `zero_byte`, `v2_wal_checkpointed`, `v2_wal_uncheckpointed_marker`, and `v2_delete_mode` across `Open`, `OpenReadOnly`, and `OpenOwned` (15 cells).
5. **QP-05 (Rejected-vs-accepted sidecar attribution):** Rejected opens allow **zero** opener-induced persistent changes (including `-shm` and `.owner.lock`). Accepted supported observer opens permit only demonstrated SQLite `-shm` read-mark effects. Supported owner opens explicitly enumerate legitimate initialization, journal conversion, and diagnostic sidecar writes. Paired no-opener controls and quiescent checks prevent blanket exemptions.
6. **QP-06 (Explicit API separation & preserved regressions):** Every applicable cell lists `Open`, `OpenReadOnly`, and `OpenOwned` separately. `Test002UnsupportedEvidence` and `Test002ProbeSchemaV1Rejected` are preserved unmodified in the uninstrumented execution plan.

## Package Inventory (19 entries + `frozen.sha256`)

- **Governance & design:** `README.md`, `plan-addendum.md`, `instrumentation.md`, `acceptance.md`, `operations.md`, `static.md`, `review.md`.
- **Machine-readable specifications & pins:** `cases.json`, `matrix.json`, `source.sha256`, `candidate.sha256`, `open.go.patch`.
- **Inert Go harness source overlays:** `overlay.go.txt`, `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt`.
- **Dormant Python control scripts:** `launch.py`, `checks.py`, `runner.py`, `reconcile.py`.
- **Package seal:** `frozen.sha256` (covers all 19 entries above, relative to `docs/q03-harness-r1/`).

## Stop Discipline

Stop serially on the first required `FAIL` or `INCONCLUSIVE`, including preflight. Preserve partial logs, unrun cases, and bounded cleanup results. No automatic retry, substitution, or remediation without explicit owner authorization.
