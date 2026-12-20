# Q03 Plan Addendum — Gate A to Gate B (Revision 008)

Preserves the original sealed Q03 proposal (`cd774f3e...`) and incorporates `QP-01`–`QP-06`, `HB-01`–`HB-08`, `R2-01`–`R2-08`, `R3-01`–`R3-08`, `R4-01`–`R4-07`, and `R5-01`–`R5-04`.

- **Candidate & platform order:** `ecfc0e5004d780156f4c25be1798c59a1641cd08` (admin `1d986c50`, closeout `37ccbc10`). macOS local APFS first, independent review before Linux `x86_64` local ext4.
- **Unchanged 4-hook Option B overlay:** `open.go.patch` (`ce2e5503...` -> `eb258e5f...`) unchanged from R4 and R5; tracked `internal/storage/open.go` (`b05e4f12...`) untouched.
- **Three independent non-host stage filesystems (R5-01):** `serial_recalibration` is removed; explicit post-calibration capacity bounds and `fixture-sizes.json` provenance + block-alignment tolerance checks are mandatory.
- **Current-run cleanup ownership (R5-02):** Cleanup deletes only paths registered in the in-memory `owned_resources` inventory after successful current-run calibration on a verified-empty mount; refused mounts and surviving production `drydock-schema-*` dirs are preserved untouched and reported in `unresolved_ownership`.
- **Safe typed helper result parsing (R5-03):** `RESULT_JSON` parsed via `json.Unmarshal` with immediate cell-local validation before advancing (`-test.failfast`).
- **Complete reconciliation (R5-04):** All 102 Row B denials, all 44 helpers, command-to-cell attribution, paired Row E reconciliation, and substantive calibration/sizing checks are enforced in `reconcile.py`.
- **Optional Stage 4:** Deferred by owner decision; zero `#14` (Q04B) credit.
- **Preserved watch item:** `OpenOwned` (`open.go:59-76, 110-155`) post-preflight unsupported transition remains a strict QP-05 `FAIL`.
