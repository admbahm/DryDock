package controller

import (
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"testing"
	"time"

	"drydock/internal/storage"
)

// TestB6CrashRecoverySubprocessHelper is executed only as a trusted test-binary
// subprocess by TestB6CrashRecoveryScenarios to simulate abrupt process death
// (os.Exit(99)) at exact transactional boundaries. It is NOT an engineering
// worker and receives no task execution capability.
func TestB6CrashRecoverySubprocessHelper(t *testing.T) {
	scenario := os.Getenv("DRYDOCK_CRASH_SCENARIO")
	dbPath := os.Getenv("DRYDOCK_CRASH_DB")
	if scenario == "" || dbPath == "" {
		return
	}

	ctx := context.Background()
	now := time.Date(2026, 12, 8, 21, 30, 0, 0, time.UTC)
	ctrl, err := Open(ctx, dbPath, "crash-helper", testResolver{})
	if err != nil {
		t.Fatalf("helper Open: %v", err)
	}
	ctrl.SetClock(func() time.Time { return now })

	switch scenario {
	case "before_intent_commit":
		ctrl.Store().SetFaultHook(func(point string) error {
			if point == "before_commit" {
				os.Exit(99)
			}
			return nil
		})
		_, _ = ctrl.CommitSeededIntent(ctx, storage.IntentRequest{
			TaskID: "task-crash", ContractRevision: 1,
			ExpectedState: storage.TaskStateQueued, ExpectedStateVersion: 1,
			NextState: storage.TaskStateRunning, OperationID: "op-c1", OperationType: "worker_step",
			PayloadDigest: "sha256:1", PolicyRevision: "pol-1", ToolRef: "worker",
			StartAttempt: &storage.StartAttemptSpec{AttemptID: "att-c1", WorkerID: "fake-local-v1", LeaseID: "lease-c1"},
			Reservations: []storage.ReservationRequest{
				{ReservationID: "r-c1", ResourceKind: storage.ResourceTaskWallSeconds, Purpose: storage.PurposeWorker, Amount: 25},
			},
			EventID: "evt-c1", Actor: "crash-helper",
		})
		os.Exit(1)

	case "after_intent_before_completion":
		if _, err := ctrl.CommitSeededIntent(ctx, storage.IntentRequest{
			TaskID: "task-crash", ContractRevision: 1,
			ExpectedState: storage.TaskStateQueued, ExpectedStateVersion: 1,
			NextState: storage.TaskStateRunning, OperationID: "op-c2", OperationType: "worker_step",
			PayloadDigest: "sha256:2", PolicyRevision: "pol-1", ToolRef: "worker",
			StartAttempt: &storage.StartAttemptSpec{AttemptID: "att-c2", WorkerID: "fake-local-v1", LeaseID: "lease-c2"},
			Reservations: []storage.ReservationRequest{
				{ReservationID: "r-c2", ResourceKind: storage.ResourceTaskWallSeconds, Purpose: storage.PurposeWorker, Amount: 25},
			},
			EventID: "evt-c2", Actor: "crash-helper",
		}); err != nil {
			t.Fatalf("intent commit failed: %v", err)
		}
		// Abrupt process death after intent commit, before completion.
		os.Exit(99)

	case "during_completion_before_commit":
		task, err := ctrl.CommitSeededIntent(ctx, storage.IntentRequest{
			TaskID: "task-crash", ContractRevision: 1,
			ExpectedState: storage.TaskStateQueued, ExpectedStateVersion: 1,
			NextState: storage.TaskStateRunning, OperationID: "op-c3", OperationType: "worker_step",
			PayloadDigest: "sha256:3", PolicyRevision: "pol-1", ToolRef: "worker",
			StartAttempt: &storage.StartAttemptSpec{AttemptID: "att-c3", WorkerID: "fake-local-v1", LeaseID: "lease-c3"},
			Reservations: []storage.ReservationRequest{
				{ReservationID: "r-c3", ResourceKind: storage.ResourceTaskWallSeconds, Purpose: storage.PurposeWorker, Amount: 25},
			},
			EventID: "evt-c3", Actor: "crash-helper",
		})
		if err != nil {
			t.Fatalf("intent commit failed: %v", err)
		}
		ctrl.Store().SetFaultHook(func(point string) error {
			if point == "after_budget_settle" {
				os.Exit(99)
			}
			return nil
		})
		_, _ = ctrl.CommitSeededCompletion(ctx, storage.CompletionRequest{
			TaskID: "task-crash", ContractRevision: 1, OperationID: "op-c3",
			ExpectedState: storage.TaskStateRunning, ExpectedStateVersion: task.StateVersion,
			NextState: storage.TaskStateQueued, OutcomeClass: storage.OutcomeSucceeded,
			ResultDigest: "sha256:res3", UsageJSON: `{"task_wall_seconds":12}`,
			AttemptFinalState: storage.AttemptStateCompleted,
			Settlements: []storage.UsageSettlement{
				{ResourceKind: storage.ResourceTaskWallSeconds, Known: true, ActualAmount: 12, Provenance: "observed"},
			},
			EventID: "evt-comp3", Actor: "crash-helper",
		})
		os.Exit(1)

	case "after_completion_commit":
		task, err := ctrl.CommitSeededIntent(ctx, storage.IntentRequest{
			TaskID: "task-crash", ContractRevision: 1,
			ExpectedState: storage.TaskStateQueued, ExpectedStateVersion: 1,
			NextState: storage.TaskStateRunning, OperationID: "op-c4", OperationType: "worker_step",
			PayloadDigest: "sha256:4", PolicyRevision: "pol-1", ToolRef: "worker",
			StartAttempt: &storage.StartAttemptSpec{AttemptID: "att-c4", WorkerID: "fake-local-v1", LeaseID: "lease-c4"},
			Reservations: []storage.ReservationRequest{
				{ReservationID: "r-c4", ResourceKind: storage.ResourceTaskWallSeconds, Purpose: storage.PurposeWorker, Amount: 25},
			},
			EventID: "evt-c4", Actor: "crash-helper",
		})
		if err != nil {
			t.Fatalf("intent commit failed: %v", err)
		}
		if _, err := ctrl.CommitSeededCompletion(ctx, storage.CompletionRequest{
			TaskID: "task-crash", ContractRevision: 1, OperationID: "op-c4",
			ExpectedState: storage.TaskStateRunning, ExpectedStateVersion: task.StateVersion,
			NextState: storage.TaskStateQueued, OutcomeClass: storage.OutcomeSucceeded,
			ResultDigest: "sha256:res4", UsageJSON: `{"task_wall_seconds":12}`,
			AttemptFinalState: storage.AttemptStateCompleted,
			Settlements: []storage.UsageSettlement{
				{ResourceKind: storage.ResourceTaskWallSeconds, Known: true, ActualAmount: 12, Provenance: "observed"},
			},
			EventID: "evt-comp4", Actor: "crash-helper",
		}); err != nil {
			t.Fatalf("completion commit failed: %v", err)
		}
		// Abrupt process death immediately after completion commit.
		os.Exit(99)
	}
}

