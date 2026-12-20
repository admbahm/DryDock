# Gate C1-A3 Calibration Compatibility Analysis (`C1A2-01`)

## 1. Authoritative Platform Block-Size Semantics (macOS APFS)

Directly verified from macOS `STATVFS(3)` (`man 3 statvfs`), `STATFS(2)` (`man 2 statfs`), and Go `go doc syscall.Statfs_t` on `darwin/arm64`:

| API / Field | Authoritative macOS Documentation | C1-A2 Observed APFS Value | Semantic Role |
|---|---|---|---|
| POSIX `statvfs.f_frsize` (`os.statvfs(p).f_frsize`) | *"The size in bytes of the minimum unit of allocation on this file system. (This corresponds to the `f_bsize` member of `struct statfs`.)"* | `4096` bytes | Fundamental filesystem allocation block size |
| POSIX `statvfs.f_bsize` (`os.statvfs(p).f_bsize`) | *"The preferred length of I/O requests for files on this file system. (Corresponds to the `f_iosize` member of `struct statfs`.)"* | `2097152` bytes (2 MiB) | Preferred I/O transfer block size (NOT allocation unit) |
| Go `syscall.Statfs_t.Bsize` (`uint32`) | `struct statfs.f_bsize`: *"fundamental file system block size"* | Measured in Phase C (`4096` expected on APFS; no fallback permitted) | Fundamental filesystem allocation block size |
| Go `syscall.Statfs_t.Iosize` (`int32`) | `struct statfs.f_iosize`: *"optimal transfer block size"* | Recorded separately in Phase C | Optimal I/O transfer length |

**Critical distinction:** Identically named `f_bsize` fields do **not** have identical semantics across `statvfs(3)` and `statfs(2)` on macOS. In POSIX `statvfs`, `f_bsize` is the preferred I/O transfer size (`2 MiB` on APFS), whereas `f_frsize` is the fundamental allocation block size (`4 KiB` on APFS).

## 2. Unchanged Frozen R9 Calibration Formulas

Inspected in frozen `docs/q03-harness-r9/` (unmodified):

- `checks.py:388` (`calibrate_stage_dir`):
  ```python
  block_size = max(int(st.f_frsize), int(st.f_bsize), 4096)
  ```
- `checks.py:322-339` (`stage_capacity_bounds`) and `reconcile.py:152-161` (`verify_calibration_and_sizes`):
  - **Stage 1 (`stage1_scratch_mkdir`):** `0 <= avail_after <= B`
  - **Stage 2 (`stage2_partial_main_copy`):** `B <= avail_after <= measured_main_size - B`
  - **Stage 3 (`stage3_partial_wal_copy`):** `measured_main_size + B <= avail_after <= measured_main_size + measured_wal_size - B`
- `checks.py:270-271` (`validate_fixture_sizes`):
  - Requires `0 < block_size <= max_tol` (`65536` bytes) in `fixture-sizes.json`.

## 3. Necessary Conditions for Nonempty Intervals

For an interval `[bound_min, bound_max]` to be nonempty (`bound_min <= bound_max`):

- **Stage 1:** `0 <= B` — always nonempty for `B > 0`.
- **Stage 2:** `B <= measured_main_size - B` $\iff$ `measured_main_size >= 2 * B`.
- **Stage 3:** `measured_main_size + B <= measured_main_size + measured_wal_size - B` $\iff$ `measured_wal_size >= 2 * B`.

Substituting the C1-A2 observed APFS values (`f_frsize = 4096`, `f_bsize = 2097152`):

$$B_{\text{R9}} = \max(4096, 2097152, 4096) = 2097152 \text{ bytes (2 MiB)}$$

Therefore, under unchanged frozen R9 `checks.py:388`:
- **Stage 2** is nonempty **if and only if** `measured_main_size >= 4,194,304` bytes (`4 MiB`).
- **Stage 3** is nonempty **if and only if** `measured_wal_size >= 4,194,304` bytes (`4 MiB`).
- Furthermore, `B_R9 = 2,097,152` exceeds `validate_fixture_sizes`'s upper bound `max_tol = 65,536` bytes by a factor of `32x`.

## 4. Static Status (Before Phase B & Phase C)

During Phase A, no actual fixture sizes are claimed. Exact numerical feasibility reconciliation using verified Phase B APFS observations and Phase C `TestQ03MeasureRowEFixtures` measurements is deferred to **Phase D** (`calibration-feasibility.json`). Frozen R9 is preserved byte-for-byte unchanged.
