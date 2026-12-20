# DryDock Q03 Gate B Handoff to Claude (Post-R13 -> Bounded R14)

- **Generated UTC:** `2026-12-20T13:21:00Z`
- **Repository:** `/Users/adam/dev/cross/DryDock` (`git@github.com:admbahm/DryDock.git`)
- **Primary Branch:** `feat/i2-persistent-control-plane` at `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` (tracked & staged tree **clean**; zero production or Go changes).
- **Implementation Candidate:** `ecfc0e5004d780156f4c25be1798c59a1641cd08` (unmodified; Go sources inherited byte-for-byte from accepted R8 Compile-Only Checkpoint 002).
- **Standing Status (DO NOT CHANGE WITHOUT OWNER AUTHORIZATION):**
  - `Q01` — ACCEPTED
  - `Q02` — ACCEPTED
  - `Q03` — UNQUALIFIED (`i2-macos-q03-001` UNUSED)
  - `Gate C1-B` — **UNAUTHORIZED** (`opval-macos-c1b-001` UNUSED)
  - `I2` — UNACCEPTED
  - `M0` — UNQUALIFIED

---

## 1. Governing Rules (Read `AGENTS.md` in Full First)
- **"A stronger sentence is never worth weakening the truth."**
- **Strict immutability:** NEVER modify any prior frozen package (`docs/q03-harness-r1/`..`r13/`, `docs/q03-gate-c1a/`..`c1a3/`, `docs/q03-gate-c1a3-reconciliation/`, `docs/q03-gate-c1a3-reconciliation-supplement/`), any `-post-seal.log`, any historical evidence manifest, or the 4 unrelated Issue #1 untracked files (`docs/investigations/issue-1/{independent-local-pipe.json,local-pipe.json,local-pipe.py}`, `tools/m0probe/reproduce_backpressure.py`).
- **Strict first-stop during formal verification:** Stop on the first formal `FAIL` or `INCONCLUSIVE`; zero retries, zero edits after freeze.
- **No Gate C1-B execution, no live `diskutil`/`hdiutil`/APFS mounts, no Go compilation, no production edits, no GitHub issue edits, no push/merge/commit without explicit owner authorization.**

---

## 2. Current State & Exact Blocker Before Gate C1-B

`docs/q03-harness-r13/` passed its single formal verification pass (`FV-01`..`FV-05`, 206/206 tests, 234/234 assertion-level traceability entries verified against AST + `unittest -v` log, 9/9 compile-only inheritance pins, 1,217/1,217 historical preservation comparisons, 0 mismatches).

However, a fresh read-only second-pass static audit of sealed R13 uncovered **1 BLOCKER (`R13-01`), 1 MAJOR (`R13-02`), and 3 MINOR (`R13-03`..`R13-05`) defects** that **MUST be fixed in a new bounded Python-only Harness Revision 014 (`docs/q03-harness-r14/`)** before Gate C1-B is authorized:

### `R13-01` — BLOCKER (Guaranteed Gate C1-B Reconciliation Failure)
- **Root cause:** `preflight.py:build_launcher_argv` passes `<outer_dir>/<attempt_id>` (e.g., `opval-macos-c1b-001`) as `<record_prefix>` to `launch.py`, which writes `<attempt_id>-launch.json`, `<attempt_id>-exit.json`, `<attempt_id>.out`, `<attempt_id>.err`. Meanwhile, `reconcile.py:verify_outer_launch` hardcodes `("q03-launch.json", "q03-exit.json", "q03.out", "q03.err")`.
- **Why R12/R13 tests missed it:** `tests/test_r12_actual_adapters_and_faults.py:85-92` (`_populate_real_inner_and_outer_evidence`) manually duplicated `<attempt_id>-*` to `q03-*` inside its mock!
- **Required R14 fix:**
  1. Add `outer_prefix: str = "q03"` parameter to `reconcile.verify_outer_launch(outer_dir, evidence_dir, outer_prefix="q03")` and `reconcile.reconcile(cases_path, matrix_path, evidence_dir, outer_dir, outer_prefix="q03")` (keeping default `"q03"` so all 166 inherited R9 tests continue passing unchanged!).
  2. In `coordinator.py:default_reconcile(harness_dir, evidence_dir, outer_dir, attempt_id="q03")` (and in `OperationalCoordinator.run` Step 11), pass `outer_prefix=attempt_id`!
  3. In `tests/test_r12_actual_adapters_and_faults.py`, **REMOVE** the `q03-*` file duplication cheat from `_populate_real_inner_and_outer_evidence` so the actual-adapter integration test proves `default_reconcile` succeeds when ONLY `<attempt_id>-{launch.json,exit.json,.out,.err}` exist!
  4. Add a dedicated regression test proving `verify_outer_launch(..., outer_prefix="opval-macos-c1b-r14-synth")` rejects missing `<attempt_id>-*` files even if stray `q03-*` files exist, and succeeds with ONLY `<attempt_id>-*` files.

