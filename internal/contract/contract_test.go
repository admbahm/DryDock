package contract

import (
	"bytes"
	"encoding/json"
	"errors"
	"strings"
	"testing"
)

type fixtureResolver struct {
	repos     map[string]string
	profiles  map[string]string
	sandboxes map[string]string
	workers   map[string]bool
	artifacts map[string]bool
}

func defaultResolver() *fixtureResolver {
	return &fixtureResolver{
		repos: map[string]string{
			"timeout-parser": "0123456789abcdef0123456789abcdef01234567",
			"csv-normalizer": "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789",
		},
		profiles: map[string]string{
			"py-timeout-profile-v1": "sha256:1111111111111111111111111111111111111111111111111111111111111111",
			"csv-profile-v1":        "sha256:2222222222222222222222222222222222222222222222222222222222222222",
		},
		sandboxes: map[string]string{
			"rootless-py-v1":  "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
			"rootless-csv-v1": "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
		},
		workers: map[string]bool{
			"fake-local-v1": true,
			"alt-local-v2":  true,
		},
		artifacts: map[string]bool{
			"fixture-timeout-cases": true,
			"fixture-csv-sample":    true,
		},
	}
}

func (r *fixtureResolver) ResolveRepositoryCommit(repoID, baseCommit string) error {
	want, ok := r.repos[repoID]
	if !ok || want != baseCommit {
		return errors.New("repository commit not found")
	}
	return nil
}

func (r *fixtureResolver) ResolveVerificationProfile(profileID, digest string) error {
	want, ok := r.profiles[profileID]
	if !ok || want != digest {
		return errors.New("verification profile mismatch")
	}
	return nil
}

func (r *fixtureResolver) ResolveSandboxProfile(profileID, imageDigest string) error {
	want, ok := r.sandboxes[profileID]
	if !ok || want != imageDigest {
		return errors.New("sandbox profile/image mismatch")
	}
	return nil
}

func (r *fixtureResolver) ResolveWorker(workerID string) error {
	if !r.workers[workerID] {
		return errors.New("worker not configured")
	}
	return nil
}

func (r *fixtureResolver) ResolveInputArtifact(artifactID string) error {
	if !r.artifacts[artifactID] {
		return errors.New("input artifact not found")
	}
	return nil
}

func validPythonTimeoutContract() Contract {
	return Contract{
		SchemaVersion: SchemaVersion,
		TaskID:        "task-timeout-001",
		Revision:      1,
		Title:         "Reject negative values in parse_timeout",
		Objective:     "Make parse_timeout reject negative values while preserving zero and positive values.",
		Repository: RepositorySpec{
			RepositoryID:   "timeout-parser",
			BaseCommit:     "0123456789abcdef0123456789abcdef01234567",
			AllowedPaths:   []string{"src/timeouts.py", "tests/test_timeouts.py"},
			ForbiddenPaths: []string{"protected/checks", ".git"},
		},
		Deliverables: DeliverablesSpec{
			ArtifactTypes:   []string{"patch", "summary"},
			MaxChangedFiles: 2,
			MaxDiffBytes:    20480,
		},
		Acceptance: AcceptanceSpec{
			Criteria: []Criterion{
				{ID: "C1", Description: "Protected negative-timeout regression passes", CheckIDs: []string{"chk-reg"}},
				{ID: "C2", Description: "Baseline Python suite passes", CheckIDs: []string{"chk-base"}},
			},
			Checks: []Check{
				{ID: "chk-reg", Argv: []string{"python3", "-m", "unittest", "tests.test_negative"}, Cwd: ".", TimeoutSeconds: 30, ExpectedExitCode: 0},
				{ID: "chk-base", Argv: []string{"python3", "-m", "unittest", "discover", "-s", "tests"}, Cwd: ".", TimeoutSeconds: 60, ExpectedExitCode: 0},
			},
		},
		Verification: VerificationSpec{
			VerificationProfileID:     "py-timeout-profile-v1",
			VerificationProfileDigest: "sha256:1111111111111111111111111111111111111111111111111111111111111111",
		},
		RequiredCapabilities: []string{"patch-edit", "python3"},
		RiskClass:            RiskClassLow,
		Routing: RoutingSpec{
			LocalWorkerID:       "fake-local-v1",
			MaxLocalAttempts:    2,
			MaxFrontierAttempts: 0,
			EscalationEnabled:   false,
		},
		Limits: LimitsSpec{
			TaskWallSeconds:        1800,
			AttemptWallSeconds:     600,
			ToolCallsPerAttempt:    40,
			OutputBytes:            1048576,
			CPULimitMillicores:     2000,
			MemoryBytes:            536870912,
			DiskBytes:              1073741824,
			ProviderTokenLimit:     0,
			FrontierSpendCapMicros: 0,
			VerificationReserve: ReserveSpec{
				TaskWallSeconds: 300,
				ToolCalls:       10,
				OutputBytes:     262144,
			},
		},
		Authorization: AuthorizationSpec{
			AuthorizedBy:      "operator-adam",
			AuthorizedAt:      "2026-12-08T21:00:00Z",
			PolicyRevision:    "pol-2026-12-08",
			FrontierAllowed:   false,
			ExternalDataScope: []string{},
			PermittedTools:    []string{"read_file", "apply_patch"},
			NetworkProfile:    NetworkProfileNone,
		},
		Execution: ExecutionSpec{
			SandboxProfileID:     "rootless-py-v1",
			ImageDigest:          "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
			EnvironmentAllowlist: []string{"PYTHONUTF8"},
			InputArtifactIDs:     []string{"fixture-timeout-cases"},
		},
	}
}

