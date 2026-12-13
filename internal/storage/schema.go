// Package storage implements the durable SQLite control-plane ledger,
// transactional state/intent/completion writes, integer budget accounting,
// and exclusive controller ownership locking for DryDock I2.
package storage

// CurrentSchemaVersion is the only supported schema version in I2.
const CurrentSchemaVersion = 2

var requiredTablesV2 = []string{
	"schema_migrations",
	"contract_revisions",
	"tasks",
	"attempts",
	"operation_intents",
	"operation_completions",
	"budget_accounts",
	"budget_reservations",
	"events",
	"findings",
	"artifact_refs",
}

var requiredIndexesV2 = []string{
	"idx_attempts_one_active",
}

var requiredTriggersV2 = []string{
	"trg_contract_revisions_no_update",
	"trg_contract_revisions_no_delete",
	"trg_operation_intents_no_update",
	"trg_operation_intents_no_delete",
	"trg_operation_completions_no_update",
	"trg_operation_completions_no_delete",
	"trg_events_no_update",
	"trg_events_no_delete",
}

const schemaV2SQL = `
CREATE TABLE schema_migrations (
	version    INTEGER PRIMARY KEY,
	applied_at TEXT NOT NULL
);

CREATE TABLE contract_revisions (
	task_id                     TEXT    NOT NULL,
	revision                    INTEGER NOT NULL CHECK (revision >= 1),
	contract_digest             TEXT    NOT NULL,
	schema_version              TEXT    NOT NULL,
	raw_bytes                   BLOB    NOT NULL,
	repository_id               TEXT    NOT NULL,
	base_commit                 TEXT    NOT NULL,
	verification_profile_id     TEXT    NOT NULL,
	verification_profile_digest TEXT    NOT NULL,
	sandbox_profile_id          TEXT    NOT NULL,
	image_digest                TEXT    NOT NULL,
	local_worker_id             TEXT    NOT NULL,
	authorized_by               TEXT    NOT NULL,
	authorized_at               TEXT    NOT NULL,
	policy_revision             TEXT    NOT NULL,
	frontier_allowed            INTEGER NOT NULL CHECK (frontier_allowed = 0),
	admitted_at                 TEXT    NOT NULL,
	PRIMARY KEY (task_id, revision)
);

CREATE TRIGGER trg_contract_revisions_no_update
BEFORE UPDATE ON contract_revisions
BEGIN
	SELECT RAISE(ABORT, 'contract_revisions is immutable');
END;

CREATE TRIGGER trg_contract_revisions_no_delete
BEFORE DELETE ON contract_revisions
BEGIN
	SELECT RAISE(ABORT, 'contract_revisions is immutable');
END;

CREATE TABLE tasks (
	task_id          TEXT    PRIMARY KEY,
	current_revision INTEGER NOT NULL CHECK (current_revision >= 1),
	contract_digest  TEXT    NOT NULL,
	state            TEXT    NOT NULL CHECK (state IN (
		'QUEUED', 'RUNNING', 'INSPECTING', 'AWAITING_REVIEW',
		'BLOCKED', 'FAILED', 'CANCELLED', 'REJECTED'
	)),
	state_version    INTEGER NOT NULL CHECK (state_version >= 1),
	execution_gate   TEXT    NOT NULL CHECK (execution_gate IN (
		'BLOCKED_UNQUALIFIED', 'BLOCKED_CLEANUP', 'BLOCKED_AMBIGUOUS',
		'BLOCKED_BUDGET_OVERRUN', 'BLOCKED_POLICY'
	)),
	cleanup_required INTEGER NOT NULL DEFAULT 0 CHECK (cleanup_required IN (0, 1)),
	qualification_ref TEXT,
	checkpoint_json  TEXT    NOT NULL DEFAULT '{}',
	created_at       TEXT    NOT NULL,
	updated_at       TEXT    NOT NULL,
	FOREIGN KEY (task_id, current_revision) REFERENCES contract_revisions(task_id, revision)
);

CREATE TABLE attempts (
	attempt_id        TEXT    PRIMARY KEY,
	task_id           TEXT    NOT NULL,
	contract_revision INTEGER NOT NULL,
	parent_attempt_id TEXT,
	worker_id         TEXT    NOT NULL,
	lease_id          TEXT    NOT NULL UNIQUE,
	owner_session_id  TEXT    NOT NULL DEFAULT '',
	state             TEXT    NOT NULL CHECK (state IN (
		'ACTIVE', 'COMPLETED', 'INCONCLUSIVE', 'FAILED', 'CANCELLED'
	)),
	started_at        TEXT    NOT NULL,
	ended_at          TEXT,
	UNIQUE (attempt_id, task_id),
	UNIQUE (attempt_id, task_id, contract_revision),
	FOREIGN KEY (task_id, contract_revision) REFERENCES contract_revisions(task_id, revision),
	FOREIGN KEY (parent_attempt_id, task_id) REFERENCES attempts(attempt_id, task_id)
);

-- Enforce global single-active-attempt invariant at the database level.
CREATE UNIQUE INDEX idx_attempts_one_active ON attempts((1)) WHERE state = 'ACTIVE';

CREATE TABLE operation_intents (
	operation_id      TEXT    PRIMARY KEY,
	task_id           TEXT    NOT NULL,
	contract_revision INTEGER NOT NULL,
	attempt_id        TEXT,
	owner_session_id  TEXT    NOT NULL DEFAULT '',
	operation_type    TEXT    NOT NULL,
	state_version     INTEGER NOT NULL CHECK (state_version >= 2),
	candidate_digest  TEXT NOT NULL DEFAULT '',
	payload_digest    TEXT    NOT NULL,
	policy_revision   TEXT    NOT NULL,
	tool_ref          TEXT    NOT NULL,
	created_at        TEXT    NOT NULL,
	UNIQUE (operation_id, task_id),
	UNIQUE (operation_id, task_id, contract_revision),
	FOREIGN KEY (task_id, contract_revision) REFERENCES contract_revisions(task_id, revision),
	FOREIGN KEY (attempt_id, task_id, contract_revision) REFERENCES attempts(attempt_id, task_id, contract_revision)
);

CREATE TRIGGER trg_operation_intents_no_update
BEFORE UPDATE ON operation_intents
BEGIN
	SELECT RAISE(ABORT, 'operation_intents is immutable');
END;

CREATE TRIGGER trg_operation_intents_no_delete
BEFORE DELETE ON operation_intents
BEGIN
	SELECT RAISE(ABORT, 'operation_intents is immutable');
END;

CREATE TABLE operation_completions (
	operation_id       TEXT    PRIMARY KEY,
	task_id            TEXT    NOT NULL,
	contract_revision  INTEGER NOT NULL,
	outcome_class      TEXT    NOT NULL CHECK (outcome_class IN (
		'SUCCEEDED', 'TRANSIENT_FAILURE', 'PERMANENT_MISS',
		'INVALID_EVIDENCE', 'AMBIGUOUS', 'BUDGET_EXHAUSTED', 'INCONCLUSIVE'
	)),
	result_digest      TEXT    NOT NULL,
	usage_json         TEXT    NOT NULL,
	settlements_digest TEXT    NOT NULL DEFAULT '',
	inspection_json    TEXT    NOT NULL DEFAULT 'null',
	completed_at       TEXT    NOT NULL,
	FOREIGN KEY (operation_id, task_id, contract_revision)
		REFERENCES operation_intents(operation_id, task_id, contract_revision)
);

CREATE TRIGGER trg_operation_completions_no_update
BEFORE UPDATE ON operation_completions
BEGIN
	SELECT RAISE(ABORT, 'operation_completions is immutable');
END;

CREATE TRIGGER trg_operation_completions_no_delete
BEFORE DELETE ON operation_completions
BEGIN
	SELECT RAISE(ABORT, 'operation_completions is immutable');
END;

CREATE TABLE budget_accounts (
	task_id               TEXT    NOT NULL,
	resource_kind         TEXT    NOT NULL,
	hard_limit            INTEGER NOT NULL CHECK (hard_limit >= 0),
	verification_reserve  INTEGER NOT NULL CHECK (verification_reserve >= 0 AND verification_reserve <= hard_limit),
	worker_consumed       INTEGER NOT NULL DEFAULT 0 CHECK (worker_consumed >= 0),
	verification_consumed INTEGER NOT NULL DEFAULT 0 CHECK (verification_consumed >= 0),
	overrun_blocked       INTEGER NOT NULL DEFAULT 0 CHECK (overrun_blocked IN (0, 1)),
	updated_at            TEXT    NOT NULL,
	PRIMARY KEY (task_id, resource_kind),
	FOREIGN KEY (task_id) REFERENCES tasks(task_id)
);

CREATE TABLE budget_reservations (
	reservation_id TEXT    PRIMARY KEY,
	operation_id   TEXT    NOT NULL,
	task_id        TEXT    NOT NULL,
	resource_kind  TEXT    NOT NULL,
	purpose        TEXT    NOT NULL CHECK (purpose IN ('WORKER', 'VERIFICATION')),
	amount         INTEGER NOT NULL CHECK (amount > 0),
	status         TEXT    NOT NULL CHECK (status IN (
		'ACTIVE', 'SETTLED', 'SETTLED_OVERRUN', 'RELEASED', 'HELD_AMBIGUOUS'
	)),
	settled_amount INTEGER CHECK (settled_amount IS NULL OR settled_amount >= 0),
	provenance     TEXT    NOT NULL DEFAULT '',
	created_at     TEXT    NOT NULL,
	updated_at     TEXT    NOT NULL,
	UNIQUE (operation_id, resource_kind),
	FOREIGN KEY (operation_id, task_id) REFERENCES operation_intents(operation_id, task_id),
	FOREIGN KEY (task_id, resource_kind) REFERENCES budget_accounts(task_id, resource_kind)
);

CREATE TABLE events (
	seq               INTEGER PRIMARY KEY AUTOINCREMENT,
	event_id          TEXT    NOT NULL UNIQUE,
	task_id           TEXT    NOT NULL,
	contract_revision INTEGER NOT NULL,
	attempt_id        TEXT,
	operation_id      TEXT,
	event_type        TEXT    NOT NULL,
	actor             TEXT    NOT NULL,
	payload_json      TEXT    NOT NULL,
	created_at        TEXT    NOT NULL,
	FOREIGN KEY (task_id, contract_revision) REFERENCES contract_revisions(task_id, revision),
	FOREIGN KEY (attempt_id, task_id, contract_revision) REFERENCES attempts(attempt_id, task_id, contract_revision),
	FOREIGN KEY (operation_id, task_id, contract_revision) REFERENCES operation_intents(operation_id, task_id, contract_revision)
);

CREATE TRIGGER trg_events_no_update
BEFORE UPDATE ON events
BEGIN
	SELECT RAISE(ABORT, 'events is append-only');
END;

CREATE TRIGGER trg_events_no_delete
BEFORE DELETE ON events
BEGIN
	SELECT RAISE(ABORT, 'events is append-only');
END;

CREATE TABLE findings (
	finding_id        TEXT    PRIMARY KEY,
	task_id           TEXT    NOT NULL,
	contract_revision INTEGER NOT NULL,
	attempt_id        TEXT,
	kind              TEXT    NOT NULL CHECK (kind IN (
		'UNRESOLVED_GATE', 'DECISION', 'AMBIGUITY',
		'CLEANUP_OBLIGATION', 'BUDGET_OVERRUN', 'POLICY_DENIAL', 'USAGE_UNKNOWN'
	)),
	resolved          INTEGER NOT NULL DEFAULT 0 CHECK (resolved IN (0, 1)),
	detail_json       TEXT    NOT NULL,
	created_at        TEXT    NOT NULL,
	resolved_at       TEXT,
	FOREIGN KEY (task_id, contract_revision) REFERENCES contract_revisions(task_id, revision),
	FOREIGN KEY (attempt_id, task_id, contract_revision) REFERENCES attempts(attempt_id, task_id, contract_revision)
);

CREATE TABLE artifact_refs (
	artifact_id         TEXT    PRIMARY KEY,
	task_id             TEXT    NOT NULL,
	contract_revision   INTEGER NOT NULL,
	attempt_id          TEXT,
	kind                TEXT    NOT NULL,
	digest              TEXT    NOT NULL,
	verification_status TEXT    NOT NULL CHECK (verification_status IN (
		'UNVERIFIED', 'VERIFIED', 'INVALID'
	)),
	size_bytes          INTEGER NOT NULL CHECK (size_bytes >= 0),
	created_at          TEXT    NOT NULL,
	FOREIGN KEY (task_id, contract_revision) REFERENCES contract_revisions(task_id, revision),
	FOREIGN KEY (attempt_id, task_id, contract_revision) REFERENCES attempts(attempt_id, task_id, contract_revision)
);
`