### `R13-02` — MAJOR (APFS Attach Exception Unsafe Disposal)
- **Root cause:** In `coordinator.py:default_apfs_prepare`, `run_cmd_fn(f"ATTACH_STAGE_{idx}", ...)` is called while `res["state"] == STATE_CONFIRMED_UNATTACHED` (transition to `STATE_ATTACHMENT_REQUESTED` only happens afterward inside `apfs.record_attach_outcome`). If `run_cmd_fn` raises an exception during attach, `finally` sees `CONFIRMED_UNATTACHED` and unlinks `.dmg` without probing `/sbin/mount` or `/usr/bin/hdiutil info` (violating `C1A3-05`).
- **Required R14 fix:** Call `apfs.transition_state(res, apfs.STATE_ATTACHMENT_REQUESTED)` **immediately before** calling `run_cmd_fn(f"ATTACH_STAGE_{idx}", ...)`; wrap the attach call in `try/except` that transitions `res` to `apfs.STATE_UNKNOWN_ATTACHMENT_STATE` on exception before re-raising; update `apfs.record_attach_outcome` (or avoid duplicate `STATE_ATTACHMENT_REQUESTED` if already in that state). Add a unit test proving an exception during `ATTACH_STAGE` preserves the `.dmg` unless both `/sbin/mount` and `/usr/bin/hdiutil info` confirm absence!

### `R13-03` — MINOR (Empty `inner_manifest_before_sha256` in `default_outer_seal`)
- In `coordinator.py:default_outer_seal`, if `not inner_manifest_before_sha256`, append an explicit error (`"R11-02 missing inner_manifest_before_sha256"`) so `default_outer_seal` never returns `ok=True` / `post_seal_verified=True` while `inner_manifest_unchanged=False`.

### `R13-04` — MINOR (Small Exception / Persistence Hardening)
- Check the return value of `ledger.transition_attempt(..., ATTEMPT_CONSUMED)` in `coordinator.py` (refuse dispatch if transition fails).
- Wrap `approval_path.read_text()` (post-preflight) and `ns.preserve_manifest.read_bytes()` in `coordinator.py:main()` in `try/except` returning structured JSON error output.
- Add `not isinstance(..., bool)` check on `external_verify_result.get("runner_exit")` in `extract_authoritative_runner_outcome`.
- Add `os.fsync` before `os.replace` in `attempt_ledger.py:transition_attempt`.

### `R13-05` — MINOR (Stale R12 Doc References)
- Update `review.md`, `revision.md`, `README.md`, `dev-history.md`, `gate-c1b-proposal.md`, and `coordinator.py` CLI description to reference R14 accurately with machine-generated counts.

---

## 3. Authoritative Frozen Digests to Preserve Unchanged

