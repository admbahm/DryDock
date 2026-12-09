package contract

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"reflect"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"
)

// ParseAndValidate decodes strict versioned JSON, rejects duplicate/case-variant/
// unknown keys, invalid UTF-8/surrogates, missing/null required fields,
// validates all PRD §2 groups and I2 policy bounds, resolves trusted references,
// and returns the immutable raw bytes with their exact-byte SHA-256 digest.
func ParseAndValidate(raw []byte, resolver Resolver) (*ParsedContract, error) {
	if resolver == nil {
		return nil, errors.New("trusted reference resolver is required")
	}
	c, err := decodeStrictContract(raw)
	if err != nil {
		return nil, err
	}
	if err := validateContract(&c, resolver); err != nil {
		return nil, err
	}

	copied := make([]byte, len(raw))
	copy(copied, raw)
	return &ParsedContract{
		Contract: c,
		RawBytes: copied,
		Digest:   DigestBytes(copied),
	}, nil
}

// VerifyParsedIntegrity re-verifies at the persistence boundary that a
// ParsedContract's RawBytes hash exactly to its Digest and decode strictly to
// the exact Contract value without post-parse mutation.
func VerifyParsedIntegrity(p *ParsedContract) error {
	if p == nil {
		return errors.New("parsed contract is nil")
	}
	if len(bytes.TrimSpace(p.RawBytes)) == 0 {
		return errors.New("parsed contract raw bytes are empty")
	}
	actualDigest := DigestBytes(p.RawBytes)
	if actualDigest != p.Digest {
		return fmt.Errorf("contract digest mismatch: declared %s, actual %s", p.Digest, actualDigest)
	}
	decoded, err := decodeStrictContract(p.RawBytes)
	if err != nil {
		return fmt.Errorf("contract raw bytes failed strict decode: %w", err)
	}
	if !reflect.DeepEqual(decoded, p.Contract) {
		return errors.New("parsed contract fields do not match immutable raw bytes")
	}
	return nil
}

func decodeStrictContract(raw []byte) (Contract, error) {
	var zero Contract
	if len(bytes.TrimSpace(raw)) == 0 {
		return zero, errors.New("contract JSON is empty")
	}
	if !utf8.Valid(raw) {
		return zero, errors.New("malformed contract JSON: invalid UTF-8 byte sequence")
	}
	if err := checkValidUnicodeEscapes(raw); err != nil {
		return zero, fmt.Errorf("malformed contract JSON: %w", err)
	}
	if err := checkStrictJSONStruct(raw, reflect.TypeOf(Contract{})); err != nil {
		return zero, fmt.Errorf("malformed contract JSON: %w", err)
	}

	var c Contract
	dec := json.NewDecoder(bytes.NewReader(raw))
	dec.DisallowUnknownFields()
	if err := dec.Decode(&c); err != nil {
		return zero, fmt.Errorf("decode contract: %w", err)
	}
	if err := ensureEOF(dec); err != nil {
		return zero, fmt.Errorf("trailing data after contract JSON: %w", err)
	}
	return c, nil
}

// checkValidUnicodeEscapes scans JSON string literals and rejects unpaired
// UTF-16 high or low surrogate escape sequences (\uD800..\uDFFF).
func checkValidUnicodeEscapes(raw []byte) error {
	inString := false
	for i := 0; i < len(raw); i++ {
		b := raw[i]
		if !inString {
			if b == '"' {
				inString = true
			}
			continue
		}
		if b == '"' {
			inString = false
			continue
		}
		if b != '\\' {
			continue
		}
		if i+1 >= len(raw) {
			return errors.New("unterminated escape sequence")
		}
		esc := raw[i+1]
		if esc != 'u' {
			i++
			continue
		}
		if i+6 > len(raw) {
			return errors.New("truncated unicode escape sequence")
		}
		code, err := strconv.ParseUint(string(raw[i+2:i+6]), 16, 16)
		if err != nil {
			return fmt.Errorf("invalid unicode escape \\u%s", string(raw[i+2:i+6]))
		}
		i += 5
		if code >= 0xD800 && code <= 0xDBFF {
			// High surrogate must be immediately followed by \uXXXX low surrogate.
			if i+6 >= len(raw) || raw[i+1] != '\\' || raw[i+2] != 'u' {
				return fmt.Errorf("unpaired high UTF-16 surrogate \\u%04x", code)
			}
			low, err := strconv.ParseUint(string(raw[i+3:i+7]), 16, 16)
			if err != nil || low < 0xDC00 || low > 0xDFFF {
				return fmt.Errorf("unpaired high UTF-16 surrogate \\u%04x", code)
			}
			i += 6
		} else if code >= 0xDC00 && code <= 0xDFFF {
			return fmt.Errorf("unpaired low UTF-16 surrogate \\u%04x", code)
		}
	}
	return nil
}

