# R10 Calibration Mathematical Analysis & Cross-Variant Feasibility (`C1A3-02`, `C1A3-06`)

## 1. Option A Allocation-Unit Formula
- Fundamental allocation unit: `B = allocation_block_size = statvfs.f_frsize` (validated integer in `(0, 65536]`; no silent `4096` fallback).
- Preferred I/O transfer size: `preferred_io_size = statvfs.f_bsize` (recorded separately; must be integer `>= f_frsize`; NEVER used as `B`).
- Stage bounds (unchanged):
  - **Stage 1:** `[0, B]`
  - **Stage 2:** `[B, main_size - B]` (nonempty iff `main_size >= 2B`, plus achievable `B`-aligned value inside interval)
  - **Stage 3:** `[main_size + B, main_size + wal_size - B]` (nonempty iff `wal_size >= 2B`, plus achievable `B`-aligned value inside interval)

## 2. Numerical Proof on Preserved C1-A3 Observations
Inputs from preserved C1-A3 (`f_frsize = 4096`, `f_bsize = 2,097,152`, `avail_bytes = 16,359,424`, `tolerance_bytes = 16,384`):
- `valid_v2_wal`: `main = 458,752`, `wal = 362,592`
- `wal_dependent_future_v99`: `main = 458,752`, `wal = 350,232`
- Representative midpoint: `main = 458,752`, `wal = 356,412`

| Stage | Unchanged R9 (`B = 2,097,152`) | R10 Option A (`B = 4,096`) | R10 Aligned Target | Inside `valid_v2_wal`? | Inside `wal_dependent_future_v99`? |
|---|---|---|---|---|---|
| Stage 1 | `[0, 2,097,152]` (512x too wide) | `[0, 4,096]` | `0` | Yes (`[0, 4096]`) | Yes (`[0, 4096]`) |
| Stage 2 | `[2,097,152, -1,638,400]` (**EMPTY**) | `[4,096, 454,656]` | `229,376` (`56 * 4096`) | Yes (`[4096, 454656]`) | Yes (`[4096, 454656]`) |
| Stage 3 | `[2,555,904, -1,281,988]` (**EMPTY**) | `[462,848, 811,068]` | `634,880` (`155 * 4096`) | Yes (`[462848, 817248]`) | Yes (`[462848, 804888]`) |

All three R10 targets are exact multiples of `4096`, lie strictly inside both observed fixture variants' intervals with `>= 170,000` bytes of margin on every side, and are well within observed APFS `avail_bytes = 16,359,424`. Mathematical feasibility does **not** establish operational success; operational behavioral assertions remain mandatory in Gate C1-B.