func mustMarshal(t *testing.T, c Contract) []byte {
	t.Helper()
	b, err := json.Marshal(c)
	if err != nil {
		t.Fatalf("marshal contract: %v", err)
	}
	return b
}

func TestB1ContractValidationAndExactByteDigest(t *testing.T) {
	res := defaultResolver()
	c := validPythonTimeoutContract()

	compact := mustMarshal(t, c)
	parsed1, err := ParseAndValidate(compact, res)
	if err != nil {
		t.Fatalf("valid contract rejected: %v", err)
	}
	if !bytes.Equal(parsed1.RawBytes, compact) {
		t.Fatalf("raw bytes not preserved immutably")
	}
	if parsed1.Digest != DigestBytes(compact) {
		t.Fatalf("digest mismatch: got %s want %s", parsed1.Digest, DigestBytes(compact))
	}

	// Formatting change must change exact-byte digest without canonicalization.
	indented, err := json.MarshalIndent(c, "", "  ")
	if err != nil {
		t.Fatalf("marshal indent: %v", err)
	}
	parsed2, err := ParseAndValidate(indented, res)
	if err != nil {
		t.Fatalf("indented valid contract rejected: %v", err)
	}
	if parsed1.Digest == parsed2.Digest {
		t.Fatalf("expected formatting change to produce distinct digest, both got %s", parsed1.Digest)
	}

	// Mutating caller slice must not mutate parsed RawBytes.
	compact[0] = 'X'
	if parsed1.RawBytes[0] == 'X' {
		t.Fatalf("ParsedContract.RawBytes aliased caller buffer")
	}
}

