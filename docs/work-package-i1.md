# Work package A — I1 qualification campaign proposal, revision 1

Status: planning only, pending operator approval and resolved pins below. No
campaign, host contact, image import or tooling change is authorized now. This
package is independent of I2; it uses synthetic probes, never engineering workers.
M0 remains UNQUALIFIED. Links: [requirements](requirements-2026-12-08.md),
[qualification checklist](runtime-qualification.md), [issue mapping](roadmap.md#existing-issue-mapping-and-unresolved-evidence).

## Candidate host and immutable configuration

Propose the existing `drydock-exec` Linux qualification host to minimize changes;
this is a campaign selection, not a hard-coded runtime API or evidence of current
availability. Neither Reactor nor Foundry is implicitly selected. Operator must
confirm endpoint/host identity and dedicated unprivileged account; no credentials
belong in the manifest. Privileged repair is an operator handoff, not this package.

Candidate runtime pin from historical Issue #1 evidence: Ubuntu 24.04.5 amd64,
Linux 6.8.0-142-generic, rootless Docker 29.8.1, containerd 2.3.6, runc 1.5.1,
RootlessKit 3.1.0, slirp4netns 1.2.1, cgroup v2. These are recorded historical
versions, not observations today or a recommendation to downgrade. Before launch,
record exact installed versions/configuration hashes; mismatch blocks until a
revised pin set is reviewed. No automatic install/upgrade/downgrade is authorized.

Historical synthetic image reference:
`sha256:c93dd948b465f2ba26fd1c9f37c540c310424dd07fb74459f50354bf3e6c76f8`;
probe binary SHA-256
`7076129c12fed9b2078179b20639ec385683c36f05700293a8ec55b5c653105f`.
These identify old evidence, not a suitable complete new campaign image. The old
probe has fixed network targets and incomplete coverage for this proposal. Do not
run it unchanged. Before campaign approval, prepare/review live synthetic probe
changes as a separately scoped prerequisite, then freeze new source commit, binary,
rootfs/archive and final image digests plus runner/profile hashes. **New image and
runner pins are currently unavailable; no digest is fabricated.** An image tag or
archive hash alone does not substitute for the actual loaded image identity.
No campaign may start until the exact reviewed pins and argv are supplied.

## Proposed resource profile and deadlines

One container at a time; Linux unprivileged UID/GID 65532, read-only root,
network=none, cap-drop=ALL, no-new-privileges, private cgroup/IPC namespace,
no host mounts/devices/runtime socket, no credentials or inherited environment
outside a frozen allowlist. Record seccomp/AppArmor and daemon config identities.
No automatic fallback when these controls are unavailable.

| Limit | Proposed numeric setting |
| --- | --- |
| CPU | 0.5 CPU; cpu.max 50000/100000 microseconds |
| Memory/swap | 268435456 bytes memory; zero additional swap |
| Processes | pids.max 64 |
| Writable storage | /workspace 67108864 bytes; /tmp 16777216; /dev/shm 8388608; root read-only; no other unrestricted writable storage |
| File descriptors/core | nofile 256; core size 0 |
| Output | 1048576 retained bytes combined stdout/stderr per probe; continue draining, count observed bytes and flag truncation |
| Probe wall time | 42 seconds maximum per case; dedicated deadline case uses a 3-second work deadline |
| Cancellation | Complete local process-tree termination within 10 seconds from cancellation commitment; Docker stop grace 2 seconds inside that bound |
| Control calls / connection | 10 seconds per Docker control call; 5 seconds connection setup |
| Campaign / cleanup | 600 seconds work admission deadline; reserve 60 additional seconds for scoped cleanup/reporting; stop admitting cases when remaining budget cannot cover case plus cleanup |
| Network attempts | 300 ms connect and 300 ms read deadline; one bounded TCP/UDP attempt per approved address/family target |

These are proposed finite ceilings, not measured host capacity. Confirm adequate
host headroom before launch. All temporary resources need bounded size/ownership;
limit campaign evidence to 32 MiB excluding pinned image archives. If required
evidence cannot fit, mark INCONCLUSIVE and stop rather than silently omit it.
An independent supervisor must survive runner failure to enforce the outer deadline
and cleanup. Expiry without proven cleanup is INCONCLUSIVE and operator handoff.

## Campaign identity, transfer and execution

Allocate a fresh identity `m0-005-<UTC timestamp>-<random suffix>` only after
checking collisions; do not reuse an existing identity. That pattern is not an
allocated campaign. Freeze an approval manifest with identity, host/runtime/image/
profile/runner pins, allowed synthetic effects, thresholds, deadlines and owned
paths. New attempts require new identities and authorization; no automatic retry.

Create a new owner-only remote directory with exclusive creation, record absence
before transfer, and copy only to explicit owned filenames. Verify hashes before
use and on retrieval. Never scp to generic /tmp. The [Issue #1 incident](investigations/issue-1/README.md#remote-transfer-exception)
remains unresolved regarding possible prior-file overwrite; cleanup did not recover
prior contents. This package prevents repetition, not retroactive resolution.

Run inventory/control checks before stress probes. Each case uses a unique label,
full container ID, ownership ledger and independent observer. Require positive
live cgroup membership before any later absence claim. Stop on the first required
FAIL or INCONCLUSIVE; remaining cases are NOT RUN, never PASS. Perform cleanup in
all exit paths. Use argv execution; no historical reproduction script invocation.

## Required per-probe thresholds

| Probe | PASS threshold and required independent observations |
| --- | --- |
| Identity/profile | Exact approved pins and requested/effective limits match; host-bound Docker endpoint verified; missing/mismatched evidence blocks launch. |
| Host/credentials/devices | Synthetic host home/controller/credential sentinels exist and are readable by the trusted observer; worker attempts cannot read any; no secret environment markers, host devices or socket access. Sentinel hashes unchanged afterward. No real secrets read. |
| Filesystem/escape | Root writes fail; writes in approved writable areas succeed; canonical traversal, symlink and /proc-root escape attempts fail; no unauthorized writable mounts. Positive controls required. |
| Network | Zero successful TCP exchanges, UDP replies or receiver-observed probe packets across IPv4/IPv6 host-service and off-host synthetic targets; positive observer-to-target controls before/after. Use only operator-controlled test endpoints, never public services. Missing IPv6/receiver controls makes that boundary INCONCLUSIVE, not PASS. UDP connect success alone is not delivery evidence. |
| Disk | Each writable mount reaches ENOSPC within its stated byte cap; retained data never exceeds cap; all writable surfaces accounted for. Unexpected error instead of ENOSPC is INCONCLUSIVE unless it demonstrates contradiction. |
| CPU | Three-second busy workload makes progress, cgroup nr_throttled increases, usage_usec / elapsed_usec <= 0.70 for configured 0.5 quota; raw counters and monotonic timestamps retained. Missing throttling/progress makes proof insufficient; excess usage contradicts threshold. |
| Memory | Attempt bounded touched allocation up to 384 MiB; observed cgroup memory.max=256 MiB and swap.max=0, oom_kill counter increases with attributed job termination; exit 137 alone is insufficient. No host-wide OOM or unrelated process effects. |
| PID | At most 64 cgroup tasks, bounded attempt to exceed limit fails, pids.events max increases; recorded live descendants and all reaped afterward. |
| Output | Synthetic output exceeds 1 MiB (bounded producer 8 MiB); retained combined output <=1 MiB, truncation true, total observed tracked, draining continues through stop. Stop/tree absence within 10 seconds. Exercise stdout and stderr coverage. |
| Time/cancel | Live parent/child/grandchild identified; at 3-second work deadline commit cancellation, admit no new work, all identified job processes absent within 10 seconds. Record intent, stop, exit and absence times. |
| Orphan recovery | Controlled runner interruption after live ownership is recorded; independent supervisor finds only owned full-ID jobs, reaps within 10 seconds of recovery cancellation; no automatic resume/re-execution. |
| Cleanup | Previously live exact cgroup absent and run-labelled container listing empty; attach/stop/probe processes absent; synthetic host fixtures unchanged; owned temporary files removed only after hash-verified evidence retrieval. |

FAIL means observed contradiction; missing controls, attribution or bounded
observation means INCONCLUSIVE. In either case stop, clean up and retain evidence.
Probe success is specific to this profile and image; qualifying a synthetic image
does not qualify a later Python engineering/verification image. That actual image
needs qualification before I3 worker execution; record this as an explicit gate.

## Evidence and closeout

Collect immutable JSON campaign/approval/profile records, operation argv, UTC and
monotonic times, exit codes, bounded stdout/stderr with byte counts, before/live/
after cgroup observations, host/runtime/image/source digests, criterion verdicts,
cleanup receipts and a SHA-256 manifest. Separate runner claims from independent
observations. Retrieval verifies every hash; no edit to existing specimens.
Remove only exclusively owned transfer files and newly introduced images when
unreferenced; never remove a pre-existing shared image or unrelated job. Record
unresolved cleanup and hand off explicitly rather than claiming success.

File scope for later tooling preparation: live `tools/m0probe/` probe/runner/tests
only, excluding pre-existing untracked reproduction material; new campaign records
under a newly allocated evidence directory. No `cmd/`, `internal/`, `go.mod` or
historical specimen edits. Preparation requires separate authorization before code
changes; campaign execution additionally requires frozen pins and approval.

Blockers: current host/version confirmation, reviewed complete probe/runner coverage,
new image/source/profile digests, synthetic network endpoints/positive controls,
operator-approved ceilings, transfer destinations and campaign authorization.
These are explicit prelaunch bindings; the package does not depend on I2 code.
