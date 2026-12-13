package storage

import (
	"context"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"sort"
	"strings"
	"time"

	"drydock/internal/contract"
)

// Task states (PRD §3; ACCEPTED is intentionally excluded from I2).
const (
	TaskStateQueued         = "QUEUED"
	TaskStateRunning        = "RUNNING"
	TaskStateInspecting     = "INSPECTING"
	TaskStateAwaitingReview = "AWAITING_REVIEW"
	TaskStateBlocked        = "BLOCKED"
	TaskStateFailed         = "FAILED"
	TaskStateCancelled      = "CANCELLED"
	TaskStateRejected       = "REJECTED"
)

// Execution gates. I2 never grants a dispatchable gate.
const (
	GateBlockedUnqualified   = "BLOCKED_UNQUALIFIED"
	GateBlockedCleanup       = "BLOCKED_CLEANUP"
	GateBlockedAmbiguous     = "BLOCKED_AMBIGUOUS"
	GateBlockedBudgetOverrun = "BLOCKED_BUDGET_OVERRUN"
	GateBlockedPolicy        = "BLOCKED_POLICY"
)

// Attempt states.
const (
	AttemptStateActive       = "ACTIVE"
	AttemptStateCompleted    = "COMPLETED"
	AttemptStateInconclusive = "INCONCLUSIVE"
	AttemptStateFailed       = "FAILED"
	AttemptStateCancelled    = "CANCELLED"
)

// Operation outcome classes (DD-E06 generic substrate).
const (
	OutcomeSucceeded        = "SUCCEEDED"
	OutcomeTransientFailure = "TRANSIENT_FAILURE"
	OutcomePermanentMiss    = "PERMANENT_MISS"
	OutcomeInvalidEvidence  = "INVALID_EVIDENCE"
	OutcomeAmbiguous        = "AMBIGUOUS"
	OutcomeBudgetExhausted  = "BUDGET_EXHAUSTED"
	OutcomeInconclusive     = "INCONCLUSIVE"
)

// Reservation purposes and statuses.
const (
	PurposeWorker       = "WORKER"
	PurposeVerification = "VERIFICATION"

	ReservationActive         = "ACTIVE"
	ReservationSettled        = "SETTLED"
	ReservationSettledOverrun = "SETTLED_OVERRUN"
	ReservationReleased       = "RELEASED"
	ReservationHeldAmbiguous  = "HELD_AMBIGUOUS"
)

// Resource kinds tracked in budget_accounts.
const (
	ResourceLocalAttempts    = "local_attempts"
	ResourceTaskWallSeconds  = "task_wall_seconds"
	ResourceToolCalls        = "tool_calls"
	ResourceOutputBytes      = "output_bytes"
	ResourceFrontierAttempts = "frontier_attempts"
	ResourceFrontierMicros   = "frontier_spend_micros"
	ResourceProviderTokens   = "provider_tokens"
)

// Finding kinds.
const (
	FindingUnresolvedGate    = "UNRESOLVED_GATE"
	FindingDecision          = "DECISION"
	FindingAmbiguity         = "AMBIGUITY"
	FindingUsageUnknown      = "USAGE_UNKNOWN"
	FindingCleanupObligation = "CLEANUP_OBLIGATION"
	FindingBudgetOverrun     = "BUDGET_OVERRUN"
	FindingPolicyDenial      = "POLICY_DENIAL"
)

// Artifact verification statuses.
const (
	ArtifactUnverified = "UNVERIFIED"
	ArtifactVerified   = "VERIFIED"
	ArtifactInvalid    = "INVALID"
)

// Sentinel errors.
var (
	ErrAttemptRequired     = errors.New("active authorized attempt required")
	ErrNotFound            = errors.New("record not found")
	ErrContractConflict    = errors.New("contract revision exists with different bytes/digest")
	ErrStaleRevision       = errors.New("stale contract revision")
	ErrStaleState          = errors.New("stale expected task state or version")
	ErrTaskActive          = errors.New("cannot revise contract while task has active work")
	ErrGateBlocked         = errors.New("task execution gate is blocked")
	ErrActiveAttemptExists = errors.New("another active attempt already exists globally")
	ErrBudgetExceeded      = errors.New("budget limit or verification reserve would be exceeded")
	ErrBudgetBlocked       = errors.New("budget account is blocked due to prior overrun")
	ErrBudgetOverflow      = errors.New("integer budget arithmetic overflow")
	ErrInvalidBudgetAmount = errors.New("invalid budget amount")
	ErrCompletionConflict  = errors.New("conflicting completion already recorded for operation_id")
	ErrIdentityMismatch    = errors.New("cross-task or cross-revision identity mismatch")
	ErrDuplicateResource   = errors.New("duplicate resource kind in single operation reservation")
	ErrInvalidTransition   = errors.New("invalid state transition")
)

type TaskRecord struct {
	TaskID           string
	CurrentRevision  int64
	ContractDigest   string
	State            string
	StateVersion     int64
	ExecutionGate    string
	CleanupRequired  bool
	QualificationRef string
	CheckpointJSON   string
	CreatedAt        string
	UpdatedAt        string
}

type ContractRevisionRecord struct {
	TaskID                    string
	Revision                  int64
	ContractDigest            string
	SchemaVersion             string
	RawBytes                  []byte
	RepositoryID              string
	BaseCommit                string
	VerificationProfileID     string
	VerificationProfileDigest string
	SandboxProfileID          string
	ImageDigest               string
	LocalWorkerID             string
	AuthorizedBy              string
	AuthorizedAt              string
	PolicyRevision            string
	AdmittedAt                string
}

type AttemptRecord struct {
	AttemptID        string
	TaskID           string
	ContractRevision int64
	ParentAttemptID  string
	WorkerID         string
	LeaseID          string
	State            string
	StartedAt        string
	EndedAt          string
}

type BudgetAccount struct {
	TaskID               string
	ResourceKind         string
	HardLimit            int64
	VerificationReserve  int64
	WorkerConsumed       int64
	VerificationConsumed int64
	OverrunBlocked       bool
	UpdatedAt            string
}

type BudgetReservation struct {
	ReservationID string
	OperationID   string
	TaskID        string
	ResourceKind  string
	Purpose       string
	Amount        int64
	Status        string
	SettledAmount *int64
	Provenance    string
	CreatedAt     string
	UpdatedAt     string
}

type FindingRecord struct {
	FindingID        string
	TaskID           string
	ContractRevision int64
	AttemptID        string
	Kind             string
	Resolved         bool
	DetailJSON       string
	CreatedAt        string
	ResolvedAt       string
}

type ArtifactRefRecord struct {
	ArtifactID         string
	TaskID             string
	ContractRevision   int64
	AttemptID          string
	Kind               string
	Digest             string
	VerificationStatus string
	SizeBytes          int64
	CreatedAt          string
}

type EventRecord struct {
	Seq              int64
	EventID          string
	TaskID           string
	ContractRevision int64
	AttemptID        string
	OperationID      string
	EventType        string
	Actor            string
	PayloadJSON      string
	CreatedAt        string
}

type OperationCompletionRecord struct {
	InspectionJSON   string
	OperationID      string
	TaskID           string
	ContractRevision int64
	OutcomeClass     string
	ResultDigest     string
	UsageJSON        string
	CompletedAt      string
}

type AdmitResult struct {
	Task       TaskRecord
	Idempotent bool
}

type StartAttemptSpec struct {
	AttemptID       string
	ParentAttemptID string
	WorkerID        string
	LeaseID         string
}

type ReservationRequest struct {
	ReservationID string
	ResourceKind  string
	Purpose       string
	Amount        int64
}

// InspectionEvidence identifies a separately recorded inspection. Completion
// flags alone cannot establish that checks ran. I2 has no live inspector.
type InspectionEvidence struct {
	OperationID               string
	TaskID                    string
	ContractRevision          int64
	CandidateArtifactID       string
	CandidateDigest           string
	VerificationProfileDigest string
	AllChecksPassed           bool
	ScopePolicyPassed         bool
}

type IntentRequest struct {
	CandidateDigest      string
	TaskID               string
	ContractRevision     int64
	ExpectedState        string
	ExpectedStateVersion int64
	NextState            string
	OperationID          string
	OperationType        string
	PayloadDigest        string
	PolicyRevision       string
	ToolRef              string
	AttemptID            string
	StartAttempt         *StartAttemptSpec
	Reservations         []ReservationRequest
	CheckpointJSON       string
	EventID              string
	Actor                string
	Now                  time.Time
}

type UsageSettlement struct {
	ResourceKind string
	Known        bool
	ActualAmount int64
	Provenance   string
}

type CompletionRequest struct {
	Inspection           *InspectionEvidence
	TaskID               string
	ContractRevision     int64
	OperationID          string
	ExpectedState        string
	ExpectedStateVersion int64
	NextState            string
	OutcomeClass         string
	ResultDigest         string
	UsageJSON            string
	AttemptID            string
	AttemptFinalState    string
	Settlements          []UsageSettlement
	CheckpointJSON       string
	EventID              string
	Actor                string
	Now                  time.Time
}

type CompletionResult struct {
	Completion       OperationCompletionRecord
	Task             TaskRecord
	AlreadyCompleted bool
	OverrunDetected  bool
	UnknownHeld      bool
}

type ReconcileReport struct {
	InterruptedTasks     []string
	InconclusiveAttempts []string
	HeldReservations     []string
	UnfinishedOperations []string
}

type ReconcileBudgetRequest struct {
	TaskID        string
	ReservationID string
	ActualAmount  int64
	Provenance    string
	Actor         string
	EventID       string
	Now           time.Time
}

type CleanupReconciliationRequest struct {
	TaskID           string
	ContractRevision int64
	EvidenceRef      string
	Actor            string
	EventID          string
	Now              time.Time
}

type ResumeRequest struct {
	TaskID               string
	ContractRevision     int64
	ExpectedStateVersion int64
	Actor                string
	EventID              string
	Reason               string
	Now                  time.Time
}

