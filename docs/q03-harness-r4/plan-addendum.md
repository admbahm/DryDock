# Q03 Plan Addendum — Gate A to Gate B (Revision 004)

Preserves the original sealed Q03 proposal (`cd774f3e...`) and incorporates `QP-01`–`QP-06`, `HB-01`–`HB-08`, `R2-01`–`R2-08`, `R3-01`–`R3-08`, and owner-approved Option B (`q03HookPreflightCopyResult`).

- **Candidate & platform order:** `ecfc0e5004d780156f4c25be1798c59a1641cd08` (admin `1d986c50`, closeout `37ccbc10`). macOS local APFS first, independent review before Linux `x86_64` local ext4.
- **Option B 4-hook overlay:** `open.go.patch` (`ce2e5503...` -> `eb258e5f...`) adds read-only `q03HookPreflightCopyResult` solely in disposable clones; tracked `internal/storage/open.go` (`b05e4f12...`) is untouched. `ROW_E` retains uninstrumented controls; `ROW_E_COPY_OBS` captures direct partial-copy byte evidence.
- **Separate-directory paired controls & zero self-attestation:** Examined and control fixtures occupy separate directories (`examined/` vs `control/`); raw observations are independently reconciled by `reconcile.py` with zero reliance on self-attested verification booleans.
- **Optional Stage 4:** Deferred by owner decision; zero `#14` (Q04B) credit.
- **Preserved watch item:** `OpenOwned` (`open.go:59-76, 110-155`) post-preflight unsupported transition remains a strict QP-05 `FAIL`; no production remediation or assertion weakening.
