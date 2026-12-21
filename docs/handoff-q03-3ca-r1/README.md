# DryDock Q03 continuity checkpoint · Gate 3C-A R1

This is a handoff branch. Use this document for the current Q03 continuation. The older R14 handoff and historical assignments describe earlier scopes. Read the project AGENTS.md including The Decision Test before resuming. No historical permission is a new execution authorization.

## Decisions and boundaries

Q01 and Q02 remain accepted. Q03 remains unqualified. I2 remains unaccepted. M0 remains unqualified. Gate C1-B stopped on a confirmed QP-05 behavioral failure. The attempt remains consumed. Cleanup 001 was procedurally inconclusive. Corrected cleanup 002 passed and resolved the resource obligations. C1B-01 and C1B-02 remain open pending evidence of the WAL lifecycle through Close and quiescence. Do not change QP-05.

Gate 2 R10 and Gate 3A R6 were accepted for preparation. Gate 3B passed in its macOS arm64 environment scope and the owner accepted the evidence. The observation covered disposable writes, cleanup and cache presence. It does not prove a successful build. Gate 3C-A R1 is a preserved development revision. Formal static/synthetic verification passed with 36 inherited and 12 new test methods. Independent implementation review 001 failed readiness. The owner accepted G3C1-01 through G3C1-04 and the refinements below. Gate 3C-B is blocked. R2 has not begun. No live compilation, diagnostics, production edits, qualification or change to acceptance status is authorized here.

## Identities

- Candidate ecfc0e5004d780156f4c25be1798c59a1641cd08
- Historical clean administrative HEAD 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4 on feat/i2-persistent-control-plane
- Prior R13 handoff parent d6424bdb29c1d7d14065e46745a57ae461ca4b0b
- Gate 3A R6 manifest fcd417068f80df7eca759e1ef39da931c7c93fc7f6bb47d88987e7ec2eb1a979
- Gate 3B environment manifest 54c6a0145fd9b118c24ba2902dab14ee9efbaec6464a7b2cc2ca1132283b75c6
- Gate 3B external manifest 81150d7f0579495373ca64be77112a979f980f724c497f169e48265483cbaadd
- Gate 3C-A R1 manifest cda82f1a1d191bf31252cd0f7f9b41cd1022585e819de738ffe532c95709042f
- Gate 3C-A R1 external post-seal cdc1c6b477cb27eb7c81fc3ca2a551c0afc0c51c406417d65994083b27c28574
- R10 overlay 370957e0a4af0e0b3a56e6354291ea5f8f7e02972fa2b75379ed42fd84f12949

The Decision Test is committed on this handoff branch. The original working checkout retains the same unstaged edit. R1 verifies a specific clean administrative HEAD. Do not run it against the handoff checkout or discard the edit. For a separately approved R2, use an isolated verified clean checkout of the historical HEAD as the Git data source and apply the current governance to the external work. Document any path mapping separately and preserve all original pins.

## Recovery

The repository is public. Machine inventories and reviewer records are inside an authenticated encrypted ZIP. Keep the 32-byte recovery key offline, separate from the repository and any public ticket. It is required for recovery. Use macOS with Swift, CryptoKit and Python 3. Begin in this document's directory in a verified checkout. Review the utilities first. Set KEY to the absolute path of the separately supplied key. Use a new private directory outside Git.

```sh
set -eu
umask 077
shasum -a 256 -c SHA256SUMS
recovery=$(mktemp -d)
swift restore.swift Q03-evidence.zip.aesgcm "$KEY" "$recovery/evidence.zip"
python3 -B verify.py "$recovery/evidence.zip"
mkdir "$recovery/restored"
unzip -q "$recovery/evidence.zip" -d "$recovery/restored"
(cd "$recovery/restored" && shasum -a 256 -c SHA256SUMS)
```

The decrypted ZIP SHA-256 is b03c0a8df56d16723167aef0e26b277be9497c48032c3043e4295c3297616138. It contains 1,681 original files and one internal SHA256SUMS. Decrypt only into private storage. Never commit the plaintext. Validate any existing destination before copying. Never overlay a working directory or regenerate a historical manifest.

- checkout/ (658 files) mirrors repository-relative AGENTS.md, R14 handoff, docs/q03-harness-r1 through r16, C1-A through A3, reconciliations and associated external seals where present. R1–R13 and the earlier handoff are also in the parent tree.
- scratch/ (25 files) holds both R8 compile checkpoints, their external seals and the 002 procedure. Restore as a separate historical scratch directory.
- administrative/ (996 files) mirrors the external administrative workspace. Start with c1b-wal-gate3c-a-r1/baseline.json and gate3b-disposition.md. q02-final/q03-proposal and q03-handoff hold planning. c1b-r16-admin-* holds the original failure and packet copies. c1b-cleanup-* holds both cleanup records. c1b-wal-plan-* and wal-gate2-handoff-* cover the investigation design. c1b-wal-adapter-* contains R1–R10 and compile checkpoints. c1b-wal-gate3a-prep-* contains R1–R6. c1b-wal-gate3b-env-* and c1b-wal-gate3b-external-* must be read together. c1b-wal-gate3c-a-r1 and its sibling seal hold the development revision.
- handoff/ contains the original independent R1 review and the Decision Test patch for the historical base. The patch is already applied on this branch.

Preserved records contain original absolute paths. Keep those bytes immutable. Use a separate relocation map when verifying on another system. The four unrelated Issue 1 files were excluded. Only their historical references and hashes remain. Original independent copies would be required for exact reproduction of all 69 preservation checks. Credentials, private recovery material, disposable caches and executable artifacts are outside this checkpoint. Scripts in the archive are evidence, not commands to execute.

## Proposed R2 after separate approval

Decision to establish: Can a short or failed compiler invocation be classified unambiguously while preserving recoverable evidence and avoiding unsafe disposal?

1. G3C1-01 blocker. Handle fast exits and transient process observations. Distinguish missing identity from verified termination and from positive clearance. Never infer operational PASS from absence alone. Retain uncertainty about potentially relevant rows. Require fresh ownership before signals or deletion.
2. G3C1-02 major. Keep live streams out of the sealed snapshot if descendants might still write to them. Seal stable partial evidence, identifying incompleteness, and retain resources until clearance. Exercise independent write, timeout and cleanup faults.
3. G3C1-03 major. Reconcile available evidence on failures. Flag missing or inconsistent seals, preserve the earliest failure and contain outer persistence exceptions. Require independent digest and membership assertions in negative tests.
4. G3C1-04 minor. Check the preparation seal's explicit overlay and freeze identities.

Keep G3A2-07 provenance assertions and G3A2-08 supervision and storage obligations. Confirm module cache protections before live use. Preserve all applicable regressions, use synthetic failures, freeze, verify once and seek independent review before execution. Do not repeat any failed or inconclusive formal attempt without owner approval.
