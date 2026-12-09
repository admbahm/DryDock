// Package controller implements DryDock's isolated serial control plane:
// contract admission, state-transition enforcement, gate checks, and
// ownership-bounded crash recovery. I2 contains no worker executor, no
// dispatch path, no provider client, and no transition to ACCEPTED.
package controller

import (
	"context"
	"errors"
	"fmt"
	"time"

	"drydock/internal/contract"
	"drydock/internal/storage"
)

var (
	// ErrUnverifiedCandidate indicates a candidate cannot reach AWAITING_REVIEW
	// without verified artifact references bound to the current revision.
	ErrUnverifiedCandidate = errors.New("candidate cannot reach AWAITING_REVIEW without verified artifact references")
	// ErrAcceptanceUnavailable indicates I2 supplies no transition to ACCEPTED.
	ErrAcceptanceUnavailable = errors.New("transition to ACCEPTED is not supplied by I2")
	// ErrDispatchUnavailable indicates I2 has no qualified runtime or dispatch path.
	ErrDispatchUnavailable = errors.New("worker dispatch is unavailable in I2 (M0 runtime unqualified)")
)

// GateStatus summarizes why a task cannot be dispatched or progressed.
type GateStatus struct {
	Dispatchable    bool
	BlockingReasons []string
}

// Controller owns an exclusive controller lock and serialized SQLite store.
type Controller struct {
	store    *storage.Store
	lease    *storage.OwnershipLease
	resolver contract.Resolver
	now      func() time.Time
}

// Open acquires exclusive controller ownership for dbPath before opening the
// SQLite store. If another live controller owns dbPath, Open fails closed with
// storage.ErrControllerOwned and never disturbs active work.
//
// Open does not automatically run recovery; callers invoke Reconcile explicitly.
func Open(ctx context.Context, dbPath, ownerID string, resolver contract.Resolver) (*Controller, error) {
	if resolver == nil {
		return nil, errors.New("contract resolver is required")
	}
	store, err := storage.OpenOwned(ctx, dbPath, ownerID)
	if err != nil {
		return nil, err
	}
	return &Controller{
		store:    store,
		lease:    store.Lease(),
		resolver: resolver,
		now:      func() time.Time { return time.Now().UTC() },
	}, nil
}

// Close closes the store and releases the exclusive ownership lease.
func (c *Controller) Close() error {
	if c.store != nil {
		return c.store.Close()
	}
	if c.lease != nil {
		return c.lease.Release()
	}
	return nil
}

// SetClock overrides the controller's UTC clock for deterministic tests.
func (c *Controller) SetClock(fn func() time.Time) {
	if fn != nil {
		c.now = fn
	}
}

// Store returns the underlying storage handle for inspection/testing.
func (c *Controller) Store() *storage.Store {
	return c.store
}

// AdmitContractJSON validates raw versioned JSON bytes against PRD §2 and I2
// policy rules, then persists the immutable contract revision as QUEUED with a
// non-dispatchable execution gate.
func (c *Controller) AdmitContractJSON(ctx context.Context, rawJSON []byte, eventID string) (storage.AdmitResult, error) {
	parsed, err := contract.ParseAndValidate(rawJSON, c.resolver)
	if err != nil {
		return storage.AdmitResult{}, err
	}
	return c.store.AdmitContract(ctx, parsed, eventID, c.now())
}

// CommitSeededIntent records a trusted control-plane intent, transition and
// atomic multi-resource budget reservation. It executes no engineering worker.
func (c *Controller) CommitSeededIntent(ctx context.Context, req storage.IntentRequest) (storage.TaskRecord, error) {
	if err := validateIntentTransition(req.ExpectedState, req.NextState); err != nil {
		return storage.TaskRecord{}, err
	}
	if req.Now.IsZero() {
		req.Now = c.now()
	}
	return c.store.CommitIntent(ctx, req)
}

// CommitSeededCompletion records an immutable operation completion, settles
// reservations, and enforces candidate verification gates before AWAITING_REVIEW.
func (c *Controller) CommitSeededCompletion(ctx context.Context, req storage.CompletionRequest) (storage.CompletionResult, error) {
	if req.NextState == "ACCEPTED" {
		return storage.CompletionResult{}, ErrAcceptanceUnavailable
	}
	if req.ExpectedState != "" {
		if err := validateCompletionTransition(req.ExpectedState, req.NextState); err != nil {
			return storage.CompletionResult{}, err
		}
	}

	if req.NextState == storage.TaskStateAwaitingReview {
		if err := c.verifyCandidateGate(ctx, req.TaskID, req.ContractRevision, req.OutcomeClass); err != nil {
			return storage.CompletionResult{}, err
		}
	}

	if req.Now.IsZero() {
		req.Now = c.now()
	}
	return c.store.CommitCompletion(ctx, req)
}

