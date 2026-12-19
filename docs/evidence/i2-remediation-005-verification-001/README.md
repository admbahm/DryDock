# I2 Remediation 005 — Verification 001 (STOPPED / INCONCLUSIVE at cleanup)

**Verdict:** **STOPPED — INCONCLUSIVE (cleanup verification blocked by macOS sandbox `pgrep`/`sysmond`).**
No retry was performed, per Section 7 first-failure stop discipline.

- **Baseline commit:** `381993d0f6e026738cec5c05a833669e838a8751` (parent `5102d99b7a88d806c5bd24af25f88aacdfae3c22`, branch `feat/i2-persistent-control-plane`)
- **Original proposal SHA-256:** `78abfdfc8f2b03dd7b5bf6e16379947c7ed9ec89d57e636784aa523a0c5a6b75`
- **Revised assignment SHA-256:** `abf81959bc3765021325addf784ddb3a75b38f8ee121b6b39d64d81426710998`
- **Candidate diff SHA-256 (`candidate.diff`):** `530f516248ed5de0b0fa4adfe8b021adb2675bd2febae48e2f064e965fb452cd`
- **Frozen manifest SHA-256 (`frozen.sha256`):** `89b2cee06f17747aec5304587cd4cd8b0b4b1a029759a4981deff235e4390a91` (8 entries)

## Observed results before stop

- **42 / 42** recorded verification commands exited `0`, including `identity`, `os`, `kernel`, `filesystem`, `go-version`, `go-env`, `go-mod-verify`, `module-list`, `module-graph`, `dependencies`, `packages`, `whitespace`, `format`, `sidecar` (`TestDiagnosticSidecarIntegrity` — 6/6 subtests), `observers`, `focused-1`–`focused-4` (Schedules 1–3), `q01` (`TestOwnershipIdentity` — 18/18 subtests), `independent-{contract,storage,controller}` (10 compatible independent assertions), `full-{contract,storage,controller}`, `race-{contract,storage,controller}` (`75.5%` / `73.0%` / `78.3%`, zero data races), `vet` (`go vet ./...`), offline Linux amd64 cross-compile (`build-linux-amd64-storage`, binary hashed and not executed), and `identity-after`.
- **16 / 16** test invocations matched exact expected tests and subtests with zero skips (`52` distinct behavioral top-level tests, `126` distinct behavioral subtests, `5` distinct inert helper entrypoints awarded 0 behavioral credit).
- **11** binaries built (10 executed macOS binaries with matching build/before/after SHA-256; 1 unexecuted Linux amd64 binary).
- **Stop point:** In `runner.py` teardown, `pgrep` exited `3` inside the macOS sandbox (`sysmon request failed with error: sysmond service not found` / `pgrep: Cannot get process list`). `runner.py` failed closed, recorded `cleanup incomplete` in `STOP.txt`, and exited `1`.
- **Post-stop cleanup:** Leftover scratch directory `/private/tmp/dd005v1-g0jrzf6c` was removed (`post-stop-cleanup.txt`). Host-wide `pgrep` verification remains `NOT VERIFIED` in this stopped packet.

Requires explicit owner authorization before running a fresh `i2-remediation-005-verification-002/` verification attempt.
