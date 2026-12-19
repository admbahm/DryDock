// Promoted from independent verification of e44f9bd; original sources and
// failing execution logs remain in /private/tmp/drydock-i2-focused-e44f9bd.
package storage

import (
	"context"
	"errors"
	"fmt"
	"testing"
	"time"
)

var focusCtx = context.Background()

func focusSetup(t *testing.T) (*Store, string, TaskRecord) {
	t.Helper()
	s, p := openTempStore(t)
	a, e := s.AdmitContract(focusCtx, makeParsedContract(t, "focus", 1, nil), "admit", time.Now())
	if e != nil {
		t.Fatal(e)
	}
	return s, p, a.Task
}
func focusIntent(s *Store, q TaskRecord, id, next string, rs ...ReservationRequest) (TaskRecord, error) {
	var start *StartAttemptSpec
	var attemptID string
	if q.State == TaskStateQueued {
		start = testAttempt(id)
	} else if q.State == TaskStateRunning || q.State == TaskStateInspecting {
		attempts, err := s.ListAttempts(focusCtx, q.TaskID)
		if err != nil {
			return TaskRecord{}, err
		}
		for _, a := range attempts {
			if a.State == AttemptStateActive {
				attemptID = a.AttemptID
			}
		}
	}
	return s.CommitIntent(focusCtx, IntentRequest{StartAttempt: start, AttemptID: attemptID, TaskID: q.TaskID, ContractRevision: q.CurrentRevision, ExpectedState: q.State, ExpectedStateVersion: q.StateVersion, NextState: next, OperationID: id, OperationType: "inspection", PayloadDigest: "sha256:payload", PolicyRevision: "pol-1", ToolRef: "inspector", Reservations: rs, CheckpointJSON: fmt.Sprintf(`{"decision":%q}`, id), EventID: "i-" + id, Actor: "review"})
}
func focusCompletion(q TaskRecord, id, next string) CompletionRequest {
	return CompletionRequest{TaskID: q.TaskID, ContractRevision: q.CurrentRevision, OperationID: id, ExpectedState: q.State, ExpectedStateVersion: q.StateVersion, NextState: next, OutcomeClass: OutcomeSucceeded, ResultDigest: "sha256:result-current", CheckpointJSON: `{"decision":"old-completion"}`, EventID: "c-" + id, Actor: "review"}
}
func focusMust(t *testing.T, e error) {
	t.Helper()
	if e != nil {
		t.Fatal(e)
	}
}
func focusArtifact(s *Store, task string, rev int64, id, kind string) error {
	return s.RecordArtifactRef(focusCtx, ArtifactRefRecord{ArtifactID: id, TaskID: task, ContractRevision: rev, Kind: kind, Digest: "sha256:unrelated", VerificationStatus: ArtifactVerified, SizeBytes: 1})
}

func TestFocusedIntentOrdering(t *testing.T) {
	s, _, q := focusSetup(t)
	a, e := focusIntent(s, q, "A", TaskStateInspecting)
	focusMust(t, e)
	b, e := focusIntent(s, a, "B", TaskStateInspecting)
	focusMust(t, e)
	_, e = s.CommitCompletion(focusCtx, focusCompletion(a, "A", TaskStateQueued))
	if e == nil {
		t.Fatal("control: obsolete expected version accepted")
	}
	t.Logf("control obsolete version rejected: %v", e)
	r, e := s.CommitCompletion(focusCtx, focusCompletion(b, "A", TaskStateQueued))
	if !errors.Is(e, ErrStaleState) {
		t.Fatalf("older completion should be stale: %+v %v", r, e)
	}
	persisted, e := s.GetTask(focusCtx, q.TaskID)
	focusMust(t, e)
	t.Logf("A version=%d B version=%d checkpoint=%s; A completion state=%s version=%d checkpoint=%s", a.StateVersion, b.StateVersion, b.CheckpointJSON, r.Task.State, persisted.StateVersion, persisted.CheckpointJSON)
	if persisted.State != b.State || persisted.CheckpointJSON != b.CheckpointJSON {
		t.Error("older intent overwrote newer task decision using current version")
	}
	late, err := s.RecordLateCompletion(focusCtx, focusCompletion(b, "A", TaskStateQueued))
	focusMust(t, err)
	if late.Task.StateVersion != b.StateVersion || late.Task.CheckpointJSON != b.CheckpointJSON {
		t.Fatal("late evidence overwrote newer decision")
	}
}

