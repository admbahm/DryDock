package storage

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"math"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"drydock/internal/contract"
)

type stubResolver struct{}

func (stubResolver) ResolveRepositoryCommit(string, string) error    { return nil }
func (stubResolver) ResolveVerificationProfile(string, string) error { return nil }
func (stubResolver) ResolveSandboxProfile(string, string) error      { return nil }
func (stubResolver) ResolveWorker(string) error                      { return nil }
func (stubResolver) ResolveInputArtifact(string) error               { return nil }

func makeParsedContract(t *testing.T, taskID string, rev int64, mutate func(*contract.Contract)) *contract.ParsedContract {
	t.Helper()
	c := contract.Contract{
		SchemaVersion: contract.SchemaVersion,
		TaskID:        taskID,
		Revision:      rev,
		Title:         "Reject negative values in parse_timeout",
		Objective:     "Reject negative values while preserving zero and positive values.",
		Repository: contract.RepositorySpec{
			RepositoryID:   "timeout-parser",
			BaseCommit:     "0123456789abcdef0123456789abcdef01234567",
			AllowedPaths:   []string{"src/timeouts.py"},
			ForbiddenPaths: []string{"protected/checks"},
		},
		Deliverables: contract.DeliverablesSpec{
			ArtifactTypes:   []string{"patch", "summary"},
			MaxChangedFiles: 2,
			MaxDiffBytes:    20480,
		},
		Acceptance: contract.AcceptanceSpec{
			Criteria: []contract.Criterion{{ID: "C1", Description: "regression", CheckIDs: []string{"chk-1"}}},
			Checks:   []contract.Check{{ID: "chk-1", Argv: []string{"python3", "-m", "unittest"}, Cwd: ".", TimeoutSeconds: 30, ExpectedExitCode: 0}},
		},
		Verification: contract.VerificationSpec{
			VerificationProfileID:     "py-timeout-v1",
			VerificationProfileDigest: "sha256:1111111111111111111111111111111111111111111111111111111111111111",
		},
		RequiredCapabilities: []string{"python3"},
		RiskClass:            contract.RiskClassLow,
		Routing: contract.RoutingSpec{
			LocalWorkerID:       "fake-local-v1",
			MaxLocalAttempts:    2,
			MaxFrontierAttempts: 0,
			EscalationEnabled:   false,
		},
		Limits: contract.LimitsSpec{
			TaskWallSeconds:        100,
			AttemptWallSeconds:     60,
			ToolCallsPerAttempt:    20,
			OutputBytes:            1000,
			CPULimitMillicores:     1000,
			MemoryBytes:            268435456,
			DiskBytes:              536870912,
			ProviderTokenLimit:     0,
			FrontierSpendCapMicros: 0,
			VerificationReserve: contract.ReserveSpec{
				TaskWallSeconds: 30,
				ToolCalls:       10,
				OutputBytes:     300,
			},
		},
		Authorization: contract.AuthorizationSpec{
			AuthorizedBy:      "operator-adam",
			AuthorizedAt:      "2026-12-08T21:00:00Z",
			PolicyRevision:    "pol-1",
			FrontierAllowed:   false,
			ExternalDataScope: []string{},
			PermittedTools:    []string{"read_file"},
			NetworkProfile:    contract.NetworkProfileNone,
		},
		Execution: contract.ExecutionSpec{
			SandboxProfileID:     "rootless-py-v1",
			ImageDigest:          "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
			EnvironmentAllowlist: []string{"PYTHONUTF8"},
			InputArtifactIDs:     []string{},
		},
	}
	if mutate != nil {
		mutate(&c)
	}
	raw, err := json.Marshal(c)
	if err != nil {
		t.Fatalf("marshal: %v", err)
	}
	parsed, err := contract.ParseAndValidate(raw, stubResolver{})
	if err != nil {
		t.Fatalf("parse: %v", err)
	}
	return parsed
}

func openTempStore(t *testing.T) (*Store, string) {
	t.Helper()
	dbPath := filepath.Join(t.TempDir(), "drydock.db")
	// Mutating fixtures model an explicitly authorized controller owner.
	s, err := OpenOwned(context.Background(), dbPath, "test-fixture")
	if err != nil {
		t.Fatalf("OpenOwned: %v", err)
	}
	t.Cleanup(func() {
		_ = s.CheckIntegrity(context.Background())
		_ = s.Close()
	})
	return s, dbPath
}

