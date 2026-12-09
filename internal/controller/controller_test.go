package controller

import (
	"context"
	"encoding/json"
	"errors"
	"path/filepath"
	"testing"
	"time"

	"drydock/internal/contract"
	"drydock/internal/storage"
)

type testResolver struct{}

func (testResolver) ResolveRepositoryCommit(string, string) error    { return nil }
func (testResolver) ResolveVerificationProfile(string, string) error { return nil }
func (testResolver) ResolveSandboxProfile(string, string) error      { return nil }
func (testResolver) ResolveWorker(string) error                      { return nil }
func (testResolver) ResolveInputArtifact(string) error               { return nil }

func sampleContractJSON(t *testing.T, taskID string, rev int64, mutate func(*contract.Contract)) []byte {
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
			AllowedPaths:   []string{"src/timeouts.py", "tests/test_timeouts.py"},
			ForbiddenPaths: []string{"protected/checks"},
		},
		Deliverables: contract.DeliverablesSpec{
			ArtifactTypes:   []string{"patch", "summary"},
			MaxChangedFiles: 2,
			MaxDiffBytes:    20480,
		},
		Acceptance: contract.AcceptanceSpec{
			Criteria: []contract.Criterion{{ID: "C1", Description: "negative timeout rejected", CheckIDs: []string{"chk-1"}}},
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
	b, err := json.Marshal(c)
	if err != nil {
		t.Fatalf("marshal: %v", err)
	}
	return b
}