func TestFocusedZeroAttemptSettlement(t *testing.T) {
	for _, zero := range []bool{false, true} {
		t.Run(fmt.Sprintf("zero_%v", zero), func(t *testing.T) {
			s, _, q := focusSetup(t)
			for n := 1; n <= 3; n++ {
				id := fmt.Sprint(n)
				r, e := s.CommitIntent(focusCtx, IntentRequest{TaskID: q.TaskID, ContractRevision: 1, ExpectedState: q.State, ExpectedStateVersion: q.StateVersion, NextState: TaskStateRunning, OperationID: id, OperationType: "worker_step", PayloadDigest: "sha256:p", PolicyRevision: "pol-1", ToolRef: "worker", StartAttempt: &StartAttemptSpec{AttemptID: "a" + id, WorkerID: "synthetic", LeaseID: "l" + id}, EventID: "i" + id, Actor: "review"})
				if e != nil {
					if n == 3 {
						t.Logf("third attempt rejected: %v", e)
						return
					}
					t.Fatal(e)
				}
				c := focusCompletion(r, id, TaskStateQueued)
				c.AttemptFinalState = AttemptStateCompleted
				if zero {
					c.Settlements = []UsageSettlement{{ResourceKind: ResourceLocalAttempts, Known: true, ActualAmount: 0, Provenance: "caller_zero"}}
				}
				done, e := s.CommitCompletion(focusCtx, c)
				focusMust(t, e)
				q = done.Task
				acct, e := s.GetBudgetAccount(focusCtx, q.TaskID, ResourceLocalAttempts)
				focusMust(t, e)
				t.Logf("completed attempts=%d limit=%d consumed=%d", n, acct.HardLimit, acct.WorkerConsumed)
				if acct.WorkerConsumed != int64(n) {
					t.Errorf("mandatory attempt count lost: got %d want %d", acct.WorkerConsumed, n)
				}
				if n == 3 {
					t.Error("third attempt admitted despite limit 2")
				}
			}
		})
	}
}
func focusRecovered(t *testing.T) (*Store, TaskRecord) {
	t.Helper()
	s, path, q := focusSetup(t)
	_, e := s.CommitIntent(focusCtx, IntentRequest{TaskID: q.TaskID, ContractRevision: 1, ExpectedState: q.State, ExpectedStateVersion: q.StateVersion, OperationID: "op", OperationType: "inspection", NextState: TaskStateInspecting, StartAttempt: testAttempt("op"), PolicyRevision: "pol-1", Actor: "review", EventID: "i-op", Reservations: []ReservationRequest{{ReservationID: "wall", ResourceKind: ResourceTaskWallSeconds, Purpose: PurposeVerification, Amount: 10}}})
	focusMust(t, e)
	focusMust(t, s.Close())
	s, e = OpenOwned(focusCtx, path, "synthetic-recovery")
	focusMust(t, e)
	t.Cleanup(func() { _ = s.Close() })
	_, e = s.ReconcileInterrupted(focusCtx, s.Lease(), time.Now())
	focusMust(t, e)
	clean, e := s.RecordCleanupReconciliation(focusCtx, CleanupReconciliationRequest{TaskID: q.TaskID, ContractRevision: 1, EvidenceRef: "synthetic-cleanup", Actor: "review", EventID: "cleanup"})
	focusMust(t, e)
	return s, clean
}
func TestFocusedReconcileBeforeLate(t *testing.T) {
	s, q := focusRecovered(t)
	before, e := s.ReconcileBudgetReservation(focusCtx, ReconcileBudgetRequest{TaskID: q.TaskID, ReservationID: "wall", ActualAmount: 7, Provenance: "same-observation", Actor: "review", EventID: "reconcile"})
	focusMust(t, e)
	c := focusCompletion(q, "op", TaskStateQueued)
	c.Settlements = []UsageSettlement{{ResourceKind: ResourceTaskWallSeconds, Known: true, ActualAmount: 7, Provenance: "same-observation"}}
	r, e := s.RecordLateCompletion(focusCtx, c)
	focusMust(t, e)
	after, e := s.GetBudgetAccount(focusCtx, q.TaskID, ResourceTaskWallSeconds)
	focusMust(t, e)
	replay, e := s.RecordLateCompletion(focusCtx, c)
	focusMust(t, e)
	last, e := s.GetBudgetAccount(focusCtx, q.TaskID, ResourceTaskWallSeconds)
	focusMust(t, e)
	t.Logf("before=%d after=%d replay=%d idempotent=%v overrun=%v", before.VerificationConsumed, after.VerificationConsumed, last.VerificationConsumed, replay.AlreadyCompleted, r.OverrunDetected)
	if after.VerificationConsumed != 7 {
		t.Error("same operation usage charged twice across reconciliation and late completion")
	}
	if last.VerificationConsumed != after.VerificationConsumed || !replay.AlreadyCompleted {
		t.Error("late replay control failed")
	}
}
func TestFocusedOverrunResume(t *testing.T) {
	s, q := focusRecovered(t)
	acct, e := s.ReconcileBudgetReservation(focusCtx, ReconcileBudgetRequest{TaskID: q.TaskID, ReservationID: "wall", ActualAmount: 101, Provenance: "observed", Actor: "review", EventID: "reconcile"})
	focusMust(t, e)
	_, e = s.RecordLateCompletion(focusCtx, focusCompletion(q, "op", TaskStateQueued))
	focusMust(t, e)
	blocked, e := s.GetTask(focusCtx, q.TaskID)
	focusMust(t, e)
	resumed, e := s.ExplicitResume(focusCtx, ResumeRequest{TaskID: q.TaskID, ContractRevision: 1, ExpectedStateVersion: blocked.StateVersion, Actor: "review", EventID: "resume"})
	t.Logf("overrun=%v consumed=%d limit=%d blocked gate=%s resume err=%v state=%s gate=%s", acct.OverrunBlocked, acct.VerificationConsumed, acct.HardLimit, blocked.ExecutionGate, e, resumed.State, resumed.ExecutionGate)
	if !errors.Is(e, ErrBudgetBlocked) {
		t.Fatalf("overrun resume was not denied by budget: %v", e)
	}
	if _, directErr := focusIntent(s, blocked, "direct-spend", TaskStateRunning, ReservationRequest{ReservationID: "direct-output", ResourceKind: ResourceOutputBytes, Purpose: PurposeWorker, Amount: 1}); !errors.Is(directErr, ErrGateBlocked) {
		t.Fatalf("direct spending after overrun allowed: %v", directErr)
	}
	if e != nil {
		return
	}
	next, e := focusIntent(s, resumed, "next", TaskStateRunning, ReservationRequest{ReservationID: "output", ResourceKind: ResourceOutputBytes, Purpose: PurposeWorker, Amount: 1})
	t.Logf("new resource reservation err=%v next state=%s gate=%s", e, next.State, next.ExecutionGate)
	if e == nil {
		t.Error("hard-limit overrun followed by resume and new resource reservation")
	}
}
func TestFocusedReviewBinding(t *testing.T) {
	for _, mode := range []string{"same_revision_unrelated_summary", "other_task", "old_revision", "completion_other_task", "completion_old_revision"} {
		t.Run(mode, func(t *testing.T) {
			s, _, q := focusSetup(t)
			if mode == "old_revision" || mode == "completion_old_revision" {
				focusMust(t, focusArtifact(s, q.TaskID, 1, "old", "patch"))
				a, e := s.AdmitContract(focusCtx, makeParsedContract(t, q.TaskID, 2, nil), "admit2", time.Now())
				focusMust(t, e)
				q = a.Task
			}
			if mode == "other_task" || mode == "completion_other_task" {
				_, e := s.AdmitContract(focusCtx, makeParsedContract(t, "other", 1, nil), "admit-other", time.Now())
				focusMust(t, e)
				focusMust(t, focusArtifact(s, "other", 1, "other", "patch"))
			}
			if mode == "same_revision_unrelated_summary" {
				focusMust(t, focusArtifact(s, q.TaskID, q.CurrentRevision, "summary", "summary"))
			}
			if mode == "completion_other_task" || mode == "completion_old_revision" {
				focusMust(t, focusArtifact(s, q.TaskID, q.CurrentRevision, "current", "patch"))
			}
			a, e := focusIntent(s, q, "inspection", TaskStateInspecting)
			focusMust(t, e)
			c := focusCompletion(a, "inspection", TaskStateAwaitingReview)
			if mode == "completion_other_task" {
				c.TaskID = "other"
			}
			if mode == "completion_old_revision" {
				c.ContractRevision = 1
			}
			result, e := s.CommitCompletion(focusCtx, c)
			persisted, readErr := s.GetTask(focusCtx, q.TaskID)
			focusMust(t, readErr)
			t.Logf("completion err=%v state=%s gate=%s unknown=%v", e, persisted.State, persisted.ExecutionGate, result.UnknownHeld)
			if e == nil && persisted.State == TaskStateAwaitingReview {
				t.Error("review reached without relevant candidate binding or clean settlement")
			}
			if e != nil && persisted.State != a.State {
				t.Error("rejected completion changed state")
			}
		})
	}
}