func TestB2IdempotentAdmissionAndRevisionIntegrity(t *testing.T) {
	ctx := context.Background()
	s, _ := openTempStore(t)
	now := time.Date(2026, 12, 8, 21, 0, 0, 0, time.UTC)

	p1 := makeParsedContract(t, "task-b2", 1, nil)
	res1, err := s.AdmitContract(ctx, p1, "evt-admit-1", now)
	if err != nil {
		t.Fatalf("AdmitContract rev1: %v", err)
	}
	if res1.Idempotent || res1.Task.State != TaskStateQueued || res1.Task.ExecutionGate != GateBlockedUnqualified {
		t.Fatalf("unexpected rev1 admit result: %+v", res1)
	}

	// Idempotent admission with exact same bytes.
	res1Dup, err := s.AdmitContract(ctx, p1, "evt-admit-1-dup", now)
	if err != nil {
		t.Fatalf("idempotent re-admit failed: %v", err)
	}
	if !res1Dup.Idempotent || res1Dup.Task.StateVersion != res1.Task.StateVersion {
		t.Fatalf("expected idempotent result, got %+v", res1Dup)
	}

	// Conflicting bytes at same revision rejected.
	p1Conflict := makeParsedContract(t, "task-b2", 1, func(c *contract.Contract) {
		c.Title = "Different title same revision"
	})
	if _, err := s.AdmitContract(ctx, p1Conflict, "evt-conflict", now); !errors.Is(err, ErrContractConflict) {
		t.Fatalf("expected ErrContractConflict, got %v", err)
	}

	// Record some consumed budget and an unresolved finding on rev 1, then upgrade to rev 2.
	task, err := s.CommitIntent(ctx, IntentRequest{
		TaskID: "task-b2", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
		NextState: TaskStateRunning, OperationID: "op-1", OperationType: "worker_step",
		PayloadDigest: "sha256:1", PolicyRevision: "pol-1", ToolRef: "t1",
		StartAttempt: &StartAttemptSpec{AttemptID: "att-1", WorkerID: "fake-local-v1", LeaseID: "lease-1"},
		Reservations: []ReservationRequest{
			{ReservationID: "res-wall-1", ResourceKind: ResourceTaskWallSeconds, Purpose: PurposeWorker, Amount: 20},
		},
		EventID: "evt-int-1", Actor: "ctrl", Now: now,
	})
	if err != nil {
		t.Fatalf("CommitIntent: %v", err)
	}
	comp, err := s.CommitCompletion(ctx, CompletionRequest{
		TaskID: "task-b2", ContractRevision: 1, OperationID: "op-1",
		ExpectedState: TaskStateRunning, ExpectedStateVersion: task.StateVersion,
		NextState: TaskStateQueued, OutcomeClass: OutcomeSucceeded, ResultDigest: "sha256:r1",
		UsageJSON: `{"task_wall_seconds":15}`, AttemptFinalState: AttemptStateCompleted,
		Settlements: []UsageSettlement{{ResourceKind: ResourceTaskWallSeconds, Known: true, ActualAmount: 15, Provenance: "observed_local"}},
		EventID:     "evt-comp-1", Actor: "ctrl", Now: now,
	})
	if err != nil {
		t.Fatalf("CommitCompletion: %v", err)
	}
	if err := s.RecordFinding(ctx, FindingRecord{
		FindingID: "find-1", TaskID: "task-b2", ContractRevision: 1, Kind: FindingUnresolvedGate, DetailJSON: `{"note":"keep me"}`,
	}); err != nil {
		t.Fatalf("RecordFinding: %v", err)
	}

	// Revision 2 attempting to lower TaskWallSeconds below consumed (15) must be rejected.
	p2TooSmall := makeParsedContract(t, "task-b2", 2, func(c *contract.Contract) {
		c.Limits.TaskWallSeconds = 10
		c.Limits.AttemptWallSeconds = 10
		c.Limits.VerificationReserve.TaskWallSeconds = 0
		c.Acceptance.Checks[0].TimeoutSeconds = 5
	})
	if _, err := s.AdmitContract(ctx, p2TooSmall, "evt-admit-2-bad", now); !errors.Is(err, ErrBudgetExceeded) {
		t.Fatalf("expected ErrBudgetExceeded when lowering limit below consumed, got %v", err)
	}

	// Valid revision 2 preserves rev 1 row, consumed budget, and unresolved finding.
	p2 := makeParsedContract(t, "task-b2", 2, func(c *contract.Contract) {
		c.Title = "Updated title rev 2"
	})
	res2, err := s.AdmitContract(ctx, p2, "evt-admit-2", now)
	if err != nil {
		t.Fatalf("AdmitContract rev2: %v", err)
	}
	if res2.Task.CurrentRevision != 2 || res2.Task.StateVersion != comp.Task.StateVersion+1 || res2.Task.ExecutionGate != GateBlockedUnqualified {
		t.Fatalf("unexpected rev2 task: %+v", res2.Task)
	}
	if _, err := s.GetContractRevision(ctx, "task-b2", 1); err != nil {
		t.Fatalf("rev 1 history lost: %v", err)
	}
	acct, err := s.GetBudgetAccount(ctx, "task-b2", ResourceTaskWallSeconds)
	if err != nil || acct.WorkerConsumed != 15 {
		t.Fatalf("expected preserved worker_consumed=15, got %+v err=%v", acct, err)
	}
	findings, err := s.ListFindings(ctx, "task-b2")
	if err != nil || len(findings) != 1 || findings[0].Resolved {
		t.Fatalf("expected unresolved finding preserved across revision, got %+v", findings)
	}

	// Stale revision 1 cannot be admitted again with different bytes or lower rev.
	if _, err := s.AdmitContract(ctx, p1Conflict, "evt-stale", now); !errors.Is(err, ErrContractConflict) {
		t.Fatalf("expected conflict on existing rev1, got %v", err)
	}
}

