# I2 bounded correctness verification 001

Local synthetic tests of uncommitted remediation based on `e44f9bd`; no workers or
campaigns. See [requirement-to-test trace](../../i2-correctness-remediation.md).

- `current.txt`: current contract/storage/controller suites, including permanent
  reproductions and unknown-settlement/binding tests.
- `preserved.txt`: unchanged full independent suite via temporary overlay.
- `race.txt`: current three packages with race detection.
- `concurrency.txt`: independent-handle and reconciliation/late-result concurrency,
  race-enabled, 20 repetitions.
- `vet.txt`: vet of the three affected packages.
- `v2-immutability.txt`: later-added complete-column replacement regression,
  race-enabled; production sources were unchanged after the main suite runs.
- `environment.json`, `source.sha256`, `preservation.txt`: candidate/environment,
  tested source identities and historical preservation checks.
- `*-correctness_test.go.txt`: final permanent test snapshots.
- `*_adversarial_test.go.txt`: byte-identical preserved independent assertions.
- `original-focused/`: copy of the preceding independent focused review's sources,
  report and failing execution evidence. Its original manifest remains verbatim;
  the copied Go source has `.txt` appended to avoid Go package discovery. Validate
  that source using its original hash with this filename mapping. The original
  external bundle itself remains unchanged and its manifest was reverified.

The temporary overlay maps virtual `internal/{contract,storage,controller}/adversarial_review_test.go`
files to the preserved source files. The original runner's candidate pin was not
changed or bypassed in place; commands here explicitly target the remediated tree.
GOTOOLCHAIN=local, GOPROXY=off and GOSUMDB=off prevented toolchain/dependency downloads.
The new bundle's `manifest.sha256` covers its files except itself.