type structFieldSpec struct {
	fieldType reflect.Type
	optional  bool
}

func structJSONFields(t reflect.Type) map[string]structFieldSpec {
	fields := make(map[string]structFieldSpec, t.NumField())
	for i := 0; i < t.NumField(); i++ {
		sf := t.Field(i)
		tag := sf.Tag.Get("json")
		if tag == "" || tag == "-" {
			continue
		}
		parts := strings.Split(tag, ",")
		name := parts[0]
		optional := false
		for _, opt := range parts[1:] {
			if opt == "omitempty" {
				optional = true
			}
		}
		fields[name] = structFieldSpec{fieldType: sf.Type, optional: optional}
	}
	return fields
}

// checkStrictJSONStruct walks the JSON token stream against the target struct
// type to enforce exact case-sensitive keys, reject duplicate/case-variant/
// unknown keys, reject missing or null required fields, and enforce a single
// root JSON object.
func checkStrictJSONStruct(raw []byte, rootType reflect.Type) error {
	dec := json.NewDecoder(bytes.NewReader(raw))
	dec.UseNumber()
	tok, err := dec.Token()
	if err != nil {
		return err
	}
	delim, ok := tok.(json.Delim)
	if !ok || delim != '{' {
		return errors.New("root JSON value must be an object")
	}
	if err := checkObjectAgainstStruct(dec, rootType); err != nil {
		return err
	}
	return ensureEOF(dec)
}

func checkObjectAgainstStruct(dec *json.Decoder, structType reflect.Type) error {
	allowed := structJSONFields(structType)
	seen := make(map[string]struct{}, len(allowed))
	seenFold := make(map[string]struct{}, len(allowed))

	for dec.More() {
		tok, err := dec.Token()
		if err != nil {
			return err
		}
		key, ok := tok.(string)
		if !ok {
			return errors.New("expected string object key")
		}
		if _, dup := seen[key]; dup {
			return fmt.Errorf("duplicate JSON key %q", key)
		}
		lower := strings.ToLower(key)
		if _, dupFold := seenFold[lower]; dupFold {
			return fmt.Errorf("case-variant duplicate JSON key %q", key)
		}
		spec, exists := allowed[key]
		if !exists {
			return fmt.Errorf("unknown or case-mismatched JSON key %q", key)
		}
		seen[key] = struct{}{}
		seenFold[lower] = struct{}{}

		if err := checkValueForType(dec, key, spec.fieldType, spec.optional); err != nil {
			return err
		}
	}
	tok, err := dec.Token()
	if err != nil {
		return err
	}
	if d, ok := tok.(json.Delim); !ok || d != '}' {
		return errors.New("expected closing brace")
	}

	for name, spec := range allowed {
		if !spec.optional {
			if _, present := seen[name]; !present {
				return fmt.Errorf("missing required field %q", name)
			}
		}
	}
	return nil
}

func checkArrayForElemType(dec *json.Decoder, fieldName string, elemType reflect.Type) error {
	for dec.More() {
		if err := checkValueForType(dec, fieldName, elemType, false); err != nil {
			return err
		}
	}
	tok, err := dec.Token()
	if err != nil {
		return err
	}
	if d, ok := tok.(json.Delim); !ok || d != ']' {
		return errors.New("expected closing bracket")
	}
	return nil
}

func checkValueForType(dec *json.Decoder, fieldName string, targetType reflect.Type, optional bool) error {
	tok, err := dec.Token()
	if err != nil {
		return err
	}
	if tok == nil {
		if !optional {
			return fmt.Errorf("required field %q cannot be null", fieldName)
		}
		return nil
	}
	if d, ok := tok.(json.Delim); ok {
		switch d {
		case '{':
			if targetType.Kind() != reflect.Struct {
				return fmt.Errorf("unexpected object for field %q", fieldName)
			}
			return checkObjectAgainstStruct(dec, targetType)
		case '[':
			if targetType.Kind() != reflect.Slice {
				return fmt.Errorf("unexpected array for field %q", fieldName)
			}
			return checkArrayForElemType(dec, fieldName, targetType.Elem())
		default:
			return fmt.Errorf("unexpected delimiter %q", d)
		}
	}
	return nil
}