func TestB1Rejections(t *testing.T) {
	res := defaultResolver()
	base := validPythonTimeoutContract()

	t.Run("duplicate_top_level_key", func(t *testing.T) {
		raw := strings.Replace(string(mustMarshal(t, base)), `"title":`, `"title":"dup","title":`, 1)
		if _, err := ParseAndValidate([]byte(raw), res); err == nil || !strings.Contains(err.Error(), "duplicate JSON key") {
			t.Fatalf("expected duplicate key error, got %v", err)
		}
	})

	t.Run("duplicate_nested_key", func(t *testing.T) {
		raw := strings.Replace(string(mustMarshal(t, base)), `"max_local_attempts":2`, `"max_local_attempts":2,"max_local_attempts":1`, 1)
		if _, err := ParseAndValidate([]byte(raw), res); err == nil || !strings.Contains(err.Error(), "duplicate JSON key") {
			t.Fatalf("expected duplicate nested key error, got %v", err)
		}
	})

	t.Run("case_variant_key_rejected", func(t *testing.T) {
		raw := strings.Replace(string(mustMarshal(t, base)), `"max_local_attempts":2`, `"max_local_attempts":2,"MAX_LOCAL_ATTEMPTS":100`, 1)
		if _, err := ParseAndValidate([]byte(raw), res); err == nil {
			t.Fatalf("expected case-variant duplicate key error")
		}
	})

	t.Run("missing_and_null_expected_exit_code_rejected", func(t *testing.T) {
		rawMissing := strings.Replace(string(mustMarshal(t, base)), `,"expected_exit_code":0`, ``, 1)
		if _, err := ParseAndValidate([]byte(rawMissing), res); err == nil {
			t.Fatalf("expected missing expected_exit_code error")
		}
		rawNull := strings.Replace(string(mustMarshal(t, base)), `"expected_exit_code":0`, `"expected_exit_code":null`, 1)
		if _, err := ParseAndValidate([]byte(rawNull), res); err == nil {
			t.Fatalf("expected null expected_exit_code error")
		}
	})

	t.Run("invalid_utf8_and_unpaired_surrogate_rejected", func(t *testing.T) {
		rawUTF8 := strings.Replace(string(mustMarshal(t, base)), `Reject negative values`, string([]byte{'x', 0xff}), 1)
		if _, err := ParseAndValidate([]byte(rawUTF8), res); err == nil {
			t.Fatalf("expected invalid UTF-8 error")
		}
		rawHighSurr := strings.Replace(string(mustMarshal(t, base)), `Reject negative values`, `\ud800`, 1)
		if _, err := ParseAndValidate([]byte(rawHighSurr), res); err == nil {
			t.Fatalf("expected unpaired high surrogate error")
		}
		rawLowSurr := strings.Replace(string(mustMarshal(t, base)), `Reject negative values`, `\udc00`, 1)
		if _, err := ParseAndValidate([]byte(rawLowSurr), res); err == nil {
			t.Fatalf("expected unpaired low surrogate error")
		}
	})

	t.Run("parsed_integrity_detects_post_parse_mutation", func(t *testing.T) {
		parsed, err := ParseAndValidate(mustMarshal(t, base), res)
		if err != nil {
			t.Fatal(err)
		}
		if err := VerifyParsedIntegrity(parsed); err != nil {
			t.Fatalf("valid parsed contract failed integrity check: %v", err)
		}
		mutBytes := *parsed
		mutBytes.RawBytes = append([]byte(nil), parsed.RawBytes...)
		mutBytes.RawBytes[0] = 'x'
		if err := VerifyParsedIntegrity(&mutBytes); err == nil {
			t.Fatalf("expected VerifyParsedIntegrity to reject mutated RawBytes")
		}
		mutField := *parsed
		mutField.Contract.Title = "tampered after parse"
		if err := VerifyParsedIntegrity(&mutField); err == nil {
			t.Fatalf("expected VerifyParsedIntegrity to reject mutated Contract struct")
		}
	})

	t.Run("unknown_field", func(t *testing.T) {
		raw := strings.Replace(string(mustMarshal(t, base)), `"risk_class":"low"`, `"risk_class":"low","composer":"Beethoven"`, 1)
		if _, err := ParseAndValidate([]byte(raw), res); err == nil {
			t.Fatalf("expected unknown field error")
		}
	})

	t.Run("trailing_json", func(t *testing.T) {
		raw := append(mustMarshal(t, base), []byte(` {"extra":true}`)...)
		if _, err := ParseAndValidate(raw, res); err == nil {
			t.Fatalf("expected trailing JSON error")
		}
	})

	cases := []struct {
		name   string
		mutate func(*Contract)
	}{
		{"unsupported_version", func(c *Contract) { c.SchemaVersion = "2" }},
		{"traversal_allowed_path", func(c *Contract) { c.Repository.AllowedPaths = []string{"../etc/passwd"} }},
		{"absolute_allowed_path", func(c *Contract) { c.Repository.AllowedPaths = []string{"/etc/passwd"} }},
		{"forbidden_overlap", func(c *Contract) { c.Repository.ForbiddenPaths = []string{"src"} }},
		{"malformed_base_commit", func(c *Contract) { c.Repository.BaseCommit = "deadbeef" }},
		{"malformed_profile_digest", func(c *Contract) { c.Verification.VerificationProfileDigest = "md5:1234" }},
		{"unresolved_repo", func(c *Contract) { c.Repository.RepositoryID = "unknown-repo" }},
		{"unresolved_profile", func(c *Contract) { c.Verification.VerificationProfileID = "unknown-profile" }},
		{"unresolved_sandbox", func(c *Contract) { c.Execution.SandboxProfileID = "unknown-sandbox" }},
		{"unresolved_worker", func(c *Contract) { c.Routing.LocalWorkerID = "unknown-worker" }},
		{"unresolved_artifact", func(c *Contract) { c.Execution.InputArtifactIDs = []string{"missing-art"} }},
		{"missing_checks", func(c *Contract) { c.Acceptance.Checks = nil }},
		{"missing_criteria", func(c *Contract) { c.Acceptance.Criteria = nil }},
		{"unknown_criterion_check", func(c *Contract) { c.Acceptance.Criteria[0].CheckIDs = []string{"no-such-check"} }},
		{"empty_argv", func(c *Contract) { c.Acceptance.Checks[0].Argv = nil }},
		{"zero_diff_limit", func(c *Contract) { c.Deliverables.MaxDiffBytes = 0 }},
		{"attempt_wall_gt_task_wall", func(c *Contract) { c.Limits.AttemptWallSeconds = c.Limits.TaskWallSeconds + 1 }},
		{"reserve_exceeds_hard_limit", func(c *Contract) { c.Limits.VerificationReserve.TaskWallSeconds = c.Limits.TaskWallSeconds + 1 }},
		{"negative_reserve", func(c *Contract) { c.Limits.VerificationReserve.ToolCalls = -1 }},
		{"frontier_allowed_enabled", func(c *Contract) { c.Authorization.FrontierAllowed = true }},
		{"escalation_enabled", func(c *Contract) { c.Routing.EscalationEnabled = true }},
		{"network_not_none", func(c *Contract) { c.Authorization.NetworkProfile = "egress" }},
		{"env_embedded_secret", func(c *Contract) { c.Execution.EnvironmentAllowlist = []string{"API_KEY=secret"} }},
		{"high_risk_class", func(c *Contract) { c.RiskClass = "high" }},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			mut := validPythonTimeoutContract()
			tc.mutate(&mut)
			if _, err := ParseAndValidate(mustMarshal(t, mut), res); err == nil {
				t.Fatalf("case %s: expected validation error, got nil", tc.name)
			}
		})
	}
}

