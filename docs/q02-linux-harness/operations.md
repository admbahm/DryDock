# Proposed operations and evidence contract

None of these actions is authorized by this document. No destination, real account or packet name is selected. Keep a separate, externally sealed operator record for every gate. All paths are canonical absolute paths without spaces, shell metacharacters, symlinks or overlapping working roots. Use argument vectors, never interpolate task input. Replace angle-bracket fields only with reviewed values. Disallow unexpected environment overrides, startup customization, proxy downloads and interactive prompts. Run as the approved unprivileged operator. Set umask 077.

## Gate 3 · separately authorized observation

Only after independent review and owner approval, confirm the exact guest via its approved console and independently pinned identity. Verify native execution against guest configuration, OS and kernel observations. No binary or harness transfer at this gate. Capture the following console observations as literal argv, 15 s each.

    uname -smrn
    id -u
    cat /etc/os-release
    cat /proc/self/mountinfo
    cat /proc/meminfo
    cat /proc/self/limits
    getconf _NPROCESSORS_ONLN
    <python> -I -B -V
    df -Pi <exec-parent> <fixture-parent> <output-parent>
    df -Pk <exec-parent> <fixture-parent> <output-parent>
    findmnt -T <parent> -n -o TARGET,SOURCE,FSTYPE,OPTIONS

Repeat findmnt once per distinct parent. Require local ext4 backed by the approved local device, same mount namespace for the future run, no ambiguous nested mounts, writable and searchable paths. Explicitly reject ro on all and noexec on executable storage. Data-only paths may be noexec. Require ordinary hard links in the fixture parent and a writable isolated root. Confirm using a fresh private directory under that parent, one empty regular file and one link, observe equal device/inode and link count two, then unlink only those files and remove that empty directory. Preserve before and after records. No real ledger. Freeze these additional argv before approval, using the approved fresh probe directory P and no replacements on collision.

    mkdir -m 700 <P>
    touch <P>/one
    ln <P>/one <P>/two
    stat -c %d:%i:%h <P>/one <P>/two
    unlink <P>/two
    unlink <P>/one
    rmdir <P>

Proposed conservative floors for review, not measured requirements: 2 online CPUs, 1 GiB available memory, 512 MiB free and 1024 free inodes per guest root, 4 GiB free on the build scratch volume, open file limit 256 and 64 available process slots. Check effective guest limits including cgroups, permissions, clock, disk and process-group visibility. Require trusted stock Python 3.11+ with standard library on both sides, /bin/cat, procfs mount IDs, SHA-256 and the listed utilities. Establish ability to observe an inert own group and ESRCH after direct wait under the launch permissions before authorizing the attempt. Use the reviewed capability procedure in runner.py as the specification for a separately approved console check. If a tool, permission, capability or minimum cannot be confirmed, stop. No installation or workaround. Preserve exact mountinfo lines for authorization and recheck them on the actual directories. Any drift requires disposition.

## Gate 4 · separate build and transport approval

Human check of owner authority is mandatory. JSON records are audit metadata, not proof of authorization. Obtain owner approval covering a single unused attempt, exact implementation, administrative child, freeze digest, guest identity, preflight record, finite limits and permitted actions. Confirm the exact archive policy. No build before authorization. Independently verify frozen.sha256 and exact directory membership before importing any script on either machine. Recheck historical and candidate pins before and after work. Record tool identities and SHA-256, environment and approvals.

Supply separate external JSON files with these mandatory keys, no secrets.

| Keys | Binding |
|---|---|
| stage, candidate, admin, plan, freeze | build or guest, exact commit IDs, approved plan digest and SHA-256 of frozen.sha256 |
| attempt, one_attempt | Same owner-issued unused string on both sides, true boolean |
| owner_reference, review_reference, preflight_reference | Durable references to the specific decisions and confirmed capabilities |
| out, work, fixtures | Distinct paths. out ends in build or guest under a private existing evidence parent. Neither output nor fixtures may exist. Build work must be new. Guest work must be a fresh 0700 directory containing only storage.test. Build fixtures is a reserved unused path. |
| module_cache · build | Absolute existing verified offline module cache. No network, fetch or install. |
| uid, node, kernel, mounts · guest | Numeric uid, exact uname node and release, ordered raw mountinfo lines for work, fixtures, out |
| binary, transport_reference · guest | SHA-256 independently verified at dispatch and receipt, and transfer record reference |

Run from the clean administrative checkout on macOS. Use a trusted absolute Python interpreter, stock standard library, unset PYTHONPATH, no user site, no credentials in the environment. Stage wrapper command:

    <python> -E -s -B <package>/launch.py build <build-approval>

