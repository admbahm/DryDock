# Revision 2 · change inventory and static verification

Prepared by Codex for owner-requested independent review against ecfc0e5004d780156f4c25be1798c59a1641cd08. The original manifest digest is e0081a902cd1f65f86b3c7bdce88a50da26bae72288e430d0d88fc5d404fd795. The owner accepted Harness Review 001 and supplemental C-01 for bounded revision only. This supplement applies to the unchanged plan and acceptance criteria.

## Changed files and review criteria

- **C-01 · runner.py and reconcile.py.** Each matrix command uses execute. A wait exception, nonzero exit, inability to confirm group absence, or a surviving group stops advancement even if cleanup succeeds. A positive presence check permits immediate cleanup of the current new session's process group only, including when its leader already exited. Direct reap and group disappearance share a five-second cleanup budget. A probe error does not establish absence or permit signaling. Final cleanup only observes historical group IDs and retains scratch on unresolved presence.
- Both ledgers carry command and process identity, exit (null if unavailable), interruption, first reason, action, absence and cleanup errors. Execution records add timing, log hash and applicable binary hashes. Digest and append errors stop the run. For a stopped attempt, independently compare the observed prefix with the matrix, reconcile both ledgers and raw logs, list unrun commands and account for every helper. Keep the first result and all later errors. The full-run reconciler rejects interrupted or incomplete results. A surviving writer can change a log after hashing. Treat uncertain cleanup or inconsistent proof as insufficient and preserve any direct FAIL.
- **H-01 · overlay.go.txt and reconcile.py.** Field five of each files event classifies the controlled fixture. Every open-store snapshot, including the death helper, is live. S5 linked, OpenOwned and AcquireControllerOwnership return checkpoints and released are quiescent with no intended open fixture handle. Check call ordering separately. A label or stable read alone cannot prove inactivity.
- **H-02 · reconcile.py.** Check the ordered before and two API observations separately for sentinel and ledger. Compare both full file records against each case baseline and the matching closed alias and main records. This supplements the unchanged Go assertions.
- **H-03 · scope only.** Normal S5 creates a fresh 0600 sidecar. Existing 0644 to 0600 correction belongs to Remediation 005 Verification 002. No formal S5 result exists.
- README.md links this record and delta-review.md. Both records are new. frozen.sha256 is regenerated only in this revision. All eleven other original inputs remain byte-identical.

## Static checks

| Criterion | Result |
|---|---|
| Original freeze, candidate, source and preservation lists | Pass, 15, 57, 21 and 38 entries respectively |
| Historical lists including original-focused mapping | Pass, 614 entries in 28 lists |
| Python syntax, JSON parsing and Go overlay formatting | Pass by AST parsing, JSON decoding and gofmt comparison |
| Scope | Pass by byte comparison of unchanged inputs and reversal of phase-only overlay edits. Five schedules, 13 subtests, eight helper launches and 14 matrix commands remain planned |
| C-01, H-01 and H-02 source paths | Present by static inspection, pending independent review |
| Build, runtime, process cleanup and actual reconciliation | Not verified. No execution authorized |

A forced runner termination, interruption outside the handled wait or unavailable evidence storage may prevent paired records. Preserve external exit and error evidence. Missing proof precludes PASS. No automatic retry, Linux work or acceptance change.