| Artifact | SHA-256 |
|---|---|
| `37ccbc10:docs/q02-macos-harness-r2/preserve.sha256` | `d4e8791bb0d48318e34a347e74e442d44123e6ced62e5f50ff0909b0a1bcc2e3` |
| `docs/q03-harness-r1/frozen.sha256` | `6c194d1621f7af3938e6ce78418e502807e42bc03e2aaf5d708801be92c0baaf` |
| `docs/q03-harness-r2/frozen.sha256` | `6c14b5c95ad9a14730e33ecbfd1ac520e6f0e0b64c320d50d6c9deaad58bba42` |
| `docs/q03-harness-r3/frozen.sha256` | `ef887994fb318a7f63b4238cc56fcbe19002f062b4bafd2e77a078550461f47a` |
| `docs/q03-harness-r4/frozen.sha256` | `83affb2b01882423ba19cc8ddf87268d53ed912ba0244416e3fa7bda037a747c` |
| `docs/q03-harness-r5/frozen.sha256` | `7e45d66bbfd001c14f994d35eea66977873db8c6be463e806f4d7e28f5783334` |
| `docs/q03-harness-r6/frozen.sha256` | `4164be3112d2a43dc72c332b6a34c62c7ad8a427a22319f6f40ec9c5cc6ee1c9` |
| `docs/q03-harness-r7/frozen.sha256` | `3f3770c940218d61e699ec71148925a30ebce2af6793df6816f74d240af68b2e` |
| `docs/q03-harness-r8/frozen.sha256` | `96ffc0249f91ab07707d5aa3584f5530bea50412d4ef5af557857a3dd6e4c8ed` |
| `docs/q03-harness-r8-post-seal.log` | `d4a463b4cc5a2cad08cdcf4237c7ee3d8127bac346d59451e80e95338f6645fe` |
| `docs/q03-harness-r9/frozen.sha256` | `e44fc80ef00946cbb43e77f3523f1b2fd50465499b1970604d47608104424f53` |
| `docs/q03-harness-r9-post-seal.log` | `733c74cc13763e8e014e4fa7825b7120b7cb676e94f6a858fed737a0cf1e8342` |
| `docs/q03-harness-r10/frozen.sha256` | `f3e8c5f72921dfe7d482466a82994bad2f730e371648347bed433149f1e62de6` |
| `docs/q03-harness-r10-post-seal.log` | `f3a885560ed90c7488d8e95324586b2b87e444122663e0a74ad1c5bd05f1626a` |
| `docs/q03-harness-r11/frozen.sha256` | `5a690b7887e5ca80f3ae562f442973a59d5f02f6042376fb07c2710b01251687` |
| `docs/q03-harness-r11-post-seal.log` | `2a6ef217a5031d09ce151bb3657d4e6c23f33ee87c931d1bedf612f9cf43a3f5` |
| `docs/q03-harness-r12/frozen.sha256` (stopped `FAIL` at `FV-03`) | `b0c206f06fba7c76f2eb150e806c0e6d6cda9c8ff17a8b6cee82d58e2931cc54` |
| `docs/q03-harness-r12-post-seal.log` | `25d51aef1e00bae8aaea19d93554937f09017dffa9b11c86b48c6e482894db13` |
| `docs/q03-harness-r13/frozen.sha256` (formal `PASS`, audit `R13-01`..`R13-05`) | `5e64658dfb0d26f074fdab5bae557b7fec8b274f008916b142df449564051895` |
| `docs/q03-harness-r13-post-seal.log` | `7d575add987098ab7419faf386ee69104684169ea87961b8dbe39b9af80293f7` |
| `docs/q03-gate-c1a/frozen.sha256` | `59b932e8f38c7caa721b3d7dc731571c9ae8c03900b6e2b3e063cb9851c42946` |
| `docs/q03-gate-c1a-post-seal.log` | `2e426e6544f88fe046573f2fd2a9da2822260bf419dd3819d9e47e388a5a3e11` |
| `docs/q03-gate-c1a2/frozen.sha256` | `b56e1ea251a63de8c5aa338383a1593492561f213d51170cf26bdf805c9e8776` |
| `docs/q03-gate-c1a2-post-seal.log` | `45155700bbefd67c4e3eeaa32835f3bf3ddf641fa11de92a5864444f8fe231cb` |
| `docs/q03-gate-c1a3/frozen.sha256` | `4eb9e7b88c9fde58ecf4f2ea0fd798f23928920734e62be5ec0c4c5d6f123316` |
| `docs/q03-gate-c1a3-post-seal.log` | `99819dde0cc1b632ae2d477b83fe86deaa51b79e72f5084fb38f7d70b26beed0` |
| `docs/q03-gate-c1a3/zz_q03_measure_test.go.txt` | `6cced777ceaed302e976c7f80e725fb6c7e493f4788c5a0731fb8f601b0f398b` |
| `docs/q03-gate-c1a3/measurement/fixture-sizes.json` | `67d2a514f03b9a89cd8b74138bbe627711d19af16d4c1048d23c8ad14943bdfd` |
| `docs/q03-gate-c1a3-reconciliation/frozen.sha256` | `e88088df5011a4d8227086920c25dd131eace1f8cf8fc4a6f64c123b3d14f22e` |
| `docs/q03-gate-c1a3-reconciliation-post-seal.log` | `a2363edde1219457fe05016de5a06e9d40ca52fe0dd061374decb6c14fba51ae` |
| `docs/q03-gate-c1a3-reconciliation-supplement/frozen.sha256` | `d3970f632c94c16fc56c0ec12cb1009513f5d248a626b7757e91a4352853f98a` |
| `docs/q03-gate-c1a3-reconciliation-supplement-post-seal.log` | `8a19e817f06f6b8c45a62495ef2de68168e187d8b8c044ed0e9f1bd7b5006052` |
| Local R8 Compile Checkpoint 001 (`/Users/adam/.gemini/antigravity/brain/8fc5e25d-9a86-4bd7-b76e-029470337ce2/scratch/q03-r8-compile-checkpoint-001/manifest.sha256`) | `1cd9f14fae4738639888ea81b80f327c2faa0e6ac1f19b2c54be6c887c97fcac` |
| Local R8 Compile Checkpoint 002 (`/Users/adam/.gemini/antigravity/brain/8fc5e25d-9a86-4bd7-b76e-029470337ce2/scratch/q03-r8-compile-checkpoint-002/manifest.sha256`) | `3b8d101931cdd5b63d4748118978328ead6b368042fd4e50e1dc465c960bc449` |

