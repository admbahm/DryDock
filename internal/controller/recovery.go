package controller

import (
	"context"

	"drydock/internal/storage"
)

// Reconcile marks any interrupted RUNNING/INSPECTING work, ACTIVE attempts, and
// unfinished intents as INCONCLUSIVE / BLOCKED / HELD_AMBIGUOUS. It requires
// this Controller's active exclusive ownership lease and never invokes any
// worker or automatic retry.
func (c *Controller) Reconcile(ctx context.Context) (storage.ReconcileReport, error) {
	return c.store.ReconcileInterrupted(ctx, c.lease, c.now())
}

// RecordCleanupReconciliation records trusted external cleanup evidence,
// clearing cleanup_required without automatically resuming or qualifying execution.
func (c *Controller) RecordCleanupReconciliation(ctx context.Context, req storage.CleanupReconciliationRequest) (storage.TaskRecord, error) {
	if req.Now.IsZero() {
		req.Now = c.now()
	}
	return c.store.RecordCleanupReconciliation(ctx, req)
}

// ExplicitResume moves a reconciled BLOCKED task back to QUEUED while keeping
// its execution gate non-dispatchable in I2.
func (c *Controller) ExplicitResume(ctx context.Context, req storage.ResumeRequest) (storage.TaskRecord, error) {
	if req.Now.IsZero() {
		req.Now = c.now()
	}
	return c.store.ExplicitResume(ctx, req)
}

// ReconcileBudget settles a HELD_AMBIGUOUS reservation using trusted
// reconciliation evidence.
func (c *Controller) ReconcileBudget(ctx context.Context, req storage.ReconcileBudgetRequest) (storage.BudgetAccount, error) {
	if req.Now.IsZero() {
		req.Now = c.now()
	}
	return c.store.ReconcileBudgetReservation(ctx, req)
}

// RecordLateCompletion preserves late completion evidence and settles held or
// unreserved usage without overwriting current task state.
func (c *Controller) RecordLateCompletion(ctx context.Context, req storage.CompletionRequest) (storage.CompletionResult, error) {
	if req.Now.IsZero() {
		req.Now = c.now()
	}
	return c.store.RecordLateCompletion(ctx, req)
}