// AdmitContract persists a validated contract revision as QUEUED with a
// non-dispatchable execution gate. Identical (task_id, revision, digest) is
// idempotent; conflicting bytes are rejected; higher revisions retain history,
// spent budgets, unresolved findings and cleanup obligations while invalidating
// prior qualification/authorization linkage.
func (s *Store) AdmitContract(ctx context.Context, parsed *contract.ParsedContract, eventID string, now time.Time) (AdmitResult, error) {
	if err := contract.VerifyParsedIntegrity(parsed); err != nil {
		return AdmitResult{}, fmt.Errorf("%w: %v", ErrContractConflict, err)
	}
	if strings.TrimSpace(eventID) == "" {
		return AdmitResult{}, errors.New("eventID is required")
	}
	ts := formatTime(now)
	c := parsed.Contract
	totalTools, err := c.TotalToolCallLimit()
	if err != nil {
		return AdmitResult{}, err
	}

	budgetSpecs := []struct {
		kind    string
		limit   int64
		reserve int64
	}{
		{ResourceLocalAttempts, c.Routing.MaxLocalAttempts, 0},
		{ResourceFrontierAttempts, c.Routing.MaxFrontierAttempts, 0},
		{ResourceTaskWallSeconds, c.Limits.TaskWallSeconds, c.Limits.VerificationReserve.TaskWallSeconds},
		{ResourceToolCalls, totalTools, c.Limits.VerificationReserve.ToolCalls},
		{ResourceOutputBytes, c.Limits.OutputBytes, c.Limits.VerificationReserve.OutputBytes},
		{ResourceFrontierMicros, c.Limits.FrontierSpendCapMicros, 0},
		{ResourceProviderTokens, c.Limits.ProviderTokenLimit, 0},
	}

	var res AdmitResult
	err = s.withImmediateTx(ctx, func(conn *sql.Conn) error {
		// Check if this exact (task_id, revision) already exists.
		var existingDigest string
		err := conn.QueryRowContext(ctx,
			`SELECT contract_digest FROM contract_revisions WHERE task_id = ? AND revision = ?`,
			c.TaskID, c.Revision,
		).Scan(&existingDigest)
		if err == nil {
			if existingDigest != parsed.Digest {
				return fmt.Errorf("%w: task=%s rev=%d", ErrContractConflict, c.TaskID, c.Revision)
			}
			task, err := getTaskConn(ctx, conn, c.TaskID)
			if err != nil {
				return err
			}
			res = AdmitResult{Task: task, Idempotent: true}
			return nil
		}
		if !errors.Is(err, sql.ErrNoRows) {
			return fmt.Errorf("lookup contract revision: %w", err)
		}

		// Check if task already exists (revision upgrade path).
		existingTask, taskErr := getTaskConn(ctx, conn, c.TaskID)
		taskExists := taskErr == nil
		if taskErr != nil && !errors.Is(taskErr, ErrNotFound) {
			return taskErr
		}

		if taskExists {
			if c.Revision < existingTask.CurrentRevision {
				return fmt.Errorf("%w: got rev %d, current %d", ErrStaleRevision, c.Revision, existingTask.CurrentRevision)
			}
			if existingTask.State == TaskStateRunning || existingTask.State == TaskStateInspecting {
				return fmt.Errorf("%w: task %s is %s", ErrTaskActive, c.TaskID, existingTask.State)
			}
		}

		if _, err := conn.ExecContext(ctx, `
			INSERT INTO contract_revisions (
				task_id, revision, contract_digest, schema_version, raw_bytes,
				repository_id, base_commit, verification_profile_id, verification_profile_digest,
				sandbox_profile_id, image_digest, local_worker_id,
				authorized_by, authorized_at, policy_revision, frontier_allowed, admitted_at
			) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)`,
			c.TaskID, c.Revision, parsed.Digest, c.SchemaVersion, parsed.RawBytes,
			c.Repository.RepositoryID, c.Repository.BaseCommit,
			c.Verification.VerificationProfileID, c.Verification.VerificationProfileDigest,
			c.Execution.SandboxProfileID, c.Execution.ImageDigest, c.Routing.LocalWorkerID,
			c.Authorization.AuthorizedBy, c.Authorization.AuthorizedAt, c.Authorization.PolicyRevision, ts,
		); err != nil {
			return fmt.Errorf("insert contract_revision: %w", err)
		}

		if !taskExists {
			if _, err := conn.ExecContext(ctx, `
				INSERT INTO tasks (
					task_id, current_revision, contract_digest, state, state_version,
					execution_gate, cleanup_required, qualification_ref, checkpoint_json, created_at, updated_at
				) VALUES (?, ?, ?, ?, 1, ?, 0, NULL, '{}', ?, ?)`,
				c.TaskID, c.Revision, parsed.Digest, TaskStateQueued, GateBlockedUnqualified, ts, ts,
			); err != nil {
				return fmt.Errorf("insert task: %w", err)
			}

			for _, b := range budgetSpecs {
				if _, err := conn.ExecContext(ctx, `
					INSERT INTO budget_accounts (
						task_id, resource_kind, hard_limit, verification_reserve,
						worker_consumed, verification_consumed, overrun_blocked, updated_at
					) VALUES (?, ?, ?, ?, 0, 0, 0, ?)`,
					c.TaskID, b.kind, b.limit, b.reserve, ts,
				); err != nil {
					return fmt.Errorf("insert budget account %s: %w", b.kind, err)
				}
			}
		} else {
			// Revision upgrade: preserve history, consumed budgets, cleanup_required,
			// unresolved findings, and ambiguous reservations; invalidate prior
			// qualification_ref and reset non-obligation gate to BLOCKED_UNQUALIFIED.
			newGate := GateBlockedUnqualified
			if existingTask.ExecutionGate == GateBlockedCleanup ||
				existingTask.ExecutionGate == GateBlockedAmbiguous ||
				existingTask.ExecutionGate == GateBlockedBudgetOverrun {
				newGate = existingTask.ExecutionGate
			}
			newState := existingTask.State
			if existingTask.CleanupRequired {
				newState = TaskStateBlocked
				newGate = GateBlockedCleanup
			}

			// Verify new budget limits do not erase or violate already consumed/reserved amounts.
			for _, b := range budgetSpecs {
				acct, err := getBudgetAccountConn(ctx, conn, c.TaskID, b.kind)
				if errors.Is(err, ErrNotFound) {
					if _, err := conn.ExecContext(ctx, `
						INSERT INTO budget_accounts (
							task_id, resource_kind, hard_limit, verification_reserve,
							worker_consumed, verification_consumed, overrun_blocked, updated_at
						) VALUES (?, ?, ?, ?, 0, 0, 0, ?)`,
						c.TaskID, b.kind, b.limit, b.reserve, ts,
					); err != nil {
						return fmt.Errorf("insert new budget account %s: %w", b.kind, err)
					}
					continue
				}
				if err != nil {
					return err
				}
				wRes, vRes, err := sumHeldReservationsConn(ctx, conn, c.TaskID, b.kind)
				if err != nil {
					return err
				}
				wUsed, ok := checkedAdd(acct.WorkerConsumed, wRes)
				if !ok {
					return ErrBudgetOverflow
				}
				vUsed, ok := checkedAdd(acct.VerificationConsumed, vRes)
				if !ok {
					return ErrBudgetOverflow
				}
				totalUsed, ok := checkedAdd(wUsed, vUsed)
				if !ok {
					return ErrBudgetOverflow
				}
				newWorkerCap := b.limit - b.reserve
				if b.limit < totalUsed || newWorkerCap < wUsed {
					return fmt.Errorf("%w: revision %d lowers %s limit (%d, reserve %d) below committed usage (worker=%d total=%d)",
						ErrBudgetExceeded, c.Revision, b.kind, b.limit, b.reserve, wUsed, totalUsed)
				}
				if _, err := conn.ExecContext(ctx, `
					UPDATE budget_accounts
					SET hard_limit = ?, verification_reserve = ?, updated_at = ?
					WHERE task_id = ? AND resource_kind = ?`,
					b.limit, b.reserve, ts, c.TaskID, b.kind,
				); err != nil {
					return fmt.Errorf("update budget limits %s: %w", b.kind, err)
				}
			}

			if _, err := conn.ExecContext(ctx, `
				UPDATE tasks
				SET current_revision = ?, contract_digest = ?, state = ?, state_version = state_version + 1,
					execution_gate = ?, qualification_ref = NULL, updated_at = ?
				WHERE task_id = ?`,
				c.Revision, parsed.Digest, newState, newGate, ts, c.TaskID,
			); err != nil {
				return fmt.Errorf("update task revision: %w", err)
			}
		}

		payload, _ := json.Marshal(map[string]any{
			"contract_digest": parsed.Digest,
			"revision":        c.Revision,
			"upgrade":         taskExists,
		})
		if err := insertEventConn(ctx, conn, EventRecord{
			EventID:          eventID,
			TaskID:           c.TaskID,
			ContractRevision: c.Revision,
			EventType:        "CONTRACT_ADMITTED",
			Actor:            c.Authorization.AuthorizedBy,
			PayloadJSON:      string(payload),
			CreatedAt:        ts,
		}); err != nil {
			return err
		}

		task, err := getTaskConn(ctx, conn, c.TaskID)
		if err != nil {
			return err
		}
		res = AdmitResult{Task: task, Idempotent: false}
		return nil
	})
	return res, err
}