func TestB3AtomicTransitionsAndFaultInjection(t *testing.T) {
	ctx := context.Background()
	now := time.Date(2026, 12, 8, 21, 0, 0, 0, time.UTC)

	faultPoints := []string{
		"after_attempt_insert",
		"after_intent_insert",
		"after_reservation_0",
		"after_reservation_1",
		"after_reservations_insert",
		"after_task_update",
		"after_event_insert",
		"before_commit",
	}

	for _, fp := range faultPoints {
		t.Run("intent_fault_"+fp, func(t *testing.T) {
			s, _ := openTempStore(t)
			p := makeParsedContract(t, "task-fault", 1, nil)
			if _, err := s.AdmitContract(ctx, p, "evt-admit", now); err != nil {
				t.Fatalf("admit: %v", err)
			}
			s.SetFaultHook(func(point string) error {
				if point == fp {
					return errors.New("injected fault at " + point)
				}
				return nil
			})

			_, err := s.CommitIntent(ctx, IntentRequest{
				TaskID: "task-fault", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
				NextState: TaskStateRunning, OperationID: "op-f", OperationType: "worker_step",
				PayloadDigest: "sha256:1", PolicyRevision: "pol-1", ToolRef: "t1",
				StartAttempt: &StartAttemptSpec{AttemptID: "att-f", WorkerID: "fake-local-v1", LeaseID: "lease-f"},
				Reservations: []ReservationRequest{
					{ReservationID: "r1", ResourceKind: ResourceTaskWallSeconds, Purpose: PurposeWorker, Amount: 10},
					{ReservationID: "r2", ResourceKind: ResourceToolCalls, Purpose: PurposeWorker, Amount: 5},
				},
				EventID: "evt-f", Actor: "ctrl", Now: now,
			})
			if err == nil {
				t.Fatalf("expected injected fault error at %s", fp)
			}
			s.SetFaultHook(nil)

			task, _ := s.GetTask(ctx, "task-fault")
			if task.State != TaskStateQueued || task.StateVersion != 1 {
				t.Fatalf("rollback failed at %s: task=%+v", fp, task)
			}
			attempts, _ := s.ListAttempts(ctx, "task-fault")
			resList, _ := s.ListReservations(ctx, "task-fault")
			events, _ := s.ListEvents(ctx, "task-fault")
			if len(attempts) != 0 || len(resList) != 0 || len(events) != 1 {
				t.Fatalf("partial state leaked at %s: attempts=%d res=%d events=%d", fp, len(attempts), len(resList), len(events))
			}
		})
	}

	// Independent observers are fenced while the owner still enforces state and attempt invariants.
	t.Run("independent_observer_and_owner_invariants", func(t *testing.T) {
		s1, dbPath := openTempStore(t)
		s2, err := Open(ctx, dbPath)
		if err != nil {
			t.Fatalf("open observer: %v", err)
		}
		defer s2.Close()

		pA := makeParsedContract(t, "task-a", 1, nil)
		pB := makeParsedContract(t, "task-b", 1, nil)
		if _, err := s1.AdmitContract(ctx, pA, "evt-a0", now); err != nil {
			t.Fatal(err)
		}
		if _, err := s1.AdmitContract(ctx, pB, "evt-b0", now); err != nil {
			t.Fatal(err)
		}

		// s1 starts active attempt on task-a.
		if _, err := s1.CommitIntent(ctx, IntentRequest{
			TaskID: "task-a", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
			NextState: TaskStateRunning, OperationID: "op-a1", OperationType: "worker_step",
			PayloadDigest: "sha256:a", PolicyRevision: "pol-1", ToolRef: "t1",
			StartAttempt: &StartAttemptSpec{AttemptID: "att-a1", WorkerID: "fake-local-v1", LeaseID: "lease-a1"},
			EventID:      "evt-a1", Actor: "ctrl", Now: now,
		}); err != nil {
			t.Fatalf("s1 start attempt: %v", err)
		}

		// An observer sees live work but cannot submit even an otherwise stale request.
		staleRequest := IntentRequest{
			TaskID: "task-a", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
			NextState: TaskStateRunning, OperationID: "op-a2", OperationType: "worker_step",
			PayloadDigest: "sha256:a2", PolicyRevision: "pol-1", ToolRef: "t1",
			EventID: "evt-a2", Actor: "ctrl2", Now: now,
		}
		if task, err := s2.GetTask(ctx, "task-a"); err != nil || task.State != TaskStateRunning {
			t.Fatalf("observer did not read owner state: %+v %v", task, err)
		}
		if _, err := s2.CommitIntent(ctx, staleRequest); !errors.Is(err, ErrOwnershipRequired) {
			t.Fatalf("expected observer authority denial, got %v", err)
		}
		// A stale request through the owner is rejected by state/version checks.
		if _, err := s1.CommitIntent(ctx, staleRequest); !errors.Is(err, ErrStaleState) {
			t.Fatalf("expected ErrStaleState on stale writer, got %v", err)
		}

		// The observer cannot attempt a second active attempt; the owner still enforces the invariant.
		secondAttempt := IntentRequest{
			TaskID: "task-b", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
			NextState: TaskStateRunning, OperationID: "op-b1", OperationType: "worker_step",
			PayloadDigest: "sha256:b1", PolicyRevision: "pol-1", ToolRef: "t1",
			StartAttempt: &StartAttemptSpec{AttemptID: "att-b1", WorkerID: "fake-local-v1", LeaseID: "lease-b1"},
			EventID:      "evt-b1", Actor: "ctrl2", Now: now,
		}
		if _, err := s2.CommitIntent(ctx, secondAttempt); !errors.Is(err, ErrOwnershipRequired) {
			t.Fatalf("expected observer authority denial for second attempt, got %v", err)
		}
		if _, err := s1.CommitIntent(ctx, secondAttempt); !errors.Is(err, ErrActiveAttemptExists) {
			t.Fatalf("expected owner to enforce ErrActiveAttemptExists, got %v", err)
		}
	})
}

