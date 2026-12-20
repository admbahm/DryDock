# DryDock — Q03 Gate C1-A2 Administrative Package (`docs/q03-gate-c1a2/`)

**Status:** Gate C1-A2 operational preflight corrections (`C1A-02`–`C1A-04`), inert Row E measurement adapter preparation (`C1A-05`), and single bounded native macOS APFS capability verification (`C1A-01`, `C1A-06`). Formal Q03 identifier `i2-macos-q03-001` remains UNUSED. `Q01` ACCEPTED · `Q02` ACCEPTED · `Q03` UNQUALIFIED · `I2` UNACCEPTED · `M0` UNQUALIFIED.

## Original Gate C1-A Disposition & `C1A-01`–`C1A-06` Dispositions

- **Original Gate C1-A (`59b932e8...`, post-seal `2e426e65...`):** Preserved byte-for-byte unchanged; formally dispositioned `INCONCLUSIVE — macOS disk-image creation failed before eligible filesystem capability was established`.
- **`C1A-01` (BLOCKER):** Addressed via native `diskutil image create blank --format RAW --size 16MiB -fs APFS` + `diskutil image attach --nobrowse --mountPoint ...` in `apfs_capability_procedure.py`; observed outcome recorded in `apfs-capability.json` / `apfs-capability.log`.
- **`C1A-02` (MAJOR):** Resolved in `preflight.py` (`validate_only` vs `execute` modes, strict JSON bool `execution_authorized`, strict `serial_recalibration == False`, approved `^opval-macos-c1b-...` namespace; `PF-UT01` split into `PF-UT01a`/`PF-UT01b`).
- **`C1A-03` (MAJOR):** Resolved in `preflight.py:validate_path_isolation` (all 8 operational paths validated inside `op_root`, zero symlinks, pairwise non-overlap, fresh empty targets).
- **`C1A-04` (MAJOR):** Resolved in `preflight.py:verify_handoff_continuity` + `classify_operational_outcome` + `gate-c1b-contract.md`.
- **`C1A-05` (MAJOR):** Resolved by inert standalone adapter `zz_q03_measure_test.go.txt` (`35030cc7...`, `/opt/homebrew/bin/gofmt -e` clean) and `measurement-plan.md` (no compilation or execution in Gate C1-A2).
- **`C1A-06` (MINOR):** Resolved via standalone frozen `apfs_capability_procedure.py` with SHA-256 identity and pre/post `/sbin/mount` + `/usr/bin/hdiutil info` attachment inventories.
