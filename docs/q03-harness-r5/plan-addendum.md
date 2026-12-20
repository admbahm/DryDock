# Q03 Plan Addendum — Gate A to Gate B (Revision 005)

Preserves the original sealed Q03 proposal (`cd774f3e...`) and incorporates `QP-01`–`QP-06`, `HB-01`–`HB-08`, `R2-01`–`R2-08`, `R3-01`–`R3-08`, and `R4-01`–`R4-07`.

- **Candidate & platform order:** `ecfc0e5004d780156f4c25be1798c59a1641cd08` (admin `1d986c50`, closeout `37ccbc10`). macOS local APFS first, independent review before Linux `x86_64` local ext4.
- **Unchanged 4-hook Option B overlay:** `open.go.patch` (`ce2e5503...` -> `eb258e5f...`) unchanged from R4; tracked `internal/storage/open.go` (`b05e4f12...`) untouched.
- **Producer-consumer JSON contract (R4-01):** All Go slices serialized as non-null JSON arrays (`[]`); `reconcile.py` validates types explicitly before indexing or `len()`.
- **First-stop cell-local checks (R4-06):** Exhaustion stage, failing operation, and Option B copy-event byte counts are checked immediately inside the cell (`-test.failfast`) AND independently reconciled offline.
- **Optional Stage 4:** Deferred by owner decision; zero `#14` (Q04B) credit.
- **Preserved watch item:** `OpenOwned` (`open.go:59-76, 110-155`) post-preflight unsupported transition remains a strict QP-05 `FAIL`.