func TestB9GenericSecondDomainProfile(t *testing.T) {
	res := defaultResolver()
	second := validPythonTimeoutContract()
	second.TaskID = "task-csv-001"
	second.Title = "Normalize CSV header quoting"
	second.Objective = "Ensure RFC4180 quoting for embedded commas without altering row order."
	second.Repository = RepositorySpec{
		RepositoryID:   "csv-normalizer",
		BaseCommit:     "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789",
		AllowedPaths:   []string{"pkg/csvnorm/quote.go"},
		ForbiddenPaths: []string{"testdata/protected"},
	}
	second.Verification = VerificationSpec{
		VerificationProfileID:     "csv-profile-v1",
		VerificationProfileDigest: "sha256:2222222222222222222222222222222222222222222222222222222222222222",
	}
	second.Execution = ExecutionSpec{
		SandboxProfileID:     "rootless-csv-v1",
		ImageDigest:          "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
		EnvironmentAllowlist: []string{"LC_ALL"},
		InputArtifactIDs:     []string{"fixture-csv-sample"},
	}
	second.Acceptance.Checks = []Check{
		{ID: "chk-reg", Argv: []string{"go", "test", "./pkg/csvnorm"}, Cwd: ".", TimeoutSeconds: 45, ExpectedExitCode: 0},
		{ID: "chk-base", Argv: []string{"go", "test", "./..."}, Cwd: ".", TimeoutSeconds: 90, ExpectedExitCode: 0},
	}

	parsed, err := ParseAndValidate(mustMarshal(t, second), res)
	if err != nil {
		t.Fatalf("second domain profile rejected: %v", err)
	}
	if parsed.Contract.TaskID != "task-csv-001" {
		t.Fatalf("unexpected task id: %s", parsed.Contract.TaskID)
	}
}