func ensureEOF(dec *json.Decoder) error {
	var extra any
	if err := dec.Decode(&extra); err != io.EOF {
		if err == nil {
			return errors.New("unexpected trailing JSON value")
		}
		return err
	}
	return nil
}

func validateContract(c *Contract, resolver Resolver) error {
	// 1. Identity
	if c.SchemaVersion != SchemaVersion {
		return fmt.Errorf("unsupported schema_version %q (want %q)", c.SchemaVersion, SchemaVersion)
	}
	if !isSafeID(c.TaskID) {
		return fmt.Errorf("invalid task_id %q", c.TaskID)
	}
	if c.Revision < 1 {
		return fmt.Errorf("revision must be >= 1, got %d", c.Revision)
	}
	if strings.TrimSpace(c.Title) == "" {
		return errors.New("title must be non-empty")
	}
	if strings.TrimSpace(c.Objective) == "" {
		return errors.New("objective must be non-empty")
	}

	// 2. Repository
	if !isSafeID(c.Repository.RepositoryID) {
		return fmt.Errorf("invalid repository_id %q", c.Repository.RepositoryID)
	}
	if !isGitCommitHex(c.Repository.BaseCommit) {
		return fmt.Errorf("base_commit must be a full 40- or 64-character lowercase hex OID, got %q", c.Repository.BaseCommit)
	}
	if len(c.Repository.AllowedPaths) == 0 {
		return errors.New("allowed_paths must be non-empty")
	}
	allowedNorm := make([]string, 0, len(c.Repository.AllowedPaths))
	for _, p := range c.Repository.AllowedPaths {
		norm, err := validateRepoRelativePath(p)
		if err != nil {
			return fmt.Errorf("invalid allowed_path %q: %w", p, err)
		}
		allowedNorm = append(allowedNorm, norm)
	}
	forbiddenNorm := make([]string, 0, len(c.Repository.ForbiddenPaths))
	for _, p := range c.Repository.ForbiddenPaths {
		norm, err := validateRepoRelativePath(p)
		if err != nil {
			return fmt.Errorf("invalid forbidden_path %q: %w", p, err)
		}
		forbiddenNorm = append(forbiddenNorm, norm)
	}
	for _, a := range allowedNorm {
		for _, f := range forbiddenNorm {
			if pathsOverlap(a, f) {
				return fmt.Errorf("allowed_path %q overlaps forbidden_path %q", a, f)
			}
		}
	}

	// 3. Deliverables
	if err := validateDeliverables(c.Deliverables); err != nil {
		return err
	}

	// 4. Acceptance criteria and checks
	if err := validateAcceptance(c.Acceptance); err != nil {
		return err
	}

	// 5. Verification baseline
	if !isSafeID(c.Verification.VerificationProfileID) {
		return fmt.Errorf("invalid verification_profile_id %q", c.Verification.VerificationProfileID)
	}
	if !isSHA256Digest(c.Verification.VerificationProfileDigest) {
		return fmt.Errorf("invalid verification_profile_digest %q", c.Verification.VerificationProfileDigest)
	}

	// 6. Capabilities and risk
	if c.RiskClass != RiskClassLow {
		return fmt.Errorf("unsupported risk_class %q (only %q permitted)", c.RiskClass, RiskClassLow)
	}
	if len(c.RequiredCapabilities) == 0 {
		return errors.New("required_capabilities must be non-empty")
	}
	for _, capName := range c.RequiredCapabilities {
		if !isSafeID(capName) {
			return fmt.Errorf("invalid required_capability %q", capName)
		}
	}

	// 7. Routing
	if !isSafeID(c.Routing.LocalWorkerID) {
		return fmt.Errorf("invalid local_worker_id %q", c.Routing.LocalWorkerID)
	}
	if c.Routing.MaxLocalAttempts <= 0 {
		return fmt.Errorf("max_local_attempts must be > 0, got %d", c.Routing.MaxLocalAttempts)
	}
	if c.Routing.MaxFrontierAttempts < 0 {
		return fmt.Errorf("max_frontier_attempts must be >= 0, got %d", c.Routing.MaxFrontierAttempts)
	}
	// Provider grants remain disabled in I2.
	if c.Routing.EscalationEnabled || c.Routing.MaxFrontierAttempts > 0 || c.Routing.FrontierWorkerID != "" {
		return errors.New("frontier escalation and provider routing are disabled in I2")
	}

	// 8. Limits & Verification Reserve
	if err := validateLimits(c); err != nil {
		return err
	}

	// 9. Authorization
	if err := validateAuthorization(c.Authorization); err != nil {
		return err
	}

	// 10. Execution
	if err := validateExecution(c.Execution); err != nil {
		return err
	}

	// 11. Trusted reference resolution (injected fixtures in I2)
	if err := resolver.ResolveRepositoryCommit(c.Repository.RepositoryID, c.Repository.BaseCommit); err != nil {
		return fmt.Errorf("unresolved repository commit: %w", err)
	}
	if err := resolver.ResolveVerificationProfile(c.Verification.VerificationProfileID, c.Verification.VerificationProfileDigest); err != nil {
		return fmt.Errorf("unresolved verification profile: %w", err)
	}
	if err := resolver.ResolveSandboxProfile(c.Execution.SandboxProfileID, c.Execution.ImageDigest); err != nil {
		return fmt.Errorf("unresolved sandbox profile/image: %w", err)
	}
	if err := resolver.ResolveWorker(c.Routing.LocalWorkerID); err != nil {
		return fmt.Errorf("unresolved local worker: %w", err)
	}
	for _, artID := range c.Execution.InputArtifactIDs {
		if err := resolver.ResolveInputArtifact(artID); err != nil {
			return fmt.Errorf("unresolved input artifact %q: %w", artID, err)
		}
	}

	return nil
}

