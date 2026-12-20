# Bounded R10 Harness Correction Proposal (`C1A2-01`)

> **Status:** PROPOSAL ONLY — Frozen R9 (`e44fc80e...`) is preserved byte-for-byte unchanged. No R10 implementation is authorized during Gate C1-A3.

## 1. Root Cause (Proven Numerically in Gate C1-A3 Phase D)

On macOS APFS (`27.2.1` / `Darwin 27.2.0` `arm64`), authoritative `STATVFS(3)` defines:
- `statvfs.f_frsize` = **minimum unit of allocation** (`4096` bytes, corresponding to `statfs.f_bsize` / Go `syscall.Statfs_t.Bsize`)
- `statvfs.f_bsize` = **preferred I/O transfer length** (`2,097,152` bytes = 2 MiB, corresponding to `statfs.f_iosize`)

Frozen R9 `docs/q03-harness-r9/checks.py:388` computes:
```python
block_size = max(int(st.f_frsize), int(st.f_bsize), 4096)
```
On macOS APFS, this yields `B = 2,097,152` bytes. With verified Phase C fixture measurements (`measured_main_size = 458,752` B, `measured_wal_size = 356,412` B), unchanged R9 produces:
- **Stage 2:** `[2,097,152, -1,638,400]` — **mathematically empty** (shortfall `3,735,552` B)
- **Stage 3:** `[2,555,904, -1,281,988]` — **mathematically empty** (shortfall `3,837,892` B)

## 2. Bounded Correction Options

### Option A (Recommended) — Use `f_frsize` for Allocation Block Size & Record `f_bsize` Separately
- In a new frozen harness revision `docs/q03-harness-r10/` (inheriting R9 Go sources and R8 Compile-Only Attempt 002 unchanged, zero Go changes):
  1. In `checks.py:calibrate_stage_dir`: derive `allocation_block_size = int(st.f_frsize)` (requiring `allocation_block_size > 0` and `allocation_block_size <= 65536`; fail closed with `ValueError` if invalid — no silent `4096` fallback), and record `f_frsize`, `f_bsize` (preferred I/O transfer size), and `allocation_block_size` separately in `calibration.json`.
  2. In `checks.py:stage_capacity_bounds`: explicitly fail closed if `bound_min > bound_max` (rejecting empty intervals before writing any filler).
  3. In `reconcile.py:verify_calibration_and_sizes`: verify `allocation_block_size == f_frsize`, `0 < allocation_block_size <= 65536`, non-empty bounds (`bound_min <= bound_max`), and preserve raw `f_bsize` in the calibration audit trail.
  4. Incorporate C1-A3's corrected `preflight.py` (`C1A2-02`, `C1A2-05`) and `apfs_capability_procedure.py` (`C1A2-04`) as the approved operational front-end.
- **Numerical check on verified Phase B/C data (`allocation_block_size = 4096`):**
  - Stage 1: `[0, 4,096]` (nonempty; `avail_bytes = 16,359,424` supports)
  - Stage 2: `[4,096, 454,656]` (width `450,560` B, midpoint `229,376` B; `avail_bytes = 16,359,424` supports)
  - Stage 3: `[462,848, 811,068]` (width `348,220` B, midpoint `636,958` B; `avail_bytes = 16,359,424` supports)
  - Preserves exact `q03PrepareRowEFixture` recipe, zero Go overlay changes, and full R8 compile-only inheritance!

### Option B (Not Recommended) — Inflate Row E Fixture Sizes to `>= 4.5 MiB` Main and `>= 4.5 MiB` WAL
- Would require modifying `overlay.go.txt` (invalidating R8 compile-only inheritance), increasing `16 MiB` capped APFS images or risking exhaustion margin tightness (`9+ MiB` fixtures inside `16 MiB` images), and would still leave `B = 2,097,152` inconsistent with `checks.validate_fixture_sizes`'s `65,536` B `block_size` ceiling.