func TestFocusedReviewOperationIdentity(t *testing.T) {
	s, _, q := focusSetup(t)
	// Synthetic worker intent remains unfinished when a newer inspection intent is recorded.
	worker, e := s.CommitIntent(focusCtx, IntentRequest{TaskID: q.TaskID, ContractRevision: 1, ExpectedState: q.State, ExpectedStateVersion: q.StateVersion, NextState: TaskStateRunning, StartAttempt: testAttempt("worker"), OperationID: "worker", OperationType: "worker_step", PayloadDigest: "sha256:worker", PolicyRevision: "pol-1", ToolRef: "worker", EventID: "i-worker", Actor: "review"})
	focusMust(t, e)
	inspection, e := focusIntent(s, worker, "inspection", TaskStateInspecting)
	focusMust(t, e)
	focusMust(t, focusArtifact(s, q.TaskID, 1, "unrelated-patch", "patch"))
	r, e := s.CommitCompletion(focusCtx, focusCompletion(inspection, "worker", TaskStateAwaitingReview))
	if !errors.Is(e, ErrStaleState) {
		t.Fatalf("unrelated completion should be stale: %+v %v", r, e)
	}
	task, e := s.GetTask(focusCtx, q.TaskID)
	focusMust(t, e)
	if task.State != TaskStateInspecting {
		t.Fatal("unrelated completion changed state")
	}
	var inspectionCompletions int
	focusMust(t, s.db.QueryRowContext(focusCtx, `SELECT count(*) FROM operation_completions WHERE operation_id='inspection'`).Scan(&inspectionCompletions))
	t.Logf("worker completion outcome=%s state=%s inspection completion rows=%d", r.Completion.OutcomeClass, r.Task.State, inspectionCompletions)
	if r.Task.State == TaskStateAwaitingReview && inspectionCompletions == 0 {
		t.Error("worker operation completion substitutes for unfinished inspection")
	}
}

