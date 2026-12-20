# Gate C1-B Operational Preflight & CLI Contract (`C1A2-02`, `C1A2-05`)

This document defines the corrected Gate C1-A3 operational preflight interface (`docs/q03-gate-c1a3/preflight.py`) outside frozen R9, C1-A, and C1-A2. Gate C1-B remains **unauthorized** until separately approved by the owner.

## 1. CLI Arguments

```
python3 -B docs/q03-gate-c1a3/preflight.py \
  --mode <validate_only|execute> \
  --r9-dir <path/to/docs/q03-harness-r9> \
  --approval <path/to/approval.json> \
  --outer-dir <path/to/outer> \
  --op-root <path/to/opval-root> \
  --preserve-manifest <path/to/preserve.sha256> \
  [--build-provenance <path/to/build-provenance.json>] \
  [--measurement-provenance <path/to/measurement-provenance.json>] \
  [--expected-build-provenance-sha256 <64-hex>] \
  [--expected-measurement-provenance-sha256 <64-hex>]
```

- In `execute` mode, `--build-provenance` and `--measurement-provenance` are **mandatory** (`CLI_MISSING_PROVENANCE`, exit `2` if absent).
- In `validate_only` mode, structural validation NEVER dispatches (`status="STRUCTURAL_VALIDATION_PASS"`, `verdict="STRUCTURAL_VALIDATION_ONLY"`, `dispatched=False`, `execution_authorized_result=False`).

## 2. Independent Provenance Schemas

### `build-provenance.json` (must reside inside `binaries_dir`)
- `uninstrumented` (64-hex SHA-256 of `storage.uninstrumented.test`)
- `instrumented` (64-hex SHA-256 of `storage.instrumented.test`, distinct from `uninstrumented`)
- `candidate_commit` (`ecfc0e5004d780156f4c25be1798c59a1641cd08`)
- `r9_manifest_sha256` (`e44fc80ef00946cbb43e77f3523f1b2fd50465499b1970604d47608104424f53`)

### `measurement-provenance.json` (must reside inside `measurement_dir`)
- `fixture_sizes_sha256` (64-hex SHA-256 of `fixture-sizes.json`, independently matching `approval.approved_fixture_sizes_sha256`)
- `fixture_sizes_path` (absolute path inside `measurement_dir`)
- `adapter_sha256` (64-hex SHA-256 of frozen C1-A3 `zz_q03_measure_test.go.txt`)
- `overlay_sha256` (`9b1dd1b2669f5b96f6661d1b2885860b768ffdbf35e8fe2315baa46bf5481c81`)
- `uninstrumented_shim_sha256` (`b4ff2f564f0486086877f2661dcbbe3bb72aeeb5c88068ff5af02d3c13392d75`)
- `candidate_commit` (`ecfc0e5004d780156f4c25be1798c59a1641cd08`)

## 3. Individual Artifact Isolation (`C1A2-05`)

- All 6 operational directories (`evidence_dir`, `outer_dir`, `fixtures_dir`, `capped_scratch_mount`, `measurement_dir`, `binaries_dir`) must reside inside `op_root`, be pairwise non-overlapping, and contain no symlinks.
- `fixture_sizes_path` and `measurement_provenance_path` must resolve strictly inside `measurement_dir`.
- `binaries.uninstrumented`, `binaries.instrumented`, and `build_provenance_path` must resolve strictly inside `binaries_dir`.
- `approval_path` must resolve strictly inside `op_root` outside `evidence_dir`, `outer_dir`, `fixtures_dir`, and `capped_scratch_mount`.
- No preserved artifact may reside inside disposable `fixtures_dir` or `capped_scratch_mount`.

## 4. Exit Interpretation

| Status | `ok` | `dispatched` | Exit Code | Meaning |
|---|---|---|---|---|
| `STRUCTURAL_VALIDATION_PASS` | `True` | `False` | `0` | Structural validation only; NOT execution authorization |
| `DISPATCH_PASS` | `True` | `True` | `0` | Authorized dispatch completed with `dispatch_rc == 0` |
| `DISPATCH_NONZERO` | `False` | `True` | `dispatch_rc` | Authorized dispatch returned nonzero exit code |
| `NO_DISPATCH_HANDLER` | `False` | `False` | `2` | Preflight refused dispatch because no explicit handler was supplied |
| `CLI_MISSING_PROVENANCE` / `CLI_ARGUMENT_ERROR` | `False` | `False` | `2` | Invalid or incomplete CLI invocation |
| `PREFLIGHT_REFUSAL` / `CONTINUITY_REFUSAL` | `False` | `False` | `1` | Input, authorization, isolation, or provenance check failed |
