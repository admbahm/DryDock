# Independent verification 003 · checkpoint record

Antigravity's [original report](i2-independent-verification-003.md) of 2026-12-13
recommends **READY FOR REMAINING QUALIFICATION**. The correction for #20
was verified on macOS arm64. Linux is inconclusive. No new confirmed defect
was reported. I2 remains unaccepted and M0 unqualified.

The report, [independent probes](scratch/probe003/probe003-run.txt),
[Q01 replay](scratch/run-003/q01-replay.txt) and [suite record](scratch/run-003/results.json)
are archived with their supporting files. All 11 files match the supplied
originals byte for byte. Only the probe source filename gained a .txt suffix
to avoid Go discovery. The original overlay preserves historical paths.
The build cache was excluded. No suite was rerun for this checkpoint.

## Snapshot boundary

The reviewed tree was 2228ca70c26f9e9cf4a7ed44f2d417c6bdd1fd53 plus the
[003 implementation and test](../i2-remediation-003/implementation.patch).
All 232 entries of the [reviewed list](../i2-remediation-003/candidate.sha256)
and 29 entries of the [003 packet](../i2-remediation-003/manifest.sha256)
matched before documentation edits. The checkpoint retains every reviewed
source and test byte. Nine administrative paths differ from that list.
Their reviewed versions are in the parent commit. This new archive and
the administrative edits were outside Antigravity's review.

- `AGENTS.md`
- `README.md`
- `docs/HANDOFF.md`
- `docs/decisions.md`
- `docs/development.md`
- `docs/evidence/README.md`
- `docs/progress.md`
- `docs/requirement-traceability.md`
- `docs/roadmap.md`

## Checkpoint verification

From the repository root at the checkpoint, verify the directory-relative
manifests and the new repository-relative checkpoint list. The latter covers
every committed file except itself and its enclosing manifest. To reconstruct
the reviewed list, substitute the parent commit bytes for only the nine paths
above. Keep the historical lists unchanged.

```sh
review=docs/evidence/i2-independent-verification-003
(cd "$review" && shasum -a 256 -c manifest.sha256)
(cd docs/evidence/i2-remediation-003 && shasum -a 256 -c manifest.sha256)
shasum -a 256 -c "$review/checkpoint.sha256"
```

See [HANDOFF](../../HANDOFF.md) for Q02 and remaining qualification.