// reviewFixture supplies a complete trusted synthetic attestation. Mutations in
// binding tests therefore reach the specific identity check under test.
func reviewFixture(t *testing.T, s *Store, q TaskRecord, id string, reservations ...ReservationRequest) (TaskRecord, CompletionRequest) {
	t.Helper()
	intent := IntentRequest{StartAttempt: testAttempt(id), TaskID: q.TaskID, ContractRevision: q.CurrentRevision, ExpectedState: q.State, ExpectedStateVersion: q.StateVersion, NextState: TaskStateInspecting, OperationID: id, OperationType: "inspection", CandidateDigest: "sha256:candidate", PayloadDigest: "sha256:payload", PolicyRevision: "pol-1", ToolRef: "inspector", Reservations: reservations, EventID: "i-" + id, Actor: "review"}
	a, e := s.CommitIntent(focusCtx, intent)
	focusMust(t, e)
	focusMust(t, s.RecordArtifactRef(focusCtx, ArtifactRefRecord{ArtifactID: "patch-" + id, TaskID: q.TaskID, ContractRevision: q.CurrentRevision, Kind: "patch", Digest: intent.CandidateDigest, VerificationStatus: ArtifactVerified, SizeBytes: 1}))
	c := focusCompletion(a, id, TaskStateAwaitingReview)
	c.Inspection = &InspectionEvidence{OperationID: id, TaskID: q.TaskID, ContractRevision: q.CurrentRevision, CandidateArtifactID: "patch-" + id, CandidateDigest: intent.CandidateDigest, VerificationProfileDigest: "sha256:1111111111111111111111111111111111111111111111111111111111111111", AllChecksPassed: true, ScopePolicyPassed: true}
	zero := 0
	c.ResultDigest, e = s.recordInspection(focusCtx, InspectionRecord{OperationID: id, TaskID: q.TaskID, ContractRevision: q.CurrentRevision, CandidateArtifactID: "patch-" + id, CandidateDigest: intent.CandidateDigest, VerificationProfileDigest: c.Inspection.VerificationProfileDigest, ScopePassed: true, ScopeReportDigest: "scope", Checks: map[string]CheckObservation{"chk-1": {ExitCode: &zero, OutputDigest: "output"}}})
	focusMust(t, e)
	c.AttemptFinalState = AttemptStateCompleted
	return a, c
}