func validateDeliverables(d DeliverablesSpec) error {
	if len(d.ArtifactTypes) != 2 {
		return errors.New("deliverables.artifact_types must contain exactly \"patch\" and \"summary\"")
	}
	seen := make(map[string]bool, 2)
	for _, t := range d.ArtifactTypes {
		if t != "patch" && t != "summary" {
			return fmt.Errorf("unsupported deliverable artifact_type %q", t)
		}
		if seen[t] {
			return fmt.Errorf("duplicate deliverable artifact_type %q", t)
		}
		seen[t] = true
	}
	if d.MaxChangedFiles <= 0 {
		return fmt.Errorf("max_changed_files must be > 0, got %d", d.MaxChangedFiles)
	}
	if d.MaxDiffBytes <= 0 {
		return fmt.Errorf("max_diff_bytes must be > 0, got %d", d.MaxDiffBytes)
	}
	return nil
}

func validateAcceptance(a AcceptanceSpec) error {
	if len(a.Criteria) == 0 {
		return errors.New("acceptance.criteria must be non-empty")
	}
	if len(a.Checks) == 0 {
		return errors.New("acceptance.checks must be non-empty")
	}

	checkIDs := make(map[string]struct{}, len(a.Checks))
	for _, ch := range a.Checks {
		if !isSafeID(ch.ID) {
			return fmt.Errorf("invalid check id %q", ch.ID)
		}
		if _, dup := checkIDs[ch.ID]; dup {
			return fmt.Errorf("duplicate check id %q", ch.ID)
		}
		checkIDs[ch.ID] = struct{}{}

		if len(ch.Argv) == 0 || strings.TrimSpace(ch.Argv[0]) == "" {
			return fmt.Errorf("check %q must specify non-empty argv", ch.ID)
		}
		for i, arg := range ch.Argv {
			if strings.ContainsRune(arg, '\x00') {
				return fmt.Errorf("check %q argv[%d] contains NUL byte", ch.ID, i)
			}
		}
		if ch.Cwd != "." {
			if _, err := validateRepoRelativePath(ch.Cwd); err != nil {
				return fmt.Errorf("check %q invalid cwd %q: %w", ch.ID, ch.Cwd, err)
			}
		}
		if ch.TimeoutSeconds <= 0 {
			return fmt.Errorf("check %q timeout_seconds must be > 0, got %d", ch.ID, ch.TimeoutSeconds)
		}
		if ch.ExpectedExitCode < 0 || ch.ExpectedExitCode > 255 {
			return fmt.Errorf("check %q expected_exit_code out of range [0,255]: %d", ch.ID, ch.ExpectedExitCode)
		}
	}

	critIDs := make(map[string]struct{}, len(a.Criteria))
	for _, cr := range a.Criteria {
		if !isSafeID(cr.ID) {
			return fmt.Errorf("invalid criterion id %q", cr.ID)
		}
		if _, dup := critIDs[cr.ID]; dup {
			return fmt.Errorf("duplicate criterion id %q", cr.ID)
		}
		critIDs[cr.ID] = struct{}{}
		if strings.TrimSpace(cr.Description) == "" {
			return fmt.Errorf("criterion %q description must be non-empty", cr.ID)
		}
		if len(cr.CheckIDs) == 0 {
			return fmt.Errorf("criterion %q must map to at least one check", cr.ID)
		}
		for _, cid := range cr.CheckIDs {
			if _, ok := checkIDs[cid]; !ok {
				return fmt.Errorf("criterion %q references unknown check %q", cr.ID, cid)
			}
		}
	}
	return nil
}