The wrapper invokes the corresponding runner stage with the same interpreter. matrix.json contains literal ordered argv. Substitute {packet} with stage out and {work} with stage work. HOME is inherited only on macOS. The private temporary source directory holds exact parent blobs, dedicated cache and separate temporary subdirectory. The Go environment is frozen in matrix.json plus absolute cache paths and PATH in runner.py. Check Go 1.24.5, module verification, complete dependency inventory, module checksums, overlay identity, build settings, file mode and ELF record. No target execution on macOS. Compare all outputs and actual outer exit with stage seal before dispatch. Reject discrepancies.

Use only a separately approved authenticated transport with pinned host identity. Record the exact approved endpoint alias and paths outside the harness. Proposed operator-controlled argv for one outbound and one return batch:

    /usr/bin/sftp -oBatchMode=yes -oStrictHostKeyChecking=yes -oConnectTimeout=15 -b <batch> <approved-alias>

Freeze batch bytes and destination inventory before use. Outbound batch uses mkdir for fresh private package and work directories, one put per frozen file including frozen.sha256, one put for the binary and chmod 700 for that binary. No repository, cache, private keys, raw historical data or recursive uploads. Supply the separately authorized guest record via approved console after receipt verification. Confirm package identity and storage.test using sha256sum on the guest before any launch, and independently compare with local shasum -a 256. No overwrite, retry, fallback or automatic acceptance of a new host. Return batch uses one get per named guest file from the sealed inventory including manifest and the four guest outer records. Obtain the seal and file list via console first. Reject unexpected paths, links and extras. Preserve partial evidence separately if sealing fails.

## Gate 5 · only the authorized serial attempt

Require explicit release to execute after receipt checks. Use the same approved user and mount namespace. Invoke once from a private directory outside work, fixtures and output.

    <python> -E -s -B <package>/launch.py guest <guest-approval>

The guest environment contains UTC, system PATH, TMPDIR and DD_Q02_ROOT on the approved fixture directory and DD_Q02_TRACE on guest output. No build-host environment is inherited by test processes. Require actual held/free observations. Preserve ordering by acknowledged barriers and direct waits, never relative clocks across hosts.

Use the matrix timeouts plus a shared five-second current-group teardown budget. Bound each administrative observation to 30 s unless specified, each transfer to 180 s, build stage to 1500 s and guest stage to 1200 s under the approved external supervisor. On unexpected loss stop advancement, preserve first status, account for direct waits and recorded group membership. No signaling unrelated or historical groups. Permission denial cannot prove absence. Preserve ambiguous scratch pending authorized resolution. Confirm guest fixture and executable directory removal separately from guest evidence retention.

## Reconciliation and retention

Maintain independent build-host, transfer and guest logs. Capture each operator action with source and destination identities, exact argv and batch bytes, cwd, nonsecret settings, UTC, elapsed time, PID, parent, group, wait or signal, raw output digests and termination proof. Preserve both stage directories, plus stage-launch.json, stage-exit.json, stage-stdout.log and stage-stderr.log at the common review root with stage replaced by build or guest. Check actual launcher return separately from the recorded runner exit. Empty stderr or an independently explained diagnostic is required.

Verify every returned byte, both outer exits and output identities locally before authorized remote evidence removal. Preserve the received guest seal, operator records and local copy permanently. Rehash the local executable before approved deletion, require the expected digest and sole file in build work, unlink only that artifact and remove the empty work directory. Retain cleanup proof. No automatic remote evidence removal. Record any separately approved remote cleanup, absence checks and final status.

Supply transport.json at the common root with attempt, dispatch, receipt and local_before_removal SHA-256 values (attempt is the shared string), guest_seal digest, transfer_exit and retrieve_exit integers, local_removed boolean, and links to the underlying raw ledgers. Use the following offline comparison only after successful stages and authorized retrieval.

    <python> -E -s -B <package>/reconcile.py <review-root>

Independently compare all original argv, raw logs and trace contents, 61 snapshots, 27 equality pairs, all allowed deltas, sessions, classifications, findings, events, funding and teardown. Check no extras, retries, skipped cases, duplicate charges or unexplained stderr. The join checker covers selected mechanical assertions only. Require a final relative SHA-256 inventory over all retained records, including transport and external exits, with its own digest stored separately. For a stopped prefix do not run full-success reconciliation. Preserve partial logs, first result, cleanup failures and all unrun items, and seal what is available without rewriting a stage. Submit to independent review and owner disposition.