func TestReviewEvidenceBindings(t *testing.T) {
	for _, mode := range []string{"valid", "operation", "task", "revision", "candidate", "profile", "checks", "policy", "artifact_task", "artifact_revision", "artifact_digest", "artifact_kind"} {
		t.Run(mode, func(t *testing.T) {
			s, _, q := focusSetup(t)
			// Prepare a real old-revision artifact before upgrading; preserve it as history.
			focusMust(t, s.RecordArtifactRef(focusCtx, ArtifactRefRecord{ArtifactID: "old", TaskID: q.TaskID, ContractRevision: 1, Kind: "patch", Digest: "sha256:candidate", VerificationStatus: ArtifactVerified}))
			admitted, e := s.AdmitContract(focusCtx, makeParsedContract(t, q.TaskID, 2, nil), "rev2", time.Now())
			focusMust(t, e)
			q = admitted.Task
			_, e = s.AdmitContract(focusCtx, makeParsedContract(t, "other", 1, nil), "other-admit", time.Now())
			focusMust(t, e)
			focusMust(t, s.RecordArtifactRef(focusCtx, ArtifactRefRecord{ArtifactID: "other", TaskID: "other", ContractRevision: 1, Kind: "patch", Digest: "sha256:candidate", VerificationStatus: ArtifactVerified}))
			a, c := reviewFixture(t, s, q, "inspect")
			switch mode {
			case "operation":
				c.Inspection.OperationID = "other-op"
			case "task":
				c.Inspection.TaskID = "other"
			case "revision":
				c.Inspection.ContractRevision = 1
			case "candidate":
				c.Inspection.CandidateDigest = "sha256:wrong"
			case "profile":
				c.Inspection.VerificationProfileDigest = "sha256:wrong"
			case "checks":
				c.Inspection.AllChecksPassed = false
			case "policy":
				c.Inspection.ScopePolicyPassed = false
			case "artifact_task":
				c.Inspection.CandidateArtifactID = "other"
			case "artifact_revision":
				c.Inspection.CandidateArtifactID = "old"
			case "artifact_digest", "artifact_kind":
				digest, kind := "sha256:wrong", "patch"
				if mode == "artifact_kind" {
					digest = "sha256:candidate"
					kind = "summary"
				}
				focusMust(t, s.RecordArtifactRef(focusCtx, ArtifactRefRecord{ArtifactID: "wrong", TaskID: q.TaskID, ContractRevision: 2, Kind: kind, Digest: digest, VerificationStatus: ArtifactVerified}))
				c.Inspection.CandidateArtifactID = "wrong"
			}
			result, e := s.CommitCompletion(focusCtx, c)
			if mode != "valid" {
				if !errors.Is(e, ErrGateBlocked) {
					t.Fatalf("binding %s accepted or unexpected error: %+v %v", mode, result, e)
				}
				after, err := s.GetTask(focusCtx, q.TaskID)
				focusMust(t, err)
				if after.StateVersion != a.StateVersion {
					t.Fatal("rejection mutated task")
				}
				return
			}
			focusMust(t, e)
			if result.Task.State != TaskStateAwaitingReview {
				t.Fatalf("valid inspection denied: %+v", result)
			}
			replay, e := s.CommitCompletion(focusCtx, c)
			focusMust(t, e)
			if !replay.AlreadyCompleted {
				t.Fatal("replay not idempotent")
			}
			c.Inspection.CandidateDigest = "sha256:changed"
			if _, e = s.CommitCompletion(focusCtx, c); !errors.Is(e, ErrCompletionConflict) {
				t.Fatalf("changed attestation replay accepted: %v", e)
			}
			var persisted string
			focusMust(t, s.db.QueryRowContext(focusCtx, `SELECT inspection_json FROM operation_completions WHERE operation_id='inspect'`).Scan(&persisted))
			if persisted != result.Completion.InspectionJSON {
				t.Fatal("inspection not persisted")
			}
		})
	}
}

