# R12 Inner/Outer Evidence Architecture, Runner Outcome Contract & Exception Safety (`R11-01`..`R11-04`)

## 1. Immutable Inner vs Outer Evidence Architecture (`R11-02`)
- **Inner Packet (`evidence_dir`):** Owned exclusively by `runner.py` and sealed as `evidence_dir/manifest.sha256`. Zero coordinator, launcher, cleanup, or administrative writes are permitted inside `evidence_dir` after runner completion.
- **Outer Packet (`outer_dir`):** Holds `<attempt_id>-launch.json`, `<attempt_id>-exit.json`, `<attempt_id>.out`, `<attempt_id>.err`, `coordinator-record.json` (explicitly marked `"sealing_status": "PRELIMINARY_UNSEALED"`), and non-self-referential `outer-manifest.sha256`.
- **External Post-Seal Record (`<op_root>/<attempt_id>-outer-post-seal.json`):** Written strictly outside BOTH `evidence_dir` and `outer_dir` after verifying `outer-manifest.sha256` AND re-verifying `evidence_dir/manifest.sha256` equals its pre-sealing digest. Definitive `PASS` is forbidden unless both packets verify cleanly.

## 2. Authoritative Runner Behavioral Outcome & Precedence (`R11-03`)
- `default_launcher_exec` returns `{"launcher_exit", "stdout", "stderr"}` only.
- `extract_authoritative_runner_outcome` reads:
  1. `outer_dir/<attempt_id>-exit.json` -> `runner_exit`
  2. `evidence_dir/STOP.json` -> `FAIL` or `INCONCLUSIVE`
  3. `evidence_dir/executions.jsonl` -> affirmative `PASS` ONLY if non-empty, valid JSONL, and every record has `verdict == "PASS"` and `exit == 0`.
- **Precedence:** Demonstrated behavioral `FAIL` (`STOP.json` or `executions.jsonl`) ALWAYS yields `RUNNER_BEHAVIORAL_FAIL` (`FAIL`), even when launcher, cleanup, or sealing also fail. Missing/malformed runner evidence with exit `0` yields `MISSING_OR_MALFORMED_RUNNER_VERDICT` (`INCONCLUSIVE`), never `PASS`.

## 3. Exception-Safe Incremental Ownership (`R11-04`)
- `default_apfs_prepare(approval, owned_sink)` appends each `apfs.new_owned_resource(...)` to `owned_sink` BEFORE `diskutil image create`, guaranteeing `finally` reverse-order cleanup even on mid-preparation exceptions.
- Exceptions in preflight, staging, reservation, APFS prep/cleanup, launcher, external verify, reconcile, outer sealing, or ledger transition are caught, preserve `first_substantive_failure`, record secondary errors separately, and write best-effort `<op_root>/<attempt_id>-emergency-disposition.json` if outer sealing raises.
