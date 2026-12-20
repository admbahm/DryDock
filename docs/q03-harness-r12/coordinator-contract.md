# R11 Operational Coordinator, CLI, Staging, Attempt-Accounting & Terminal Decision Contract

## 1. Exact 13-Element CLI Producer/Consumer Contract (`R10-01`, `R10-03`)
```
[0]  <python_bin>
[1]  -B
[2]  <harness_dir>/launch.py
[3]  <outer_dir>/<attempt_id>
[4]  <timeout_sec>
[5]  --evidence-dir
[6]  <evidence_dir>
[7]  --
[8]  <python_bin>
[9]  -B
[10] <harness_dir>/runner.py
[11] run
[12] <approval_path>
```
Verified against `launch.py:160-174` and `runner.py:705-710` without weakening either consumer.

## 2. 14-Step Coordinator Lifecycle & Ordering Justification (`R10-02`)
- **Reversible validation (Steps 1–5):** Authorization, frozen harness, provenance + immutable measurement staging (`R10-04`), path isolation, and read-only attempt inspection (`R10-05`). `validate_only` stops here with zero side effects.
- **Reversible resource preparation (Steps 6–7):** 3-device APFS preparation & eligibility verification (`apfs_lifecycle.py`). Failure triggers immediate reverse-order cleanup without consuming the attempt identifier.
- **Irreversible consumption boundary (Step 8):** Final continuity recheck (including re-verifying immutable measurement staging), argv contract validation, and atomic `O_CREAT|O_EXCL` attempt reservation (`RESERVED`). An interruption between reservation and launcher-record creation leaves the attempt in `INTERRUPTED`, blocking automatic reuse until owner disposition.
- **Execution, independent verification, cleanup & disposition (Steps 9–14):** Single launcher handoff (`CONSUMED`), distinct outcome interpretation, external evidence verification (`launch.verify_external_evidence`), independent reconciliation (`reconcile.reconcile`), mandatory `finally` reverse-order APFS cleanup, final sealing, and definitive terminal disposition.

## 3. Terminal Outcome & First-Stop Decision Table (`R10-03`)
| Earliest Failing Stage | Terminal Classification | Verdict |
|---|---|---|
| Preflight / Auth / Harness / Isolation | `PREFLIGHT_REFUSAL` | `INCONCLUSIVE` |
| Immutable Measurement Staging | `MEASUREMENT_STAGING_REFUSAL` | `INCONCLUSIVE` |
| Persistent Attempt Ledger | `ATTEMPT_REUSE_REFUSED` | `INCONCLUSIVE` |
| APFS 3-Device Preparation | `APFS_PREPARATION_FAILURE` | `INCONCLUSIVE` |
| Final Continuity Recheck | `CONTINUITY_REFUSAL` | `INCONCLUSIVE` |
| Argv Consumer Contract | `INVALID_LAUNCHER_ARGV` | `INCONCLUSIVE` |
| Launcher Exception | `LAUNCHER_EXCEPTION` | `INCONCLUSIVE` |
| Runner Behavioral `FAIL` | `RUNNER_BEHAVIORAL_FAIL` | `FAIL` |
| Runner `INCONCLUSIVE` / Nonzero Exit | `RUNNER_INCONCLUSIVE` / `RUNNER_NONZERO_EXIT` | `INCONCLUSIVE` |
| Launcher Nonzero Exit | `LAUNCHER_NONZERO_EXIT` | `INCONCLUSIVE` |
| External Evidence Verification | `EXTERNAL_EVIDENCE_FAILURE` | `INCONCLUSIVE` |
| Independent Reconciliation | `RECONCILIATION_FAILURE` | `FAIL` |
| APFS Cleanup / Outstanding Obligation | `CLEANUP_FAILURE` | `INCONCLUSIVE` |
| Final Evidence Sealing | `SEALING_FAILURE` | `INCONCLUSIVE` |
| All Required Checks Passed | `OPERATIONAL_VALIDATION_PASS` | `PASS` |
