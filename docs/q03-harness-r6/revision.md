# Q03 Gate B Harness Revision 006 — R5-to-R6 Delta Record

Preserves R1 (`6c194d16...`), R2 (`6c14b5c9...`), R3 (`ef887994...`), R4 (`83affb2b...`), and R5 (`7e45d66b...`) byte-for-byte.

## R5-01 through R5-04 Resolution Summary

| ID | R5 Defect | R6 Resolution |
|---|---|---|
| **R5-01** | Allowed `serial_recalibration` on a shared device; lacked explicit post-calibration capacity acceptance bounds and tolerance checks against actual generated fixture sizes | Removed `serial_recalibration` completely; `checks.py:verify_three_distinct_mounts` requires 3 distinct non-host `st_dev` mounts (`<= 16 MiB` each) + host reserve `>= 2 GiB`; `calibrate_stage_dir` enforces explicit post-calibration `avail_after` bounds per stage; `fixture-sizes.json` carries authenticated provenance (`fixture_recipe`, `measured_utc`, `source_sha256`, `block_size`, `tolerance_bytes <= 65536`), and `reconcile.py` checks actual `main_size`/`wal_size` against `fixture-sizes.json` within `tolerance_bytes`. |
| **R5-02** | Cleanup authorized deletion from on-disk marker / `drydock-schema-*` prefix; unattributed production temp dirs could be deleted | `runner.py` maintains an exact in-memory `owned_resources` inventory registered **only** after successful current-run calibration on a verified-empty mount; refused mounts are never registered and preserved untouched; `cleanup_and_verify_scratch` deletes **only** `owned_resources` (never from on-disk markers or prefixes); surviving production-created `drydock-schema-*` dirs are preserved untouched and recorded in `cleanup.json["unresolved_ownership"]` (`scratch_absent=False`, `INCONCLUSIVE` without overwriting earlier `FAIL`). |
| **R5-03** | Unchecked `line[strings.Index(...):]` slicing and `fmt.Sscanf` parsing in `overlay.go.txt` | Replaced with strict `RESULT_JSON <json>` emitted by helpers and parsed via `json.Unmarshal` into typed `q03HelperResult` with explicit validation (`q03ValidateStageResult`), returning controlled `Q03_VERDICT=INCONCLUSIVE` on any missing/malformed field and validating all stage-specific fields (`fail_op`, `fail_path`, `errno`, `copy_events` order, byte counts, copy error, source sizes, isolation, scratch cleanup) immediately inside the cell (`-test.failfast`). |
| **R5-04** | Missing enforcement of all 102 Row B `denial` records, command-to-cell attribution, substantive `calibration.json`/`fixture-sizes.json` validation, and conditional vs optional field distinctions | `cases.json` adds `per_cell_denials` (102 Row B) and `per_cell_cmd_id` (173 cells); `reconcile.py` enforces all 102 Row B denials, exact role+multiplicity `== 1` for all 44 helpers, command/cell/role binding on every mandatory trace record, full paired `ROW_E` vs `ROW_E_COPY_OBS` reconciliation, and substantive `calibration.json`/`fixture-sizes.json` validation; `static.md` updates the Producer-Consumer Compatibility Matrix (Mandatory / Conditional / Optional) and adds the 13-row Static Decision Table. |

## Unchanged Files from R5 (Byte-Identical)

- `source.sha256`, `candidate.sha256`, `open.go.patch` (`ce2e5503...`), `hooks_uninstrumented.go.txt`, `hooks_instrumented.go.txt`, `launch.py`.