// CommitIntent atomically persists a task state transition, optional new attempt,
// immutable operation intent, multi-resource budget reservations and audit event.
// No worker is dispatched by I2.
func (s *Store) CommitIntent(ctx context.Context, req IntentRequest) (TaskRecord, error) {
	if req.TaskID == "" || req.OperationID == "" || req.EventID == "" {
		return TaskRecord{}, errors.New("task_id, operation_id and event_id are required")
	}
	if req.NextState == "ACCEPTED" {
		return TaskRecord{}, fmt.Errorf("%w: ACCEPTED transition is not supplied by I2", ErrInvalidTransition)
	}
	if req.NextState == TaskStateAwaitingReview {
		return TaskRecord{}, fmt.Errorf("%w: AWAITING_REVIEW requires a verified inspection completion, not an intent", ErrInvalidTransition)
	}
	if req.CheckpointJSON == "" {
		req.CheckpointJSON = "{}"
	}
	ts := formatTime(req.Now)

	// Derive authoritative reservation purpose from trusted operation semantics.
	expectedPurpose := deriveOperationPurpose(req.OperationType, req.NextState)

	// Validate reservation request list for duplicates/negatives and trusted purpose.
	seenKinds := make(map[string]struct{}, len(req.Reservations)+1)
	reservations := make([]ReservationRequest, 0, len(req.Reservations)+1)
	for _, r := range req.Reservations {
		if r.ResourceKind == ResourceLocalAttempts && (req.StartAttempt == nil || r.Amount != 1) {
			return TaskRecord{}, fmt.Errorf("%w: attempt reservations require exactly one new attempt", ErrInvalidBudgetAmount)
		}
		if r.ReservationID == "" || r.ResourceKind == "" {
			return TaskRecord{}, fmt.Errorf("%w: reservation_id and resource_kind required", ErrInvalidBudgetAmount)
		}
		if r.Amount <= 0 {
			return TaskRecord{}, fmt.Errorf("%w: amount must be > 0, got %d", ErrInvalidBudgetAmount, r.Amount)
		}
		if r.Purpose != PurposeWorker && r.Purpose != PurposeVerification {
			return TaskRecord{}, fmt.Errorf("%w: invalid purpose %q", ErrInvalidBudgetAmount, r.Purpose)
		}
		if r.Purpose != expectedPurpose {
			return TaskRecord{}, fmt.Errorf("%w: reservation purpose %q rejected for operation %q (expected %q)",
				ErrInvalidBudgetAmount, r.Purpose, req.OperationType, expectedPurpose)
		}
		if _, dup := seenKinds[r.ResourceKind]; dup {
			return TaskRecord{}, fmt.Errorf("%w: %s", ErrDuplicateResource, r.ResourceKind)
		}
		seenKinds[r.ResourceKind] = struct{}{}
		reservations = append(reservations, r)
	}
	// Atomically enforce attempt limits whenever a new attempt is started.
	if req.StartAttempt != nil {
		if _, hasAttemptRes := seenKinds[ResourceLocalAttempts]; !hasAttemptRes {
			reservations = append(reservations, ReservationRequest{
				ReservationID: "res-attempt-" + req.OperationID,
				ResourceKind:  ResourceLocalAttempts,
				Purpose:       PurposeWorker,
				Amount:        1,
			})
		}
	}

	var updated TaskRecord
	err := s.withImmediateTx(ctx, func(conn *sql.Conn) error {
		task, err := getTaskConn(ctx, conn, req.TaskID)
		if err != nil {
			return err
		}
		if req.ContractRevision != task.CurrentRevision {
			return fmt.Errorf("%w: got %d want %d", ErrStaleRevision, req.ContractRevision, task.CurrentRevision)
		}
		if task.State != req.ExpectedState || task.StateVersion != req.ExpectedStateVersion {
			return fmt.Errorf("%w: got (%s, v%d) want (%s, v%d)",
				ErrStaleState, task.State, task.StateVersion, req.ExpectedState, req.ExpectedStateVersion)
		}
		readOnlyReview := req.OperationType == "review_evidence" && req.NextState == TaskStateInspecting && req.StartAttempt == nil && req.AttemptID == "" && len(reservations) == 0
		if req.OperationType == "review_evidence" && !readOnlyReview {
			return fmt.Errorf("%w: evidence review cannot reserve resources or start attempts", ErrInvalidTransition)
		}
		overrun, err := hasBudgetOverrunConn(ctx, conn, req.TaskID)
		if err != nil {
			return err
		}
		unknown, err := hasUnknownUsageConn(ctx, conn, req.TaskID)
		if err != nil {
			return err
		}
		if overrun || task.CleanupRequired || task.ExecutionGate == GateBlockedCleanup || task.ExecutionGate == GateBlockedBudgetOverrun ||
			((unknown || task.ExecutionGate == GateBlockedAmbiguous) && !readOnlyReview) {
			return fmt.Errorf("%w: gate=%s cleanup_required=%v", ErrGateBlocked, task.ExecutionGate, task.CleanupRequired)
		}

		if task.State == TaskStateBlocked && !readOnlyReview {
			return ErrGateBlocked
		}
		if task.State == TaskStateCancelled || task.State == TaskStateFailed || task.State == TaskStateRejected || task.State == TaskStateAwaitingReview {
			return ErrInvalidTransition
		}
		if !readOnlyReview && req.StartAttempt == nil && req.AttemptID == "" {
			return ErrAttemptRequired
		}
		if req.StartAttempt != nil && req.AttemptID != "" && req.StartAttempt.AttemptID != req.AttemptID {
			return ErrIdentityMismatch
		}
		if readOnlyReview {
			var active bool
			if err := conn.QueryRowContext(ctx, "SELECT EXISTS(SELECT 1 FROM attempts WHERE task_id=? AND state=?)", req.TaskID, AttemptStateActive).Scan(&active); err != nil {
				return err
			}
			if active {
				return ErrGateBlocked
			}
		} else {
			if task.State != TaskStateQueued && task.State != TaskStateRunning && task.State != TaskStateInspecting {
				return ErrInvalidTransition
			}
			if req.NextState != TaskStateRunning && req.NextState != TaskStateInspecting {
				return ErrInvalidTransition
			}
			var policy string
			if err := conn.QueryRowContext(ctx, `SELECT policy_revision FROM contract_revisions WHERE task_id=? AND revision=?`, req.TaskID, req.ContractRevision).Scan(&policy); err != nil {
				return err
			}
			if req.PolicyRevision != policy {
				return ErrGateBlocked
			}
		}
		attemptID := req.AttemptID
		if req.StartAttempt != nil {
			// Attempt eligibility derives from durable attempts, never resource prices.
			var used int64
			if err := conn.QueryRowContext(ctx, `SELECT COUNT(*) FROM attempts WHERE task_id = ?`, req.TaskID).Scan(&used); err != nil {
				return err
			}
			acct, err := getBudgetAccountConn(ctx, conn, req.TaskID, ResourceLocalAttempts)
			if err != nil {
				return err
			}
			if used >= acct.HardLimit {
				return ErrBudgetExceeded
			}
			sa := req.StartAttempt
			if strings.TrimSpace(sa.AttemptID) == "" || strings.TrimSpace(sa.WorkerID) == "" || strings.TrimSpace(sa.LeaseID) == "" {
				return errors.New("start_attempt requires attempt_id, worker_id and lease_id")
			}
			attemptID = sa.AttemptID
			var parentVal any
			if sa.ParentAttemptID != "" {
				// Enforce parent attempt belongs to the same task.
				var parentTask string
				if err := conn.QueryRowContext(ctx,
					`SELECT task_id FROM attempts WHERE attempt_id = ?`, sa.ParentAttemptID,
				).Scan(&parentTask); err != nil {
					if errors.Is(err, sql.ErrNoRows) {
						return fmt.Errorf("%w: parent_attempt_id %q not found", ErrIdentityMismatch, sa.ParentAttemptID)
					}
					return err
				}
				if parentTask != req.TaskID {
					return fmt.Errorf("%w: parent_attempt_id %q belongs to task %q", ErrIdentityMismatch, sa.ParentAttemptID, parentTask)
				}
				parentVal = sa.ParentAttemptID
			}
			if _, err := conn.ExecContext(ctx, `
				INSERT INTO attempts (
					attempt_id, task_id, contract_revision, parent_attempt_id,
					worker_id, lease_id, owner_session_id, state, started_at, ended_at
				) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)`,
				sa.AttemptID, req.TaskID, req.ContractRevision, parentVal,
				sa.WorkerID, sa.LeaseID, s.ownerSessionID(), AttemptStateActive, ts,
			); err != nil {
				if isUniqueConstraint(err) && strings.Contains(err.Error(), "attempts") {
					return fmt.Errorf("%w: %v", ErrActiveAttemptExists, err)
				}
				return fmt.Errorf("insert attempt: %w", err)
			}
			if err := s.injectFault("after_attempt_insert"); err != nil {
				return err
			}
		} else if attemptID != "" {
			if task.State != TaskStateRunning && task.State != TaskStateInspecting {
				return ErrAttemptRequired
			}
			if err := s.activeAttempt(ctx, conn, task, attemptID); err != nil {
				return err
			}
		}

		var attemptVal any
		if attemptID != "" {
			attemptVal = attemptID
		}
		if _, err := conn.ExecContext(ctx, `
			INSERT INTO operation_intents (
				operation_id, task_id, contract_revision, attempt_id, owner_session_id,
				operation_type, payload_digest, policy_revision, tool_ref, created_at, state_version, candidate_digest
			) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
			req.OperationID, req.TaskID, req.ContractRevision, attemptVal, s.ownerSessionID(),
			req.OperationType, req.PayloadDigest, req.PolicyRevision, req.ToolRef, ts, task.StateVersion+1, req.CandidateDigest,
		); err != nil {
			return fmt.Errorf("insert operation_intent: %w", err)
		}
		if err := s.injectFault("after_intent_insert"); err != nil {
			return err
		}

		// Atomically validate and insert all resource reservations for this operation.
		for i, r := range reservations {
			acct, err := getBudgetAccountConn(ctx, conn, req.TaskID, r.ResourceKind)
			if err != nil {
				return fmt.Errorf("budget account %s: %w", r.ResourceKind, err)
			}
			if acct.OverrunBlocked {
				return fmt.Errorf("%w: resource %s", ErrBudgetBlocked, r.ResourceKind)
			}
			wRes, vRes, err := sumHeldReservationsConn(ctx, conn, req.TaskID, r.ResourceKind)
			if err != nil {
				return err
			}
			if err := checkReservationFits(acct, wRes, vRes, r.Purpose, r.Amount); err != nil {
				return fmt.Errorf("resource %s: %w", r.ResourceKind, err)
			}
			if _, err := conn.ExecContext(ctx, `
				INSERT INTO budget_reservations (
					reservation_id, operation_id, task_id, resource_kind, purpose,
					amount, status, settled_amount, provenance, created_at, updated_at
				) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, '', ?, ?)`,
				r.ReservationID, req.OperationID, req.TaskID, r.ResourceKind, r.Purpose,
				r.Amount, ReservationActive, ts, ts,
			); err != nil {
				return fmt.Errorf("insert budget_reservation %s: %w", r.ResourceKind, err)
			}
			if err := s.injectFault(fmt.Sprintf("after_reservation_%d", i)); err != nil {
				return err
			}
		}
		if err := s.injectFault("after_reservations_insert"); err != nil {
			return err
		}

		resExec, err := conn.ExecContext(ctx, `
			UPDATE tasks
			SET state = ?, state_version = state_version + 1, checkpoint_json = ?, updated_at = ?
			WHERE task_id = ? AND state = ? AND state_version = ?`,
			req.NextState, req.CheckpointJSON, ts,
			req.TaskID, req.ExpectedState, req.ExpectedStateVersion,
		)
		if err != nil {
			return fmt.Errorf("update task state: %w", err)
		}
		affected, _ := resExec.RowsAffected()
		if affected != 1 {
			return ErrStaleState
		}
		if err := s.injectFault("after_task_update"); err != nil {
			return err
		}

		payload, _ := json.Marshal(map[string]any{
			"from_state":     req.ExpectedState,
			"to_state":       req.NextState,
			"operation_type": req.OperationType,
			"reservations":   len(req.Reservations),
		})
		if err := insertEventConn(ctx, conn, EventRecord{
			EventID:          req.EventID,
			TaskID:           req.TaskID,
			ContractRevision: req.ContractRevision,
			AttemptID:        attemptID,
			OperationID:      req.OperationID,
			EventType:        "OPERATION_INTENT_COMMITTED",
			Actor:            req.Actor,
			PayloadJSON:      string(payload),
			CreatedAt:        ts,
		}); err != nil {
			return err
		}
		if err := s.injectFault("after_event_insert"); err != nil {
			return err
		}

		updated, err = getTaskConn(ctx, conn, req.TaskID)
		return err
	})
	return updated, err
}

// CommitCompletion atomically records an immutable operation completion, settles
// budget reservations (holding unknown usage conservatively and blocking on
// observed overruns without discarding evidence), updates attempt/task state,
// and appends an audit event. Identical replays return AlreadyCompleted=true
// with no double charging; conflicting completions fail closed.
func (s *Store) CommitCompletion(ctx context.Context, req CompletionRequest) (CompletionResult, error) {
	if req.TaskID == "" || req.OperationID == "" || req.EventID == "" {
		return CompletionResult{}, errors.New("task_id, operation_id and event_id are required")
	}
	if req.NextState == "ACCEPTED" {
		return CompletionResult{}, fmt.Errorf("%w: ACCEPTED transition is not supplied by I2", ErrInvalidTransition)
	}
	if req.UsageJSON == "" {
		req.UsageJSON = "{}"
	}
	if req.CheckpointJSON == "" {
		req.CheckpointJSON = "{}"
	}
	ts := formatTime(req.Now)

	inspectionBytes, _ := json.Marshal(req.Inspection)
	inspectionJSON := string(inspectionBytes)
	settlementByKind, settlementsDigest, err := validateAndDigestSettlements(req.Settlements)
	if err != nil {
		return CompletionResult{}, err
	}

	var out CompletionResult
	err = s.withImmediateTx(ctx, func(conn *sql.Conn) error {
		// 1. Check idempotent replay or conflict on existing completion.
		var existing OperationCompletionRecord
		var existingSettleDigest string
		err := conn.QueryRowContext(ctx, `
			SELECT operation_id, task_id, contract_revision, outcome_class, result_digest, usage_json, settlements_digest, inspection_json, completed_at
			FROM operation_completions WHERE operation_id = ?`, req.OperationID,
		).Scan(&existing.OperationID, &existing.TaskID, &existing.ContractRevision,
			&existing.OutcomeClass, &existing.ResultDigest, &existing.UsageJSON, &existingSettleDigest, &existing.InspectionJSON, &existing.CompletedAt)
		if err == nil {
			if existing.TaskID == req.TaskID &&
				existing.ContractRevision == req.ContractRevision &&
				existing.OutcomeClass == req.OutcomeClass &&
				existing.ResultDigest == req.ResultDigest &&
				existing.UsageJSON == req.UsageJSON &&
				existingSettleDigest == settlementsDigest && existing.InspectionJSON == inspectionJSON {
				task, err := getTaskConn(ctx, conn, req.TaskID)
				if err != nil {
					return err
				}
				out = CompletionResult{
					Completion:       existing,
					Task:             task,
					AlreadyCompleted: true,
				}
				return nil
			}
			return fmt.Errorf("%w: operation_id=%s", ErrCompletionConflict, req.OperationID)
		}
		if !errors.Is(err, sql.ErrNoRows) {
			return fmt.Errorf("lookup operation_completion: %w", err)
		}

		// 2. Verify intent exists and matches exact (task_id, contract_revision).
		var intentTask, intentOpType string
		var intentRev, intentVersion int64
		var candidateDigest string
		var intentAttempt sql.NullString
		if err := conn.QueryRowContext(ctx, `
			SELECT task_id, contract_revision, attempt_id, operation_type, state_version, candidate_digest
			FROM operation_intents WHERE operation_id = ?`, req.OperationID,
		).Scan(&intentTask, &intentRev, &intentAttempt, &intentOpType, &intentVersion, &candidateDigest); err != nil {
			if errors.Is(err, sql.ErrNoRows) {
				return fmt.Errorf("%w: operation_intent %q not found", ErrNotFound, req.OperationID)
			}
			return err
		}
		if intentTask != req.TaskID || intentRev != req.ContractRevision {
			return fmt.Errorf("%w: intent %q belongs to (%s, rev %d), not (%s, rev %d)",
				ErrIdentityMismatch, req.OperationID, intentTask, intentRev, req.TaskID, req.ContractRevision)
		}
		if req.AttemptID != "" {
			if !intentAttempt.Valid {
				return fmt.Errorf("%w: attempt %q cannot be attached to attempt-less intent %q",
					ErrIdentityMismatch, req.AttemptID, req.OperationID)
			}
			if req.AttemptID != intentAttempt.String {
				return fmt.Errorf("%w: attempt %q does not match intent attempt %q",
					ErrIdentityMismatch, req.AttemptID, intentAttempt.String)
			}
		}

		task, err := getTaskConn(ctx, conn, req.TaskID)
		if err != nil {
			return err
		}
		if req.ContractRevision != task.CurrentRevision {
			return fmt.Errorf("%w: completion revision %d != current revision %d (use RecordLateCompletion for late evidence)",
				ErrStaleRevision, req.ContractRevision, task.CurrentRevision)
		}
		if req.ExpectedState == "" || req.ExpectedStateVersion <= 0 {
			return fmt.Errorf("%w: expected_state and expected_state_version are required for CommitCompletion", ErrStaleState)
		}
		if task.State != req.ExpectedState || task.StateVersion != req.ExpectedStateVersion {
			return fmt.Errorf("%w: got (%s, v%d) want (%s, v%d)",
				ErrStaleState, task.State, task.StateVersion, req.ExpectedState, req.ExpectedStateVersion)
		}
		if task.StateVersion != intentVersion {
			return fmt.Errorf("%w: intent version %d != task version %d (use RecordLateCompletion)", ErrStaleState, intentVersion, task.StateVersion)
		}
		if !intentAttempt.Valid && intentOpType != "review_evidence" {
			return ErrAttemptRequired
		}
		if intentOpType == "review_evidence" && (len(req.Settlements) != 0 || req.NextState == TaskStateRunning) {
			return fmt.Errorf("%w: evidence review is read-only", ErrInvalidTransition)
		}
		if intentAttempt.Valid {
			if err := s.activeAttempt(ctx, conn, task, intentAttempt.String); err != nil {
				return err
			}
		}
		if req.NextState == TaskStateRunning && (!intentAttempt.Valid || req.AttemptFinalState != "" || req.OutcomeClass != OutcomeSucceeded) {
			return ErrAttemptRequired
		}
		if req.AttemptFinalState == AttemptStateActive || (!intentAttempt.Valid && req.AttemptFinalState != "") {
			return ErrInvalidTransition
		}
		if intentAttempt.Valid && req.AttemptFinalState == "" && req.NextState != TaskStateRunning && (req.NextState != TaskStateInspecting || req.OutcomeClass != OutcomeSucceeded) {
			req.AttemptFinalState = AttemptStateInconclusive
			if req.OutcomeClass == OutcomeSucceeded {
				req.AttemptFinalState = AttemptStateCompleted
			}
		}
		if req.NextState == TaskStateAwaitingReview {
			if intentAttempt.Valid && req.AttemptFinalState != AttemptStateCompleted {
				return ErrGateBlocked
			}
			if err := verifyCandidateGateConn(ctx, conn, req, intentOpType, candidateDigest); err != nil {
				return err
			}
		}

		if req.Inspection != nil && req.NextState != TaskStateAwaitingReview {
			if intentOpType == "review_evidence" {
				return ErrGateBlocked
			}
			if err := verifyCandidateGateConn(ctx, conn, req, intentOpType, candidateDigest); err != nil {
				return err
			}
		}
		// 3. Insert immutable operation_completion.
		if _, err := conn.ExecContext(ctx, `
			INSERT INTO operation_completions (
				operation_id, task_id, contract_revision, outcome_class, result_digest, usage_json, settlements_digest, inspection_json, completed_at
			) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
			req.OperationID, req.TaskID, req.ContractRevision, req.OutcomeClass, req.ResultDigest, req.UsageJSON, settlementsDigest, inspectionJSON, ts,
		); err != nil {
			return fmt.Errorf("insert operation_completion: %w", err)
		}
		if err := s.injectFault("after_completion_insert"); err != nil {
			return err
		}

		// 4. Settle all active reservations AND account for any unreserved observed usage.
		reservations, err := listOperationReservationsConn(ctx, conn, req.OperationID)
		if err != nil {
			return err
		}
		for _, r := range reservations {
			if r.Status == ReservationHeldAmbiguous {
				return fmt.Errorf("%w: operation %q has recovered HELD_AMBIGUOUS reservation %q (use RecordLateCompletion)",
					ErrStaleState, req.OperationID, r.ReservationID)
			}
		}

		defaultPurpose := deriveOperationPurpose(intentOpType, "")
		overrunDetected, unknownHeld, err := settleCompletionUsageConn(
			ctx, conn, req.TaskID, req.ContractRevision, req.OperationID, intentAttempt.String,
			defaultPurpose, reservations, settlementByKind, false, ts,
		)
		if err != nil {
			return err
		}
		if err := s.injectFault("after_budget_settle"); err != nil {
			return err
		}

		// 5. Update attempt if requested.
		targetAttempt := req.AttemptID
		if targetAttempt == "" && intentAttempt.Valid {
			targetAttempt = intentAttempt.String
		}
		if targetAttempt != "" && req.AttemptFinalState != "" {
			if _, err := conn.ExecContext(ctx, `
				UPDATE attempts SET state = ?, ended_at = ?
				WHERE attempt_id = ? AND task_id = ? AND contract_revision = ?`,
				req.AttemptFinalState, ts, targetAttempt, req.TaskID, req.ContractRevision,
			); err != nil {
				return fmt.Errorf("update attempt %s: %w", targetAttempt, err)
			}
		}

		// 6. Compute resulting task state & gate. Overruns and unknown usage
		// block further spending conservatively without discarding evidence.
		persistedOverrun, err := hasBudgetOverrunConn(ctx, conn, req.TaskID)
		if err != nil {
			return err
		}
		persistedUnknown, err := hasUnknownUsageConn(ctx, conn, req.TaskID)
		if err != nil {
			return err
		}
		nextState := req.NextState
		nextGate := task.ExecutionGate
		if overrunDetected || persistedOverrun {
			nextState = TaskStateBlocked
			nextGate = GateBlockedBudgetOverrun
		} else if (unknownHeld || persistedUnknown) && nextGate != GateBlockedBudgetOverrun && nextGate != GateBlockedCleanup {
			nextGate = GateBlockedAmbiguous
			if nextState == TaskStateRunning {
				nextState = TaskStateBlocked
			}
		}

		if targetAttempt != "" && nextState == TaskStateBlocked && req.AttemptFinalState == "" {
			if _, err := conn.ExecContext(ctx, `UPDATE attempts SET state=?, ended_at=? WHERE attempt_id=? AND state=?`, AttemptStateInconclusive, ts, targetAttempt, AttemptStateActive); err != nil {
				return err
			}
		}
		if _, err := conn.ExecContext(ctx, `
			UPDATE tasks
			SET state = ?, state_version = state_version + 1, execution_gate = ?,
				checkpoint_json = ?, updated_at = ?
			WHERE task_id = ?`,
			nextState, nextGate, req.CheckpointJSON, ts, req.TaskID,
		); err != nil {
			return fmt.Errorf("update task completion: %w", err)
		}
		if err := s.injectFault("after_task_update"); err != nil {
			return err
		}

		payload, _ := json.Marshal(map[string]any{
			"outcome_class":    req.OutcomeClass,
			"result_digest":    req.ResultDigest,
			"next_state":       nextState,
			"overrun_detected": overrunDetected,
			"unknown_held":     unknownHeld,
		})
		if err := insertEventConn(ctx, conn, EventRecord{
			EventID:          req.EventID,
			TaskID:           req.TaskID,
			ContractRevision: req.ContractRevision,
			AttemptID:        targetAttempt,
			OperationID:      req.OperationID,
			EventType:        "OPERATION_COMPLETION_COMMITTED",
			Actor:            req.Actor,
			PayloadJSON:      string(payload),
			CreatedAt:        ts,
		}); err != nil {
			return err
		}

		updatedTask, err := getTaskConn(ctx, conn, req.TaskID)
		if err != nil {
			return err
		}
		out = CompletionResult{
			Completion: OperationCompletionRecord{
				OperationID:      req.OperationID,
				TaskID:           req.TaskID,
				ContractRevision: req.ContractRevision,
				OutcomeClass:     req.OutcomeClass,
				ResultDigest:     req.ResultDigest,
				UsageJSON:        req.UsageJSON,
				InspectionJSON:   inspectionJSON,
				CompletedAt:      ts,
			},
			Task:             updatedTask,
			AlreadyCompleted: false,
			OverrunDetected:  overrunDetected,
			UnknownHeld:      unknownHeld,
		}
		return nil
	})
	return out, err
}