---

## 4. Inherited Go Inputs (Byte-for-Byte Unchanged, Zero Go Changes Permitted)
- `overlay.go.txt`: `9b1dd1b2669f5b96f6661d1b2885860b768ffdbf35e8fe2315baa46bf5481c81`
- `hooks_uninstrumented.go.txt`: `b4ff2f564f0486086877f2661dcbbe3bb72aeeb5c88068ff5af02d3c13392d75`
- `hooks_instrumented.go.txt`: `52ddffd159e87fd6e8076bfbacd28e5f2a93027ae78521e8ed0f58ff8ccee109`
- `open.go.patch`: `ce2e55034d368fd8668e9562f7ea140788e38cb4b77cc75862e061216ea98ceb`
- `internal/storage/open.go`: `b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8`

---

## 5. Ready-to-Paste Kickoff Prompt for Claude
```text
You are assuming primary implementation responsibility for DryDock Q03 Gate B
Harness Revision 014 from Antigravity.

Read AGENTS.md and docs/HANDOFF-CLAUDE-Q03-R14.md in full before making any changes.

Repository: /Users/adam/dev/cross/DryDock
Branch: feat/i2-persistent-control-plane (HEAD 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4)
Implementation candidate: ecfc0e5004d780156f4c25be1798c59a1641cd08

Preserve R1 through R13, C1-A through C1-A3, reconciliations, compile-only
checkpoints, and all 4 Issue #1 files byte-for-byte unchanged.

Initialize docs/q03-harness-r14/ from frozen docs/q03-harness-r13/ and resolve
R13-01 (BLOCKER: reconcile.verify_outer_launch outer_prefix vs launch.py
<attempt_id>-* + remove q03-* test duplication), R13-02 (MAJOR: transition to
STATE_ATTACHMENT_REQUESTED before ATTACH_STAGE and STATE_UNKNOWN_ATTACHMENT_STATE
on attach exception), and R13-03..R13-05 (MINOR) as specified in
docs/HANDOFF-CLAUDE-Q03-R14.md.

Run draft tests (including verify_traceability.py against unittest -v output),
freeze R14, execute ONE single formal verification pass (FV-01..FV-05), seal
docs/q03-harness-r14/frozen.sha256 + docs/q03-harness-r14-post-seal.log, and
return for owner disposition before Gate C1-B.

Do NOT execute Gate C1-B, live APFS/diskutil, Go builds, commits, or pushes.
```
