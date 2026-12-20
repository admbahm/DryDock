# Proposed Gate C1-B Operational Validation Procedure (FOR REVIEW ONLY — UNAUTHORIZED)

> **Status:** PROPOSAL ONLY. Gate C1-B remains **UNAUTHORIZED** until Codex completes independent R12 review and the owner issues explicit separate authorization. Neither `opval-macos-c1b-001` nor `i2-macos-q03-001` has been allocated or consumed.

## Exact Proposed Operational Invocation (When Separately Authorized)
```
/opt/homebrew/bin/python3 -B docs/q03-harness-r12/coordinator.py \
  --mode execute \
  --enable-operational-handlers \
  --harness-dir /Users/adam/dev/cross/DryDock/docs/q03-harness-r12 \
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
- **Execution scope:** Single attempt (`opval-macos-c1b-001`), offline `darwin/arm64` operational binaries from `ecfc0e5`, staged immutable C1-A3 `fixture-sizes.json` (`67d2a514...`), 3 fresh `16 MiB` APFS mounts, immutable inner runner packet (`evidence_dir/manifest.sha256`), separate outer packet (`outer_dir/outer-manifest.sha256`), and external post-seal (`<op_root>/opval-macos-c1b-001-outer-post-seal.json`).
- **Stop conditions:** First-stop on any `FAIL` or `INCONCLUSIVE`; zero retries; reverse-order APFS cleanup always runs; return sealed inner + outer packets for independent Codex review.