func TestB7GatesNoDispatchNoAcceptedAndUnverifiedArtifactBlocked(t *testing.T) {
	ctx := context.Background()
	dbPath := filepath.Join(t.TempDir(), "gates.db")
	ctrl, err := Open(ctx, dbPath, "ctrl-b7", testResolver{})
	if err != nil {
		t.Fatalf("Open: %v", err)
	}
	defer ctrl.Close()
	now := time.Date(2026, 12, 8, 21, 0, 0, 0, time.UTC)
	ctrl.SetClock(func() time.Time { return now })

	admit, err := ctrl.AdmitContractJSON(ctx, sampleContractJSON(t, "task-b7", 1, nil), "evt-admit")
	if err != nil {
		t.Fatalf("AdmitContractJSON: %v", err)
	}

	// Unqualified runtime gate is always non-dispatchable in I2.
	gate, err := ctrl.EvaluateDispatchGate(ctx, "task-b7")
	if err != nil {
		t.Fatalf("EvaluateDispatchGate: %v", err)
	}
	if gate.Dispatchable || len(gate.BlockingReasons) == 0 {
		t.Fatalf("expected non-dispatchable gate in I2, got %+v", gate)
	}

	// Move QUEUED -> INSPECTING (seeded trusted transition, no worker execution).
	t1, err := ctrl.CommitSeededIntent(ctx, storage.IntentRequest{
		TaskID: "task-b7", ContractRevision: 1,
		ExpectedState: storage.TaskStateQueued, ExpectedStateVersion: admit.Task.StateVersion,
		NextState: storage.TaskStateInspecting, OperationID: "op-insp-1", OperationType: "inspect",
		PayloadDigest: "sha256:i1", PolicyRevision: "pol-1", ToolRef: "inspector",
		StartAttempt: &storage.StartAttemptSpec{AttemptID: "att-1", WorkerID: "fake-local-v1", LeaseID: "lease-1"},
		Reservations: []storage.ReservationRequest{
			{ReservationID: "rv-1", ResourceKind: storage.ResourceTaskWallSeconds, Purpose: storage.PurposeVerification, Amount: 10},
		},
		EventID: "evt-i1", Actor: "ctrl-b7",
	})
	if err != nil {
		t.Fatalf("CommitSeededIntent: %v", err)
	}

	// Record an UNVERIFIED artifact: cannot reach AWAITING_REVIEW.
	if err := ctrl.Store().RecordArtifactRef(ctx, storage.ArtifactRefRecord{
		ArtifactID: "art-unverified", TaskID: "task-b7", ContractRevision: 1, AttemptID: "att-1",
		Kind: "patch", Digest: "sha256:abc", VerificationStatus: storage.ArtifactUnverified, SizeBytes: 128,
	}); err != nil {
		t.Fatalf("RecordArtifactRef: %v", err)
	}
	if _, err := ctrl.CommitSeededCompletion(ctx, storage.CompletionRequest{
		TaskID: "task-b7", ContractRevision: 1, OperationID: "op-insp-1",
		ExpectedState: storage.TaskStateInspecting, ExpectedStateVersion: t1.StateVersion,
		NextState: storage.TaskStateAwaitingReview, OutcomeClass: storage.OutcomeSucceeded,
		ResultDigest: "sha256:res1", UsageJSON: `{"task_wall_seconds":5}`,
		Settlements: []storage.UsageSettlement{
			{ResourceKind: storage.ResourceTaskWallSeconds, Known: true, ActualAmount: 5, Provenance: "observed"},
		},
		EventID: "evt-c1-bad", Actor: "ctrl-b7",
	}); !errors.Is(err, ErrUnverifiedCandidate) {
		t.Fatalf("expected ErrUnverifiedCandidate, got %v", err)
	}

	// Transition to ACCEPTED is not supplied by I2.
	if _, err := ctrl.CommitSeededCompletion(ctx, storage.CompletionRequest{
		TaskID: "task-b7", ContractRevision: 1, OperationID: "op-insp-1",
		ExpectedState: storage.TaskStateInspecting, ExpectedStateVersion: t1.StateVersion,
		NextState: "ACCEPTED", OutcomeClass: storage.OutcomeSucceeded,
		ResultDigest: "sha256:res1", UsageJSON: `{}`, EventID: "evt-acc", Actor: "ctrl-b7",
	}); !errors.Is(err, ErrAcceptanceUnavailable) {
		t.Fatalf("expected ErrAcceptanceUnavailable, got %v", err)
	}

	// Complete back to QUEUED, upgrade to revision 2 with a VERIFIED artifact, verify stale rev 1 rejected.
	t2, err := ctrl.CommitSeededCompletion(ctx, storage.CompletionRequest{
		TaskID: "task-b7", ContractRevision: 1, OperationID: "op-insp-1",
		ExpectedState: storage.TaskStateInspecting, ExpectedStateVersion: t1.StateVersion,
		NextState: storage.TaskStateQueued, OutcomeClass: storage.OutcomeInconclusive,
		ResultDigest: "sha256:res-inc", UsageJSON: `{"task_wall_seconds":5}`,
		AttemptFinalState: storage.AttemptStateInconclusive,
		Settlements: []storage.UsageSettlement{
			{ResourceKind: storage.ResourceTaskWallSeconds, Known: true, ActualAmount: 5, Provenance: "observed"},
		},
		EventID: "evt-c1-ok", Actor: "ctrl-b7",
	})
	if err != nil {
		t.Fatalf("complete inconclusive: %v", err)
	}

	admit2, err := ctrl.AdmitContractJSON(ctx, sampleContractJSON(t, "task-b7", 2, func(c *contract.Contract) {
		c.Title = "Rev 2"
	}), "evt-admit-2")
	if err != nil {
		t.Fatalf("admit rev 2: %v", err)
	}
	if admit2.Task.StateVersion != t2.Task.StateVersion+1 {
		t.Fatalf("expected state_version bump on rev 2")
	}

	// Stale revision 1 intent must be rejected.
	if _, err := ctrl.CommitSeededIntent(ctx, storage.IntentRequest{
		TaskID: "task-b7", ContractRevision: 1,
		ExpectedState: storage.TaskStateQueued, ExpectedStateVersion: admit2.Task.StateVersion,
		NextState: storage.TaskStateInspecting, OperationID: "op-stale", OperationType: "inspect",
		PayloadDigest: "sha256:s", PolicyRevision: "pol-1", ToolRef: "inspector",
		EventID: "evt-stale", Actor: "ctrl-b7",
	}); !errors.Is(err, storage.ErrStaleRevision) {
		t.Fatalf("expected ErrStaleRevision, got %v", err)
	}
}

