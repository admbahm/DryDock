# I2 focused independent verification — review gate

Candidate: e44f9bd17ffdc4761c0c7a0312a627b1418e8bb3. Local Go 1.24.5 darwin/arm64. This phase ran only new TestFocused tests through a temporary Go overlay against internal/storage; existing suites were not repeated. No workers, campaigns, provider calls, dependency downloads, production edits, or remediation. Tests use disposable databases and trusted synthetic API calls. No worker-facing exploit, dispatch, acceptance, or Linux runtime qualification is established.

Authority: original docs/DryDock_PRD_v0.1.1.docx (extracted into prd.txt for reading), December amendment docs/requirements-2026-12-08.md, and I2 work-package invariants/B1–B9 in docs/work-package-i2.md. The work package still labels itself a proposal; current user authorization covers this verification only. No missing historical authorization record or ownership amendment is assumed.

## 1. Intent-specific transaction ordering — CONFIRMED

Requirement: I2 minimal persistence invariants and B3: concurrent/stale writes cannot silently overwrite a decision; transitions use expected prior state/revision.
Expected: completion for A must not replace the newer decision established by B simply because the caller supplies B's current state/version.
Actual: A established INSPECTING v2, B established INSPECTING v3 and checkpoint {"decision":"B"}. Completing A with v2 was rejected (positive control). Completing A with v3 succeeded, yielding QUEUED v4 and checkpoint {"decision":"old-completion"}.
Source: focused_review_test.go, TestFocusedIntentOrdering, line 37. Evidence: execution.txt. This is a trusted internal API ordering failure; no concurrent worker execution was needed.

## 2. Mandatory attempt accounting — CONFIRMED

Requirement: PRD §3 stops retries at the attempt limit; AC06 finite execution; I2 durable attempt counts and B4 finite budgets.
Expected: each completed started attempt consumes one mandatory attempt, or inconsistent caller settlement is rejected; configured limit 2 prevents a third attempt.
Actual: with omitted settlement, consumption was 1 then 2 and the third intent was rejected. With explicit known zero settlement, three attempts completed, consumption remained 0, and the third intent was admitted despite limit 2.
Source: focused_review_test.go, TestFocusedZeroAttemptSettlement, line 57. Evidence: execution.txt (zero_false control PASS, zero_true FAIL). Synthetic attempt records only; no worker process ran.

## 3a. Overrun and execution eligibility — CONFIRMED (reservation/state boundary)

Requirement: I2 hard-limit invariant/B4; December DD-E06 says exhausted budgets end work without escalation. Reconciliation cannot erase budget exhaustion.
Expected: consumption 101 against hard limit 100 remains a spending blocker after late evidence and explicit resume; no new reservation against another resource.
Actual: recovery held a wall-time reservation; cleanup was recorded; reconciliation charged 101 and set BLOCKED_BUDGET_OVERRUN. A late completion with no additional usage finalized the operation. ExplicitResume succeeded and changed the gate to BLOCKED_UNQUALIFIED; a subsequent intent reserved output bytes and entered RUNNING. The overrun account remained flagged.
Source: focused_review_test.go, TestFocusedOverrunResume, line 128 (setup at focusRecovered). Evidence: execution.txt.
Limit: gate remained BLOCKED_UNQUALIFIED. Actual dispatch eligibility was not established; I2 has no dispatch path. This finding is loss of the budget gate and permission to reserve additional resources through the trusted storage API.

## 3b. Reconciliation before late completion — CONFIRMED

Requirement: I2 completion accounting is exactly once; B4 preserves consumption and B5 rejects duplicate charging; reconciliation establishes actual consumed amount for the same operation reservation.
Expected: reconciliation of usage 7 followed by the same operation's late usage 7 leaves total consumption 7, or rejects inconsistent settlement without charging again.
Actual: reconciliation charged 7; late completion charged the same 7 again, total 14, and reported an overrun. Identical replay of that late completion was idempotent and left 14 (positive control). The defect crosses reconciliation/completion boundaries rather than ordinary completion replay.
Source: focused_review_test.go, TestFocusedReconcileBeforeLate, line 106. Evidence: execution.txt.

