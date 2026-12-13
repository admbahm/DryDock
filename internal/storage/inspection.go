package storage

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"time"

	"drydock/internal/contract"
)

// InspectionRecord is supplied by the trusted inspection boundary, separately
// from completion. I2 tests seed observations without executing any checks.
type InspectionRecord struct {
	OperationID, TaskID                                             string
	ContractRevision                                                int64
	CandidateArtifactID, CandidateDigest, VerificationProfileDigest string
	ScopeReportDigest                                               string
	ScopePassed                                                     bool
	Checks                                                          map[string]CheckObservation
}

type CheckObservation struct {
	ExitCode     *int
	OutputDigest string
}

// OpenWithInspectionRecorder gives the owner a separate write capability to
// retain at the trusted inspector boundary. Neither Store nor the completion
// request exposes this capability.
func OpenWithInspectionRecorder(ctx context.Context, path, owner string) (*Store, func(context.Context, InspectionRecord) (string, error), error) {
	s, err := OpenOwned(ctx, path, owner)
	if err != nil {
		return nil, nil, err
	}
	return s, s.recordInspection, nil
}

// recordInspection freezes the first observation, including incomplete/failed
// results. Retrying checks requires a new inspection operation.
func (s *Store) recordInspection(ctx context.Context, r InspectionRecord) (string, error) {
	raw, err := json.Marshal(r)
	if err != nil {
		return "", err
	}
	err = s.withImmediateTx(ctx, func(conn *sql.Conn) error {
		var attempt string
		err := conn.QueryRowContext(ctx, `SELECT COALESCE(i.attempt_id,'') FROM operation_intents i
 JOIN tasks t ON t.task_id=i.task_id AND t.current_revision=i.contract_revision AND t.state_version=i.state_version
 WHERE i.operation_id=? AND i.task_id=? AND i.contract_revision=? AND i.candidate_digest=?
 AND i.operation_type IN ('inspect','inspection') AND t.state='INSPECTING'
 AND NOT EXISTS(SELECT 1 FROM operation_completions WHERE operation_id=i.operation_id)`,
			r.OperationID, r.TaskID, r.ContractRevision, r.CandidateDigest).Scan(&attempt)
		if errors.Is(err, sql.ErrNoRows) {
			return ErrGateBlocked
		}
		if err != nil {
			return err
		}
		if attempt == "" {
			return ErrAttemptRequired
		}
		task, err := getTaskConn(ctx, conn, r.TaskID)
		if err != nil {
			return err
		}
		if err = s.activeAttempt(ctx, conn, task, attempt); err != nil {
			return err
		}
		return insertEventConn(ctx, conn, EventRecord{EventID: "inspection:" + r.OperationID, TaskID: r.TaskID, ContractRevision: r.ContractRevision, AttemptID: attempt, OperationID: r.OperationID, EventType: "INSPECTION_RECORDED", Actor: "inspector", PayloadJSON: string(raw), CreatedAt: formatTime(time.Now())})
	})
	if err != nil {
		return "", err
	}
	return contract.DigestBytes(raw), nil
}

func verifyInspectionRecord(ctx context.Context, conn *sql.Conn, req CompletionRequest, kind string) error {
	e := req.Inspection
	var raw, contractBytes []byte
	err := conn.QueryRowContext(ctx, `SELECT ev.payload_json,c.raw_bytes FROM events ev
 JOIN contract_revisions c ON c.task_id=ev.task_id AND c.revision=ev.contract_revision
 WHERE ev.event_type='INSPECTION_RECORDED' AND ev.operation_id=? AND ev.task_id=? AND ev.contract_revision=?`,
		e.OperationID, req.TaskID, req.ContractRevision).Scan(&raw, &contractBytes)
	if errors.Is(err, sql.ErrNoRows) {
		return ErrGateBlocked
	}
	if err != nil {
		return err
	}
	var r InspectionRecord
	var frozen contract.Contract
	if contract.DigestBytes(raw) != req.ResultDigest || json.Unmarshal(raw, &r) != nil || json.Unmarshal(contractBytes, &frozen) != nil ||
		r.OperationID != e.OperationID || r.TaskID != e.TaskID || r.ContractRevision != e.ContractRevision ||
		r.CandidateArtifactID != e.CandidateArtifactID || r.CandidateDigest != e.CandidateDigest ||
		r.VerificationProfileDigest != e.VerificationProfileDigest || !r.ScopePassed || r.ScopeReportDigest == "" ||
		len(frozen.Acceptance.Checks) == 0 || len(r.Checks) != len(frozen.Acceptance.Checks) {
		return ErrGateBlocked
	}
	for _, check := range frozen.Acceptance.Checks {
		observed := r.Checks[check.ID]
		if observed.ExitCode == nil || *observed.ExitCode != check.ExpectedExitCode || observed.OutputDigest == "" {
			return ErrGateBlocked
		}
	}
	if kind == "review_evidence" {
		// Reuse only the latest, normally completed inspection on this revision.
		var prior string
		err := conn.QueryRowContext(ctx, `SELECT c.inspection_json FROM operation_completions c
 JOIN events e ON e.operation_id=c.operation_id AND e.event_type='OPERATION_COMPLETION_COMMITTED'
 WHERE c.operation_id=? AND c.task_id=? AND c.contract_revision=? AND c.outcome_class='SUCCEEDED' AND c.result_digest=?
 AND c.operation_id=(SELECT operation_id FROM operation_intents WHERE task_id=c.task_id AND contract_revision=c.contract_revision AND operation_type IN ('inspect','inspection') ORDER BY state_version DESC LIMIT 1)`, e.OperationID, req.TaskID, req.ContractRevision, req.ResultDigest).Scan(&prior)
		if errors.Is(err, sql.ErrNoRows) {
			return ErrGateBlocked
		}
		if err != nil {
			return err
		}
		encoded, _ := json.Marshal(e)
		if prior != string(encoded) {
			return ErrGateBlocked
		}
	}
	return nil
}
