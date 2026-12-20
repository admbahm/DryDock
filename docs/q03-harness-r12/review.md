# Independent Review Instructions — Q03 Harness Revision 012

Perform a strictly read-only independent review of `docs/q03-harness-r12/` (`frozen.sha256` + `docs/q03-harness-r12-post-seal.log`).

Verify:
1. Actual CLI-to-handler binding (`coordinator.build_coordinator_for_cli`, `default_apfs_prepare`, `default_apfs_cleanup`).
2. Actual adapter result schemas (`default_launcher_exec`, `default_external_verify`, `extract_authoritative_runner_outcome`).
3. Authoritative runner behavioral verdict propagation & FAIL precedence.
4. Inner runner evidence immutability & outer manifest + external post-seal finalization.
5. Exception safety, incremental resource ownership (`owned_sink`), and emergency disposition preservation.
6. Persistent 6-state attempt accounting (`attempt_ledger.py`).
7. Assertion-level traceability (`verify_traceability.py` + `assertion-traceability.json`, 234 entries verified against AST AND `formal-verification.log`).
8. Actual-adapter integration & A–Z fault-injection suite (`tests/test_r12_actual_adapters_and_faults.py`, 205 total methods).
9. Historical preservation (`historical-comparisons.json`) and compile-only inheritance (`compile-inheritance.json`).
10. `R11-07` disclosure and readiness of `gate-c1b-proposal.md` for separate owner authorization.
