// Independent reviewer probes (Antigravity, 2026-12-13). Promoted with required rejection assertions.
package storage

import (
	"bytes"
	"database/sql"
	"errors"
	"os"
	"path/filepath"
	"reflect"
	"testing"
	"time"
)

func probeWorkerIntent(s *Store, q TaskRecord, id string, start *StartAttemptSpec, attemptID string) (TaskRecord, error) {
	return s.CommitIntent(focusCtx, IntentRequest{TaskID: q.TaskID, ContractRevision: q.CurrentRevision, ExpectedState: q.State,
		ExpectedStateVersion: q.StateVersion, NextState: TaskStateRunning, OperationID: id, OperationType: "worker_step",
		PayloadDigest: "sha256:p", PolicyRevision: "pol-1", ToolRef: "worker", StartAttempt: start, AttemptID: attemptID,
		Reservations: []ReservationRequest{{ReservationID: "r-" + id, ResourceKind: ResourceToolCalls, Purpose: PurposeWorker, Amount: 1}},
		EventID:      "i-" + id, Actor: "probe"})
}

func probeFinish(t *testing.T, s *Store, q TaskRecord, id string, final string) TaskRecord {
	t.Helper()
	r, e := s.CommitCompletion(focusCtx, CompletionRequest{TaskID: q.TaskID, ContractRevision: q.CurrentRevision, OperationID: id,
		ExpectedState: q.State, ExpectedStateVersion: q.StateVersion, NextState: TaskStateQueued, OutcomeClass: "TRANSIENT_FAILURE",
		ResultDigest: "sha256:r-" + id, AttemptFinalState: final,
		Settlements: []UsageSettlement{{ResourceKind: ResourceToolCalls, Known: true, ActualAmount: 1, Provenance: "probe"}},
		EventID:     "c-" + id, Actor: "probe"})
	focusMust(t, e)
	return r.Task
}

// PROBE-1: after the authorized attempt limit is exhausted, can resource-consuming
// RUNNING execution still be committed (a) without starting an attempt or (b) by
// reusing a terminated attempt id?
func Test002ProbeAttemptLimitBypassWithoutStartAttempt(t *testing.T) {
	for _, mode := range []string{"no_attempt", "reuse_terminated_attempt"} {
		t.Run(mode, func(t *testing.T) {
			s, _, q := focusSetup(t)
			for _, n := range []string{"1", "2"} {
				r, e := probeWorkerIntent(s, q, "op"+n, &StartAttemptSpec{AttemptID: "a" + n, WorkerID: "synthetic", LeaseID: "l" + n}, "")
				focusMust(t, e)
				q = probeFinish(t, s, r, "op"+n, AttemptStateFailed)
			}
			_, e := probeWorkerIntent(s, q, "op3", &StartAttemptSpec{AttemptID: "a3", WorkerID: "synthetic", LeaseID: "l3"}, "")
			if !errors.Is(e, ErrBudgetExceeded) {
				t.Fatalf("control: third started attempt not rejected: %v", e)
			}
			attemptRef := ""
			if mode == "reuse_terminated_attempt" {
				attemptRef = "a2"
			}
			r, e := probeWorkerIntent(s, q, "op4", nil, attemptRef)
			atts, err := s.ListAttempts(focusCtx, q.TaskID)
			focusMust(t, err)
			acct, err := s.GetBudgetAccount(focusCtx, q.TaskID, ResourceToolCalls)
			focusMust(t, err)
			if len(atts) != 2 || acct.WorkerConsumed != 2 || !errors.Is(e, ErrAttemptRequired) {
				t.Errorf("unexpected attempt denial or accounting: %v %+v %+v", e, atts, acct)
			}
			t.Logf("intent err=%v state=%s attempts=%d tool_calls worker_consumed=%d", e, r.State, len(atts), acct.WorkerConsumed)
			if e == nil {
				c, ce := s.CommitCompletion(focusCtx, CompletionRequest{TaskID: q.TaskID, ContractRevision: q.CurrentRevision, OperationID: "op4",
					ExpectedState: r.State, ExpectedStateVersion: r.StateVersion, NextState: TaskStateQueued, OutcomeClass: "TRANSIENT_FAILURE",
					ResultDigest: "sha256:r4", Settlements: []UsageSettlement{{ResourceKind: ResourceToolCalls, Known: true, ActualAmount: 1, Provenance: "probe"}},
					EventID: "c-op4", Actor: "probe"})
				acct, _ = s.GetBudgetAccount(focusCtx, q.TaskID, ResourceToolCalls)
				t.Logf("completion err=%v state=%s tool_calls worker_consumed=%d", ce, c.Task.State, acct.WorkerConsumed)
				t.Errorf("DD-E09 attempt limit: resource-consuming RUNNING intent committed after limit exhausted (%s)", mode)
			}
		})
	}
}