func TestB9HistoryLineageAndSecondProfileSurviveRestart(t *testing.T) {
	ctx := context.Background()
	dbPath := filepath.Join(t.TempDir(), "history.db")
	now := time.Date(2026, 12, 8, 21, 0, 0, 0, time.UTC)

	ctrl, err := Open(ctx, dbPath, "ctrl-1", testResolver{})
	if err != nil {
		t.Fatalf("Open: %v", err)
	}
	ctrl.SetClock(func() time.Time { return now })

	// Admit Python timeout-parser task and an arbitrary second non-domain task.
	if _, err := ctrl.AdmitContractJSON(ctx, sampleContractJSON(t, "task-py", 1, nil), "evt-py-0"); err != nil {
		t.Fatal(err)
	}
	secondJSON := sampleContractJSON(t, "task-other", 1, func(c *contract.Contract) {
		c.Title = "Fix JSON schema validator edge case"
		c.Repository.RepositoryID = "schema-lib"
		c.Repository.AllowedPaths = []string{"lib/validate.py"}
		c.Verification.VerificationProfileID = "schema-lib-v1"
	})
	if _, err := ctrl.AdmitContractJSON(ctx, secondJSON, "evt-other-0"); err != nil {
		t.Fatal(err)
	}

	// Attempt 1 -> Attempt 2 (with parent lineage), checkpoint, finding, decision.
	t1, err := ctrl.CommitSeededIntent(ctx, storage.IntentRequest{
		TaskID: "task-py", ContractRevision: 1,
		ExpectedState: storage.TaskStateQueued, ExpectedStateVersion: 1,
		NextState: storage.TaskStateRunning, OperationID: "op-1", OperationType: "worker_step",
		PayloadDigest: "sha256:1", PolicyRevision: "pol-1", ToolRef: "worker",
		StartAttempt:   &storage.StartAttemptSpec{AttemptID: "att-1", WorkerID: "fake-local-v1", LeaseID: "lease-1"},
		CheckpointJSON: `{"step":"attempt-1-started"}`,
		EventID:        "evt-i1", Actor: "ctrl-1",
	})
	if err != nil {
		t.Fatal(err)
	}
	c1, err := ctrl.CommitSeededCompletion(ctx, storage.CompletionRequest{
		TaskID: "task-py", ContractRevision: 1, OperationID: "op-1",
		ExpectedState: storage.TaskStateRunning, ExpectedStateVersion: t1.StateVersion,
		NextState: storage.TaskStateQueued, OutcomeClass: storage.OutcomeTransientFailure,
		ResultDigest: "sha256:f1", UsageJSON: `{"tokens":null,"provenance":"local_unreported"}`,
		AttemptFinalState: storage.AttemptStateFailed,
		CheckpointJSON:    `{"step":"attempt-1-failed"}`,
		EventID:           "evt-c1", Actor: "ctrl-1",
	})
	if err != nil {
		t.Fatal(err)
	}
	t2, err := ctrl.CommitSeededIntent(ctx, storage.IntentRequest{
		TaskID: "task-py", ContractRevision: 1,
		ExpectedState: storage.TaskStateQueued, ExpectedStateVersion: c1.Task.StateVersion,
		NextState: storage.TaskStateRunning, OperationID: "op-2", OperationType: "worker_retry",
		PayloadDigest: "sha256:2", PolicyRevision: "pol-1", ToolRef: "worker",
		StartAttempt:   &storage.StartAttemptSpec{AttemptID: "att-2", ParentAttemptID: "att-1", WorkerID: "alt-local-v2", LeaseID: "lease-2"},
		CheckpointJSON: `{"step":"attempt-2-started"}`,
		EventID:        "evt-i2", Actor: "ctrl-1",
	})
	if err != nil {
		t.Fatal(err)
	}
	if _, err := ctrl.CommitSeededCompletion(ctx, storage.CompletionRequest{
		TaskID: "task-py", ContractRevision: 1, OperationID: "op-2",
		ExpectedState: storage.TaskStateRunning, ExpectedStateVersion: t2.StateVersion,
		NextState: storage.TaskStateInspecting, OutcomeClass: storage.OutcomeSucceeded,
		ResultDigest: "sha256:s2", UsageJSON: `{"tokens":null,"provenance":"local_unreported"}`,
		AttemptFinalState: storage.AttemptStateCompleted,
		CheckpointJSON:    `{"step":"awaiting-inspection"}`,
		EventID:           "evt-c2", Actor: "ctrl-1",
	}); err != nil {
		t.Fatal(err)
	}
	if err := ctrl.Store().RecordFinding(ctx, storage.FindingRecord{
		FindingID: "dec-1", TaskID: "task-py", ContractRevision: 1, AttemptID: "att-2",
		Kind: storage.FindingDecision, Resolved: true, DetailJSON: `{"decision":"retry_with_alt_worker"}`,
		ResolvedAt: now.Format(time.RFC3339Nano),
	}); err != nil {
		t.Fatal(err)
	}

	// Close and reopen controller; verify lineage, findings, checkpoint survive.
	if err := ctrl.Close(); err != nil {
		t.Fatal(err)
	}
	ctrl2, err := Open(ctx, dbPath, "ctrl-2", testResolver{})
	if err != nil {
		t.Fatalf("reopen controller: %v", err)
	}
	defer ctrl2.Close()

	reopenedTask, err := ctrl2.Store().GetTask(ctx, "task-py")
	if err != nil || reopenedTask.CheckpointJSON != `{"step":"awaiting-inspection"}` {
		t.Fatalf("checkpoint did not survive reopen: %+v err=%v", reopenedTask, err)
	}
	attempts, err := ctrl2.Store().ListAttempts(ctx, "task-py")
	if err != nil || len(attempts) != 2 || attempts[1].ParentAttemptID != "att-1" || attempts[1].WorkerID != "alt-local-v2" {
		t.Fatalf("attempt lineage did not survive reopen: %+v err=%v", attempts, err)
	}
	findings, err := ctrl2.Store().ListFindings(ctx, "task-py")
	if err != nil || len(findings) != 1 || findings[0].Kind != storage.FindingDecision {
		t.Fatalf("decisions/findings did not survive reopen: %+v err=%v", findings, err)
	}
	if err := ctrl2.Store().CheckIntegrity(ctx); err != nil {
		t.Fatalf("integrity check failed: %v", err)
	}
}

func TestAmendment2ControllerOwnershipRejectsSecondController(t *testing.T) {
	ctx := context.Background()
	dbPath := filepath.Join(t.TempDir(), "owner.db")

	c1, err := Open(ctx, dbPath, "controller-A", testResolver{})
	if err != nil {
		t.Fatalf("Open controller-A: %v", err)
	}
	defer c1.Close()

	if _, err := Open(ctx, dbPath, "controller-B", testResolver{}); !errors.Is(err, storage.ErrControllerOwned) {
		t.Fatalf("expected ErrControllerOwned for second live controller, got %v", err)
	}

	// Independent read-only/inspection store handle still opens without triggering recovery.
	obs, err := storage.Open(ctx, dbPath)
	if err != nil {
		t.Fatalf("observer storage.Open: %v", err)
	}
	defer obs.Close()
	if _, err := obs.ReconcileInterrupted(ctx, nil, time.Now()); !errors.Is(err, storage.ErrOwnershipRequired) {
		t.Fatalf("observer must not be able to run recovery: %v", err)
	}
}
