# Requirement traceability — 2026-12-08 revision 2

Authority: [PRD](DryDock_PRD_v0.1.1.docx), [decisions](decisions.md), and
[December amendment](requirements-2026-12-08.md). Increment IDs refer to the
[roadmap](roadmap.md); CR-A IDs refer to the [reference contract](reference-workload.md).
All new requirements are unimplemented/unverified. M0 remains UNQUALIFIED.
This is requirement-to-proof traceability, not a duplicate actionable issue list.

| Requirement | Existing PRD anchors | Increment and planned acceptance evidence | Current evidence / limitation |
| --- | --- | --- | --- |
| CM1 serial bounded task | §§1–4; AC01, AC04–09, AC12 | I2–I6: submit, disconnect, delegate, persist, independently inspect and review exact candidate; fake and live results identified separately | `cmd/drydock/main.go:run` supports only preflight; no service/task loop |
| DD-E01 ledger/capsules | §§2–4; AC07, AC09 | I2/I4: fault at intent/completion boundaries; committed IDs never replay; unknown effects block; capsule retains findings, hashes and budgets | No storage/worker packages; `go.mod` has no SQLite dependency |
| DD-E02 resources | §§3,5; AC05, AC06, AC11 | I2/I3/I6/I7: preserve usage provenance, reserve inspection budget, deny unbounded cost, no quota bypass; compare eligible routes only | `tools/m0probe/behavior.py:evaluate` observes synthetic limits, not task/provider accounting |
| DD-E03 reuse | §4; AC04, AC09 | I4: change input/candidate/tool/policy/scope/invariant individually; invalidate affected evidence and acceptance, keep historical records; valid committed records retained | Historical manifests exist; no task evidence reuse/invalidation engine |
| DD-E04 authorization | §§2–4; AC05, AC08, AC12 | I2/I3/I5: stale precondition/hash, expanded effect, extra retry and late lease rejected; discovery/dry run never grants execution | Prerequisite checks fail closed; no approval manifests |
| DD-E05 transactions | §§3–4; AC07, AC09 | I2/I4: fault-injected ledger/artifact staging, unchanged protected state and explicit atomicity limits. Separate reference proof adds CR-A05 scratch rollback; not required for timeout-parser fake proof | Probe cleanup is not transactional task recovery |
| DD-E06 scheduling | §§3,5; AC06–08 | I2: generic immutable outcomes and attempt/request budgets only. I6/I7: applicable provider cooldown/backoff, bounded retry and negative-cache expiry/invalidation persist across restart/worker changes | No provider scheduler or negative cache |
| DD-E07 review | §§4–5; AC04, AC09, AC12 | I4/I5: Python timeout-parser alone supports fake proof, provenance/exclusions and stale/duplicate acceptance denial. Separate reference proof adds scratch-state checks and CR-A08 | No task inspector or human acceptance implementation |
| DD-E08 domain policy | §§2,4; AC04, AC11 | I0/I6 reference target (I4 verifier reused): external pinned profile owns CR-A01–08, identity and validation rules; no domain logic in DryDock | Reference contract defined; fixture/schema/checks unavailable |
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
| [I2 proposal](work-package-i2.md), part of #4 | DD-E01/02/04/05; DD-E06 generic outcome/budget substrate only; tests B1–B9. No provider scheduling implementation. |
| Separate authorization boundaries | DD-E04: isolated I2 development may precede I1 after authorization; worker execution requires I1; providers and production require separate grants |
| CR-A03/04 accepted semantics | DD-E05/08: separate duplicate occurrences, idempotent reimport, all-or-nothing invalid batch with all invalid ordinals in deterministic order; external schema/bytes/checks still pending |
| Unresolved transfer incident | #1 history, DD-E01/04/05; preserved uncertainty and unique destination/ownership checks in I1, not a new claim of resolution |

See [issue mappings](roadmap.md#existing-issue-mapping-and-unresolved-evidence).
Current issue status is unknown; historical observations are not refreshed here.