func TestB4BudgetsMultiResourceReserveUnknownAndOverrun(t *testing.T) {
	ctx := context.Background()
	now := time.Date(2026, 12, 8, 21, 0, 0, 0, time.UTC)

	// Task limits from makeParsedContract:
	// TaskWallSeconds: hard=100, verification_reserve=30 => worker_cap=70
	// OutputBytes:     hard=1000, verification_reserve=300 => worker_cap=700
	// ToolCalls:       hard=20*2+10=50, verification_reserve=10 => worker_cap=40
	s, dbPath := openTempStore(t)
	p := makeParsedContract(t, "task-b4", 1, nil)
	if _, err := s.AdmitContract(ctx, p, "evt-admit", now); err != nil {
		t.Fatal(err)
	}

	// Amendment #1: Multi-resource partial reservation failure rolls back completely.
	// Resource 1 (wall=50 <= 70) fits, Resource 2 (output=701 > 700) violates verification reserve.
	if _, err := s.CommitIntent(ctx, IntentRequest{
		TaskID: "task-b4", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
		NextState: TaskStateRunning, OperationID: "op-partial-fail", OperationType: "worker_step",
		PayloadDigest: "sha256:1", PolicyRevision: "pol-1", ToolRef: "t1",
		StartAttempt: &StartAttemptSpec{AttemptID: "att-pf", WorkerID: "fake-local-v1", LeaseID: "lease-pf"},
		Reservations: []ReservationRequest{
			{ReservationID: "r-pf-1", ResourceKind: ResourceTaskWallSeconds, Purpose: PurposeWorker, Amount: 50},
			{ReservationID: "r-pf-2", ResourceKind: ResourceOutputBytes, Purpose: PurposeWorker, Amount: 701},
		},
		EventID: "evt-pf", Actor: "ctrl", Now: now,
	}); !errors.Is(err, ErrBudgetExceeded) {
		t.Fatalf("expected ErrBudgetExceeded on partial multi-resource failure, got %v", err)
	}
	if resList, _ := s.ListReservations(ctx, "task-b4"); len(resList) != 0 {
		t.Fatalf("partial reservation was not rolled back: %+v", resList)
	}

	// Overflow and negative values rejected.
	if _, err := s.CommitIntent(ctx, IntentRequest{
		TaskID: "task-b4", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
		NextState: TaskStateRunning, OperationID: "op-neg", OperationType: "worker_step",
		PayloadDigest: "sha256:1", PolicyRevision: "pol-1", ToolRef: "t1",
		Reservations: []ReservationRequest{
			{ReservationID: "r-neg", ResourceKind: ResourceTaskWallSeconds, Purpose: PurposeWorker, Amount: -5},
		},
		EventID: "evt-neg", Actor: "ctrl", Now: now,
	}); !errors.Is(err, ErrInvalidBudgetAmount) {
		t.Fatalf("expected ErrInvalidBudgetAmount, got %v", err)
	}
	if _, err := s.CommitIntent(ctx, IntentRequest{
		TaskID: "task-b4", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
		NextState: TaskStateRunning, StartAttempt: testAttempt("overflow"), OperationID: "op-ovf", OperationType: "worker_step",
		PayloadDigest: "sha256:1", PolicyRevision: "pol-1", ToolRef: "t1",
		Reservations: []ReservationRequest{
			{ReservationID: "r-ovf", ResourceKind: ResourceTaskWallSeconds, Purpose: PurposeWorker, Amount: math.MaxInt64},
		},
		EventID: "evt-ovf", Actor: "ctrl", Now: now,
	}); !errors.Is(err, ErrBudgetExceeded) && !errors.Is(err, ErrBudgetOverflow) {
		t.Fatalf("expected budget exceeded/overflow, got %v", err)
	}

	// Amendment #4: Verification uses 20s from its 30s reserve.
	// Must NOT be double-counted against the worker's 70s allocation!
	t1, err := s.CommitIntent(ctx, IntentRequest{
		TaskID: "task-b4", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
		NextState: TaskStateInspecting, StartAttempt: testAttempt("baseline"), OperationID: "op-verif-1", OperationType: "baseline_check",
		PayloadDigest: "sha256:v1", PolicyRevision: "pol-1", ToolRef: "inspector",
		Reservations: []ReservationRequest{
			{ReservationID: "rv-wall-1", ResourceKind: ResourceTaskWallSeconds, Purpose: PurposeVerification, Amount: 20},
			{ReservationID: "rv-out-1", ResourceKind: ResourceOutputBytes, Purpose: PurposeVerification, Amount: 200},
		},
		EventID: "evt-v1", Actor: "ctrl", Now: now,
	})
	if err != nil {
		t.Fatalf("verification reserve intent failed: %v", err)
	}
	c1, err := s.CommitCompletion(ctx, CompletionRequest{
		TaskID: "task-b4", ContractRevision: 1, OperationID: "op-verif-1",
		ExpectedState: TaskStateInspecting, ExpectedStateVersion: t1.StateVersion,
		NextState: TaskStateQueued, OutcomeClass: OutcomeSucceeded, AttemptFinalState: AttemptStateCompleted, ResultDigest: "sha256:vr1",
		UsageJSON: `{"task_wall_seconds":20,"output_bytes":200}`,
		Settlements: []UsageSettlement{
			{ResourceKind: ResourceTaskWallSeconds, Known: true, ActualAmount: 20, Provenance: "observed_inspector"},
			{ResourceKind: ResourceOutputBytes, Known: true, ActualAmount: 200, Provenance: "observed_inspector"},
		},
		EventID: "evt-vc1", Actor: "ctrl", Now: now,
	})
	if err != nil {
		t.Fatalf("verification completion failed: %v", err)
	}

	// Now worker reserves full 70s + 700 output bytes (multi-resource).
	// Because verification's 20s/200B came from verification_reserve, worker still has 70s/700B!
	t2, err := s.CommitIntent(ctx, IntentRequest{
		TaskID: "task-b4", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: c1.Task.StateVersion,
		NextState: TaskStateRunning, OperationID: "op-work-1", OperationType: "worker_attempt",
		PayloadDigest: "sha256:w1", PolicyRevision: "pol-1", ToolRef: "worker",
		StartAttempt: &StartAttemptSpec{AttemptID: "att-w1", WorkerID: "fake-local-v1", LeaseID: "lease-w1"},
		Reservations: []ReservationRequest{
			{ReservationID: "rw-wall-1", ResourceKind: ResourceTaskWallSeconds, Purpose: PurposeWorker, Amount: 70},
			{ReservationID: "rw-out-1", ResourceKind: ResourceOutputBytes, Purpose: PurposeWorker, Amount: 700},
			{ReservationID: "rw-tool-1", ResourceKind: ResourceToolCalls, Purpose: PurposeWorker, Amount: 20},
		},
		EventID: "evt-w1", Actor: "ctrl", Now: now,
	})
	if err != nil {
		t.Fatalf("worker full allocation after verification reserve should succeed, got %v", err)
	}

	// Amendment #3: Complete op-work-1 with UNKNOWN wall time (Known: false) and known output/tools.
	// Wall reservation (70) must move to HELD_AMBIGUOUS, NOT 0 and NOT released!
	c2, err := s.CommitCompletion(ctx, CompletionRequest{
		TaskID: "task-b4", ContractRevision: 1, OperationID: "op-work-1",
		ExpectedState: TaskStateRunning, ExpectedStateVersion: t2.StateVersion,
		NextState: TaskStateQueued, OutcomeClass: OutcomeAmbiguous, ResultDigest: "sha256:wr1",
		UsageJSON:         `{"task_wall_seconds":null,"output_bytes":500,"tool_calls":10,"provenance":"unknown_wall"}`,
		AttemptFinalState: AttemptStateInconclusive,
		Settlements: []UsageSettlement{
			{ResourceKind: ResourceTaskWallSeconds, Known: false, Provenance: "unknown_wall_clock"},
			{ResourceKind: ResourceOutputBytes, Known: true, ActualAmount: 500, Provenance: "observed_local"},
			{ResourceKind: ResourceToolCalls, Known: true, ActualAmount: 10, Provenance: "observed_local"},
		},
		EventID: "evt-wc1", Actor: "ctrl", Now: now,
	})
	if err != nil {
		t.Fatalf("unknown usage completion failed: %v", err)
	}
	if !c2.UnknownHeld || c2.Task.ExecutionGate != GateBlockedAmbiguous {
		t.Fatalf("expected UnknownHeld and BLOCKED_AMBIGUOUS, got %+v", c2)
	}

	// Reopen DB and verify consumed + held ambiguous capacity survived restart and worker change cannot reset it.
	if err := s.Close(); err != nil {
		t.Fatal(err)
	}
	sReopened, err := OpenOwned(ctx, dbPath, "budget-successor")
	if err != nil {
		t.Fatalf("reopen: %v", err)
	}
	defer sReopened.Close()

	wallAcct, err := sReopened.GetBudgetAccount(ctx, "task-b4", ResourceTaskWallSeconds)
	if err != nil {
		t.Fatal(err)
	}
	if wallAcct.VerificationConsumed != 20 || wallAcct.WorkerConsumed != 0 {
		t.Fatalf("unexpected wall account after reopen: %+v", wallAcct)
	}

	// Reconcile held wall reservation to 40s (within 70s), clearing ambiguity via trusted reconciliation.
	reconciled, err := sReopened.ReconcileBudgetReservation(ctx, ReconcileBudgetRequest{
		TaskID: "task-b4", ReservationID: "rw-wall-1", ActualAmount: 40,
		Provenance: "reconciled_host_audit", Actor: "operator-adam", EventID: "evt-rec-1", Now: now,
	})
	if err != nil || reconciled.WorkerConsumed != 40 {
		t.Fatalf("reconcile budget failed: %+v err=%v", reconciled, err)
	}

	// Amendment #3 overrun test on a fresh task: actual exceeds reserved -> persist outcome AND block further spending.
	pOver := makeParsedContract(t, "task-overrun", 1, nil)
	if _, err := sReopened.AdmitContract(ctx, pOver, "evt-ov-admit", now); err != nil {
		t.Fatal(err)
	}
	tOv, err := sReopened.CommitIntent(ctx, IntentRequest{
		TaskID: "task-overrun", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
		NextState: TaskStateRunning, OperationID: "op-ov-1", OperationType: "worker_step",
		PayloadDigest: "sha256:ov", PolicyRevision: "pol-1", ToolRef: "worker",
		StartAttempt: &StartAttemptSpec{AttemptID: "att-ov1", WorkerID: "alt-local-v2", LeaseID: "lease-ov1"},
		Reservations: []ReservationRequest{
			{ReservationID: "r-ov-wall", ResourceKind: ResourceTaskWallSeconds, Purpose: PurposeWorker, Amount: 50},
		},
		EventID: "evt-ov-int", Actor: "ctrl", Now: now,
	})
	if err != nil {
		t.Fatal(err)
	}
	cOv, err := sReopened.CommitCompletion(ctx, CompletionRequest{
		TaskID: "task-overrun", ContractRevision: 1, OperationID: "op-ov-1",
		ExpectedState: TaskStateRunning, ExpectedStateVersion: tOv.StateVersion,
		NextState: TaskStateQueued, OutcomeClass: OutcomeBudgetExhausted, ResultDigest: "sha256:ov-res",
		UsageJSON: `{"task_wall_seconds":85}`, AttemptFinalState: AttemptStateFailed,
		Settlements: []UsageSettlement{
			{ResourceKind: ResourceTaskWallSeconds, Known: true, ActualAmount: 85, Provenance: "observed_overrun"},
		},
		EventID: "evt-ov-comp", Actor: "ctrl", Now: now,
	})
	if err != nil {
		t.Fatalf("overrun completion must persist evidence, not fail: %v", err)
	}
	if !cOv.OverrunDetected || cOv.Task.State != TaskStateBlocked || cOv.Task.ExecutionGate != GateBlockedBudgetOverrun {
		t.Fatalf("expected overrun blocked task, got %+v", cOv)
	}
	ovAcct, _ := sReopened.GetBudgetAccount(ctx, "task-overrun", ResourceTaskWallSeconds)
	if !ovAcct.OverrunBlocked || ovAcct.WorkerConsumed != 85 {
		t.Fatalf("expected overrun_blocked=true and worker_consumed=85, got %+v", ovAcct)
	}
	// Further spending must be blocked.
	if _, err := sReopened.CommitIntent(ctx, IntentRequest{
		TaskID: "task-overrun", ContractRevision: 1, ExpectedState: TaskStateBlocked, ExpectedStateVersion: cOv.Task.StateVersion,
		NextState: TaskStateRunning, OperationID: "op-ov-2", OperationType: "worker_step",
		PayloadDigest: "sha256:ov2", PolicyRevision: "pol-1", ToolRef: "worker",
		Reservations: []ReservationRequest{
			{ReservationID: "r-ov-wall-2", ResourceKind: ResourceTaskWallSeconds, Purpose: PurposeWorker, Amount: 1},
		},
		EventID: "evt-ov-int2", Actor: "ctrl", Now: now,
	}); !errors.Is(err, ErrGateBlocked) && !errors.Is(err, ErrBudgetBlocked) {
		t.Fatalf("expected further spending blocked after overrun, got %v", err)
	}
}