func TestUnknownSettlementReviewAndSpendingGates(t *testing.T) {
	for _, next := range []string{TaskStateAwaitingReview, TaskStateBlocked} {
		t.Run(next, func(t *testing.T) {
			s, path, q := focusSetup(t)
			_, c := reviewFixture(t, s, q, "inspect", ReservationRequest{ReservationID: "wall", ResourceKind: ResourceTaskWallSeconds, Purpose: PurposeVerification, Amount: 10})
			c.NextState = next
			c.Settlements = []UsageSettlement{{ResourceKind: ResourceTaskWallSeconds, Known: false, Provenance: "unknown-clock"}}
			result, e := s.CommitCompletion(focusCtx, c)
			focusMust(t, e)
			if !result.UnknownHeld || result.Task.State != next || result.Task.ExecutionGate != GateBlockedAmbiguous {
				t.Fatalf("unknown usage lost: %+v", result)
			}
			// All subsequent assertions use reopened state, including usage findings.
			focusMust(t, s.Close())
			s, e = OpenOwned(focusCtx, path, "review-reopen")
			focusMust(t, e)
			defer s.Close()
			q, e = s.GetTask(focusCtx, q.TaskID)
			focusMust(t, e)
			acct, e := s.GetBudgetAccount(focusCtx, q.TaskID, ResourceTaskWallSeconds)
			focusMust(t, e)
			rs, e := s.ListReservations(focusCtx, q.TaskID)
			focusMust(t, e)
			if len(rs) != 2 || rs[0].ResourceKind != ResourceLocalAttempts || rs[0].Status != ReservationSettled {
				t.Fatalf("missing attempt charge: %+v", rs)
			}
			rs = rs[1:]
			if acct.VerificationConsumed != 0 || len(rs) != 1 || rs[0].Status != ReservationHeldAmbiguous || rs[0].SettledAmount != nil {
				t.Fatalf("unknown treated as settled zero: %+v %+v", acct, rs)
			}
			if _, e = focusIntent(s, q, "spend", TaskStateInspecting, ReservationRequest{ReservationID: "output", ResourceKind: ResourceOutputBytes, Purpose: PurposeVerification, Amount: 1}); !errors.Is(e, ErrGateBlocked) {
				t.Fatalf("new reservation allowed: %v", e)
			}
			if _, e = focusIntent(s, q, "run", TaskStateRunning); !errors.Is(e, ErrGateBlocked) {
				t.Fatalf("resource-consuming execution allowed: %v", e)
			}
			if _, e = s.ExplicitResume(focusCtx, ResumeRequest{TaskID: q.TaskID, ContractRevision: 1, ExpectedStateVersion: q.StateVersion, Actor: "review", EventID: "resume"}); e == nil {
				t.Fatal("resume allowed with unknown usage")
			}
			if _, e = s.CommitCompletion(focusCtx, focusCompletion(q, "inspect", "ACCEPTED")); !errors.Is(e, ErrInvalidTransition) {
				t.Fatalf("acceptance allowed: %v", e)
			}
			if next == TaskStateAwaitingReview {
				return
			}
			// This operation reads existing evidence only; it cannot create reservations,
			// start attempts or run checks. No worker or inspector process is launched.
			read := IntentRequest{TaskID: q.TaskID, ContractRevision: 1, ExpectedState: q.State, ExpectedStateVersion: q.StateVersion, NextState: TaskStateInspecting, OperationID: "read", OperationType: "review_evidence", CandidateDigest: "sha256:candidate", PayloadDigest: "sha256:read", PolicyRevision: "pol-1", ToolRef: "evidence-reader", EventID: "read", Actor: "review"}
			bad := read
			bad.Reservations = []ReservationRequest{{ReservationID: "bad", ResourceKind: ResourceOutputBytes, Purpose: PurposeVerification, Amount: 1}}
			if _, e = s.CommitIntent(focusCtx, bad); e == nil {
				t.Fatal("read-only operation reserved resources")
			}
			a, e := s.CommitIntent(focusCtx, read)
			focusMust(t, e)
			review := focusCompletion(a, "read", TaskStateAwaitingReview)
			evidence := *c.Inspection
			review.ResultDigest = c.ResultDigest
			review.Inspection = &evidence
			done, e := s.CommitCompletion(focusCtx, review)
			focusMust(t, e)
			if done.Task.State != TaskStateAwaitingReview || done.Task.ExecutionGate != GateBlockedAmbiguous {
				t.Fatalf("read-only review lost gate: %+v", done)
			}
		})
	}
}