// PROBE-2: can a read-only review_evidence operation, with no inspection
// operation ever executed, self-attest passing checks and reach AWAITING_REVIEW?
func Test002ProbeReviewEvidenceSelfAttestation(t *testing.T) {
	s, _, q := focusSetup(t)
	const digest = "sha256:candidate"
	focusMust(t, s.RecordArtifactRef(focusCtx, ArtifactRefRecord{ArtifactID: "patch", TaskID: q.TaskID, ContractRevision: 1, Kind: "patch", Digest: digest, VerificationStatus: ArtifactVerified, SizeBytes: 1}))
	rev, e := s.GetContractRevision(focusCtx, q.TaskID, 1)
	focusMust(t, e)
	a, e := s.CommitIntent(focusCtx, IntentRequest{TaskID: q.TaskID, ContractRevision: 1, ExpectedState: q.State, ExpectedStateVersion: q.StateVersion,
		NextState: TaskStateInspecting, OperationID: "rev", OperationType: "review_evidence", CandidateDigest: digest, PayloadDigest: "sha256:p",
		PolicyRevision: "pol-1", ToolRef: "none", EventID: "i-rev", Actor: "probe"})
	focusMust(t, e)
	r, e := s.CommitCompletion(focusCtx, CompletionRequest{TaskID: q.TaskID, ContractRevision: 1, OperationID: "rev", ExpectedState: a.State,
		ExpectedStateVersion: a.StateVersion, NextState: TaskStateAwaitingReview, OutcomeClass: OutcomeSucceeded, ResultDigest: "sha256:r",
		Inspection: &InspectionEvidence{OperationID: "rev", TaskID: q.TaskID, ContractRevision: 1, CandidateArtifactID: "patch", CandidateDigest: digest,
			VerificationProfileDigest: rev.VerificationProfileDigest, AllChecksPassed: true, ScopePolicyPassed: true},
		EventID: "c-rev", Actor: "probe"})
	if !errors.Is(e, ErrGateBlocked) {
		t.Errorf("self-attestation must fail closed: %v", e)
	}
	evs, err := s.ListEvents(focusCtx, q.TaskID)
	focusMust(t, err)
	t.Logf("err=%v state=%s events=%d", e, r.Task.State, len(evs))
	if e == nil && r.Task.State == TaskStateAwaitingReview {
		t.Errorf("OBSERVED: AWAITING_REVIEW reached via review_evidence with no inspection-typed operation in history")
	}
}

// PROBE-3: late known settlement of a reservation previously held by
// ReconcileInterrupted, then ReconcileBudgetReservation: charged once?
func Test002ProbeLateThenReconcileChargedOnce(t *testing.T) {
	s, p, q := focusSetup(t)
	r, e := probeWorkerIntent(s, q, "op1", &StartAttemptSpec{AttemptID: "a1", WorkerID: "synthetic", LeaseID: "l1"}, "")
	focusMust(t, e)
	_ = r
	focusMust(t, s.Close())
	s2, e := OpenOwned(focusCtx, p, "probe-successor")
	focusMust(t, e)
	defer s2.Close()
	_, e = s2.ReconcileInterrupted(focusCtx, s2.Lease(), time.Now())
	focusMust(t, e)
	_, e = s2.RecordLateCompletion(focusCtx, CompletionRequest{TaskID: q.TaskID, ContractRevision: 1, OperationID: "op1", OutcomeClass: "TRANSIENT_FAILURE", ResultDigest: "sha256:x",
		Settlements: []UsageSettlement{{ResourceKind: ResourceToolCalls, Known: true, ActualAmount: 1, Provenance: "late"}}, EventID: "late", Actor: "probe"})
	focusMust(t, e)
	_, e = s2.ReconcileBudgetReservation(focusCtx, ReconcileBudgetRequest{TaskID: q.TaskID, ReservationID: "r-op1", ActualAmount: 1, Provenance: "recon", Actor: "probe", EventID: "recon", Now: time.Now()})
	acct, _ := s2.GetBudgetAccount(focusCtx, q.TaskID, ResourceToolCalls)
	t.Logf("reconcile-after-late err=%v worker_consumed=%d", e, acct.WorkerConsumed)
	if e == nil || acct.WorkerConsumed != 1 {
		t.Errorf("double charge or reconcile accepted after late settlement: consumed=%d err=%v", acct.WorkerConsumed, e)
	}
}