// RecordLateCompletion preserves late-arriving completion evidence for an
// operation that was interrupted, recovered, or superseded by a newer contract
// revision. It accounts for late observed usage (settling HELD_AMBIGUOUS
// reservations and recording unreserved usage) exactly once without overwriting
// current task state or revision (except blocking further spending on overrun).
func (s *Store) RecordLateCompletion(ctx context.Context, req CompletionRequest) (CompletionResult, error) {
	if req.TaskID == "" || req.OperationID == "" || req.EventID == "" {
		return CompletionResult{}, errors.New("task_id, operation_id and event_id are required")
	}
	if req.UsageJSON == "" {
		req.UsageJSON = "{}"
	}
	ts := formatTime(req.Now)

	inspectionBytes, _ := json.Marshal(req.Inspection)
	inspectionJSON := string(inspectionBytes)
	settlementByKind, settlementsDigest, err := validateAndDigestSettlements(req.Settlements)
	if err != nil {
		return CompletionResult{}, err
	}

	var out CompletionResult
	err = s.withImmediateTx(ctx, func(conn *sql.Conn) error {
		var existing OperationCompletionRecord
		var existingSettleDigest string
		err := conn.QueryRowContext(ctx, `
			SELECT operation_id, task_id, contract_revision, outcome_class, result_digest, usage_json, settlements_digest, inspection_json, completed_at
			FROM operation_completions WHERE operation_id = ?`, req.OperationID,
		).Scan(&existing.OperationID, &existing.TaskID, &existing.ContractRevision,
			&existing.OutcomeClass, &existing.ResultDigest, &existing.UsageJSON, &existingSettleDigest, &existing.InspectionJSON, &existing.CompletedAt)
		if err == nil {
			if existing.TaskID == req.TaskID &&
				existing.ContractRevision == req.ContractRevision &&
				existing.OutcomeClass == req.OutcomeClass &&
				existing.ResultDigest == req.ResultDigest &&
				existing.UsageJSON == req.UsageJSON &&
				existingSettleDigest == settlementsDigest && existing.InspectionJSON == inspectionJSON {
				task, err := getTaskConn(ctx, conn, req.TaskID)
				if err != nil {
					return err
				}
				out = CompletionResult{Completion: existing, Task: task, AlreadyCompleted: true}
				return nil
			}
			return fmt.Errorf("%w: operation_id=%s", ErrCompletionConflict, req.OperationID)
		}
		if !errors.Is(err, sql.ErrNoRows) {
			return fmt.Errorf("lookup operation_completion: %w", err)
		}

		var intentTask, intentOpType string
		var intentRev int64
		var intentAttempt sql.NullString
		if err := conn.QueryRowContext(ctx, `
			SELECT task_id, contract_revision, attempt_id, operation_type
			FROM operation_intents WHERE operation_id = ?`, req.OperationID,
		).Scan(&intentTask, &intentRev, &intentAttempt, &intentOpType); err != nil {
			if errors.Is(err, sql.ErrNoRows) {
				return fmt.Errorf("%w: operation_intent %q not found", ErrNotFound, req.OperationID)
			}
			return err
		}
		if intentTask != req.TaskID || intentRev != req.ContractRevision {
			return fmt.Errorf("%w: intent %q belongs to (%s, rev %d), not (%s, rev %d)",
				ErrIdentityMismatch, req.OperationID, intentTask, intentRev, req.TaskID, req.ContractRevision)
		}
		if req.AttemptID != "" {
			if !intentAttempt.Valid || req.AttemptID != intentAttempt.String {
				return fmt.Errorf("%w: attempt %q does not match intent attempt", ErrIdentityMismatch, req.AttemptID)
			}
		}

		// A current operation must close through the normal transaction.
		var current bool
		if err := conn.QueryRowContext(ctx, `SELECT i.state_version=t.state_version AND i.contract_revision=t.current_revision FROM operation_intents i JOIN tasks t USING(task_id) WHERE operation_id=?`, req.OperationID).Scan(&current); err != nil {
			return err
		}
		if current || (!intentAttempt.Valid && intentOpType == "review_evidence" && len(req.Settlements) > 0) {
			return ErrInvalidTransition
		}
		if _, err := conn.ExecContext(ctx, `
			INSERT INTO operation_completions (
				operation_id, task_id, contract_revision, outcome_class, result_digest, usage_json, settlements_digest, inspection_json, completed_at
			) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
			req.OperationID, req.TaskID, req.ContractRevision, req.OutcomeClass, req.ResultDigest, req.UsageJSON, settlementsDigest, inspectionJSON, ts,
		); err != nil {
			return fmt.Errorf("insert late operation_completion: %w", err)
		}

		reservations, err := listOperationReservationsConn(ctx, conn, req.OperationID)
		if err != nil {
			return err
		}
		defaultPurpose := deriveOperationPurpose(intentOpType, "")
		overrunDetected, unknownHeld, err := settleCompletionUsageConn(
			ctx, conn, req.TaskID, req.ContractRevision, req.OperationID, intentAttempt.String,
			defaultPurpose, reservations, settlementByKind, true, ts,
		)
		if err != nil {
			return err
		}

		// Preserve current task state and revision; only escalate execution_gate on overrun.
		if overrunDetected {
			if _, err := conn.ExecContext(ctx, `
				UPDATE tasks SET state = ?, execution_gate = ?, state_version = state_version + 1, updated_at = ?
				WHERE task_id = ?`,
				TaskStateBlocked, GateBlockedBudgetOverrun, ts, req.TaskID,
			); err != nil {
				return err
			}
		}

		if unknownHeld {
			if _, err := conn.ExecContext(ctx, `UPDATE tasks SET execution_gate = ?, updated_at = ? WHERE task_id = ? AND execution_gate NOT IN (?, ?)`, GateBlockedAmbiguous, ts, req.TaskID, GateBlockedBudgetOverrun, GateBlockedCleanup); err != nil {
				return err
			}
		}
		payload, _ := json.Marshal(map[string]any{
			"outcome_class":    req.OutcomeClass,
			"result_digest":    req.ResultDigest,
			"late":             true,
			"overrun_detected": overrunDetected,
			"unknown_held":     unknownHeld,
		})
		if err := insertEventConn(ctx, conn, EventRecord{
			EventID:          req.EventID,
			TaskID:           req.TaskID,
			ContractRevision: req.ContractRevision,
			AttemptID:        intentAttempt.String,
			OperationID:      req.OperationID,
			EventType:        "LATE_OPERATION_COMPLETION_RECORDED",
			Actor:            req.Actor,
			PayloadJSON:      string(payload),
			CreatedAt:        ts,
		}); err != nil {
			return err
		}

		task, err := getTaskConn(ctx, conn, req.TaskID)
		if err != nil {
			return err
		}
		out = CompletionResult{
			Completion: OperationCompletionRecord{
				OperationID:      req.OperationID,
				TaskID:           req.TaskID,
				ContractRevision: req.ContractRevision,
				OutcomeClass:     req.OutcomeClass,
				ResultDigest:     req.ResultDigest,
				UsageJSON:        req.UsageJSON,
				InspectionJSON:   inspectionJSON,
				CompletedAt:      ts,
			},
			Task:             task,
			AlreadyCompleted: false,
			OverrunDetected:  overrunDetected,
			UnknownHeld:      unknownHeld,
		}
		return nil
	})
	return out, err
}

// ReconcileInterrupted transitions any interrupted RUNNING/INSPECTING tasks,
// ACTIVE attempts, and unsettled intents/reservations into conservative
// INCONCLUSIVE / BLOCKED / HELD_AMBIGUOUS states.
//
// Amendment #2: Caller MUST hold an active exclusive OwnershipLease for this
// database. Independent inspection/test handles cannot invoke recovery.
func (s *Store) ReconcileInterrupted(ctx context.Context, lease *OwnershipLease, now time.Time) (ReconcileReport, error) {
	if lease == nil || !lease.Active(s.dbPath) {
		return ReconcileReport{}, ErrOwnershipRequired
	}
	ts := formatTime(now)
	var report ReconcileReport

	err := s.withImmediateTx(ctx, func(conn *sql.Conn) error {
		// 0. Fence against recovering live work owned by the caller's own active session.
		if sid := lease.SessionID(); sid != "" {
			var liveAttempts, liveIntents int
			if err := conn.QueryRowContext(ctx,
				`SELECT COUNT(*) FROM attempts WHERE state = ? AND owner_session_id = ?`,
				AttemptStateActive, sid,
			).Scan(&liveAttempts); err != nil {
				return err
			}
			if err := conn.QueryRowContext(ctx, `
				SELECT COUNT(*)
				FROM operation_intents i
				LEFT JOIN operation_completions c ON c.operation_id = i.operation_id
				WHERE c.operation_id IS NULL AND i.owner_session_id = ?`, sid,
			).Scan(&liveIntents); err != nil {
				return err
			}
			if liveAttempts > 0 || liveIntents > 0 {
				return fmt.Errorf("%w: live_attempts=%d live_intents=%d", ErrLiveWorkActive, liveAttempts, liveIntents)
			}
		}

		// 1. Mark all ACTIVE attempts from prior/unowned sessions INCONCLUSIVE.
		rows, err := conn.QueryContext(ctx,
			`SELECT attempt_id, task_id, contract_revision FROM attempts WHERE state = ?`, AttemptStateActive)
		if err != nil {
			return fmt.Errorf("query active attempts: %w", err)
		}
		type activeAtt struct {
			id, taskID string
			rev        int64
		}
		var activeAttempts []activeAtt
		for rows.Next() {
			var a activeAtt
			if err := rows.Scan(&a.id, &a.taskID, &a.rev); err != nil {
				rows.Close()
				return err
			}
			activeAttempts = append(activeAttempts, a)
		}
		rows.Close()

		for _, a := range activeAttempts {
			if _, err := conn.ExecContext(ctx,
				`UPDATE attempts SET state = ?, ended_at = ? WHERE attempt_id = ?`,
				AttemptStateInconclusive, ts, a.id,
			); err != nil {
				return err
			}
			report.InconclusiveAttempts = append(report.InconclusiveAttempts, a.id)
		}

		// 2. Find any operation_intents lacking an operation_completions row.
		intentRows, err := conn.QueryContext(ctx, `
			SELECT i.operation_id, i.task_id, i.contract_revision, COALESCE(i.attempt_id, '')
			FROM operation_intents i
			LEFT JOIN operation_completions c ON c.operation_id = i.operation_id
			WHERE c.operation_id IS NULL`)
		if err != nil {
			return fmt.Errorf("query unfinished intents: %w", err)
		}
		type unfinIntent struct {
			opID, taskID, attemptID string
			rev                     int64
		}
		var unfinished []unfinIntent
		affectedTasks := make(map[string]int64)
		for _, a := range activeAttempts {
			affectedTasks[a.taskID] = a.rev
		}
		for intentRows.Next() {
			var u unfinIntent
			if err := intentRows.Scan(&u.opID, &u.taskID, &u.rev, &u.attemptID); err != nil {
				intentRows.Close()
				return err
			}
			unfinished = append(unfinished, u)
			affectedTasks[u.taskID] = u.rev
		}
		intentRows.Close()

		for _, u := range unfinished {
			report.UnfinishedOperations = append(report.UnfinishedOperations, u.opID)
			// Hold all ACTIVE reservations for this unfinished operation conservatively.
			resRows, err := conn.QueryContext(ctx,
				`SELECT reservation_id FROM budget_reservations WHERE operation_id = ? AND status = ?`,
				u.opID, ReservationActive)
			if err != nil {
				return err
			}
			var resIDs []string
			for resRows.Next() {
				var rid string
				if err := resRows.Scan(&rid); err != nil {
					resRows.Close()
					return err
				}
				resIDs = append(resIDs, rid)
			}
			resRows.Close()
			for _, rid := range resIDs {
				if _, err := conn.ExecContext(ctx, `
					UPDATE budget_reservations
					SET status = ?, provenance = 'interrupted_unknown', updated_at = ?
					WHERE reservation_id = ?`,
					ReservationHeldAmbiguous, ts, rid,
				); err != nil {
					return err
				}
				report.HeldReservations = append(report.HeldReservations, rid)
			}
		}

		// 3. Find all tasks currently RUNNING or INSPECTING (plus any with unfinished intents).
		taskRows, err := conn.QueryContext(ctx, `
			SELECT task_id, current_revision, state
			FROM tasks WHERE state IN (?, ?)`, TaskStateRunning, TaskStateInspecting)
		if err != nil {
			return fmt.Errorf("query interrupted tasks: %w", err)
		}
		for taskRows.Next() {
			var tid, st string
			var rev int64
			if err := taskRows.Scan(&tid, &rev, &st); err != nil {
				taskRows.Close()
				return err
			}
			affectedTasks[tid] = rev
		}
		taskRows.Close()

		for tid, rev := range affectedTasks {
			task, err := getTaskConn(ctx, conn, tid)
			if err != nil {
				return err
			}
			if task.State == TaskStateBlocked && task.CleanupRequired {
				continue
			}
			if _, err := conn.ExecContext(ctx, `
				UPDATE tasks
				SET state = ?, state_version = state_version + 1,
					execution_gate = ?, cleanup_required = 1, updated_at = ?
				WHERE task_id = ?`,
				TaskStateBlocked, GateBlockedCleanup, ts, tid,
			); err != nil {
				return err
			}
			detail, _ := json.Marshal(map[string]any{
				"reason":       "interrupted_execution_requires_reconciliation_and_cleanup",
				"prior_state":  task.State,
				"recovered_by": lease.OwnerID(),
			})
			if err := insertFindingConn(ctx, conn, FindingRecord{
				FindingID:        fmt.Sprintf("cleanup-%s-%d", tid, now.UTC().UnixNano()),
				TaskID:           tid,
				ContractRevision: rev,
				Kind:             FindingCleanupObligation,
				Resolved:         false,
				DetailJSON:       string(detail),
				CreatedAt:        ts,
			}); err != nil {
				return err
			}
			if err := insertEventConn(ctx, conn, EventRecord{
				EventID:          fmt.Sprintf("evt-recover-%s-%d", tid, now.UTC().UnixNano()),
				TaskID:           tid,
				ContractRevision: rev,
				EventType:        "INTERRUPTED_WORK_BLOCKED",
				Actor:            lease.OwnerID(),
				PayloadJSON:      string(detail),
				CreatedAt:        ts,
			}); err != nil {
				return err
			}
			report.InterruptedTasks = append(report.InterruptedTasks, tid)
		}
		return nil
	})
	return report, err
}

// ReconcileBudgetReservation settles a HELD_AMBIGUOUS reservation once trusted
// reconciliation establishes the actual consumed amount.
func (s *Store) ReconcileBudgetReservation(ctx context.Context, req ReconcileBudgetRequest) (BudgetAccount, error) {
	if req.ActualAmount < 0 {
		return BudgetAccount{}, ErrInvalidBudgetAmount
	}
	if strings.TrimSpace(req.Provenance) == "" || strings.TrimSpace(req.Actor) == "" || strings.TrimSpace(req.EventID) == "" {
		return BudgetAccount{}, errors.New("provenance, actor and event_id are required")
	}
	ts := formatTime(req.Now)

	var updated BudgetAccount
	err := s.withImmediateTx(ctx, func(conn *sql.Conn) error {
		var r BudgetReservation
		if err := conn.QueryRowContext(ctx, `
			SELECT reservation_id, operation_id, task_id, resource_kind, purpose, amount, status
			FROM budget_reservations WHERE reservation_id = ? AND task_id = ?`,
			req.ReservationID, req.TaskID,
		).Scan(&r.ReservationID, &r.OperationID, &r.TaskID, &r.ResourceKind, &r.Purpose, &r.Amount, &r.Status); err != nil {
			if errors.Is(err, sql.ErrNoRows) {
				return ErrNotFound
			}
			return err
		}
		if r.Status != ReservationHeldAmbiguous {
			return fmt.Errorf("reservation %s is %s, not %s", r.ReservationID, r.Status, ReservationHeldAmbiguous)
		}

		if r.ResourceKind == ResourceLocalAttempts {
			req.ActualAmount = 1
			req.Provenance = "controller_attempt_count"
		}

		acct, err := getBudgetAccountConn(ctx, conn, req.TaskID, r.ResourceKind)
		if err != nil {
			return err
		}
		var newW, newV int64
		var ok bool
		if r.Purpose == PurposeWorker {
			newW, ok = checkedAdd(acct.WorkerConsumed, req.ActualAmount)
			newV = acct.VerificationConsumed
		} else {
			newW = acct.WorkerConsumed
			newV, ok = checkedAdd(acct.VerificationConsumed, req.ActualAmount)
		}
		if !ok {
			return ErrBudgetOverflow
		}
		newTotal, ok := checkedAdd(newW, newV)
		if !ok {
			return ErrBudgetOverflow
		}
		workerCap := acct.HardLimit - acct.VerificationReserve
		isOverrun := req.ActualAmount > r.Amount || newTotal > acct.HardLimit || (r.Purpose == PurposeWorker && newW > workerCap)

		resStatus := ReservationSettled
		overrunFlag := 0
		if acct.OverrunBlocked || isOverrun {
			overrunFlag = 1
		}
		if isOverrun {
			resStatus = ReservationSettledOverrun
		}

		if _, err := conn.ExecContext(ctx, `
			UPDATE budget_accounts
			SET worker_consumed = ?, verification_consumed = ?, overrun_blocked = ?, updated_at = ?
			WHERE task_id = ? AND resource_kind = ?`,
			newW, newV, overrunFlag, ts, req.TaskID, r.ResourceKind,
		); err != nil {
			return err
		}
		if _, err := conn.ExecContext(ctx, `
			UPDATE budget_reservations
			SET status = ?, settled_amount = ?, provenance = ?, updated_at = ?
			WHERE reservation_id = ?`,
			resStatus, req.ActualAmount, req.Provenance, ts, r.ReservationID,
		); err != nil {
			return err
		}

		if _, err := conn.ExecContext(ctx, `UPDATE findings SET resolved = 1, resolved_at = ? WHERE finding_id = ? AND task_id = ? AND kind = ?`, ts, "amb-"+r.OperationID+"-"+r.ResourceKind, req.TaskID, FindingUsageUnknown); err != nil {
			return err
		}
		task, err := getTaskConn(ctx, conn, req.TaskID)
		if err != nil {
			return err
		}
		if isOverrun {
			if _, err := conn.ExecContext(ctx, `
				UPDATE tasks SET state = ?, execution_gate = ?, state_version = state_version + 1, updated_at = ?
				WHERE task_id = ?`,
				TaskStateBlocked, GateBlockedBudgetOverrun, ts, req.TaskID,
			); err != nil {
				return err
			}
		}

		payload, _ := json.Marshal(map[string]any{
			"reservation_id": req.ReservationID,
			"resource_kind":  r.ResourceKind,
			"actual_amount":  req.ActualAmount,
			"provenance":     req.Provenance,
			"overrun":        isOverrun,
		})
		if err := insertEventConn(ctx, conn, EventRecord{
			EventID:          req.EventID,
			TaskID:           req.TaskID,
			ContractRevision: task.CurrentRevision,
			OperationID:      r.OperationID,
			EventType:        "BUDGET_RESERVATION_RECONCILED",
			Actor:            req.Actor,
			PayloadJSON:      string(payload),
			CreatedAt:        ts,
		}); err != nil {
			return err
		}
		updated, err = getBudgetAccountConn(ctx, conn, req.TaskID, r.ResourceKind)
		return err
	})
	return updated, err
}

// RecordCleanupReconciliation records trusted external cleanup evidence,
// clearing cleanup_required and resolving CLEANUP_OBLIGATION findings.
// It does NOT automatically resume the task or grant runtime qualification.
func (s *Store) RecordCleanupReconciliation(ctx context.Context, req CleanupReconciliationRequest) (TaskRecord, error) {
	if strings.TrimSpace(req.EvidenceRef) == "" || strings.TrimSpace(req.Actor) == "" || strings.TrimSpace(req.EventID) == "" {
		return TaskRecord{}, errors.New("evidence_ref, actor and event_id are required")
	}
	ts := formatTime(req.Now)
	var updated TaskRecord
	err := s.withImmediateTx(ctx, func(conn *sql.Conn) error {
		task, err := getTaskConn(ctx, conn, req.TaskID)
		if err != nil {
			return err
		}
		if req.ContractRevision != task.CurrentRevision {
			return fmt.Errorf("%w: got %d want %d", ErrStaleRevision, req.ContractRevision, task.CurrentRevision)
		}
		if _, err := conn.ExecContext(ctx, `
			UPDATE findings SET resolved = 1, resolved_at = ?
			WHERE task_id = ? AND kind = ? AND resolved = 0`,
			ts, req.TaskID, FindingCleanupObligation,
		); err != nil {
			return err
		}

		newGate := GateBlockedUnqualified
		if task.ExecutionGate == GateBlockedBudgetOverrun {
			newGate = GateBlockedBudgetOverrun
		} else {
			hasAmb, err := hasUnresolvedAmbiguityConn(ctx, conn, req.TaskID)
			if err != nil {
				return err
			}
			if hasAmb {
				newGate = GateBlockedAmbiguous
			}
		}
		if _, err := conn.ExecContext(ctx, `
			UPDATE tasks
			SET cleanup_required = 0, execution_gate = ?, state_version = state_version + 1, updated_at = ?
			WHERE task_id = ?`,
			newGate, ts, req.TaskID,
		); err != nil {
			return err
		}

		payload, _ := json.Marshal(map[string]any{
			"evidence_ref": req.EvidenceRef,
		})
		if err := insertEventConn(ctx, conn, EventRecord{
			EventID:          req.EventID,
			TaskID:           req.TaskID,
			ContractRevision: req.ContractRevision,
			EventType:        "CLEANUP_RECONCILED",
			Actor:            req.Actor,
			PayloadJSON:      string(payload),
			CreatedAt:        ts,
		}); err != nil {
			return err
		}
		updated, err = getTaskConn(ctx, conn, req.TaskID)
		return err
	})
	return updated, err
}

// ExplicitResume moves a BLOCKED task back to QUEUED only after cleanup is
// reconciled and no unresolved blocking findings remain. Execution gate stays
// non-dispatchable (BLOCKED_UNQUALIFIED) in I2.
func (s *Store) ExplicitResume(ctx context.Context, req ResumeRequest) (TaskRecord, error) {
	if strings.TrimSpace(req.Actor) == "" || strings.TrimSpace(req.EventID) == "" {
		return TaskRecord{}, errors.New("actor and event_id are required")
	}
	ts := formatTime(req.Now)
	var updated TaskRecord
	err := s.withImmediateTx(ctx, func(conn *sql.Conn) error {
		task, err := getTaskConn(ctx, conn, req.TaskID)
		if err != nil {
			return err
		}
		if req.ContractRevision != task.CurrentRevision {
			return fmt.Errorf("%w: got %d want %d", ErrStaleRevision, req.ContractRevision, task.CurrentRevision)
		}
		if task.State != TaskStateBlocked || task.StateVersion != req.ExpectedStateVersion {
			return fmt.Errorf("%w: got (%s, v%d)", ErrStaleState, task.State, task.StateVersion)
		}
		overrun, err := hasBudgetOverrunConn(ctx, conn, req.TaskID)
		if err != nil {
			return err
		}
		if overrun || task.ExecutionGate == GateBlockedBudgetOverrun {
			return ErrBudgetBlocked
		}
		if task.CleanupRequired {
			return fmt.Errorf("%w: unresolved cleanup obligation", ErrGateBlocked)
		}
		var blockingFindings int
		if err := conn.QueryRowContext(ctx, `
			SELECT COUNT(*) FROM findings
			WHERE task_id = ? AND resolved = 0 AND kind IN (?, ?, ?, ?, ?)`,
			req.TaskID, FindingCleanupObligation, FindingBudgetOverrun, FindingUnresolvedGate, FindingAmbiguity, FindingUsageUnknown,
		).Scan(&blockingFindings); err != nil {
			return err
		}
		if blockingFindings > 0 {
			return fmt.Errorf("%w: %d unresolved blocking finding(s)", ErrGateBlocked, blockingFindings)
		}
		var heldReservations int
		if err := conn.QueryRowContext(ctx, `
			SELECT COUNT(*) FROM budget_reservations
			WHERE task_id = ? AND status = ?`,
			req.TaskID, ReservationHeldAmbiguous,
		).Scan(&heldReservations); err != nil {
			return err
		}
		if heldReservations > 0 {
			return fmt.Errorf("%w: %d unreconciled HELD_AMBIGUOUS reservation(s)", ErrGateBlocked, heldReservations)
		}
		var unfinishedOps int
		if err := conn.QueryRowContext(ctx, `
			SELECT COUNT(*)
			FROM operation_intents i
			LEFT JOIN operation_completions c ON c.operation_id = i.operation_id
			WHERE i.task_id = ? AND c.operation_id IS NULL`,
			req.TaskID,
		).Scan(&unfinishedOps); err != nil {
			return err
		}
		if unfinishedOps > 0 {
			return fmt.Errorf("%w: %d unfinished/unreconciled operation(s)", ErrGateBlocked, unfinishedOps)
		}

		if _, err := conn.ExecContext(ctx, `
			UPDATE tasks
			SET state = ?, execution_gate = ?, state_version = state_version + 1, updated_at = ?
			WHERE task_id = ? AND state = ? AND state_version = ?`,
			TaskStateQueued, GateBlockedUnqualified, ts,
			req.TaskID, TaskStateBlocked, req.ExpectedStateVersion,
		); err != nil {
			return err
		}
		payload, _ := json.Marshal(map[string]any{"reason": req.Reason})
		if err := insertEventConn(ctx, conn, EventRecord{
			EventID:          req.EventID,
			TaskID:           req.TaskID,
			ContractRevision: req.ContractRevision,
			EventType:        "TASK_EXPLICITLY_RESUMED",
			Actor:            req.Actor,
			PayloadJSON:      string(payload),
			CreatedAt:        ts,
		}); err != nil {
			return err
		}
		updated, err = getTaskConn(ctx, conn, req.TaskID)
		return err
	})
	return updated, err
}

// RecordFinding persists a finding or completed decision bound to (task_id, contract_revision).
func (s *Store) RecordFinding(ctx context.Context, f FindingRecord) error {
	if f.FindingID == "" || f.TaskID == "" || f.Kind == "" {
		return errors.New("finding_id, task_id and kind are required")
	}
	if f.DetailJSON == "" {
		f.DetailJSON = "{}"
	}
	if f.CreatedAt == "" {
		f.CreatedAt = time.Now().UTC().Format(time.RFC3339Nano)
	}
	return s.withImmediateTx(ctx, func(conn *sql.Conn) error {
		task, err := getTaskConn(ctx, conn, f.TaskID)
		if err != nil {
			return err
		}
		if f.ContractRevision != task.CurrentRevision {
			return fmt.Errorf("%w: finding revision %d != current %d", ErrStaleRevision, f.ContractRevision, task.CurrentRevision)
		}
		return insertFindingConn(ctx, conn, f)
	})
}

// RecordArtifactRef persists an opaque artifact reference bound to (task_id, contract_revision, optional attempt_id).
func (s *Store) RecordArtifactRef(ctx context.Context, a ArtifactRefRecord) error {
	if a.ArtifactID == "" || a.TaskID == "" || a.Kind == "" || a.Digest == "" {
		return errors.New("artifact_id, task_id, kind and digest are required")
	}
	if a.SizeBytes < 0 {
		return errors.New("size_bytes must be >= 0")
	}
	if a.CreatedAt == "" {
		a.CreatedAt = time.Now().UTC().Format(time.RFC3339Nano)
	}
	return s.withImmediateTx(ctx, func(conn *sql.Conn) error {
		task, err := getTaskConn(ctx, conn, a.TaskID)
		if err != nil {
			return err
		}
		if a.ContractRevision != task.CurrentRevision {
			return fmt.Errorf("%w: artifact revision %d != current %d", ErrStaleRevision, a.ContractRevision, task.CurrentRevision)
		}
		var attVal any
		if a.AttemptID != "" {
			var aTask string
			var aRev int64
			if err := conn.QueryRowContext(ctx,
				`SELECT task_id, contract_revision FROM attempts WHERE attempt_id = ?`, a.AttemptID,
			).Scan(&aTask, &aRev); err != nil {
				if errors.Is(err, sql.ErrNoRows) {
					return fmt.Errorf("%w: attempt %q not found", ErrIdentityMismatch, a.AttemptID)
				}
				return err
			}
			if aTask != a.TaskID || aRev != a.ContractRevision {
				return fmt.Errorf("%w: attempt %q belongs to (%s, rev %d)", ErrIdentityMismatch, a.AttemptID, aTask, aRev)
			}
			attVal = a.AttemptID
		}
		_, err = conn.ExecContext(ctx, `
			INSERT INTO artifact_refs (
				artifact_id, task_id, contract_revision, attempt_id,
				kind, digest, verification_status, size_bytes, created_at
			) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
			a.ArtifactID, a.TaskID, a.ContractRevision, attVal,
			a.Kind, a.Digest, a.VerificationStatus, a.SizeBytes, a.CreatedAt,
		)
		return err
	})
}

