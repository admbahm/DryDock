// Package contract implements strict versioned JSON task contract parsing,
// exact-byte digesting, and structural/policy validation for DryDock.
package contract

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"time"
)

// SchemaVersion is the only contract JSON schema version accepted in I2.
const SchemaVersion = "1"

// RiskClassLow is the only risk class permitted in v0.1 / I2.
const RiskClassLow = "low"

// NetworkProfileNone is the deny-by-default sandbox network profile required in I2.
const NetworkProfileNone = "none"

// ParsedContract pairs a validated contract with its immutable original bytes
// and exact-byte SHA-256 digest. No JSON canonicalization is performed.
type ParsedContract struct {
	Contract Contract
	RawBytes []byte
	Digest   string
}

// Contract mirrors the PRD §2 task contract schema with integer resource units
// and explicit verification reserves.
type Contract struct {
	SchemaVersion        string            `json:"schema_version"`
	TaskID               string            `json:"task_id"`
	Revision             int64             `json:"revision"`
	Title                string            `json:"title"`
	Objective            string            `json:"objective"`
	Repository           RepositorySpec    `json:"repository"`
	Deliverables         DeliverablesSpec  `json:"deliverables"`
	Acceptance           AcceptanceSpec    `json:"acceptance"`
	Verification         VerificationSpec  `json:"verification"`
	RequiredCapabilities []string          `json:"required_capabilities"`
	RiskClass            string            `json:"risk_class"`
	Routing              RoutingSpec       `json:"routing"`
	Limits               LimitsSpec        `json:"limits"`
	Authorization        AuthorizationSpec `json:"authorization"`
	Execution            ExecutionSpec     `json:"execution"`
}

type RepositorySpec struct {
	RepositoryID   string   `json:"repository_id"`
	BaseCommit     string   `json:"base_commit"`
	AllowedPaths   []string `json:"allowed_paths"`
	ForbiddenPaths []string `json:"forbidden_paths"`
}

type DeliverablesSpec struct {
	ArtifactTypes   []string `json:"artifact_types"`
	MaxChangedFiles int64    `json:"max_changed_files"`
	MaxDiffBytes    int64    `json:"max_diff_bytes"`
}

type AcceptanceSpec struct {
	Criteria []Criterion `json:"criteria"`
	Checks   []Check     `json:"checks"`
}

type Criterion struct {
	ID          string   `json:"id"`
	Description string   `json:"description"`
	CheckIDs    []string `json:"check_ids"`
}

type Check struct {
	ID               string   `json:"id"`
	Argv             []string `json:"argv"`
	Cwd              string   `json:"cwd"`
	TimeoutSeconds   int64    `json:"timeout_seconds"`
	ExpectedExitCode int      `json:"expected_exit_code"`
	TrustedAssertion string   `json:"trusted_assertion,omitempty"`
}

type VerificationSpec struct {
	VerificationProfileID     string `json:"verification_profile_id"`
	VerificationProfileDigest string `json:"verification_profile_digest"`
}

type RoutingSpec struct {
	LocalWorkerID       string `json:"local_worker_id"`
	FrontierWorkerID    string `json:"frontier_worker_id,omitempty"`
	MaxLocalAttempts    int64  `json:"max_local_attempts"`
	MaxFrontierAttempts int64  `json:"max_frontier_attempts"`
	EscalationEnabled   bool   `json:"escalation_enabled"`
}

type LimitsSpec struct {
	TaskWallSeconds        int64       `json:"task_wall_seconds"`
	AttemptWallSeconds     int64       `json:"attempt_wall_seconds"`
	ToolCallsPerAttempt    int64       `json:"tool_calls_per_attempt"`
	OutputBytes            int64       `json:"output_bytes"`
	CPULimitMillicores     int64       `json:"cpu_limit_millicores"`
	MemoryBytes            int64       `json:"memory_bytes"`
	DiskBytes              int64       `json:"disk_bytes"`
	ProviderTokenLimit     int64       `json:"provider_token_limit"`
	FrontierSpendCapMicros int64       `json:"frontier_spend_cap_micros"`
	VerificationReserve    ReserveSpec `json:"verification_reserve"`
}

// ReserveSpec defines integer capacity reserved exclusively for independent
// verification within the task's hard limits.
type ReserveSpec struct {
	TaskWallSeconds int64 `json:"task_wall_seconds"`
	ToolCalls       int64 `json:"tool_calls"`
	OutputBytes     int64 `json:"output_bytes"`
}

type AuthorizationSpec struct {
	AuthorizedBy      string   `json:"authorized_by"`
	AuthorizedAt      string   `json:"authorized_at"`
	PolicyRevision    string   `json:"policy_revision"`
	FrontierAllowed   bool     `json:"frontier_allowed"`
	ExternalDataScope []string `json:"external_data_scope"`
	PermittedTools    []string `json:"permitted_tools"`
	NetworkProfile    string   `json:"network_profile"`
}

type ExecutionSpec struct {
	SandboxProfileID     string   `json:"sandbox_profile_id"`
	ImageDigest          string   `json:"image_digest"`
	EnvironmentAllowlist []string `json:"environment_allowlist"`
	InputArtifactIDs     []string `json:"input_artifact_ids"`
}

// Resolver resolves trusted external references during admission. In I2 this is
// backed by deterministic trusted test fixtures; syntax validation alone is not
// proof of repository revision existence or enforceable runtime limits.
type Resolver interface {
	ResolveRepositoryCommit(repoID, baseCommit string) error
	ResolveVerificationProfile(profileID, digest string) error
	ResolveSandboxProfile(profileID, imageDigest string) error
	ResolveWorker(workerID string) error
	ResolveInputArtifact(artifactID string) error
}

// DigestBytes computes the immutable exact-byte SHA-256 digest of raw contract bytes.
func DigestBytes(raw []byte) string {
	sum := sha256.Sum256(raw)
	return "sha256:" + hex.EncodeToString(sum[:])
}

// AuthorizedTime parses the contract's validated RFC3339 timestamp.
func (c Contract) AuthorizedTime() (time.Time, error) {
	t, err := time.Parse(time.RFC3339, c.Authorization.AuthorizedAt)
	if err != nil {
		return time.Time{}, fmt.Errorf("invalid authorized_at timestamp: %w", err)
	}
	return t.UTC(), nil
}

// TotalToolCallLimit computes the checked integer total tool-call hard limit
// across all authorized attempts plus the verification reserve.
func (c Contract) TotalToolCallLimit() (int64, error) {
	attempts, ok := checkedAdd(c.Routing.MaxLocalAttempts, c.Routing.MaxFrontierAttempts)
	if !ok {
		return 0, fmt.Errorf("attempt count overflow")
	}
	workerTools, ok := checkedMul(c.Limits.ToolCallsPerAttempt, attempts)
	if !ok {
		return 0, fmt.Errorf("tool call budget overflow")
	}
	total, ok := checkedAdd(workerTools, c.Limits.VerificationReserve.ToolCalls)
	if !ok {
		return 0, fmt.Errorf("total tool call budget overflow")
	}
	return total, nil
}