func TestReconciledUsageConflictAndConcurrentLateCompletion(t *testing.T) {
	t.Run("conflict", func(t *testing.T) {
		s, q := focusRecovered(t)
		_, e := s.ReconcileBudgetReservation(focusCtx, ReconcileBudgetRequest{TaskID: q.TaskID, ReservationID: "wall", ActualAmount: 7, Provenance: "observed", Actor: "review", EventID: "reconcile"})
		focusMust(t, e)
		c := focusCompletion(q, "op", TaskStateQueued)
		c.Settlements = []UsageSettlement{{ResourceKind: ResourceTaskWallSeconds, Known: true, ActualAmount: 8, Provenance: "conflicting"}}
		if _, e = s.RecordLateCompletion(focusCtx, c); !errors.Is(e, ErrCompletionConflict) {
			t.Fatalf("conflicting late settlement accepted: %v", e)
		}
		a, e := s.GetBudgetAccount(focusCtx, q.TaskID, ResourceTaskWallSeconds)
		focusMust(t, e)
		if a.VerificationConsumed != 7 {
			t.Fatal("conflict changed usage")
		}
		var rows int
		focusMust(t, s.db.QueryRowContext(focusCtx, `SELECT count(*) FROM operation_completions`).Scan(&rows))
		if rows != 0 {
			t.Fatal("conflict persisted completion")
		}
	})
	t.Run("concurrent", func(t *testing.T) {
		s, q := focusRecovered(t)
		// One serialized writer is shared by two independent callers. The preserved
		// independent-handle suite separately exercises multi-connection transactions.
		start := make(chan struct{})
		results := make(chan error, 2)
		go func() {
			<-start
			_, e := s.ReconcileBudgetReservation(focusCtx, ReconcileBudgetRequest{TaskID: q.TaskID, ReservationID: "wall", ActualAmount: 7, Provenance: "observed", Actor: "review", EventID: "reconcile"})
			results <- e
		}()
		go func() {
			<-start
			c := focusCompletion(q, "op", TaskStateQueued)
			c.Settlements = []UsageSettlement{{ResourceKind: ResourceTaskWallSeconds, Known: true, ActualAmount: 7, Provenance: "observed"}}
			_, e := s.RecordLateCompletion(focusCtx, c)
			results <- e
		}()
		close(start)
		a, b := <-results, <-results
		if a != nil && b != nil {
			t.Fatalf("neither settlement succeeded: %v %v", a, b)
		}
		acct, e := s.GetBudgetAccount(focusCtx, q.TaskID, ResourceTaskWallSeconds)
		focusMust(t, e)
		if acct.VerificationConsumed != 7 || acct.OverrunBlocked {
			t.Fatalf("race charged incorrectly: %+v", acct)
		}
		var rows int
		focusMust(t, s.db.QueryRowContext(focusCtx, `SELECT count(*) FROM operation_completions WHERE operation_id='op'`).Scan(&rows))
		if rows != 1 {
			t.Fatalf("late completion missing: %d", rows)
		}
	})
}

func TestCurrentNonInspectionCannotEstablishReview(t *testing.T) {
	s, _, q := focusSetup(t)
	a, e := s.CommitIntent(focusCtx, IntentRequest{TaskID: q.TaskID, ContractRevision: 1, ExpectedState: q.State, ExpectedStateVersion: q.StateVersion, NextState: TaskStateInspecting, StartAttempt: testAttempt("worker"), OperationID: "worker", OperationType: "worker_step", CandidateDigest: "sha256:candidate", PayloadDigest: "sha256:p", PolicyRevision: "pol-1", ToolRef: "worker", EventID: "i-worker", Actor: "review"})
	focusMust(t, e)
	focusMust(t, s.RecordArtifactRef(focusCtx, ArtifactRefRecord{ArtifactID: "patch", TaskID: q.TaskID, ContractRevision: 1, Kind: "patch", Digest: "sha256:candidate", VerificationStatus: ArtifactVerified}))
	c := focusCompletion(a, "worker", TaskStateAwaitingReview)
	c.Inspection = &InspectionEvidence{OperationID: "worker", TaskID: q.TaskID, ContractRevision: 1, CandidateArtifactID: "patch", CandidateDigest: "sha256:candidate", VerificationProfileDigest: "sha256:1111111111111111111111111111111111111111111111111111111111111111", AllChecksPassed: true, ScopePolicyPassed: true}
	if _, e = s.CommitCompletion(focusCtx, c); !errors.Is(e, ErrGateBlocked) {
		t.Fatalf("non-inspection completion accepted: %v", e)
	}
}

