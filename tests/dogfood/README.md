# Dogfood fixture contract

This is an executable specification for the one-album metadata pilot. It
is isolated from the DryDock runtime and from Q03. It uses synthetic
inputs, a deterministic stand-in, and fresh subprocesses. It has no
provider calls, dependencies beyond Python 3, or real media. No test
writes a metadata correction to the source manifest or WAV.

## Verify

From the repository root:

```sh
python3 -B -m unittest discover -s tests/dogfood -p 'test_*.py' -v
```

The GitHub Actions draft uses the same command. To dispatch it in GitHub,
the workflow must be present on the default branch. It does not run on
push or PR. It checks out the selected revision with read-only contents
permission and does not persist checkout credentials.

## What a pass means

- The expected title change has an exact before/after and source; ambiguous
  entries remain unresolved, and already-correct titles are not proposed.
- Starting a fresh process after proposal persistence returns the pending
  proposal without recreating it, even when the resolver input is absent.
- No review record, or a review record for a different proposal, leaves
  the proposal pending; a separate matching fixture review is recognized.
- Corrupt or inconsistent checkpoints fail closed.
- Source manifest and synthetic WAV bytes are unchanged in every test.

The review record is a simulation of a decision, not authenticated
approval. The restart check is between processes, not a crash during a
write or power-loss test. File-byte equality is stronger than the fixture
needs but does not test audio preservation after real tag edits. Passing
does not prove DryDock runtime behavior, qualify any gate, authorize a
live run, or establish model quality or cost savings.

## Later, when separately authorized

Keep these assertions and replace the stand-in with an adapter to the
approved DryDock entry point on disposable fixtures. Have that run report
the exact candidate and independently observed acceptance outcomes.
Then replay a real, disposable album against a manual baseline and
compare accepted corrections, frontier usage, and human review/rework
minutes, including any failed attempts. Do not introduce that adapter or
a provider call into this draft.