// Read helpers.

func (s *Store) GetTask(ctx context.Context, taskID string) (TaskRecord, error) {
	conn, err := s.db.Conn(ctx)
	if err != nil {
		return TaskRecord{}, err
	}
	defer conn.Close()
	return getTaskConn(ctx, conn, taskID)
}

func (s *Store) GetContractRevision(ctx context.Context, taskID string, rev int64) (ContractRevisionRecord, error) {
	var r ContractRevisionRecord
	err := s.db.QueryRowContext(ctx, `
		SELECT task_id, revision, contract_digest, schema_version, raw_bytes,
			repository_id, base_commit, verification_profile_id, verification_profile_digest,
			sandbox_profile_id, image_digest, local_worker_id,
			authorized_by, authorized_at, policy_revision, admitted_at
		FROM contract_revisions WHERE task_id = ? AND revision = ?`, taskID, rev,
	).Scan(&r.TaskID, &r.Revision, &r.ContractDigest, &r.SchemaVersion, &r.RawBytes,
		&r.RepositoryID, &r.BaseCommit, &r.VerificationProfileID, &r.VerificationProfileDigest,
		&r.SandboxProfileID, &r.ImageDigest, &r.LocalWorkerID,
		&r.AuthorizedBy, &r.AuthorizedAt, &r.PolicyRevision, &r.AdmittedAt)
	if errors.Is(err, sql.ErrNoRows) {
		return r, ErrNotFound
	}
	return r, err
}

