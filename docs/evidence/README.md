# Evidence records and integrity

Each `m0-NNN/` directory is a closed, immutable campaign specimen. Its README and
result describe the final disposition; a SHA-256 manifest binds the listed files.
The manifest's own digest is recorded in [progress](../progress.md). Hashes detect
changes relative to those references; they are not signatures or protection from
a compromised host/administrator.

| Campaign | Final result | Observed stopping point |
| --- | --- | --- |
| m0-001 | INCONCLUSIVE | Execution hostname could not resolve |
| m0-002 | INCONCLUSIVE | SSH succeeded; noninteractive privileged bootstrap unavailable |
| m0-003 | INCONCLUSIVE | Setup tool reported nf_tables prerequisite missing; operator later loaded it |
| m0-004 | INCONCLUSIVE | Output-flood termination command exceeded ten seconds |

PASS means a specific check was demonstrated for the recorded configuration.
FAIL means observed behavior contradicted a requirement. INCONCLUSIVE means
insufficient evidence, including missing observations or infrastructure/harness
errors. None of these campaigns qualifies the runtime. Per-probe PASS entries
in m0-004 do not override its final INCONCLUSIVE result.

m0-004 contains command records, outputs, inspection data, runtime versions,
source snapshots and compressed synthetic image inputs. Earlier campaigns stopped
before runtime probes and have smaller records. Source snapshots intentionally
preserve known bugs. Archived binaries are synthetic Linux probes, not releases.
Do not execute archives or reproduction scripts merely to verify integrity.

Verify from each campaign directory with `shasum -a 256 -c manifest.sha256`
(or `sha256sum -c manifest.sha256` on Linux). Also compare the manifest digest
against progress. Keep paths, bytes and manifests unchanged. Any correction,
interpretation or repaired harness belongs outside a historical specimen. A new
campaign needs a new identity and must record exact runtime/profile/image/config.

Public evidence retains ordinary hostnames, private network addresses, user IDs,
non-secret home/runtime paths and versions for reproducibility. Real credentials
must never be collected. If sensitive material is discovered, stop publication
and propose a remedy retaining private originals and explicit derivation/provenance;
never silently sanitize or regenerate the historical manifest.

## Isolated I2 records

| Record | Scope and evidentiary limit |
| --- | --- |
| [i2-remediation-001](i2-remediation-001/README.md) | Closed local synthetic correctness verification on Go 1.24.5 darwin/arm64, with original focused failures and unchanged independent assertions. Tests passed on the remediation candidate; no acceptance or Linux runtime qualification. |
| [i2-review-preparation-001](i2-review-preparation-001/README.md) | Historical 001 documentation and candidate hashes reviewed by Antigravity. |
| [i2-remediation-002](i2-remediation-002/README.md) | Antigravity findings on 001, DD-E10 trace, local results including eight unchanged suite failures, and 002 candidate hashes. Verification 002 classified the eight failures as fixture incompatibilities. |
| [i2-remediation-003](i2-remediation-003/README.md) | Q01 baseline failure, ownership change and local replay. |
| [i2-independent-verification-003](i2-independent-verification-003/README.md) | Independent macOS verification, original observations and checkpoint comparison. Linux was outstanding at that checkpoint. |
| [i2-linux-q01-001](i2-linux-q01-001/README.md) | Attempt 1 INCONCLUSIVE, attempt 2 PASS on Linux ext4. See the separate [independent review summary and owner disposition](i2-linux-q01-001-disposition.md) for F-01 through F-05. |
| [i2-macos-q02-001](i2-macos-q02-001/README.md) | INCONCLUSIVE. The control occupied the active-attempt slot. |
| [i2-macos-q02-002](i2-macos-q02-002/README.md) | FAIL on schedule 1. See the [independent review summary and owner disposition](i2-macos-q02-disposition.md) for both outcomes and digests. |
| [i2-macos-q02-003](i2-macos-q02-003/manifest.sha256) | PASS accepted on macOS only (5 schedules, 13 subtests). [Owner disposition](i2-macos-q02-003-disposition.md) · [Independent review](i2-macos-q02-003-review-001.txt) · [External records](i2-macos-q02-003-external/manifest.sha256). |
| [i2-linux-q02-001](i2-linux-q02-001/README.md) | Linux and overall Q02 ACCEPTED on ecfc0e5. [Gate 5](i2-linux-q02-001/linux-q02-gate5/manifest.sha256) · [Independent review](i2-linux-q02-001/gate5.txt) · [Archive](i2-linux-q02-001/archive.sha256). |
| [i2-remediation-004-local](i2-remediation-004-local/README.md) | Junie local implementation summary for Alternative 3 (Review 001: ADDITIONAL VERIFICATION REQUIRED due to missing raw logs and Schedule 3 test issue). |
| [i2-remediation-004-verification-001](i2-remediation-004-verification-001/README.md) | Historical stopped verification attempt (failed compile gate on undefined `sql.ErrDBClosed`; Review 002). Empty nested directory left untouched. |
| [i2-remediation-004-verification-002](i2-remediation-004-verification-002/README.md) | Historical stopped verification attempt (Schedule 3 child contender `signal: killed` during cleanup). |
| [i2-remediation-004-verification-003](i2-remediation-004-verification-003/README.md) | PASS on macOS 27.2.1 arm64 APFS (59 commands, 35 selections, 32 clean child exits, 10 compatible independent assertions, race/coverage, vet). See [independent review summary and owner disposition](i2-remediation-004-disposition.md). |
| [i2-remediation-005-verification-001](i2-remediation-005-verification-001/README.md) | Historical stopped verification attempt (42/42 commands exited 0; INCONCLUSIVE at sandbox `pgrep` teardown; Codex Review 001 raised F-01–F-04). Preserved immutable. |
| [i2-remediation-005-verification-002](i2-remediation-005-verification-002/README.md) | PASS on macOS 27.2.1 arm64 APFS (42 commands, 16 raw-log selections, 11 binaries incl. unexecuted Linux amd64 cross-compile, race/coverage, 42/42 `ESRCH` process-group teardown; Codex Review 002 PASS WITH NON-BLOCKING OBSERVATIONS). See [independent review summary and owner disposition](i2-remediation-005-disposition.md). |

Closed I2 and investigation records receive the same preservation discipline as
M0 specimens. Keep their manifests and findings unchanged. A new candidate with
changed documentation gets a new record; do not regenerate the old source manifest
to imply its tests ran on those later bytes. Read each manifest's stated root and
filename mapping; the focused source copy has `.txt` appended to prevent Go test
package discovery. Candidate hashes detect changes relative to the captured tree;
they are not signatures or evidence that behavior is correct.