// EvaluateDispatchGate inspects all execution gates for taskID. In I2,
// Dispatchable is always false because M0 runtime qualification and the I3
// dispatch path do not exist.
func (c *Controller) EvaluateDispatchGate(ctx context.Context, taskID string) (GateStatus, error) {
	task, err := c.store.GetTask(ctx, taskID)
	if err != nil {
		return GateStatus{}, err
	}
	status := GateStatus{Dispatchable: false}
	status.BlockingReasons = append(status.BlockingReasons, ErrDispatchUnavailable.Error())

	if task.ExecutionGate != "" {
		status.BlockingReasons = append(status.BlockingReasons, "execution_gate:"+task.ExecutionGate)
	}
	if task.CleanupRequired {
		status.BlockingReasons = append(status.BlockingReasons, "cleanup_required")
	}
	findings, err := c.store.ListFindings(ctx, taskID)
	if err != nil {
		return GateStatus{}, err
	}
	for _, f := range findings {
		if !f.Resolved && (f.Kind == storage.FindingCleanupObligation ||
			f.Kind == storage.FindingBudgetOverrun ||
			f.Kind == storage.FindingAmbiguity ||
			f.Kind == storage.FindingUnresolvedGate) {
			status.BlockingReasons = append(status.BlockingReasons, "unresolved_finding:"+f.Kind)
		}
	}
	reservations, err := c.store.ListReservations(ctx, taskID)
	if err != nil {
		return GateStatus{}, err
	}
	for _, r := range reservations {
		if r.Status == storage.ReservationHeldAmbiguous {
			status.BlockingReasons = append(status.BlockingReasons, "held_ambiguous_reservation:"+r.ResourceKind)
		}
	}
	return status, nil
}

func (c *Controller) verifyCandidateGate(ctx context.Context, taskID string, rev int64, outcomeClass string) error {
	if outcomeClass != storage.OutcomeSucceeded {
		return fmt.Errorf("%w: outcome_class=%s", ErrUnverifiedCandidate, outcomeClass)
	}
	task, err := c.store.GetTask(ctx, taskID)
	if err != nil {
		return err
	}
	if task.CurrentRevision != rev {
		return fmt.Errorf("%w: got rev %d want %d", storage.ErrStaleRevision, rev, task.CurrentRevision)
	}
	if task.CleanupRequired {
		return fmt.Errorf("%w: cleanup required", storage.ErrGateBlocked)
	}

	findings, err := c.store.ListFindings(ctx, taskID)
	if err != nil {
		return err
	}
	for _, f := range findings {
		if !f.Resolved && (f.Kind == storage.FindingCleanupObligation ||
			f.Kind == storage.FindingBudgetOverrun ||
			f.Kind == storage.FindingUnresolvedGate) {
			return fmt.Errorf("%w: unresolved finding %s (%s)", storage.ErrGateBlocked, f.FindingID, f.Kind)
		}
	}

	artifacts, err := c.store.ListArtifacts(ctx, taskID)
	if err != nil {
		return err
	}
	verifiedCount := 0
	for _, a := range artifacts {
		if a.ContractRevision != rev {
			continue
		}
		if a.VerificationStatus == storage.ArtifactInvalid || a.VerificationStatus == storage.ArtifactUnverified {
			return fmt.Errorf("%w: artifact %s has status %s", ErrUnverifiedCandidate, a.ArtifactID, a.VerificationStatus)
		}
		if a.VerificationStatus == storage.ArtifactVerified {
			verifiedCount++
		}
	}
	if verifiedCount == 0 {
		return fmt.Errorf("%w: no verified artifacts for revision %d", ErrUnverifiedCandidate, rev)
	}
	return nil
}

func validateIntentTransition(from, to string) error {
	if to == "ACCEPTED" {
		return ErrAcceptanceUnavailable
	}
	if to == storage.TaskStateAwaitingReview {
		return fmt.Errorf("%w: AWAITING_REVIEW requires verified inspection completion", storage.ErrInvalidTransition)
	}
	return validateCompletionTransition(from, to)
}

func validateCompletionTransition(from, to string) error {
	if to == "ACCEPTED" {
		return ErrAcceptanceUnavailable
	}
	allowed := map[string]map[string]bool{
		storage.TaskStateQueued: {
			storage.TaskStateRunning:    true,
			storage.TaskStateInspecting: true,
			storage.TaskStateBlocked:    true,
			storage.TaskStateCancelled:  true,
		},
		storage.TaskStateRunning: {
			storage.TaskStateInspecting: true,
			storage.TaskStateRunning:    true,
			storage.TaskStateQueued:     true,
			storage.TaskStateBlocked:    true,
			storage.TaskStateFailed:     true,
			storage.TaskStateCancelled:  true,
		},
		storage.TaskStateInspecting: {
			storage.TaskStateAwaitingReview: true,
			storage.TaskStateRunning:        true,
			storage.TaskStateQueued:         true,
			storage.TaskStateBlocked:        true,
			storage.TaskStateFailed:         true,
			storage.TaskStateCancelled:      true,
		},
		storage.TaskStateAwaitingReview: {
			storage.TaskStateRejected: true,
		},
		storage.TaskStateBlocked: {
			storage.TaskStateQueued:    true,
			storage.TaskStateCancelled: true,
			storage.TaskStateFailed:    true,
		},
	}
	nexts, ok := allowed[from]
	if !ok || !nexts[to] {
		return fmt.Errorf("%w: %s -> %s", storage.ErrInvalidTransition, from, to)
	}
	return nil
}
