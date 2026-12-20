# Requirement traceability — reconciled 2026-12-19

Authority: [PRD](DryDock_PRD_v0.1.1.docx), [decisions](decisions.md), and
[December amendment](requirements-2026-12-08.md). Increment IDs refer to the
[roadmap](roadmap.md); CR-A IDs refer to the [reference contract](reference-workload.md).
Isolated I2 implementation and remediation exist with local synthetic test
observations, independent macOS verification and accepted Linux Q01 and cross-platform Q02 evidence. I2 is
UNACCEPTED and M0 remains UNQUALIFIED. This is requirement-to-proof traceability,
not a duplicate actionable issue list. Detailed test names and observations for
the five defects/DD-E09 live in the [I2 trace](i2-correctness-remediation.md#requirement-to-test-trace).

| Requirement | Existing PRD anchors | Increment and planned acceptance evidence | Current evidence / limitation |
| --- | --- | --- | --- |
| CM1 serial bounded task | §§1–4; AC01, AC04–09, AC12 | I2–I6: submit, disconnect, delegate, persist, independently inspect and review exact candidate; fake and live results identified separately | `cmd/drydock/main.go:run` supports only preflight; no service/task loop |
| DD-E01 ledger/capsules | §§2–4; AC07, AC09 | I2/I4: fault at intent/completion boundaries; committed IDs never replay; unknown effects block; capsule retains findings, hashes and budgets | I2 storage/controller and pinned SQLite driver exist; transaction/recovery unit tests recorded. No worker or evidence-capsule execution path; Q01 and Q02 accepted, broader Linux proof pending |
| DD-E02 resources | §§3,5; AC05, AC06, AC11 | I2/I3/I6/I7: preserve usage provenance, reserve inspection budget, deny unbounded cost, no quota bypass; compare eligible routes only | I2 integer reservation/settlement/attempt regressions recorded, including zero settlements and task-wide overruns; no actual resource enforcement/provider proof |
| DD-E03 reuse | §4; AC04, AC09 | I4: change input/candidate/tool/policy/scope/invariant individually; invalidate affected evidence and acceptance, keep historical records; valid committed records retained | Historical manifests exist; no task evidence reuse/invalidation engine |
| DD-E04 authorization | §§2–4; AC05, AC08, AC12 | I2/I3/I5: stale precondition/hash, expanded effect, extra retry and late lease rejected; discovery/dry run never grants execution | I2 revision and review-binding tests recorded; no execution or acceptance authority/approval manifests supplied |
| DD-E05 transactions | §§3–4; AC07, AC09 | I2/I4: fault-injected ledger/artifact staging, unchanged protected state and explicit atomicity limits. Separate reference proof adds CR-A05 scratch rollback; not required for timeout-parser fake proof | I2 intent/completion fault and process-crash tests recorded; no power-loss, full disk-full/commit-fault coverage or cross-system atomicity proof |
| DD-E06 scheduling | §§3,5; AC06–08 | I2: generic immutable outcomes and attempt/request budgets only. I6/I7: applicable provider cooldown/backoff, bounded retry and negative-cache expiry/invalidation persist across restart/worker changes | Generic I2 accounting/outcomes implemented and tested locally; no provider scheduler or negative cache |
| DD-E07 review | §§4–5; AC04, AC09, AC12 | I4/I5: Python timeout-parser alone supports fake proof, provenance/exclusions and stale/duplicate acceptance denial. Separate reference proof adds scratch-state checks and CR-A08 | Synthetic trusted inspection attestations and review gates tested; no actual check executor or human acceptance implementation |
| DD-E08 domain policy | §§2,4; AC04, AC11 | I0/I6 reference target (I4 verifier reused): external pinned profile owns CR-A01–08, identity and validation rules; no domain logic in DryDock | Reference contract defined; fixture/schema/checks unavailable |
| DD-E09 bounded I2 correctness | §§3–4; AC06/07/09; B3–B7 | Preserve intent ordering, mandatory attempts, overrun barriers, exactly-once usage and bound inspection evidence; unknown usage permits read-only review but no spending/resume/acceptance | [Permanent regression trace](i2-correctness-remediation.md#requirement-to-test-trace); [local observations](evidence/i2-remediation-001/README.md); Q02 S4 single settlement accepted on macOS and Linux, no I2 acceptance |
| DD-E10 lifecycle, inspection and schema | DD-E09, B3–B8 | [002 tests and results](evidence/i2-remediation-002/README.md) cover active attempt authority, independent observations and rejection without writes. Q02 S4 confirms bounded recovery on both platforms. |
| Commercial measurements | §5 metrics | I2 onward captures raw samples; I6 comparison protocol freezes equivalent manual baseline and reports failures/unknowns | No comparative measurements or savings evidence |

## Existing release gates remain required

| PRD gate | Planned coverage / deliberate remaining boundary |
| --- | --- |
| AC01 headless execution | I3/I4 prove CLI lifecycle; TUI reattachment remains M4 release work |
| AC02 live local | I6 must use qualified Ollama on Reactor to claim AC02; another worker does not satisfy it |
| AC03 live escalation | Later authorized M3 integration; fake failures alone cannot satisfy it |
| AC04 honest verification | I4 bad candidates, missing output, timeouts and protected-check tampering |
| AC05 permissions | I1 qualified isolation plus I3 broker and later live-provider disclosure denials |
| AC06 finite execution | I1/I3 local limits plus I6/I7 provider admission/reservation evidence |
| AC07 durability | I2–I4 crash/restart, cleanup, explicit resume; later paid-call ambiguity tests |
| AC08 cancellation | I3/I4 barrier, process-tree termination within ten seconds and closed-lease rejection |
| AC09 integrity | I4/I5 exact-candidate evidence and stale bundle/approval denial |
| AC10 CLI/TUI parity | Minimal CLI in CM1; full parity stays M4, not waived |
| AC11 adapter boundary | I3 fake, I6 local, later frontier; all must independently demonstrate protocol conformance |
| AC12 human gate | I5 attributable digest-bound acceptance with zero publish/merge/deploy effects |

The Go preflight tests and Python harness tests cover prerequisite denial and
specific probe behavior only. No complete AC01–AC12 gate is established by this
review. Historical evidence is not regenerated or promoted to new qualification.

## Restored evaluation and work-package traceability

PRD §6 EF01 localized bug fix, EF02 missing regression test and EF03
behavior-preserving refactor are all explicitly deferred to M4 full evaluation
coverage; see the [roadmap fixture matrix](roadmap.md#original-prd-evaluation-fixture-coverage--m4).
Python timeout-parser may cover EF01, never EF02/EF03 by implication.

| Package / rule | Requirement and proof mapping |
| --- | --- |
| [I1 proposal](work-package-i1.md), #3 with #1/#2 history | AC05/06/08 runtime boundary evidence; contributes orphan cleanup evidence to AC07, not complete lifecycle proof |
| [I2 work package](work-package-i2.md), part of #4 | DD-E01/02/04/05/09; DD-E06 generic outcome/budget substrate only; B1–B9 remain review criteria, not accepted gates. No provider scheduling implementation. |
| Separate authorization boundaries | DD-E04: isolated I2 development may precede I1 after authorization; worker execution requires I1; providers and production require separate grants |
| CR-A03/04 accepted semantics | DD-E05/08: separate duplicate occurrences, idempotent reimport, all-or-nothing invalid batch with all invalid ordinals in deterministic order; external schema/bytes/checks still pending |
| Unresolved transfer incident | #1 history, DD-E01/04/05; preserved uncertainty and unique destination/ownership checks in I1, not a new claim of resolution |

See [issue mappings](roadmap.md#existing-issue-mapping-and-unresolved-evidence).
Current issue status is unknown; historical observations are not refreshed here.

## Candidate evidence boundary

Antigravity verified the original five on tested paths in 001 and raised F-1
through F-3. The [002 packet](evidence/i2-remediation-002/README.md) distinguishes
current synthetic checks from independent observations. The unchanged historical
suite has eight failures on attempt-free requests. Its adjusted companion passes.
The [compatibility decision](decisions.md#i2-schema-compatibility--current-schema-only)
defers migration and export. Verification 002 classified the eight failures as
fixture incompatibilities. For B3/B8, [verification 003](evidence/i2-independent-verification-003/README.md)
covers #20 on macOS. The [Linux Q01 disposition](evidence/i2-linux-q01-001-disposition.md)
records accepted same-inode exclusion across temporary roots and aliases plus
successor acquisition after close and process death on `e1aa2fe`. These checks
do not establish stale-handle fencing or recovery of live work.

For B3 and the DD-E01/05 ledger boundary, [Q02 macOS 002](evidence/i2-macos-q02-disposition.md)
failed schedule 1 on `db74120`. The owner read back a competing intent,
attempt and reservations. F-01 blocks acceptance. F-02 requires wider proof.
[Alternative 3](decisions.md#i2-remediation-004) requires owned initialization
and exclusive authority through transaction resolution and transfer. On 2026-12-19
the owner accepted Remediation 004 within implementation scope based on macOS
[Verification 003](evidence/i2-remediation-004-verification-003/README.md) and
Antigravity Review 003 ([disposition](evidence/i2-remediation-004-disposition.md)),
preserving DD-E09/10 and Q01 regressions and recording the 12-path mutation inventory
(three paths with direct observer-denial assertions, one separately tested schema
observation and initialization-prevention path, and eight remaining paths without
individual direct observer-denial assertions) plus un-injected SQL rollback-command
failure (assigned to Q04B #14). At that stage #22 awaited formal confirmation; for
Schedule 5 (diagnostic sidecar hard-link concern, then awaiting formal qualification),
the owner selected Option B (pre-Q02 engineering disposition under I2 Remediation 005),
and on 2026-12-19 accepted Remediation 005 within implementation scope based on macOS
[Verification 002](evidence/i2-remediation-005-verification-002/README.md) (offline Linux
amd64 cross-compile compile-only) and Codex Independent Review 002
([disposition](evidence/i2-remediation-005-disposition.md), tracking `OBS-01`–`OBS-03`).

The owner accepted [Q02 macOS 003](evidence/i2-macos-q02-003-disposition.md) on `ecfc0e5` for macOS only.
B3 and the ledger boundary have S1–3 observer, transfer and stale-write evidence.
S4 supplies bounded B6 live/death recovery and DD-E09/DD-E10 accounting evidence.
S5 confirms fresh diagnostic creation and both linked fixtures. The owner accepted Linux 001 and overall Q02
on the same implementation. [Cross-platform evidence](evidence/i2-linux-q02-001/README.md)
confirms Remediation 004 via S1–3 and 005 via S5. B8 remaining checks, Q03,
complete B1–B9 coverage, Q07 and I2 owner acceptance remain outstanding.
