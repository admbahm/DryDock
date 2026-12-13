package controller

import (
	"context"
	"errors"
	"path/filepath"
	"testing"
	"time"

	"drydock/internal/storage"
)

func TestBoundReviewWithUnknownUsageThroughController(t *testing.T) {
	ctx := context.Background()
	store, record, e := storage.OpenWithInspectionRecorder(ctx, filepath.Join(t.TempDir(), "db"), "review-owner")
	if e != nil {
		t.Fatal(e)
	}
	c := &Controller{store: store, lease: store.Lease(), resolver: testResolver{}, now: time.Now}
	defer c.Close()
	a, e := c.AdmitContractJSON(ctx, sampleContractJSON(t, "review", 1, nil), "admit")
	if e != nil {
		t.Fatal(e)
	}
	rev, e := c.Store().GetContractRevision(ctx, "review", 1)
	if e != nil {
		t.Fatal(e)
	}
	intent, e := c.CommitSeededIntent(ctx, storage.IntentRequest{TaskID: "review", ContractRevision: 1, ExpectedState: a.Task.State, ExpectedStateVersion: a.Task.StateVersion, NextState: storage.TaskStateInspecting, OperationID: "inspection", StartAttempt: &storage.StartAttemptSpec{AttemptID: "a", WorkerID: "fake-local-v1", LeaseID: "l"}, OperationType: "inspection", CandidateDigest: "sha256:candidate", PayloadDigest: "sha256:p", PolicyRevision: "pol-1", ToolRef: "inspector", Reservations: []storage.ReservationRequest{{ReservationID: "wall", ResourceKind: storage.ResourceTaskWallSeconds, Purpose: storage.PurposeVerification, Amount: 1}}, EventID: "intent", Actor: "review"})
	if e != nil {
		t.Fatal(e)
	}
	if e = c.Store().RecordArtifactRef(ctx, storage.ArtifactRefRecord{ArtifactID: "patch", TaskID: "review", ContractRevision: 1, Kind: "patch", Digest: "sha256:candidate", VerificationStatus: storage.ArtifactVerified}); e != nil {
		t.Fatal(e)
	}
	req := storage.CompletionRequest{TaskID: "review", ContractRevision: 1, OperationID: "inspection", ExpectedState: intent.State, ExpectedStateVersion: intent.StateVersion, NextState: storage.TaskStateAwaitingReview, OutcomeClass: storage.OutcomeSucceeded, ResultDigest: "sha256:inspection-report", Inspection: &storage.InspectionEvidence{OperationID: "wrong", TaskID: "review", ContractRevision: 1, CandidateArtifactID: "patch", CandidateDigest: "sha256:candidate", VerificationProfileDigest: rev.VerificationProfileDigest, AllChecksPassed: true, ScopePolicyPassed: true}, Settlements: []storage.UsageSettlement{{ResourceKind: storage.ResourceTaskWallSeconds, Known: false, Provenance: "missing-clock"}}, EventID: "complete", Actor: "review"}
	zero := 0
	req.ResultDigest, e = record(ctx, storage.InspectionRecord{OperationID: "inspection", TaskID: "review", ContractRevision: 1, CandidateArtifactID: "patch", CandidateDigest: "sha256:candidate", VerificationProfileDigest: rev.VerificationProfileDigest, ScopePassed: true, ScopeReportDigest: "scope", Checks: map[string]storage.CheckObservation{"chk-1": {ExitCode: &zero, OutputDigest: "output"}}})
	if e != nil {
		t.Fatal(e)
	}
	if _, e = c.CommitSeededCompletion(ctx, req); !errors.Is(e, ErrUnverifiedCandidate) {
		t.Fatalf("mismatched inspection allowed: %v", e)
	}
	req.Inspection.OperationID = "inspection"
	result, e := c.CommitSeededCompletion(ctx, req)
	if e != nil {
		t.Fatal(e)
	}
	if result.Task.State != storage.TaskStateAwaitingReview || result.Task.ExecutionGate != storage.GateBlockedAmbiguous {
		t.Fatalf("wrong review state/gate: %+v", result)
	}
	gate, e := c.EvaluateDispatchGate(ctx, "review")
	if e != nil {
		t.Fatal(e)
	}
	if gate.Dispatchable {
		t.Fatal("unknown usage became dispatchable")
	}
	req.NextState = "ACCEPTED"
	if _, e = c.CommitSeededCompletion(ctx, req); !errors.Is(e, ErrAcceptanceUnavailable) {
		t.Fatalf("final acceptance permitted: %v", e)
	}
}

func Test002ControllerNoAttempt(t *testing.T) {
	ctx := context.Background()
	c, err := Open(ctx, filepath.Join(t.TempDir(), "db"), "owner", testResolver{})
	if err != nil {
		t.Fatal(err)
	}
	defer c.Close()
	a, err := c.AdmitContractJSON(ctx, sampleContractJSON(t, "no-attempt", 1, nil), "admit")
	if err != nil {
		t.Fatal(err)
	}
	_, err = c.CommitSeededIntent(ctx, storage.IntentRequest{TaskID: a.Task.TaskID, ContractRevision: 1, ExpectedState: a.Task.State, ExpectedStateVersion: a.Task.StateVersion, NextState: storage.TaskStateRunning, OperationType: "worker_step", OperationID: "run", EventID: "run", PolicyRevision: "pol-1"})
	if !errors.Is(err, storage.ErrAttemptRequired) {
		t.Fatal(err)
	}
	gate, err := c.EvaluateDispatchGate(ctx, a.Task.TaskID)
	if err != nil || gate.Dispatchable {
		t.Fatal(gate, err)
	}
}