func validateLimits(c *Contract) error {
	l := c.Limits
	if l.TaskWallSeconds <= 0 {
		return fmt.Errorf("task_wall_seconds must be > 0, got %d", l.TaskWallSeconds)
	}
	if l.AttemptWallSeconds <= 0 {
		return fmt.Errorf("attempt_wall_seconds must be > 0, got %d", l.AttemptWallSeconds)
	}
	if l.AttemptWallSeconds > l.TaskWallSeconds {
		return fmt.Errorf("attempt_wall_seconds (%d) exceeds task_wall_seconds (%d)", l.AttemptWallSeconds, l.TaskWallSeconds)
	}
	if l.ToolCallsPerAttempt <= 0 {
		return fmt.Errorf("tool_calls_per_attempt must be > 0, got %d", l.ToolCallsPerAttempt)
	}
	if l.OutputBytes <= 0 {
		return fmt.Errorf("output_bytes must be > 0, got %d", l.OutputBytes)
	}
	if l.CPULimitMillicores <= 0 {
		return fmt.Errorf("cpu_limit_millicores must be > 0, got %d", l.CPULimitMillicores)
	}
	if l.MemoryBytes <= 0 {
		return fmt.Errorf("memory_bytes must be > 0, got %d", l.MemoryBytes)
	}
	if l.DiskBytes <= 0 {
		return fmt.Errorf("disk_bytes must be > 0, got %d", l.DiskBytes)
	}
	if l.ProviderTokenLimit < 0 || l.FrontierSpendCapMicros < 0 {
		return errors.New("provider limits must be non-negative")
	}
	if l.ProviderTokenLimit > 0 || l.FrontierSpendCapMicros > 0 {
		return errors.New("provider token and frontier spend limits must be 0 while provider grants are disabled in I2")
	}

	r := l.VerificationReserve
	if r.TaskWallSeconds < 0 || r.ToolCalls < 0 || r.OutputBytes < 0 {
		return errors.New("verification_reserve values must be non-negative")
	}
	if r.TaskWallSeconds > l.TaskWallSeconds {
		return fmt.Errorf("verification_reserve.task_wall_seconds (%d) exceeds task_wall_seconds (%d)", r.TaskWallSeconds, l.TaskWallSeconds)
	}
	if r.OutputBytes > l.OutputBytes {
		return fmt.Errorf("verification_reserve.output_bytes (%d) exceeds output_bytes (%d)", r.OutputBytes, l.OutputBytes)
	}
	totalTools, err := c.TotalToolCallLimit()
	if err != nil {
		return err
	}
	if r.ToolCalls > totalTools {
		return fmt.Errorf("verification_reserve.tool_calls (%d) exceeds total tool call limit (%d)", r.ToolCalls, totalTools)
	}

	// Ensure every check timeout fits within the task wall limit.
	for _, ch := range c.Acceptance.Checks {
		if ch.TimeoutSeconds > l.TaskWallSeconds {
			return fmt.Errorf("check %q timeout_seconds (%d) exceeds task_wall_seconds (%d)", ch.ID, ch.TimeoutSeconds, l.TaskWallSeconds)
		}
	}
	return nil
}

func validateAuthorization(a AuthorizationSpec) error {
	if strings.TrimSpace(a.AuthorizedBy) == "" {
		return errors.New("authorization.authorized_by must be non-empty")
	}
	if _, err := time.Parse(time.RFC3339, a.AuthorizedAt); err != nil {
		return fmt.Errorf("authorization.authorized_at must be valid RFC3339: %w", err)
	}
	if !isSafeID(a.PolicyRevision) {
		return fmt.Errorf("invalid authorization.policy_revision %q", a.PolicyRevision)
	}
	if a.FrontierAllowed {
		return errors.New("authorization.frontier_allowed must be false in I2")
	}
	if len(a.ExternalDataScope) > 0 {
		return errors.New("authorization.external_data_scope must be empty when frontier_allowed is false")
	}
	if a.NetworkProfile != NetworkProfileNone {
		return fmt.Errorf("authorization.network_profile must be %q in I2, got %q", NetworkProfileNone, a.NetworkProfile)
	}
	for _, tool := range a.PermittedTools {
		if !isSafeID(tool) {
			return fmt.Errorf("invalid permitted_tool %q", tool)
		}
	}
	return nil
}

