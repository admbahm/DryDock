# Q03 Operating Procedure and Platform Scratch Design

**Gate B static design only.** Do not provision storage, execute probes, build binaries, or contact the Linux guest until the applicable Gate C or Gate D authorization is granted by the owner.

## 1. Gate Sequence

1. **Gate B (current):** Static harness preparation, static verification, and independent static review by a different reviewer.
2. **Gate C1 (macOS capability & scratch preflight):** Separate owner authorization to inspect local APFS mount, free space, Go 1.24.5 offline cache, and create/verify the isolated private APFS scratch image.
3. **Gate C2 (macOS build & single-attempt execution):** Separate owner authorization to materialize clean disposable clone of `ecfc0e50`, build `storage.uninstrumented.test` and `storage.instrumented.test`, execute the frozen Q03 matrix once, reconcile, seal, and clean up. Stop for independent review and owner disposition before Linux.
4. **Gate D (Linux `x86_64` ext4):** Separate owner authorizations for (D1) guest capability/mount/scratch preflight, (D2) offline macOS cross-build (`GOOS=linux GOARCH=amd64 CGO_ENABLED=0`) of both binaries + transfer/receipt, and (D3) single-attempt guest execution, retrieval, and joined reconciliation. No standing access from Q02.
5. **Gate E (Closeout):** Independent review, owner disposition, administrative archive commit, and separately authorized cleanup of retained clones/guest directories.

## 2. Isolated Capped Scratch Storage Design (QP-02)

Never fill a shared host volume, `/tmp`, or repository filesystem. Only the Row E opener child process receives `TMPDIR=<capped_mount>`. Fixtures, Go `t.TempDir()`, binaries, evidence, and controls remain on the normal local workspace/scratch mount with >= 2 GiB free host reserve.

### macOS Local APFS (Gate C)
- **Facility:** Private sparse/fixed APFS disk image created via `hdiutil create -size <N>k -fs APFS -volname drydock-q03-cap <image_path>` and mounted privately with `hdiutil attach -nobrowse -mountpoint <mount_dir> <image_path>` (unmounted via `hdiutil detach <mount_dir>` and image removed during cleanup).
- **Stage calibration (measured dynamically during Gate C1/C2 using a pre-sized filler file on the private mount, never guessing block/metadata overhead):**
  - `stage1_scratch_mkdir`: pre-fill private mount until `mkdir` returns `ENOSPC` (inode/block exhaustion on the private image only); verify `errno == ENOSPC` on a control `mkdir` before launching opener, then remove 0 bytes so `os.MkdirTemp` fails at Stage 1.
  - `stage2_partial_main_copy`: calibrate filler so remaining allocatable space is `>= 16 KiB` and `< len(main) - 16 KiB` (with `main` padded to >= 256 KiB via deterministic synthetic rows so APFS block granularity is well-cleared).
  - `stage3_partial_wal_copy`: calibrate filler so remaining allocatable space is `>= len(main) + 16 KiB` and `< len(main) + len(wal) - 16 KiB` (with `-wal` >= 256 KiB via deterministic synthetic commits).
  - `optional_stage4_post_copy_wal_replay`: calibrate filler so `main + wal` copy completes (`>= len(main) + len(wal) + 8 KiB`) while remaining space is insufficient for SQLite WAL replay + `-shm` growth inside `dir`.
- **Host reserve & guard limits:** Require >= 2 GiB free on host APFS volume; private image hard-capped at `<= 16 MiB`; every Row E child runs with 60 s wall deadline.

### Linux `x86_64` Local `ext4` (Gate D)
- **Facility (selected at Gate D1 capability check; no privilege escalation without owner approval):**
  - *Primary unprivileged option:* User-quota or pre-provisioned small `ext4` loopback mount (or bounded `tmpfs -o size=<N>k,nr_inodes=<M>` only if owner approves `tmpfs` for scratch-copy exhaustion while keeping the ledger itself on local `ext4`). Note: `ext4` reserves 5% blocks for root (`-m 0` when creating a loopback `ext4` image avoids reserve skew).
  - *Calibration:* Identical deterministic filler calibration on the private mount before each Row E stage, verifying actual `ENOSPC`/`EDQUOT` (never `EACCES`/`EROFS`).
- **Host reserve & guard limits:** Require >= 2 GiB free on guest local `ext4` (`/tmp`), >= 100,000 free inodes, private cap `<= 16 MiB`, and 60 s per-child deadline.

## 3. Dual-Binary Build & Provenance Rules

1. Create a clean disposable clone of `37ccbc10780270beb38ca3d45d57a69fd0fbe2d4` and check out `ecfc0e5004d780156f4c25be1798c59a1641cd08` (detached HEAD). Verify `source.sha256` against the checkout.
2. **Uninstrumented build:** Copy `overlay.go.txt` -> `internal/storage/zz_q03_qual_test.go` and `hooks_uninstrumented.go.txt` -> `internal/storage/zz_q03_hooks_test.go`. Build `storage.uninstrumented.test` offline (`GOPROXY=off`, `GOSUMDB=off`, `CGO_ENABLED=0`, Go 1.24.5). Record binary SHA-256 and `go version -m`.
3. **Instrumented build:** Verify `internal/storage/open.go` SHA-256 == `b05e4f12...`, apply `open.go.patch` (`d6ad354a...`), verify resultant `internal/storage/open.go` SHA-256 == `59fc53e1...`, swap `zz_q03_hooks_test.go` with `hooks_instrumented.go.txt`, build `storage.instrumented.test` offline, and record binary SHA-256 and `go version -m`.
4. **Cleanup:** Remove temporary binaries, disposable fixtures, and unmounted scratch images only after verifying and sealing the evidence manifest; record `before-removal.json` and `cleanup.json`.