## 4a. Review evidence and operation binding — CONFIRMED

Requirement: PRD §4 requires inspection of the resulting candidate digest with pinned profile and all required checks plus clean scope/policy; AC09 binds every criterion to the exact candidate. I2 artifact references must establish a candidate verdict, and B7 checks evidence preconditions.
Expected: an unrelated summary or unfinished inspection cannot establish readiness for the current candidate. A worker operation's successful completion cannot substitute for its newer inspection result.
Actual: a VERIFIED summary with unrelated digest, no candidate patch and no operation linkage allowed an inspection completion to enter AWAITING_REVIEW. A separate focused test recorded a worker intent and newer inspection intent, then completed the worker operation using current state/version; the task reached AWAITING_REVIEW while the inspection had zero completion rows. A same-revision VERIFIED patch reference with unrelated digest sufficed.
Source: focused_review_test.go, TestFocusedReviewBinding/same_revision_unrelated_summary (line 147) and TestFocusedReviewOperationIdentity (line 198). Evidence: execution.txt and operation-identity.txt. Both Go invocations exited 1 on expected-invariant assertion failures.
Limits: these tests exercise trusted storage APIs, not an actual inspector or human acceptance. The artifact API exposes no operation ID. This does not claim the full future I4 inspector exists or was exercised.

## 4b. Cross-task and cross-revision evidence — DISPROVEN for tested paths

Requirement: frozen revision/identity binding in I2 B2/B7 and PRD §4/AC09.
Expected: foreign-task and old-revision artifacts cannot satisfy the current task/revision gate; a completion cannot claim an intent belonging to another task/revision.
Actual: an artifact only on another task or only on the older revision was insufficient; both completions were rejected and task remained INSPECTING. Completion requests using the wrong task or revision were rejected as identity mismatches and left task state unchanged.
Source: focused_review_test.go, TestFocusedReviewBinding/{other_task,old_revision,completion_other_task,completion_old_revision}. Evidence: execution.txt, all four PASS. Narrow disproof only; not exhaustive identity verification.

## 4c. Unknown settlement at review transition — REQUIREMENT AMBIGUITY

Requirements: I2 B4 requires unknown usage remain explicitly unknown; B6 blocks ambiguous outcomes. PRD §4 requires complete successful check evidence for AWAITING_REVIEW. December DD-E06 says ambiguity blocks for review, while DD-E07 allows review packets containing unresolved findings. None of the inspected authoritative text explicitly requires every usage value to be known before AWAITING_REVIEW.
Expected under the stricter suspected invariant: settlement introducing ambiguity must prevent the review transition, just as pre-existing ambiguity does in the implementation. Whether this is a mandatory product requirement needs clarification.
Actual: successful completion with an explicitly unknown reserved wall-time settlement produced AWAITING_REVIEW, BLOCKED_AMBIGUOUS and UnknownHeld=true. The local test deliberately asserts the stricter interpretation and fails; this test failure alone does not establish a requirements violation. Usage was not silently converted to zero and no dispatch was established.
Source: focused_review_test.go, TestFocusedReviewBinding/unknown_settlement. Evidence: execution.txt. A clean artifact/inspection identity is not established by the existing API, as separately reported above.

## Evidence and preservation

The overlay adds a virtual test file only; existing tests and production sources are unchanged. Test source line references above refer to the preserved final source (the operation-identity test was appended after the first invocation, whose tests remain unchanged). execution.txt records the initial focused invocation; operation-identity.txt records only the additional operation-identity test. No prior suites were repeated. Environment uses GOTOOLCHAIN=local, GOPROXY=off and GOSUMDB=off.

repository-before.json contains SHA-256 hashes for tracked files and the four pre-existing untracked files. preservation.txt records final byte comparison and tree state. manifest.sha256 covers this new bundle. All original historical evidence and the earlier review bundle are preserved.

Stopped at review gate. I2 remains unaccepted. No remediation, merge, push or execution authorization is implied. Await owner approval for the next phase; settle the unknown-usage readiness requirement before treating that observation as a confirmed violation.
