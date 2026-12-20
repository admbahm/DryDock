# R10 Operational Preflight, Provenance & APFS Lifecycle Contract (`C1A3-03`, `C1A3-04`, `C1A3-05`)

## 1. Operational Preflight & Handoff (`preflight.py`)
- **Default mode:** `validate_only` (execution disabled; never dispatches).
- **Authoritative approval & CLI reconciliation (`C1A3-04`):** `approval.json` is authoritative for `approved_harness_manifest_sha256`, `approved_build_provenance_sha256`, `approved_measurement_provenance_sha256`, `approved_fixture_sizes_sha256`, and `approved_binary_sha256`. Optional CLI `--expected-*-sha256` flags may strengthen verification and MUST equal the corresponding approval digest; any conflict fails closed.
- **Non-self-referential R10 manifest verification:** `preflight.py` never embeds R10's own `frozen.sha256` digest. Instead, the external owner-approved R10 `frozen.sha256` digest is supplied in `approval.approved_harness_manifest_sha256` (and optionally pinned via `--expected-harness-manifest-sha256`) and verified against `docs/q03-harness-r10/frozen.sha256` before reading `cases.json` or `matrix.json`.
- **Measurement vs operational provenance separation:**
  - `measurement-provenance.json` MUST carry `provenance_kind = "measurement_only"` and pin `adapter_sha256 = 6cced777...`, `overlay_sha256 = 9b1dd1b2...`, `uninstrumented_shim_sha256 = b4ff2f56...`, `open_go_sha256 = b05e4f12...`, `candidate_commit = ecfc0e5...`.
  - `build-provenance.json` MUST carry `provenance_kind = "operational_binaries"` and pin distinct `uninstrumented` and `instrumented` executable digests, `harness_manifest_sha256`, `candidate_commit`, `admin_head`, `overlay_sha256`, and `open_go_sha256`.
  - Supplying a historical measurement executable SHA-256 as an operational binary is explicitly refused.
- **Staging immutable C1-A3 measurement evidence:** `docs/q03-gate-c1a3/measurement/fixture-sizes.json` (`67d2a514...`) is immutable. When Gate C1-B is later authorized and stages a copy into `<op_root>/measurement/fixture-sizes.json`, a separate staging record binds the original immutable C1-A3 digest (`67d2a514...`) to the staged path without modifying C1-A3.
- **Single-use `OperationalHandoff` (`C1A3-03`):** Connects verified preflight to `build_launcher_argv(...)` (`launch.py <outer_dir>/<attempt_id> 900 -- runner.py <approval.json>`). Refuses repeated invocation on the same `attempt_id` or existing `<attempt_id>-launch.json`, catches exceptions as `DISPATCH_EXCEPTION`, and never reports nonzero launcher exit as preflight success.

## 2. Explicit 7-State APFS Resource Lifecycle (`apfs_lifecycle.py`)
States: `CONFIRMED_UNATTACHED`, `ATTACHMENT_REQUESTED`, `CONFIRMED_ATTACHED`, `UNKNOWN_ATTACHMENT_STATE`, `DETACHMENT_REQUESTED`, `CONFIRMED_DETACHED`, `OUTSTANDING_CLEANUP_OBLIGATION`.
- Nonzero `attach` enters `UNKNOWN_ATTACHMENT_STATE`. Safe `.dmg` disposal requires independent confirmation from BOTH non-failing `/sbin/mount` and non-failing `/usr/bin/hdiutil info` that neither mount point nor image is attached.
- Any eject failure, unresolved mount, inventory failure, or unconfirmed detachment transitions to `OUTSTANDING_CLEANUP_OBLIGATION`, preserves the `.dmg` untouched, refuses recursive deletion of unresolved mounts, preserves earlier substantive failures, and prevents overall `PASS`.