func TestB5ImmutableOperationsAndIdentityIntegrity(t *testing.T) {
	ctx := context.Background()
	s, dbPath := openTempStore(t)
	now := time.Date(2026, 12, 8, 21, 0, 0, 0, time.UTC)

	p1 := makeParsedContract(t, "task-b5-a", 1, nil)
	p2 := makeParsedContract(t, "task-b5-b", 1, nil)
	if _, err := s.AdmitContract(ctx, p1, "evt-a0", now); err != nil {
		t.Fatal(err)
	}
	if _, err := s.AdmitContract(ctx, p2, "evt-b0", now); err != nil {
		t.Fatal(err)
	}

	t1, err := s.CommitIntent(ctx, IntentRequest{
		TaskID: "task-b5-a", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
		NextState: TaskStateRunning, OperationID: "op-b5-1", OperationType: "worker_step",
		PayloadDigest: "sha256:p1", PolicyRevision: "pol-1", ToolRef: "worker",
		StartAttempt: &StartAttemptSpec{AttemptID: "att-b5-a1", WorkerID: "fake-local-v1", LeaseID: "lease-b5-a1"},
		Reservations: []ReservationRequest{
			{ReservationID: "res-b5-1", ResourceKind: ResourceTaskWallSeconds, Purpose: PurposeWorker, Amount: 10},
		},
		EventID: "evt-b5-i1", Actor: "ctrl", Now: now,
	})
	if err != nil {
		t.Fatal(err)
	}

	// Cross-task completion must be rejected (Amendment #5).
	if _, err := s.CommitCompletion(ctx, CompletionRequest{
		TaskID: "task-b5-b", ContractRevision: 1, OperationID: "op-b5-1",
		NextState: TaskStateQueued, OutcomeClass: OutcomeSucceeded, ResultDigest: "sha256:r1",
		UsageJSON: `{"task_wall_seconds":5}`,
		EventID:   "evt-cross", Actor: "ctrl", Now: now,
	}); !errors.Is(err, ErrIdentityMismatch) {
		t.Fatalf("expected ErrIdentityMismatch on cross-task completion, got %v", err)
	}

	// Cross-task artifact reference with attempt from task-a bound to task-b must fail.
	if err := s.RecordArtifactRef(ctx, ArtifactRefRecord{
		ArtifactID: "art-cross", TaskID: "task-b5-b", ContractRevision: 1, AttemptID: "att-b5-a1",
		Kind: "patch", Digest: "sha256:1", VerificationStatus: ArtifactUnverified, SizeBytes: 10,
	}); !errors.Is(err, ErrIdentityMismatch) {
		t.Fatalf("expected ErrIdentityMismatch on cross-task artifact, got %v", err)
	}

	// Commit completion once.
	compReq := CompletionRequest{
		TaskID: "task-b5-a", ContractRevision: 1, OperationID: "op-b5-1",
		ExpectedState: TaskStateRunning, ExpectedStateVersion: t1.StateVersion,
		NextState: TaskStateQueued, OutcomeClass: OutcomeSucceeded, ResultDigest: "sha256:r1",
		UsageJSON: `{"task_wall_seconds":5}`, AttemptFinalState: AttemptStateCompleted,
		Settlements: []UsageSettlement{{ResourceKind: ResourceTaskWallSeconds, Known: true, ActualAmount: 5, Provenance: "observed_local"}},
		EventID:     "evt-b5-c1", Actor: "ctrl", Now: now,
	}
	c1, err := s.CommitCompletion(ctx, compReq)
	if err != nil || c1.AlreadyCompleted {
		t.Fatalf("first completion failed: %+v err=%v", c1, err)
	}

	// Duplicate identical completion is idempotent: single charge (5), single completion event.
	compReq.EventID = "evt-b5-c1-replay"
	c2, err := s.CommitCompletion(ctx, compReq)
	if err != nil || !c2.AlreadyCompleted {
		t.Fatalf("duplicate identical completion should be idempotent, got %+v err=%v", c2, err)
	}
	acct, _ := s.GetBudgetAccount(ctx, "task-b5-a", ResourceTaskWallSeconds)
	if acct.WorkerConsumed != 5 {
		t.Fatalf("double charge occurred on replay: worker_consumed=%d", acct.WorkerConsumed)
	}
	events, _ := s.ListEvents(ctx, "task-b5-a")
	if len(events) != 3 { // admit + intent + 1 completion
		t.Fatalf("expected exactly 3 events, got %d", len(events))
	}

	// Conflicting completion under same operation_id rejected.
	conflictReq := compReq
	conflictReq.ResultDigest = "sha256:DIFFERENT"
	conflictReq.EventID = "evt-b5-conflict"
	if _, err := s.CommitCompletion(ctx, conflictReq); !errors.Is(err, ErrCompletionConflict) {
		t.Fatalf("expected ErrCompletionConflict, got %v", err)
	}

	// Verify SQLite triggers enforce immutability even via direct raw SQL.
	rawDB, err := sql.Open("sqlite", buildDSN(dbPath))
	if err != nil {
		t.Fatal(err)
	}
	defer rawDB.Close()
	for _, stmt := range []string{
		`UPDATE contract_revisions SET title = 'hacked'`,
		`DELETE FROM contract_revisions`,
		`UPDATE operation_intents SET tool_ref = 'hacked'`,
		`DELETE FROM operation_intents`,
		`UPDATE operation_completions SET outcome_class = 'FAILED'`,
		`DELETE FROM operation_completions`,
		`UPDATE events SET event_type = 'hacked'`,
		`DELETE FROM events`,
	} {
		if _, err := rawDB.ExecContext(ctx, stmt); err == nil {
			t.Fatalf("expected immutability trigger to reject: %s", stmt)
		}
	}
}

