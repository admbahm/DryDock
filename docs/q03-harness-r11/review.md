# Independent Codex Review Instructions — `REC-01` Supplement & Q03 Harness Revision 011

Perform a strictly read-only independent review of:
1. `docs/q03-gate-c1a3-reconciliation-supplement/` (`frozen.sha256` + external post-seal)
2. `docs/q03-harness-r11/` (`frozen.sha256` + external post-seal)

Verify:
- `REC-01` supplement recovers exact `tool_calls[].args.CommandLine` for all four unsuccessful C1-A3 invocations and their subsequent invocations, confirms both `SyntaxError`s via static `ast.parse`, and leaves C1-A3 and original reconciliation unchanged.
- Clean tracked Git tree (`37ccbc10` / `ecfc0e5`), R11 frozen manifest, external post-seal, `formal-freeze.json` continuity, `compile-inheritance.json` (9/9), and `historical-comparisons.json` (including `docs/q02-macos-review/candidate.sha256` verified against `ecfc0e5`).
- `R10-01` through `R10-06` implementation across `preflight.py`, `attempt_ledger.py`, `coordinator.py`, `assertion-traceability.json` (220 entries), and `tests/test_r11_integration_and_fault_injection.py` (Scenarios A–X + 12 fault injections).
- Readiness of `gate-c1b-proposal.md` for separate owner authorization.