func validateExecution(e ExecutionSpec) error {
	if !isSafeID(e.SandboxProfileID) {
		return fmt.Errorf("invalid sandbox_profile_id %q", e.SandboxProfileID)
	}
	if !isSHA256Digest(e.ImageDigest) {
		return fmt.Errorf("invalid image_digest %q", e.ImageDigest)
	}
	for _, envName := range e.EnvironmentAllowlist {
		if !isEnvVarName(envName) {
			return fmt.Errorf("invalid environment_allowlist entry %q (must be variable name without value)", envName)
		}
	}
	for _, artID := range e.InputArtifactIDs {
		if !isSafeID(artID) {
			return fmt.Errorf("invalid input_artifact_id %q", artID)
		}
	}
	return nil
}

func validateRepoRelativePath(p string) (string, error) {
	if p == "" {
		return "", errors.New("path is empty")
	}
	if strings.ContainsRune(p, '\x00') {
		return "", errors.New("path contains NUL byte")
	}
	if strings.Contains(p, "\\") {
		return "", errors.New("path must use POSIX forward slashes")
	}
	if strings.HasPrefix(p, "/") {
		return "", errors.New("absolute paths are forbidden")
	}
	if len(p) >= 2 && p[1] == ':' && ((p[0] >= 'a' && p[0] <= 'z') || (p[0] >= 'A' && p[0] <= 'Z')) {
		return "", errors.New("drive-prefixed paths are forbidden")
	}
	trimmed := strings.TrimSuffix(p, "/")
	if trimmed == "" {
		return "", errors.New("path resolves to root")
	}
	segments := strings.Split(trimmed, "/")
	for _, seg := range segments {
		if seg == "" || seg == "." || seg == ".." {
			return "", fmt.Errorf("forbidden path segment %q", seg)
		}
	}
	return strings.Join(segments, "/"), nil
}

func pathsOverlap(a, b string) bool {
	if a == b {
		return true
	}
	if strings.HasPrefix(a, b+"/") {
		return true
	}
	if strings.HasPrefix(b, a+"/") {
		return true
	}
	return false
}

func isSafeID(s string) bool {
	if len(s) == 0 || len(s) > 128 {
		return false
	}
	for i := 0; i < len(s); i++ {
		c := s[i]
		ok := (c >= 'a' && c <= 'z') ||
			(c >= 'A' && c <= 'Z') ||
			(c >= '0' && c <= '9') ||
			c == '-' || c == '_' || c == '.' || c == ':' || c == '/'
		if !ok {
			return false
		}
	}
	return true
}

func isGitCommitHex(s string) bool {
	if len(s) != 40 && len(s) != 64 {
		return false
	}
	return isLowerHex(s)
}

func isSHA256Digest(s string) bool {
	if !strings.HasPrefix(s, "sha256:") {
		return false
	}
	hexPart := strings.TrimPrefix(s, "sha256:")
	return len(hexPart) == 64 && isLowerHex(hexPart)
}

func isLowerHex(s string) bool {
	for i := 0; i < len(s); i++ {
		c := s[i]
		if !((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f')) {
			return false
		}
	}
	return true
}

func isEnvVarName(s string) bool {
	if len(s) == 0 || len(s) > 128 {
		return false
	}
	for i := 0; i < len(s); i++ {
		c := s[i]
		if i == 0 {
			if !((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c == '_') {
				return false
			}
		} else {
			if !((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_') {
				return false
			}
		}
	}
	return true
}

func checkedAdd(a, b int64) (int64, bool) {
	if a < 0 || b < 0 || a > math.MaxInt64-b {
		return 0, false
	}
	return a + b, true
}

func checkedMul(a, b int64) (int64, bool) {
	if a < 0 || b < 0 {
		return 0, false
	}
	if a == 0 || b == 0 {
		return 0, true
	}
	if a > math.MaxInt64/b {
		return 0, false
	}
	return a * b, true
}