func runCrashHelper(t *testing.T, scenario, dbPath string) {
	t.Helper()
	cmd := exec.Command(os.Args[0], "-test.run=^TestB6CrashRecoverySubprocessHelper$")
	cmd.Env = append(os.Environ(),
		"DRYDOCK_CRASH_SCENARIO="+scenario,
		"DRYDOCK_CRASH_DB="+dbPath,
	)
	out, err := cmd.CombinedOutput()
	var exitErr *exec.ExitError
	if err == nil || !errorsAsExitCode(err, &exitErr, 99) {
		t.Fatalf("scenario %s: expected abrupt exit code 99, got err=%v output=%s", scenario, err, string(out))
	}
}

func errorsAsExitCode(err error, target **exec.ExitError, want int) bool {
	if ee, ok := err.(*exec.ExitError); ok {
		*target = ee
		return ee.ExitCode() == want
	}
	return false
}

func seedCrashDB(t *testing.T) string {
	t.Helper()
	ctx := context.Background()
	dbPath := filepath.Join(t.TempDir(), "crash.db")
	ctrl, err := Open(ctx, dbPath, "seeder", testResolver{})
	if err != nil {
		t.Fatalf("seed Open: %v", err)
	}
	if _, err := ctrl.AdmitContractJSON(ctx, sampleContractJSON(t, "task-crash", 1, nil), "evt-seed"); err != nil {
		t.Fatalf("seed admit: %v", err)
	}
	if err := ctrl.Close(); err != nil {
		t.Fatalf("seed Close: %v", err)
	}
	return dbPath
}