func (s *Store) GetBudgetAccount(ctx context.Context, taskID, resourceKind string) (BudgetAccount, error) {
	conn, err := s.db.Conn(ctx)
	if err != nil {
		return BudgetAccount{}, err
	}
	defer conn.Close()
	return getBudgetAccountConn(ctx, conn, taskID, resourceKind)
}

func (s *Store) ListReservations(ctx context.Context, taskID string) ([]BudgetReservation, error) {
	rows, err := s.db.QueryContext(ctx, `
		SELECT reservation_id, operation_id, task_id, resource_kind, purpose,
			amount, status, settled_amount, provenance, created_at, updated_at
		FROM budget_reservations WHERE task_id = ? ORDER BY created_at, reservation_id`, taskID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []BudgetReservation
	for rows.Next() {
		var r BudgetReservation
		var settled sql.NullInt64
		if err := rows.Scan(&r.ReservationID, &r.OperationID, &r.TaskID, &r.ResourceKind, &r.Purpose,
			&r.Amount, &r.Status, &settled, &r.Provenance, &r.CreatedAt, &r.UpdatedAt); err != nil {
			return nil, err
		}
		if settled.Valid {
			v := settled.Int64
			r.SettledAmount = &v
		}
		out = append(out, r)
	}
	return out, rows.Err()
}

func (s *Store) ListAttempts(ctx context.Context, taskID string) ([]AttemptRecord, error) {
	rows, err := s.db.QueryContext(ctx, `
		SELECT attempt_id, task_id, contract_revision, COALESCE(parent_attempt_id, ''),
			worker_id, lease_id, state, started_at, COALESCE(ended_at, '')
		FROM attempts WHERE task_id = ? ORDER BY started_at, attempt_id`, taskID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []AttemptRecord
	for rows.Next() {
		var a AttemptRecord
		if err := rows.Scan(&a.AttemptID, &a.TaskID, &a.ContractRevision, &a.ParentAttemptID,
			&a.WorkerID, &a.LeaseID, &a.State, &a.StartedAt, &a.EndedAt); err != nil {
			return nil, err
		}
		out = append(out, a)
	}
	return out, rows.Err()
}

func (s *Store) ListFindings(ctx context.Context, taskID string) ([]FindingRecord, error) {
	rows, err := s.db.QueryContext(ctx, `
		SELECT finding_id, task_id, contract_revision, COALESCE(attempt_id, ''),
			kind, resolved, detail_json, created_at, COALESCE(resolved_at, '')
		FROM findings WHERE task_id = ? ORDER BY created_at, finding_id`, taskID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []FindingRecord
	for rows.Next() {
		var f FindingRecord
		var res int
		if err := rows.Scan(&f.FindingID, &f.TaskID, &f.ContractRevision, &f.AttemptID,
			&f.Kind, &res, &f.DetailJSON, &f.CreatedAt, &f.ResolvedAt); err != nil {
			return nil, err
		}
		f.Resolved = res == 1
		out = append(out, f)
	}
	return out, rows.Err()
}

func (s *Store) ListArtifacts(ctx context.Context, taskID string) ([]ArtifactRefRecord, error) {
	rows, err := s.db.QueryContext(ctx, `
		SELECT artifact_id, task_id, contract_revision, COALESCE(attempt_id, ''),
			kind, digest, verification_status, size_bytes, created_at
		FROM artifact_refs WHERE task_id = ? ORDER BY created_at, artifact_id`, taskID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []ArtifactRefRecord
	for rows.Next() {
		var a ArtifactRefRecord
		if err := rows.Scan(&a.ArtifactID, &a.TaskID, &a.ContractRevision, &a.AttemptID,
			&a.Kind, &a.Digest, &a.VerificationStatus, &a.SizeBytes, &a.CreatedAt); err != nil {
			return nil, err
		}
		out = append(out, a)
	}
	return out, rows.Err()
}

func (s *Store) ListEvents(ctx context.Context, taskID string) ([]EventRecord, error) {
	rows, err := s.db.QueryContext(ctx, `
		SELECT seq, event_id, task_id, contract_revision, COALESCE(attempt_id, ''),
			COALESCE(operation_id, ''), event_type, actor, payload_json, created_at
		FROM events WHERE task_id = ? ORDER BY seq`, taskID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []EventRecord
	for rows.Next() {
		var e EventRecord
		if err := rows.Scan(&e.Seq, &e.EventID, &e.TaskID, &e.ContractRevision, &e.AttemptID,
			&e.OperationID, &e.EventType, &e.Actor, &e.PayloadJSON, &e.CreatedAt); err != nil {
			return nil, err
		}
		out = append(out, e)
	}
	return out, rows.Err()
}

// Internal helpers.

func getTaskConn(ctx context.Context, conn *sql.Conn, taskID string) (TaskRecord, error) {
	var t TaskRecord
	var cleanup int
	var qual sql.NullString
	err := conn.QueryRowContext(ctx, `
		SELECT task_id, current_revision, contract_digest, state, state_version,
			execution_gate, cleanup_required, qualification_ref, checkpoint_json, created_at, updated_at
		FROM tasks WHERE task_id = ?`, taskID,
	).Scan(&t.TaskID, &t.CurrentRevision, &t.ContractDigest, &t.State, &t.StateVersion,
		&t.ExecutionGate, &cleanup, &qual, &t.CheckpointJSON, &t.CreatedAt, &t.UpdatedAt)
	if errors.Is(err, sql.ErrNoRows) {
		return t, ErrNotFound
	}
	if err != nil {
		return t, err
	}
	t.CleanupRequired = cleanup == 1
	if qual.Valid {
		t.QualificationRef = qual.String
	}
	return t, nil
}

func getBudgetAccountConn(ctx context.Context, conn *sql.Conn, taskID, resourceKind string) (BudgetAccount, error) {
	var b BudgetAccount
	var overrun int
	err := conn.QueryRowContext(ctx, `
		SELECT task_id, resource_kind, hard_limit, verification_reserve,
			worker_consumed, verification_consumed, overrun_blocked, updated_at
		FROM budget_accounts WHERE task_id = ? AND resource_kind = ?`, taskID, resourceKind,
	).Scan(&b.TaskID, &b.ResourceKind, &b.HardLimit, &b.VerificationReserve,
		&b.WorkerConsumed, &b.VerificationConsumed, &overrun, &b.UpdatedAt)
	if errors.Is(err, sql.ErrNoRows) {
		return b, ErrNotFound
	}
	if err != nil {
		return b, err
	}
	b.OverrunBlocked = overrun == 1
	return b, nil
}

func sumHeldReservationsConn(ctx context.Context, conn *sql.Conn, taskID, resourceKind string) (workerHeld, verifHeld int64, err error) {
	rows, err := conn.QueryContext(ctx, `
		SELECT purpose, amount
		FROM budget_reservations
		WHERE task_id = ? AND resource_kind = ? AND status IN (?, ?)`,
		taskID, resourceKind, ReservationActive, ReservationHeldAmbiguous)
	if err != nil {
		return 0, 0, err
	}
	defer rows.Close()
	for rows.Next() {
		var purpose string
		var amt int64
		if err := rows.Scan(&purpose, &amt); err != nil {
			return 0, 0, err
		}
		var ok bool
		if purpose == PurposeWorker {
			workerHeld, ok = checkedAdd(workerHeld, amt)
		} else {
			verifHeld, ok = checkedAdd(verifHeld, amt)
		}
		if !ok {
			return 0, 0, ErrBudgetOverflow
		}
	}
	return workerHeld, verifHeld, rows.Err()
}

func listOperationReservationsConn(ctx context.Context, conn *sql.Conn, opID string) ([]BudgetReservation, error) {
	rows, err := conn.QueryContext(ctx, `
		SELECT reservation_id, operation_id, task_id, resource_kind, purpose, amount, status, settled_amount
		FROM budget_reservations WHERE operation_id = ? ORDER BY reservation_id`, opID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []BudgetReservation
	for rows.Next() {
		var r BudgetReservation
		if err := rows.Scan(&r.ReservationID, &r.OperationID, &r.TaskID, &r.ResourceKind, &r.Purpose, &r.Amount, &r.Status, &r.SettledAmount); err != nil {
			return nil, err
		}
		out = append(out, r)
	}
	return out, rows.Err()
}

// checkReservationFits enforces Amendment #4:
// - Workers cannot consume verification_reserve: worker_used + amount <= hard_limit - verification_reserve
// - Verification can use verification_reserve and is NOT double-counted against worker_cap
// - Combined worker + verification usage can never exceed hard_limit.
func checkReservationFits(acct BudgetAccount, workerHeld, verifHeld int64, purpose string, amount int64) error {
	if amount <= 0 {
		return ErrInvalidBudgetAmount
	}
	workerUsed, ok := checkedAdd(acct.WorkerConsumed, workerHeld)
	if !ok {
		return ErrBudgetOverflow
	}
	verifUsed, ok := checkedAdd(acct.VerificationConsumed, verifHeld)
	if !ok {
		return ErrBudgetOverflow
	}
	totalUsed, ok := checkedAdd(workerUsed, verifUsed)
	if !ok {
		return ErrBudgetOverflow
	}
	newTotal, ok := checkedAdd(totalUsed, amount)
	if !ok {
		return ErrBudgetOverflow
	}
	if newTotal > acct.HardLimit {
		return fmt.Errorf("%w: total usage %d + %d exceeds hard_limit %d", ErrBudgetExceeded, totalUsed, amount, acct.HardLimit)
	}
	if purpose == PurposeWorker {
		workerCap := acct.HardLimit - acct.VerificationReserve
		newWorker, ok := checkedAdd(workerUsed, amount)
		if !ok {
			return ErrBudgetOverflow
		}
		if newWorker > workerCap {
			return fmt.Errorf("%w: worker usage %d + %d exceeds worker allocation %d (verification_reserve=%d)",
				ErrBudgetExceeded, workerUsed, amount, workerCap, acct.VerificationReserve)
		}
	}
	return nil
}

func insertEventConn(ctx context.Context, conn *sql.Conn, e EventRecord) error {
	var attVal, opVal any
	if e.AttemptID != "" {
		attVal = e.AttemptID
	}
	if e.OperationID != "" {
		opVal = e.OperationID
	}
	_, err := conn.ExecContext(ctx, `
		INSERT INTO events (
			event_id, task_id, contract_revision, attempt_id, operation_id,
			event_type, actor, payload_json, created_at
		) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		e.EventID, e.TaskID, e.ContractRevision, attVal, opVal,
		e.EventType, e.Actor, e.PayloadJSON, e.CreatedAt,
	)
	return err
}

func insertFindingConn(ctx context.Context, conn *sql.Conn, f FindingRecord) error {
	var attVal, resAt any
	if f.AttemptID != "" {
		attVal = f.AttemptID
	}
	resolved := 0
	if f.Resolved {
		resolved = 1
		resAt = f.ResolvedAt
	}
	_, err := conn.ExecContext(ctx, `
		INSERT INTO findings (
			finding_id, task_id, contract_revision, attempt_id,
			kind, resolved, detail_json, created_at, resolved_at
		) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		f.FindingID, f.TaskID, f.ContractRevision, attVal,
		f.Kind, resolved, f.DetailJSON, f.CreatedAt, resAt,
	)
	return err
}

func checkedAdd(a, b int64) (int64, bool) {
	if a < 0 || b < 0 || a > math.MaxInt64-b {
		return 0, false
	}
	return a + b, true
}

func formatTime(t time.Time) string {
	if t.IsZero() {
		t = time.Now()
	}
	return t.UTC().Format(time.RFC3339Nano)
}

func deriveOperationPurpose(operationType, nextState string) string {
	if nextState == TaskStateRunning {
		return PurposeWorker
	}
	switch strings.ToLower(strings.TrimSpace(operationType)) {
	case "inspect", "inspection", "baseline_check", "verification", "verify":
		return PurposeVerification
	default:
		return PurposeWorker
	}
}

func validateAndDigestSettlements(settlements []UsageSettlement) (map[string]UsageSettlement, string, error) {
	byKind := make(map[string]UsageSettlement, len(settlements))
	sorted := make([]UsageSettlement, 0, len(settlements))
	for _, st := range settlements {
		if st.ResourceKind == "" {
			return nil, "", errors.New("settlement resource_kind required")
		}
		if st.Known && st.ActualAmount < 0 {
			return nil, "", fmt.Errorf("%w: negative actual amount %d for %s", ErrInvalidBudgetAmount, st.ActualAmount, st.ResourceKind)
		}
		if strings.TrimSpace(st.Provenance) == "" {
			return nil, "", fmt.Errorf("settlement provenance required for %s", st.ResourceKind)
		}
		if _, dup := byKind[st.ResourceKind]; dup {
			return nil, "", fmt.Errorf("%w: duplicate settlement for %s", ErrDuplicateResource, st.ResourceKind)
		}
		byKind[st.ResourceKind] = st
		sorted = append(sorted, st)
	}
	sort.Slice(sorted, func(i, j int) bool { return sorted[i].ResourceKind < sorted[j].ResourceKind })
	raw, _ := json.Marshal(sorted)
	sum := sha256.Sum256(raw)
	return byKind, "sha256:" + hex.EncodeToString(sum[:]), nil
}

func settleCompletionUsageConn(
	ctx context.Context,
	conn *sql.Conn,
	taskID string,
	contractRev int64,
	opID string,
	attemptID string,
	defaultPurpose string,
	reservations []BudgetReservation,
	settlementByKind map[string]UsageSettlement,
	allowHeldSettlement bool,
	ts string,
) (overrunDetected bool, unknownHeld bool, err error) {
	handledKinds := make(map[string]bool, len(reservations))

	for _, r := range reservations {
		handledKinds[r.ResourceKind] = true
		st, provided := settlementByKind[r.ResourceKind]
		if r.Status == ReservationSettled || r.Status == ReservationSettledOverrun {
			if provided && r.ResourceKind != ResourceLocalAttempts && (!st.Known || r.SettledAmount == nil || st.ActualAmount != *r.SettledAmount) {
				return false, false, fmt.Errorf("%w: reconciled usage differs for %s", ErrCompletionConflict, r.ResourceKind)
			}
			continue
		}
		if r.Status != ReservationActive && !(allowHeldSettlement && r.Status == ReservationHeldAmbiguous) {
			return false, false, fmt.Errorf("%w: reservation %s is %s", ErrCompletionConflict, r.ReservationID, r.Status)
		}
		// System-created attempt reservations count 1 attempt consumed automatically.
		if r.ResourceKind == ResourceLocalAttempts {
			st = UsageSettlement{
				ResourceKind: ResourceLocalAttempts,
				Known:        true,
				ActualAmount: 1,
				Provenance:   "controller_attempt_count",
			}
			provided = true
		}

		if !provided || !st.Known {
			unknownHeld = true
			prov := "unknown_omitted"
			if provided {
				prov = st.Provenance
			}
			if _, err := conn.ExecContext(ctx, `
				UPDATE budget_reservations
				SET status = ?, provenance = ?, updated_at = ?
				WHERE reservation_id = ?`,
				ReservationHeldAmbiguous, prov, ts, r.ReservationID,
			); err != nil {
				return false, false, fmt.Errorf("hold ambiguous reservation %s: %w", r.ReservationID, err)
			}
			detail, _ := json.Marshal(map[string]any{
				"operation_id":   opID,
				"reservation_id": r.ReservationID,
				"resource_kind":  r.ResourceKind,
				"held_amount":    r.Amount,
				"provenance":     prov,
			})
			if err := insertFindingConn(ctx, conn, FindingRecord{
				FindingID:        fmt.Sprintf("amb-%s-%s", opID, r.ResourceKind),
				TaskID:           taskID,
				ContractRevision: contractRev,
				AttemptID:        attemptID,
				Kind:             FindingUsageUnknown,
				Resolved:         false,
				DetailJSON:       string(detail),
				CreatedAt:        ts,
			}); err != nil {
				return false, false, err
			}
			continue
		}

		isOverrun, err := applyKnownUsageConn(ctx, conn, taskID, contractRev, opID, attemptID, r.ReservationID, r.ResourceKind, r.Purpose, r.Amount, st.ActualAmount, st.Provenance, ts)
		if err != nil {
			return false, false, err
		}
		if isOverrun {
			overrunDetected = true
		}
		resStatus := ReservationSettled
		if isOverrun {
			resStatus = ReservationSettledOverrun
		}
		if _, err := conn.ExecContext(ctx, `
			UPDATE budget_reservations
			SET status = ?, settled_amount = ?, provenance = ?, updated_at = ?
			WHERE reservation_id = ?`,
			resStatus, st.ActualAmount, st.Provenance, ts, r.ReservationID,
		); err != nil {
			return false, false, fmt.Errorf("settle reservation %s: %w", r.ReservationID, err)
		}
	}

	// Account for all remaining unreserved observed usage deterministically.
	unreservedKinds := make([]string, 0)
	for kind := range settlementByKind {
		if !handledKinds[kind] {
			unreservedKinds = append(unreservedKinds, kind)
		}
	}
	sort.Strings(unreservedKinds)

	for _, kind := range unreservedKinds {
		st := settlementByKind[kind]
		if !st.Known {
			unknownHeld = true
			detail, _ := json.Marshal(map[string]any{
				"operation_id":  opID,
				"resource_kind": kind,
				"unreserved":    true,
				"provenance":    st.Provenance,
			})
			if err := insertFindingConn(ctx, conn, FindingRecord{
				FindingID:        fmt.Sprintf("amb-unres-%s-%s", opID, kind),
				TaskID:           taskID,
				ContractRevision: contractRev,
				AttemptID:        attemptID,
				Kind:             FindingUsageUnknown,
				Resolved:         false,
				DetailJSON:       string(detail),
				CreatedAt:        ts,
			}); err != nil {
				return false, false, err
			}
			continue
		}
		isOverrun, err := applyKnownUsageConn(ctx, conn, taskID, contractRev, opID, attemptID, "", kind, defaultPurpose, 0, st.ActualAmount, st.Provenance, ts)
		if err != nil {
			return false, false, err
		}
		if isOverrun {
			overrunDetected = true
		}
	}

	return overrunDetected, unknownHeld, nil
}

func applyKnownUsageConn(
	ctx context.Context,
	conn *sql.Conn,
	taskID string,
	contractRev int64,
	opID, attemptID, reservationID, resourceKind, purpose string,
	reservedAmount, actualAmount int64,
	provenance, ts string,
) (bool, error) {
	acct, err := getBudgetAccountConn(ctx, conn, taskID, resourceKind)
	if err != nil {
		return false, err
	}
	var newWorkerConsumed, newVerifConsumed int64
	var ok bool
	if purpose == PurposeWorker {
		newWorkerConsumed, ok = checkedAdd(acct.WorkerConsumed, actualAmount)
		newVerifConsumed = acct.VerificationConsumed
	} else {
		newWorkerConsumed = acct.WorkerConsumed
		newVerifConsumed, ok = checkedAdd(acct.VerificationConsumed, actualAmount)
	}
	if !ok {
		return false, ErrBudgetOverflow
	}
	newTotalConsumed, ok := checkedAdd(newWorkerConsumed, newVerifConsumed)
	if !ok {
		return false, ErrBudgetOverflow
	}
	workerCap := acct.HardLimit - acct.VerificationReserve
	isOverrun := actualAmount > reservedAmount ||
		newTotalConsumed > acct.HardLimit ||
		(purpose == PurposeWorker && newWorkerConsumed > workerCap)

	overrunFlag := 0
	if acct.OverrunBlocked || isOverrun {
		overrunFlag = 1
	}
	if isOverrun {
		detail, _ := json.Marshal(map[string]any{
			"operation_id":       opID,
			"reservation_id":     reservationID,
			"resource_kind":      resourceKind,
			"purpose":            purpose,
			"reserved_amount":    reservedAmount,
			"actual_amount":      actualAmount,
			"hard_limit":         acct.HardLimit,
			"worker_cap":         workerCap,
			"new_total_consumed": newTotalConsumed,
			"provenance":         provenance,
		})
		if err := insertFindingConn(ctx, conn, FindingRecord{
			FindingID:        fmt.Sprintf("overrun-%s-%s", opID, resourceKind),
			TaskID:           taskID,
			ContractRevision: contractRev,
			AttemptID:        attemptID,
			Kind:             FindingBudgetOverrun,
			Resolved:         false,
			DetailJSON:       string(detail),
			CreatedAt:        ts,
		}); err != nil {
			return false, err
		}
	}

	if _, err := conn.ExecContext(ctx, `
		UPDATE budget_accounts
		SET worker_consumed = ?, verification_consumed = ?, overrun_blocked = ?, updated_at = ?
		WHERE task_id = ? AND resource_kind = ?`,
		newWorkerConsumed, newVerifConsumed, overrunFlag, ts, taskID, resourceKind,
	); err != nil {
		return false, fmt.Errorf("update budget account %s: %w", resourceKind, err)
	}
	return isOverrun, nil
}

func verifyCandidateGateConn(ctx context.Context, conn *sql.Conn, req CompletionRequest, operationType, candidateDigest string) error {
	taskID, rev := req.TaskID, req.ContractRevision
	if req.OutcomeClass != OutcomeSucceeded || req.ExpectedState != TaskStateInspecting || (operationType != "inspection" && operationType != "inspect" && operationType != "review_evidence") {
		return fmt.Errorf("%w: review requires a successful inspection operation", ErrGateBlocked)
	}
	evidence := req.Inspection
	if evidence == nil || (operationType != "review_evidence" && evidence.OperationID != req.OperationID) || evidence.TaskID != req.TaskID || evidence.ContractRevision != req.ContractRevision || candidateDigest == "" || evidence.CandidateDigest != candidateDigest || !evidence.AllChecksPassed || !evidence.ScopePolicyPassed || req.ResultDigest == "" {
		return fmt.Errorf("%w: missing or mismatched candidate inspection evidence", ErrGateBlocked)
	}
	if err := verifyInspectionRecord(ctx, conn, req, operationType); err != nil {
		return err
	}
	var profile string
	if err := conn.QueryRowContext(ctx, `SELECT verification_profile_digest FROM contract_revisions WHERE task_id = ? AND revision = ?`, taskID, rev).Scan(&profile); err != nil {
		return err
	}
	if evidence.VerificationProfileDigest != profile {
		return fmt.Errorf("%w: inspection profile mismatch", ErrGateBlocked)
	}
	var matches int
	if err := conn.QueryRowContext(ctx, `SELECT COUNT(*) FROM artifact_refs WHERE artifact_id = ? AND task_id = ? AND contract_revision = ? AND digest = ? AND kind = 'patch' AND verification_status = ?`, evidence.CandidateArtifactID, taskID, rev, candidateDigest, ArtifactVerified).Scan(&matches); err != nil {
		return err
	}
	if matches != 1 {
		return fmt.Errorf("%w: candidate artifact identity mismatch", ErrGateBlocked)
	}
	overrun, err := hasBudgetOverrunConn(ctx, conn, taskID)
	if err != nil {
		return err
	}
	if overrun {
		return ErrBudgetBlocked
	}
	task, err := getTaskConn(ctx, conn, taskID)
	if err != nil {
		return err
	}
	if task.CurrentRevision != rev {
		return fmt.Errorf("%w: got rev %d want %d", ErrStaleRevision, rev, task.CurrentRevision)
	}
	if task.CleanupRequired {
		return fmt.Errorf("%w: cleanup required", ErrGateBlocked)
	}
	var blockingFindings int
	if err := conn.QueryRowContext(ctx, `
		SELECT COUNT(*) FROM findings
		WHERE task_id = ? AND resolved = 0 AND kind IN (?, ?, ?, ?)`,
		taskID, FindingCleanupObligation, FindingBudgetOverrun, FindingUnresolvedGate, FindingAmbiguity,
	).Scan(&blockingFindings); err != nil {
		return err
	}
	if blockingFindings > 0 {
		return fmt.Errorf("%w: %d unresolved blocking finding(s)", ErrGateBlocked, blockingFindings)
	}
	rows, err := conn.QueryContext(ctx, `
		SELECT artifact_id, verification_status FROM artifact_refs
		WHERE task_id = ? AND contract_revision = ?`, taskID, rev)
	if err != nil {
		return err
	}
	defer rows.Close()
	verifiedCount := 0
	for rows.Next() {
		var id, st string
		if err := rows.Scan(&id, &st); err != nil {
			return err
		}
		if st == ArtifactInvalid || st == ArtifactUnverified {
			return fmt.Errorf("%w: artifact %s has status %s", ErrGateBlocked, id, st)
		}
		if st == ArtifactVerified {
			verifiedCount++
		}
	}
	if err := rows.Err(); err != nil {
		return err
	}
	if verifiedCount == 0 {
		return fmt.Errorf("%w: no verified candidate artifacts for revision %d", ErrGateBlocked, rev)
	}
	return nil
}

func hasUnresolvedAmbiguityConn(ctx context.Context, conn *sql.Conn, taskID string) (bool, error) {
	var n int
	if err := conn.QueryRowContext(ctx,
		`SELECT COUNT(*) FROM budget_reservations WHERE task_id = ? AND status = ?`,
		taskID, ReservationHeldAmbiguous,
	).Scan(&n); err != nil {
		return false, err
	}
	if n > 0 {
		return true, nil
	}
	if err := conn.QueryRowContext(ctx, `
		SELECT COUNT(*) FROM operation_intents i
		LEFT JOIN operation_completions c ON c.operation_id = i.operation_id
		WHERE i.task_id = ? AND c.operation_id IS NULL`, taskID,
	).Scan(&n); err != nil {
		return false, err
	}
	if n > 0 {
		return true, nil
	}
	if err := conn.QueryRowContext(ctx,
		`SELECT COUNT(*) FROM findings WHERE task_id = ? AND resolved = 0 AND kind IN (?, ?)`,
		taskID, FindingAmbiguity, FindingUsageUnknown,
	).Scan(&n); err != nil {
		return false, err
	}
	return n > 0, nil
}

func isUniqueConstraint(err error) bool {
	if err == nil {
		return false
	}
	msg := err.Error()
	return strings.Contains(msg, "UNIQUE constraint failed") || strings.Contains(msg, "constraint failed")
}

// Budget eligibility is task-wide and derived from persisted accounts, not just
// the mutable summary gate or the resource requested by the next intent.
func hasBudgetOverrunConn(ctx context.Context, conn *sql.Conn, taskID string) (bool, error) {
	var n int
	err := conn.QueryRowContext(ctx, `SELECT COUNT(*) FROM budget_accounts WHERE task_id = ? AND overrun_blocked = 1`, taskID).Scan(&n)
	return n > 0, err
}

func hasUnknownUsageConn(ctx context.Context, conn *sql.Conn, taskID string) (bool, error) {
	var n int
	err := conn.QueryRowContext(ctx, `SELECT
 (SELECT COUNT(*) FROM budget_reservations WHERE task_id = ? AND status = ?) +
 (SELECT COUNT(*) FROM findings WHERE task_id = ? AND resolved = 0 AND kind IN (?, ?))`,
		taskID, ReservationHeldAmbiguous, taskID, FindingUsageUnknown, FindingAmbiguity).Scan(&n)
	return n > 0, err
}

// An active lease must belong to this writer session and have a controller
// attempt reservation. A reopened controller must recover prior work first.
func (s *Store) activeAttempt(ctx context.Context, conn *sql.Conn, task TaskRecord, id string) error {
	var tid, state, owner string
	var rev int64
	var authorized bool
	err := conn.QueryRowContext(ctx, `SELECT a.task_id,a.contract_revision,a.state,a.owner_session_id,
 a.ended_at IS NULL AND a.lease_id<>'' AND EXISTS(
 SELECT 1 FROM operation_intents i JOIN budget_reservations r USING(operation_id)
 WHERE i.attempt_id=a.attempt_id AND r.resource_kind='local_attempts' AND r.amount=1
 AND r.status IN ('ACTIVE','SETTLED'))
 FROM attempts a WHERE a.attempt_id=?`, id).Scan(&tid, &rev, &state, &owner, &authorized)
	if errors.Is(err, sql.ErrNoRows) {
		return ErrIdentityMismatch
	}
	if err != nil {
		return err
	}
	if tid != task.TaskID || rev != task.CurrentRevision {
		return ErrIdentityMismatch
	}
	if state != AttemptStateActive || owner != s.ownerSessionID() || !authorized {
		return ErrAttemptRequired
	}
	return nil
}