func TestB8PersistenceFailuresOwnershipAndLockTimeout(t *testing.T) {
	ctx := context.Background()
	now := time.Date(2026, 12, 8, 21, 0, 0, 0, time.UTC)

	// 1. In-memory DB rejected (fail closed).
	if _, err := Open(ctx, ":memory:"); err == nil {
		t.Fatalf("expected :memory: to fail closed")
	}

	// 2. Newer/unsupported schema version fails closed.
	t.Run("unsupported_schema_version", func(t *testing.T) {
		dbPath := filepath.Join(t.TempDir(), "future.db")
		s, err := OpenOwned(ctx, dbPath, "future-fixture")
		if err != nil {
			t.Fatal(err)
		}
		if _, err := s.db.ExecContext(ctx, `INSERT INTO schema_migrations (version, applied_at) VALUES (99, '2026-12-08T00:00:00Z')`); err != nil {
			t.Fatal(err)
		}
		_ = s.Close()

		if _, err := Open(ctx, dbPath); err == nil || !strings.Contains(err.Error(), "unsupported schema version") {
			t.Fatalf("expected unsupported schema version error, got %v", err)
		}
	})

	// 3. Independent connection holding BEGIN IMMEDIATE triggers bounded busy_timeout.
	t.Run("bounded_busy_timeout", func(t *testing.T) {
		s, dbPath := openTempStore(t)
		p := makeParsedContract(t, "task-lock", 1, nil)
		if _, err := s.AdmitContract(ctx, p, "evt-0", now); err != nil {
			t.Fatal(err)
		}

		blockerDB, err := sql.Open("sqlite", buildDSN(dbPath))
		if err != nil {
			t.Fatal(err)
		}
		defer blockerDB.Close()
		blockerConn, err := blockerDB.Conn(ctx)
		if err != nil {
			t.Fatal(err)
		}
		defer blockerConn.Close()
		if _, err := blockerConn.ExecContext(ctx, "BEGIN IMMEDIATE"); err != nil {
			t.Fatal(err)
		}
		defer blockerConn.ExecContext(ctx, "ROLLBACK")

		start := time.Now()
		p2 := makeParsedContract(t, "task-lock-2", 1, nil)
		_, err = s.AdmitContract(ctx, p2, "evt-1", now)
		elapsed := time.Since(start)
		if err == nil {
			t.Fatalf("expected busy timeout error while another connection holds write lock")
		}
		if elapsed < 800*time.Millisecond || elapsed > 5*time.Second {
			t.Fatalf("busy timeout out of bounded range (want ~1s): elapsed=%v err=%v", elapsed, err)
		}
	})

	// 4. Exclusive ownership and independent observer boundaries.
	t.Run("exclusive_ownership_and_independent_handle_safety", func(t *testing.T) {
		s, dbPath := openTempStore(t)
		p := makeParsedContract(t, "task-own", 1, nil)
		if _, err := s.AdmitContract(ctx, p, "evt-own-0", now); err != nil {
			t.Fatal(err)
		}
		// The fixture store is controller 1 and retains its explicit lease.
		lease1 := s.Lease()
		if lease1 == nil || !lease1.Active(dbPath) {
			t.Fatal("fixture owner has no active lease")
		}

		if _, err := s.CommitIntent(ctx, IntentRequest{
			TaskID: "task-own", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
			NextState: TaskStateRunning, OperationID: "op-own-1", OperationType: "worker_step",
			PayloadDigest: "sha256:own", PolicyRevision: "pol-1", ToolRef: "worker",
			StartAttempt: &StartAttemptSpec{AttemptID: "att-own-1", WorkerID: "fake-local-v1", LeaseID: "lease-own-1"},
			EventID:      "evt-own-1", Actor: "controller-1", Now: now,
		}); err != nil {
			t.Fatal(err)
		}

		// Second controller cannot acquire ownership while controller-1 is alive.
		if _, err := OpenOwned(ctx, dbPath, "controller-2"); !errors.Is(err, ErrControllerOwned) {
			t.Fatalf("expected ErrControllerOwned, got %v", err)
		}

		// Opening an independent handle for inspection/testing MUST NOT trigger recovery.
		observer, err := Open(ctx, dbPath)
		if err != nil {
			t.Fatalf("observer Open: %v", err)
		}
		defer observer.Close()

		// Observer attempting recovery without ownership fails closed.
		if _, err := observer.ReconcileInterrupted(ctx, nil, now); !errors.Is(err, ErrOwnershipRequired) {
			t.Fatalf("expected ErrOwnershipRequired, got %v", err)
		}

		// Verify controller-1's live task is completely untouched (still RUNNING).
		liveTask, err := observer.GetTask(ctx, "task-own")
		if err != nil || liveTask.State != TaskStateRunning {
			t.Fatalf("live controller work was disturbed by independent open: %+v err=%v", liveTask, err)
		}
		// Observer handle opened while owner holds lock is fenced to read-only.
		if !observer.IsReadOnly() {
			t.Fatalf("expected observer opened during live ownership to be read-only")
		}
		if _, err := observer.AdmitContract(ctx, makeParsedContract(t, "task-obs-mut", 1, nil), "evt-obs", now); !errors.Is(err, ErrOwnershipRequired) {
			t.Fatalf("expected ErrOwnershipRequired on observer mutation, got %v", err)
		}
	})
}