// TestB6CrashRecoveryScenarios exercises process-crash recovery across all four
// transactional boundaries. Note: process-crash testing verifies SQLite WAL
// rollback/durability across OS process termination, not power-loss durability.
func TestB6CrashRecoveryScenarios(t *testing.T) {
	ctx := context.Background()

	t.Run("before_intent_commit", func(t *testing.T) {
		dbPath := seedCrashDB(t)
		runCrashHelper(t, "before_intent_commit", dbPath)

		ctrl, err := Open(ctx, dbPath, "recover-1", testResolver{})
		if err != nil {
			t.Fatalf("reopen after crash: %v", err)
		}
		defer ctrl.Close()

		report, err := ctrl.Reconcile(ctx)
		if err != nil {
			t.Fatalf("Reconcile: %v", err)
		}
		if len(report.InterruptedTasks) != 0 || len(report.HeldReservations) != 0 {
			t.Fatalf("expected clean state after pre-commit crash, got %+v", report)
		}
		task, _ := ctrl.Store().GetTask(ctx, "task-crash")
		if task.State != storage.TaskStateQueued || task.StateVersion != 1 {
			t.Fatalf("expected QUEUED v1, got %+v", task)
		}
		if err := ctrl.Store().CheckIntegrity(ctx); err != nil {
			t.Fatalf("integrity check failed: %v", err)
		}
	})

	t.Run("after_intent_before_completion", func(t *testing.T) {
		dbPath := seedCrashDB(t)
		runCrashHelper(t, "after_intent_before_completion", dbPath)

		ctrl, err := Open(ctx, dbPath, "recover-2", testResolver{})
		if err != nil {
			t.Fatalf("reopen after crash: %v", err)
		}
		defer ctrl.Close()

		report, err := ctrl.Reconcile(ctx)
		if err != nil {
			t.Fatalf("Reconcile: %v", err)
		}
		if len(report.InterruptedTasks) != 1 || len(report.InconclusiveAttempts) != 1 || len(report.HeldReservations) != 2 {
			t.Fatalf("expected 1 interrupted task, 1 inconclusive attempt, 2 held reservations (wall + attempt), got %+v", report)
		}

		task, _ := ctrl.Store().GetTask(ctx, "task-crash")
		if task.State != storage.TaskStateBlocked || !task.CleanupRequired || task.ExecutionGate != storage.GateBlockedCleanup {
			t.Fatalf("expected BLOCKED with cleanup_required, got %+v", task)
		}

		// Explicit resume before cleanup reconciliation must fail closed.
		if _, err := ctrl.ExplicitResume(ctx, storage.ResumeRequest{
			TaskID: "task-crash", ContractRevision: 1, ExpectedStateVersion: task.StateVersion,
			Actor: "operator-adam", EventID: "evt-resume-early", Reason: "premature",
		}); err == nil {
			t.Fatalf("expected ExplicitResume to fail while cleanup_required=true")
		}

		// Record trusted cleanup reconciliation; resume MUST STILL fail while op-c2 and its HELD_AMBIGUOUS reservations remain unreconciled.
		reconciled, err := ctrl.RecordCleanupReconciliation(ctx, storage.CleanupReconciliationRequest{
			TaskID: "task-crash", ContractRevision: 1, EvidenceRef: "cleanup-manifest:sha256:999",
			Actor: "operator-adam", EventID: "evt-clean",
		})
		if err != nil || reconciled.CleanupRequired || reconciled.ExecutionGate != storage.GateBlockedAmbiguous {
			t.Fatalf("cleanup reconciliation should keep BLOCKED_AMBIGUOUS until op-c2 reconciled: %+v err=%v", reconciled, err)
		}
		if _, err := ctrl.ExplicitResume(ctx, storage.ResumeRequest{
			TaskID: "task-crash", ContractRevision: 1, ExpectedStateVersion: reconciled.StateVersion,
			Actor: "operator-adam", EventID: "evt-resume-still-ambiguous", Reason: "ambiguous",
		}); err == nil {
			t.Fatalf("expected ExplicitResume to fail while unfinished op and HELD_AMBIGUOUS reservations exist")
		}

		// Reconcile the interrupted operation via RecordLateCompletion (without overwriting BLOCKED state).
		late, err := ctrl.RecordLateCompletion(ctx, storage.CompletionRequest{
			TaskID: "task-crash", ContractRevision: 1, OperationID: "op-c2",
			OutcomeClass: storage.OutcomeInconclusive, ResultDigest: "sha256:reconciled-c2",
			UsageJSON: `{"task_wall_seconds":10}`,
			Settlements: []storage.UsageSettlement{
				{ResourceKind: storage.ResourceTaskWallSeconds, Known: true, ActualAmount: 10, Provenance: "reconciled_audit"},
			},
			EventID: "evt-late-c2", Actor: "operator-adam",
		})
		if err != nil || late.Task.State != storage.TaskStateBlocked {
			t.Fatalf("RecordLateCompletion should settle usage without unblocking task: %+v err=%v", late, err)
		}

		// Now explicit resume succeeds -> QUEUED (still non-dispatchable).
		resumed, err := ctrl.ExplicitResume(ctx, storage.ResumeRequest{
			TaskID: "task-crash", ContractRevision: 1, ExpectedStateVersion: late.Task.StateVersion,
			Actor: "operator-adam", EventID: "evt-resume", Reason: "cleanup and ambiguity verified",
		})
		if err != nil || resumed.State != storage.TaskStateQueued || resumed.ExecutionGate != storage.GateBlockedUnqualified {
			t.Fatalf("explicit resume failed: %+v err=%v", resumed, err)
		}

		// Reconciled wall budget charge (10) and attempt count (1) are preserved.
		acctWall, _ := ctrl.Store().GetBudgetAccount(ctx, "task-crash", storage.ResourceTaskWallSeconds)
		acctAtt, _ := ctrl.Store().GetBudgetAccount(ctx, "task-crash", storage.ResourceLocalAttempts)
		if acctWall.WorkerConsumed != 10 || acctAtt.WorkerConsumed != 1 {
			t.Fatalf("expected wall=10 and attempts=1 after reconciliation, got wall=%d attempts=%d", acctWall.WorkerConsumed, acctAtt.WorkerConsumed)
		}
		if err := ctrl.Store().CheckIntegrity(ctx); err != nil {
			t.Fatalf("integrity check failed: %v", err)
		}
	})

	t.Run("during_completion_before_commit", func(t *testing.T) {
		dbPath := seedCrashDB(t)
		runCrashHelper(t, "during_completion_before_commit", dbPath)

		ctrl, err := Open(ctx, dbPath, "recover-3", testResolver{})
		if err != nil {
			t.Fatalf("reopen after crash: %v", err)
		}
		defer ctrl.Close()

		// Uncommitted completion rolled back; recovery treats the still-running op as ambiguous/blocked.
		report, err := ctrl.Reconcile(ctx)
		if err != nil {
			t.Fatalf("Reconcile: %v", err)
		}
		if len(report.InterruptedTasks) != 1 || len(report.HeldReservations) != 2 {
			t.Fatalf("expected interrupted task and 2 held reservations (wall + attempt), got %+v", report)
		}
		acct, _ := ctrl.Store().GetBudgetAccount(ctx, "task-crash", storage.ResourceTaskWallSeconds)
		if acct.WorkerConsumed != 0 {
			t.Fatalf("uncommitted completion mutated worker_consumed: %+v", acct)
		}
		if err := ctrl.Store().CheckIntegrity(ctx); err != nil {
			t.Fatalf("integrity check failed: %v", err)
		}
	})

	t.Run("after_completion_commit", func(t *testing.T) {
		dbPath := seedCrashDB(t)
		runCrashHelper(t, "after_completion_commit", dbPath)

		ctrl, err := Open(ctx, dbPath, "recover-4", testResolver{})
		if err != nil {
			t.Fatalf("reopen after crash: %v", err)
		}
		defer ctrl.Close()

		report, err := ctrl.Reconcile(ctx)
		if err != nil {
			t.Fatalf("Reconcile: %v", err)
		}
		if len(report.InterruptedTasks) != 0 || len(report.HeldReservations) != 0 {
			t.Fatalf("committed completion should not be treated as interrupted, got %+v", report)
		}
		acct, _ := ctrl.Store().GetBudgetAccount(ctx, "task-crash", storage.ResourceTaskWallSeconds)
		if acct.WorkerConsumed != 12 {
			t.Fatalf("committed budget charge lost: got %d want 12", acct.WorkerConsumed)
		}

		// Replaying identical completion after crash recovery is idempotent (no double charge).
		replay, err := ctrl.CommitSeededCompletion(ctx, storage.CompletionRequest{
			TaskID: "task-crash", ContractRevision: 1, OperationID: "op-c4",
			NextState: storage.TaskStateQueued, OutcomeClass: storage.OutcomeSucceeded,
			ResultDigest: "sha256:res4", UsageJSON: `{"task_wall_seconds":12}`,
			Settlements: []storage.UsageSettlement{
				{ResourceKind: storage.ResourceTaskWallSeconds, Known: true, ActualAmount: 12, Provenance: "observed"},
			},
			EventID: "evt-replay-c4", Actor: "recover-4",
		})
		if err != nil || !replay.AlreadyCompleted {
			t.Fatalf("expected idempotent replay after crash, got %+v err=%v", replay, err)
		}
		acct2, _ := ctrl.Store().GetBudgetAccount(ctx, "task-crash", storage.ResourceTaskWallSeconds)
		if acct2.WorkerConsumed != 12 {
			t.Fatalf("double charge after crash replay: got %d want 12", acct2.WorkerConsumed)
		}
		if err := ctrl.Store().CheckIntegrity(ctx); err != nil {
			t.Fatalf("integrity check failed: %v", err)
		}
	})
}