func TestInspectionCompletionRollback(t *testing.T) {
	s, _, q := focusSetup(t)
	a, c := reviewFixture(t, s, q, "inspect")
	s.SetFaultHook(func(point string) error {
		if point == "after_task_update" {
			return errors.New("synthetic completion fault")
		}
		return nil
	})
	if _, e := s.CommitCompletion(focusCtx, c); e == nil {
		t.Fatal("fault not injected")
	}
	var rows int
	focusMust(t, s.db.QueryRowContext(focusCtx, `SELECT count(*) FROM operation_completions`).Scan(&rows))
	if rows != 0 {
		t.Fatal("partial inspection evidence committed")
	}
	after, e := s.GetTask(focusCtx, q.TaskID)
	focusMust(t, e)
	if after.StateVersion != a.StateVersion || after.CheckpointJSON != a.CheckpointJSON {
		t.Fatal("completion rollback changed task")
	}
	s.SetFaultHook(nil)
	done, e := s.CommitCompletion(focusCtx, c)
	focusMust(t, e)
	if done.Task.State != TaskStateAwaitingReview {
		t.Fatal("completion retry failed")
	}
}

func TestAttemptReconciliationIgnoresZeroSettlement(t *testing.T) {
	s, path, q := focusSetup(t)
	_, e := s.CommitIntent(focusCtx, IntentRequest{TaskID: q.TaskID, ContractRevision: 1, ExpectedState: q.State, ExpectedStateVersion: q.StateVersion, NextState: TaskStateRunning, OperationID: "attempt", OperationType: "worker_step", StartAttempt: &StartAttemptSpec{AttemptID: "a", WorkerID: "synthetic", LeaseID: "l"}, PayloadDigest: "sha256:p", PolicyRevision: "pol-1", ToolRef: "worker", EventID: "intent", Actor: "review"})
	focusMust(t, e)
	focusMust(t, s.Close())
	s, e = OpenOwned(focusCtx, path, "recovery")
	focusMust(t, e)
	t.Cleanup(func() { _ = s.Close() })
	_, e = s.ReconcileInterrupted(focusCtx, s.Lease(), time.Now())
	focusMust(t, e)
	acct, e := s.ReconcileBudgetReservation(focusCtx, ReconcileBudgetRequest{TaskID: q.TaskID, ReservationID: "res-attempt-attempt", ActualAmount: 0, Provenance: "zero", Actor: "review", EventID: "reconcile"})
	focusMust(t, e)
	if acct.WorkerConsumed != 1 {
		t.Fatalf("attempt reconciliation lost count: %+v", acct)
	}
	c := focusCompletion(q, "attempt", TaskStateQueued)
	c.Settlements = []UsageSettlement{{ResourceKind: ResourceLocalAttempts, Known: true, ActualAmount: 0, Provenance: "zero"}}
	_, e = s.RecordLateCompletion(focusCtx, c)
	focusMust(t, e)
	acct, e = s.GetBudgetAccount(focusCtx, q.TaskID, ResourceLocalAttempts)
	focusMust(t, e)
	if acct.WorkerConsumed != 1 {
		t.Fatalf("late settlement changed mandatory count: %+v", acct)
	}
}

func TestV2IntentBindingCannotBeReplaced(t *testing.T) {
	s, _, q := focusSetup(t)
	_, e := focusIntent(s, q, "op", TaskStateInspecting)
	focusMust(t, e)
	// Supply all v2 columns so NOT NULL validation cannot mask the immutable-row
	// protection that the preserved v1 INSERT OR REPLACE assertion exercised.
	_, e = s.db.ExecContext(focusCtx, `INSERT OR REPLACE INTO operation_intents
 (operation_id,task_id,contract_revision,attempt_id,owner_session_id,operation_type,state_version,candidate_digest,payload_digest,policy_revision,tool_ref,created_at)
 SELECT operation_id,task_id,contract_revision,attempt_id,owner_session_id,operation_type,state_version+1,candidate_digest,'changed',policy_revision,tool_ref,created_at FROM operation_intents WHERE operation_id='op'`)
	if e == nil {
		t.Fatal("immutable v2 intent replaced")
	}
	var version int64
	var digest string
	focusMust(t, s.db.QueryRowContext(focusCtx, `SELECT state_version,payload_digest FROM operation_intents WHERE operation_id='op'`).Scan(&version, &digest))
	if version != q.StateVersion+1 || digest != "sha256:payload" {
		t.Fatal("intent binding changed")
	}
}

func testAttempt(id string) *StartAttemptSpec {
	return &StartAttemptSpec{AttemptID: "a-" + id, WorkerID: "fake-local-v1", LeaseID: "lease-" + id}
}
