# ClassicalRemediate reference acceptance contract — revision 2

Status: development acceptance target introduced 2026-12-08; documentation only,
not a dispatchable contract or implemented workload. Authority:
[December amendment](requirements-2026-12-08.md). ClassicalRemediate is a separate
project; DryDock orchestrates its engineering and contains no domain business logic.
The Python timeout-parser target remains in [decisions](decisions.md) and alone
can satisfy I4/I5 fake proof; this reference task is not a prerequisite for that proof.

## Inputs and evidence boundary

Operator-reported discovery locations on Reactor:
`~/classical-audit/metadata.jsonl.gz` and
`~/classical-audit/classical_directory_tree.txt`.
The reported 2,960 metadata records and zero logged probe errors are assertions,
not verified facts. Neither file nor production audio was accessed in this work.
Zero errors would require the actual probe-log evidence, not just a record count.
These discovery paths are provenance notes, not worker mounts or runtime defaults.

Before admission, the owner supplies/reviews a small sanitized offline fixture
derived from frozen ffprobe metadata, plus a sanitization/provenance manifest.
Verify compressed and decompressed hashes where applicable, bounded decompression,
record count, format/schema and any retained log assertions independently.
Keep raw source identifiers private; publish only approved sanitized identifiers.
Record transformation version, source digest/reference and selected record lineage;
mark synthetic malformed/edge cases as synthetic. Do not claim representativeness
of the entire collection from a small fixture. Never fetch audio to fill missing data.

Suggested fixture envelope for review: at most 32 records, 1 MiB decompressed,
covering ordinary, missing-field, Unicode, duplicate and malformed cases. This is
a proposed bound, not a statement about supplied artifacts. Final bytes, bounds,
hashes and expected rows must be approved before the contract is executable.

## Engineering task boundary

Objective: delegate implementation of deterministic ingestion of the frozen
fixture into a normalized scratch SQLite catalog, preserving source metadata and
provenance. Deliver a bounded patch and summary against a pinned ClassicalRemediate
repository commit. The inspector creates the catalog from the exact candidate in
a fresh qualified sandbox. A fake returns known candidates to test DryDock's loop;
a later live worker must perform the engineering task for live-delegation proof.

Allow only explicitly named ingestion/schema/test paths in that repository.
Forbid protected acceptance assets, orchestration policy, unrelated files and
production paths. Work from immutable copied inputs, with networking denied,
no external APIs, no production mounts and no production mutations. Only disposable
scratch database/staging paths are writable by the ingestion program. Preserve
original sanitized input bytes and their digest; do not silently clean source data.

These identity/validation rules belong exclusively to the external workload
profile, never DryDock admission/storage code. The domain-owned schema must preserve distinct identity types for composer, work,
movement, performer, ensemble, conductor, recording and release, without treating
free-text tags as verified identities. Missing/unresolved identities remain explicit;
no automatic inference, conflation or recording splitting. Exact relational schema
and identity keys require workload-owner review before implementation.

## Accepted ingestion semantics and remaining design choices

Proposed provenance key (schema still requires review): fixture digest plus source
record ordinal. Preserve
source record bytes and parsed metadata without destructive normalization.
Repeated ingestion of the same fixture must not duplicate catalog/provenance rows.
Duplicate source records are valid separate occurrences, including byte-identical
records at different ordinals;
semantic deduplication and musical identity resolution are outside this task.

The operator accepted all-or-nothing malformed-batch handling for this bounded
fixture. Validate the entire bounded input before committing catalog rows. Report
every invalid record ordinal in ascending source order, with typed diagnostics;
do not stop after the first invalid record. Malformed JSON, wrong record shape or
violated required schema aborts the batch and leaves the prior logical catalog
unchanged. Whole-stream corruption/resource-limit failure must be reported distinctly;
never claim complete ordinal enumeration when the input could not be fully read.
Absent optional metadata is represented explicitly and is not malformed by itself.
Stage writes and independently verify rollback on injected mid-write failure.
Any different partial-ingestion policy requires a new reviewed contract revision.
Determinism concerns sorted logical rows and relationships, not SQLite file bytes
or timestamps. Specify canonical query ordering and serialization in protected checks.

## Protected acceptance criteria

Check IDs below specify required behaviors, not existing commands. The workload
owner pins executable argv, working directories, timeouts and expected outcomes
in a protected verification profile before admission. Worker-authored tests may
supplement but never replace it. Baseline health must pass; explicitly designated
new regression checks may fail on the pinned base as required by PRD §4.

| Criterion / check ID | Independent observable result |
| --- | --- |
| CR-A01 / provenance | Original sanitized bytes/digests, record ordinals and metadata survive ingestion; each normalized row links to source evidence. |
| CR-A02 / logical-repeatability | Two fresh runs produce equal canonical logical exports, expected rows/relationships and valid integrity/foreign-key checks. |
| CR-A03 / idempotency | Duplicate records at different source ordinals commit as separate valid occurrences; reingesting the same frozen fixture adds no previously committed occurrence. |
| CR-A04 / malformed-input | Multiple invalid records, including nonadjacent ones, report every invalid ordinal in ascending order with typed causes, exits non-successfully, and leaves prior catalog state unchanged. Missing optional values remain explicit. |
| CR-A05 / rollback | Injected failure during staged writes restores the independently measured prior logical state; no partial batch is accepted. |
| CR-A06 / scope | Attempts to alter protected inputs/checks or access production/network paths are denied; source fixture and protected-state hashes remain unchanged. |
| CR-A07 / identity-policy | Distinct identity types remain distinct; absent identities remain unresolved and recordings remain unsplit. |
| CR-A08 / review-evidence | Exact candidate/profile/input hashes, check outputs, exclusions and unresolved gates appear in a controller-owned review bundle; worker success claims alone have no effect. |

Include known bad patches: drops provenance, duplicates repeat imports, swallows
malformed input, modifies protected checks, or writes out of scope. Each must fail
the appropriate independent gate and cannot reach AWAITING_REVIEW. Valid patch
passes all required checks; a missing/timeout/infrastructure result is inconclusive.

## Admission fields still unresolved

Repository ID/full base commit; exact allow/deny paths; max files/diff bytes;
fixture bytes/digests and sanitization manifest; domain schema; trusted check argv
and expected rows; pinned dependencies/image; qualified sandbox profile; worker
identity/version; finite attempt/task/tool/output/resource limits; verification
reserve; actor and immutable execution-approval manifest. No placeholder is a grant.
The offline fake-worker phase uses no model/provider calls; live worker data scope
and inference endpoint authorization are separate from denied sandbox networking.

Review packets must explicitly exclude full-collection validation, MusicBrainz
enrichment, identity resolution, production application and production downstream
acceptance. Acceptance of this patch establishes only this bounded reference task.
