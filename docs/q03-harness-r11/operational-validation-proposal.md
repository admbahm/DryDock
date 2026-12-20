# Proposed Next Bounded Assignment — Gate C1 Operational Harness Validation (macOS APFS, Proposal Only)

**PROPOSAL ONLY — NOT AUTHORIZED AND NOT EXECUTED.**

## 1. Strict Boundary: Harness Validation vs Formal Q03 Qualification

- **Operational harness validation (this proposal):** Verifies that the compiled R9/R8 binaries, 3-device APFS capped scratch provisioning, reproducible `fixture-sizes.json` measurement, `launch.py` + `runner.py` orchestration, and `reconcile.py` work end-to-end on local macOS APFS under controlled non-qualification conditions — **WITHOUT** allocating a formal Q03 qualification attempt ID (`i2-macos-q03-001` remains UNUSED) and **WITHOUT** claiming Q03 qualification credit!
- **Formal Q03 qualification (separate future gate):** Requires owner acceptance of Gate C1 operational harness validation AND separate explicit authorization before allocating `i2-macos-q03-001` (macOS APFS) and later `i2-linux-q03-001` (Linux ext4).

## 2. Proposed Bounded Scope for Owner Review

1. Build the two approved offline `darwin/arm64` test executables (`storage.uninstrumented.test` and `storage.instrumented.test`) inside a fresh disposable clone of `ecfc0e5` using R9's verified frozen inputs (inheriting the accepted R8 compiled Go materials).
2. Perform a single reproducible Row E fixture-size measurement (`fixture-sizes.json` pinned to `overlay.go.txt` `9b1dd1b2...`) in a disposable local directory.
3. Provision 3 distinct local APFS disk-image mounts (`<= 16 MiB` each, distinct `st_dev`, host reserve `>= 2 GiB`).
4. Execute one bounded dry-run / operational harness validation under `launch.py --evidence-dir <external-validation-dir> -- runner.py run <approval.json>` with first-stop discipline, followed by independent `reconcile.py` execution, full cleanup verification (unmount/detach images, remove clone/binaries), and external sealing.
5. Return complete evidence for independent Codex review and owner disposition before authorizing formal `i2-macos-q03-001`.
