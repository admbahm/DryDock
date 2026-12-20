# Proposed Gate C1-B Operational Validation Procedure (FOR REVIEW ONLY — UNAUTHORIZED)

> **Status:** PROPOSAL ONLY. Gate C1-B remains **UNAUTHORIZED** until Codex completes independent R13 review and the owner issues explicit separate authorization. Neither `opval-macos-c1b-001` nor `i2-macos-q03-001` has been allocated or consumed.

## Exact Proposed Operational Invocation (When Separately Authorized)
```
/opt/homebrew/bin/python3 -B docs/q03-harness-r13/coordinator.py \
  --mode execute \
  --enable-operational-handlers \
  --harness-dir /Users/adam/dev/cross/DryDock/docs/q03-harness-r13 \
  --approval <op_root>/approval.json \
  --outer-dir <op_root>/outer \
  --op-root <op_root> \
  --ledger-dir <op_root>/attempt-ledger \
  --preserve-manifest <op_root>/preserve.sha256 \
  --build-provenance <op_root>/bin/build-provenance.json \
  --measurement-provenance <op_root>/measurement/measurement-provenance.json \
  --measurement-staging <op_root>/measurement/measurement-staging.json
```
- **Pre-run structural check:** Run the identical command with `--mode validate_only` (without `--enable-operational-handlers`); confirms all paths, digests, staging, and unused `opval-macos-c1b-001` attempt state with zero side effects.
- **Stop conditions:** First-stop on any `FAIL` or `INCONCLUSIVE`; zero retries; reverse-order APFS cleanup always runs; inner `evidence_dir/manifest.sha256` remains strictly immutable; separate `outer_dir/outer-manifest.sha256` and external post-seal record returned for independent Codex review.