// PROBE-4: a synthetic disposable v1-labelled database is rejected and its main file bytes are unchanged.
func Test002ProbeSchemaV1Rejected(t *testing.T) {
	p := t.TempDir() + "/v1.db"
	db, e := sql.Open("sqlite", p)
	focusMust(t, e)
	_, e = db.Exec(`CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL); INSERT INTO schema_migrations VALUES (1, 'x');`)
	focusMust(t, e)
	focusMust(t, db.Close())
	before, err := os.ReadFile(p)
	focusMust(t, err)
	s, e := Open(focusCtx, p)
	if e == nil {
		s.Close()
		t.Fatal("v1 database opened")
	}
	after, err := os.ReadFile(p)
	focusMust(t, err)
	if !bytes.Equal(before, after) {
		t.Fatal("rejection modified v1")
	}
	t.Logf("open err=%v main_file_unchanged=%v", e, bytes.Equal(before, after))
}

func Test002Lifecycle(t *testing.T) {
	s, path, q := focusSetup(t)
	for _, kind := range []string{"inspection", "worker_step", "unknown"} {
		_, err := s.CommitIntent(focusCtx, IntentRequest{TaskID: q.TaskID, ContractRevision: 1, OperationID: "bad", EventID: "bad", ExpectedState: q.State, ExpectedStateVersion: q.StateVersion, NextState: TaskStateInspecting, OperationType: kind, Reservations: []ReservationRequest{{ReservationID: "bad", ResourceKind: ResourceToolCalls, Purpose: deriveOperationPurpose(kind, TaskStateInspecting), Amount: 1}}})
		if !errors.Is(err, ErrAttemptRequired) {
			t.Fatalf("%s: %v", kind, err)
		}
	}
	r, err := probeWorkerIntent(s, q, "first", testAttempt("first"), "")
	focusMust(t, err)
	for _, id := range []string{"", "missing"} {
		if _, err = probeWorkerIntent(s, r, "invalid", nil, id); err == nil {
			t.Fatal("active task state substituted for valid attempt")
		}
	}
	c := focusCompletion(r, "first", TaskStateRunning)
	c.Settlements = []UsageSettlement{{ResourceKind: ResourceToolCalls, Known: true, ActualAmount: 1, Provenance: "observed"}}
	c.AttemptID = "wrong"
	if _, err = s.CommitCompletion(focusCtx, c); !errors.Is(err, ErrIdentityMismatch) {
		t.Fatal(err)
	}
	c.AttemptID = ""
	c.AttemptFinalState = AttemptStateCompleted
	if _, err = s.CommitCompletion(focusCtx, c); !errors.Is(err, ErrAttemptRequired) {
		t.Fatal(err)
	}
	if _, err = s.RecordLateCompletion(focusCtx, c); !errors.Is(err, ErrInvalidTransition) {
		t.Fatal(err)
	}
	c.AttemptFinalState = ""
	done, err := s.CommitCompletion(focusCtx, c)
	focusMust(t, err)
	r, err = probeWorkerIntent(s, done.Task, "second", nil, "a-first")
	focusMust(t, err)
	other, err := Open(focusCtx, path)
	focusMust(t, err)
	defer other.Close()
	if _, err = probeWorkerIntent(other, r, "foreign", nil, "a-first"); !errors.Is(err, ErrOwnershipRequired) {
		t.Fatalf("observer mutation was not denied by ownership boundary: %v", err)
	}
	q = probeFinish(t, s, r, "second", AttemptStateCancelled)
	if _, err = probeWorkerIntent(s, q, "after", nil, "a-first"); !errors.Is(err, ErrAttemptRequired) {
		t.Fatal(err)
	}
	rs, err := s.ListReservations(focusCtx, q.TaskID)
	focusMust(t, err)
	if len(rs) != 3 {
		t.Fatalf("unexpected reservation: %+v", rs)
	}
}

