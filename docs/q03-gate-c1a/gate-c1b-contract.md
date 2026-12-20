# Proposed Gate C1-B Operational Execution Contract (macOS APFS — Proposal Only)

**Status:** Proposal for owner review after Gate C1-A. NOT authorized and NOT executed during Gate C1-A. Formal Q03 identifier `i2-macos-q03-001` remains UNUSED.

## 1. Exact Approved CLI Invocations

- **Approved Python interpreter:** `/opt/homebrew/bin/python3 -B` (zero `.pyc` bytecode written into frozen `docs/q03-harness-r9/`).
- **Separate operational validation root:** `/tmp/drydock-opval-c1b-001/` with 4 distinct subdirectories:
  - `evidence_dir`: `/tmp/drydock-opval-c1b-001/evidence`
  - `fixtures_dir`: `/tmp/drydock-opval-c1b-001/fixtures`
  - `capped_scratch_mount`: `/tmp/drydock-opval-c1b-001/cap-mounts` (containing 3 independently mounted APFS stage volumes)
  - `outer_dir`: `/tmp/drydock-opval-c1b-001/outer` (launcher record prefix `/tmp/drydock-opval-c1b-001/outer/q03` produces exact `q03-launch.json`, `q03-exit.json`, `q03.out`, `q03.err` required by `reconcile.py:55-85`)

### Step 1 — Mandatory Operational Preflight (`R9-01`)
```bash
/opt/homebrew/bin/python3 -B \
  /Users/adam/dev/cross/DryDock/docs/q03-gate-c1a/preflight.py \
  /Users/adam/dev/cross/DryDock/docs/q03-harness-r9 \
  /tmp/drydock-opval-c1b-001/approval.json \
  /tmp/drydock-opval-c1b-001/outer \
  /tmp/drydock-opval-c1b-001/preserve.sha256
```
- **Gate:** Must exit `0` with `"verdict": "PASS"`. Any nonzero exit (`1` = `INCONCLUSIVE`, `2` = usage) STOPS before launch.

### Step 2 — Outer Launcher + Runner Invocation (`launch.py` -> `runner.py`)
```bash
/opt/homebrew/bin/python3 -B \
  /Users/adam/dev/cross/DryDock/docs/q03-harness-r9/launch.py \
  /tmp/drydock-opval-c1b-001/outer/q03 \
  2100 \
  --evidence-dir /tmp/drydock-opval-c1b-001/evidence \
  -- \
  /opt/homebrew/bin/python3 -B \
  /Users/adam/dev/cross/DryDock/docs/q03-harness-r9/runner.py \
  run \
  /tmp/drydock-opval-c1b-001/approval.json
```
- **Deadlines:** Per-command `go_test_internal = 180s`, `outer_command = 195s` (10 commands × 195s = 1950s + 150s cleanup/sealing allowance = `2100s` outer timeout).
- **Exit status interpretation:** `0` = all 10 commands PASS + cleanup complete + `manifest.sha256` verified externally; `1` = first-stop `FAIL`/`INCONCLUSIVE`, timeout, cleanup error, or external evidence mismatch; `2` = pre-execution refusal (`execution_authorized=false`, non-empty destination, etc.).
- **Partial/interrupted handling:** `runner.py` writes `STOP.json`, `cleanup.json`, and seals `manifest.sha256`; `launch.py` captures `q03.out`, `q03.err`, `q03-launch.json`, `q03-exit.json` (including `external_evidence_check`).

### Step 3 — Independent Post-Run Reconciliation (`reconcile.py`)
```bash
/opt/homebrew/bin/python3 -B \
  /Users/adam/dev/cross/DryDock/docs/q03-harness-r9/reconcile.py \
  /Users/adam/dev/cross/DryDock/docs/q03-harness-r9/cases.json \
  /Users/adam/dev/cross/DryDock/docs/q03-harness-r9/matrix.json \
  /tmp/drydock-opval-c1b-001/evidence \
  /tmp/drydock-opval-c1b-001/outer
```
- **Gate:** Must exit `0` with `"ok": true`, `commands_verified == 10`, `cells_verified == 173`, `denials_verified == 102`, `total_helpers_verified == 44`, `helper_registrations_verified == 44`, `total_snapshots_verified == 46`.

## 2. Inert `approval.json` Schema

See `approval.example.json` (`execution_authorized: false`). Mandatory keys: `execution_authorized`, `attempt_id` (non-formal namespace), `serial_recalibration: false`, `evidence_dir`, `fixtures_dir`, `capped_scratch_mount`, `matrix_path`, `cases_path`, `fixture_sizes_path`, `binaries.{uninstrumented,instrumented}`, `approved_binary_sha256.{uninstrumented,instrumented}`.