func TestRegressionAllReviewFindings(t *testing.T) {
	ctx := context.Background()
	now := time.Date(2026, 12, 8, 22, 0, 0, 0, time.UTC)

	t.Run("late_completion_preserves_evidence_and_usage_without_overwriting_state", func(t *testing.T) {
		s, dbPath := openTempStore(t)
		p := makeParsedContract(t, "task-late", 1, nil)
		if _, err := s.AdmitContract(ctx, p, "evt-admit", now); err != nil {
			t.Fatal(err)
		}
		lease := s.Lease()

		if _, err := s.CommitIntent(ctx, IntentRequest{
			TaskID: "task-late", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
			NextState: TaskStateRunning, OperationID: "op-late", OperationType: "worker_step",
			PayloadDigest: "sha256:p", PolicyRevision: "pol-1", ToolRef: "worker",
			StartAttempt: &StartAttemptSpec{AttemptID: "att-late", WorkerID: "fake-local-v1", LeaseID: "lease-late"},
			Reservations: []ReservationRequest{{ReservationID: "r-late", ResourceKind: ResourceTaskWallSeconds, Purpose: PurposeWorker, Amount: 10}},
			EventID:      "evt-int", Actor: "ctrl", Now: now,
		}); err != nil {
			t.Fatal(err)
		}
		if err := s.Close(); err != nil {
			t.Fatal(err)
		}
		s, err := OpenOwned(ctx, dbPath, "owner-successor")
		if err != nil {
			t.Fatalf("open recovery successor: %v", err)
		}
		t.Cleanup(func() { _ = s.Close() })
		lease = s.Lease()
		if _, err := s.ReconcileInterrupted(ctx, lease, now); err != nil {
			t.Fatal(err)
		}

		// CommitCompletion on recovered operation must fail closed.
		if _, err := s.CommitCompletion(ctx, CompletionRequest{
			TaskID: "task-late", ContractRevision: 1, OperationID: "op-late",
			NextState: TaskStateQueued, OutcomeClass: OutcomeSucceeded,
			Settlements: []UsageSettlement{{ResourceKind: ResourceTaskWallSeconds, Known: true, ActualAmount: 7, Provenance: "late"}},
			EventID:     "evt-bad-comp", Actor: "ctrl", Now: now,
		}); err == nil {
			t.Fatalf("expected CommitCompletion to reject recovered/stale operation")
		}

		// RecordLateCompletion preserves evidence and charges 7s once without changing BLOCKED state.
		lateReq := CompletionRequest{
			TaskID: "task-late", ContractRevision: 1, OperationID: "op-late",
			OutcomeClass: OutcomeSucceeded, ResultDigest: "sha256:late-res", UsageJSON: `{"task_wall_seconds":7}`,
			Settlements: []UsageSettlement{{ResourceKind: ResourceTaskWallSeconds, Known: true, ActualAmount: 7, Provenance: "late"}},
			EventID:     "evt-late-1", Actor: "ctrl", Now: now,
		}
		res, err := s.RecordLateCompletion(ctx, lateReq)
		if err != nil || res.Task.State != TaskStateBlocked {
			t.Fatalf("RecordLateCompletion failed or altered state: %+v err=%v", res, err)
		}
		acct, _ := s.GetBudgetAccount(ctx, "task-late", ResourceTaskWallSeconds)
		if acct.WorkerConsumed != 7 {
			t.Fatalf("expected late usage 7 charged once, got %d", acct.WorkerConsumed)
		}

		// Replay of identical late completion is idempotent; conflicting settlement rejected.
		lateReq.EventID = "evt-late-replay"
		res2, err := s.RecordLateCompletion(ctx, lateReq)
		if err != nil || !res2.AlreadyCompleted {
			t.Fatalf("expected idempotent late replay, got %+v err=%v", res2, err)
		}
		acct2, _ := s.GetBudgetAccount(ctx, "task-late", ResourceTaskWallSeconds)
		if acct2.WorkerConsumed != 7 {
			t.Fatalf("double charge on late replay: %d", acct2.WorkerConsumed)
		}
		lateReq.Settlements[0].ActualAmount = 9
		lateReq.EventID = "evt-late-conflict"
		if _, err := s.RecordLateCompletion(ctx, lateReq); !errors.Is(err, ErrCompletionConflict) {
			t.Fatalf("expected ErrCompletionConflict on conflicting late replay, got %v", err)
		}
	})

	t.Run("storage_blocks_direct_intent_to_awaiting_review", func(t *testing.T) {
		s, _ := openTempStore(t)
		p := makeParsedContract(t, "task-revgate", 1, nil)
		if _, err := s.AdmitContract(ctx, p, "evt-admit", now); err != nil {
			t.Fatal(err)
		}
		insp, err := s.CommitIntent(ctx, IntentRequest{
			TaskID: "task-revgate", ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
			NextState: TaskStateInspecting, StartAttempt: testAttempt("op-i1"), OperationID: "op-i1", OperationType: "inspection",
			PayloadDigest: "sha256:i1", PolicyRevision: "pol-1", ToolRef: "inspector",
			EventID: "evt-i1", Actor: "ctrl", Now: now,
		})
		if err != nil {
			t.Fatal(err)
		}
		if _, err := s.CommitIntent(ctx, IntentRequest{
			TaskID: "task-revgate", ContractRevision: 1, ExpectedState: TaskStateInspecting, ExpectedStateVersion: insp.StateVersion,
			NextState: TaskStateAwaitingReview, OperationID: "op-i2", OperationType: "inspection",
			PayloadDigest: "sha256:i2", PolicyRevision: "pol-1", ToolRef: "inspector",
			EventID: "evt-i2", Actor: "ctrl", Now: now,
		}); !errors.Is(err, ErrInvalidTransition) {
			t.Fatalf("expected ErrInvalidTransition on direct intent to AWAITING_REVIEW, got %v", err)
		}
	})
}