func Test002IndependentObservations(t *testing.T) {
	for _, mode := range []string{"absent", "missing", "failure", "scope", "digest"} {
		t.Run(mode, func(t *testing.T) {
			s, _, q := focusSetup(t)
			a, err := s.CommitIntent(focusCtx, IntentRequest{TaskID: q.TaskID, ContractRevision: 1, ExpectedState: q.State, ExpectedStateVersion: q.StateVersion, OperationID: "inspect", OperationType: "inspection", CandidateDigest: "candidate", StartAttempt: testAttempt("inspect"), NextState: TaskStateInspecting, EventID: "intent", PolicyRevision: "pol-1"})
			focusMust(t, err)
			focusMust(t, s.RecordArtifactRef(focusCtx, ArtifactRefRecord{ArtifactID: "patch", TaskID: q.TaskID, ContractRevision: 1, Kind: "patch", Digest: "candidate", VerificationStatus: ArtifactVerified}))
			rev, err := s.GetContractRevision(focusCtx, q.TaskID, 1)
			focusMust(t, err)
			c := focusCompletion(a, "inspect", TaskStateAwaitingReview)
			c.Inspection = &InspectionEvidence{OperationID: "inspect", TaskID: q.TaskID, ContractRevision: 1, CandidateArtifactID: "patch", CandidateDigest: "candidate", VerificationProfileDigest: rev.VerificationProfileDigest, AllChecksPassed: true, ScopePolicyPassed: true}
			exit := 0
			if mode == "failure" {
				exit = 1
			}
			record := InspectionRecord{OperationID: "inspect", TaskID: q.TaskID, ContractRevision: 1, CandidateArtifactID: "patch", CandidateDigest: "candidate", VerificationProfileDigest: rev.VerificationProfileDigest, ScopeReportDigest: "scope", ScopePassed: mode != "scope", Checks: map[string]CheckObservation{"chk-1": {ExitCode: &exit, OutputDigest: "output"}}}
			if mode == "missing" {
				record.Checks = nil
			}
			if mode != "absent" {
				c.ResultDigest, err = s.recordInspection(focusCtx, record)
				focusMust(t, err)
				if _, err = s.recordInspection(focusCtx, record); err == nil {
					t.Fatal("duplicate inspection record")
				}
			}
			if mode == "digest" {
				c.ResultDigest = "wrong"
			}
			if _, err = s.CommitCompletion(focusCtx, c); !errors.Is(err, ErrGateBlocked) {
				t.Fatalf("unexpected review result %v", err)
			}
			after, err := s.GetTask(focusCtx, q.TaskID)
			focusMust(t, err)
			if after.State != TaskStateInspecting || after.StateVersion != a.StateVersion {
				t.Fatal(after)
			}
		})
	}
}

func Test002UnsupportedEvidence(t *testing.T) {
	for _, mode := range []string{"v1", "future-wal", "unknown", "hot-journal"} {
		t.Run(mode, func(t *testing.T) {
			dir := t.TempDir()
			path := filepath.Join(dir, "legacy.db")
			db, err := sql.Open("sqlite", path)
			focusMust(t, err)
			if mode == "future-wal" {
				// Main alone is supported. Only the uncheckpointed WAL rejects it.
				seed, err := OpenOwned(focusCtx, path, "unsupported-fixture")
				focusMust(t, err)
				focusMust(t, seed.Close())
				_, err = db.Exec("INSERT INTO schema_migrations VALUES (99,'test')")
				focusMust(t, err)
				defer db.Close()
			} else {
				_, err = db.Exec("CREATE TABLE schema_migrations(version INTEGER); INSERT INTO schema_migrations VALUES (1)")
				focusMust(t, err)
				focusMust(t, db.Close())
			}
			if mode == "unknown" {
				focusMust(t, os.WriteFile(path, []byte("opaque"), 0600))
			}
			if mode == "hot-journal" {
				focusMust(t, os.WriteFile(path+"-journal", []byte("preserve"), 0600))
			}
			focusMust(t, os.WriteFile(path+".owner.lock", []byte("prior owner"), 0600))
			snapshot := func() map[string]string {
				files, err := os.ReadDir(dir)
				focusMust(t, err)
				result := map[string]string{}
				for _, f := range files {
					b, err := os.ReadFile(filepath.Join(dir, f.Name()))
					focusMust(t, err)
					result[f.Name()] = string(b)
				}
				return result
			}
			before := snapshot()
			if mode == "future-wal" && len(before["legacy.db-wal"]) == 0 {
				t.Fatal("missing WAL fixture")
			}
			for _, open := range []func() (*Store, error){
				func() (*Store, error) { return Open(focusCtx, path) },
				func() (*Store, error) { return OpenReadOnly(focusCtx, path) },
				func() (*Store, error) { return OpenOwned(focusCtx, path, "owner") },
			} {
				store, err := open()
				if err == nil {
					store.Close()
					t.Fatal("opened unsupported schema")
				}
				if !reflect.DeepEqual(before, snapshot()) {
					t.Fatal("database or sidecar changed")
				}
			}
		})
	}
}
