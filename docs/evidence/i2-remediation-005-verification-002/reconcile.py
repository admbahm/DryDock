import hashlib, json, re, sys
from pathlib import Path

V = Path(__file__).resolve().parent


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def expand_expected(plan, top_list):
    out = list(top_list)
    for t in top_list:
        out += [t + "/" + sub for sub in plan["required_subtests"].get(t, [])]
    return sorted(out)


def main():
    check_manifest = "--check-manifest" in sys.argv
    assert not (V / "STOP.txt").exists(), "STOP.txt present"

    # 1. Verify frozen.sha256 independently
    frozen_cnt = 0
    for line in (V / "frozen.sha256").read_text().splitlines():
        exp, fn = line.split("  ", 1)
        assert sha(V / fn) == exp, f"frozen mismatch: {fn}"
        frozen_cnt += 1

    plan = json.loads((V / "expected.json").read_text())
    helpers = set(plan["helper_entrypoints"])

    # 2. Reconcile executions.jsonl against raw log bytes & exit codes
    execs = [json.loads(l) for l in (V / "executions.jsonl").read_text().splitlines() if l.strip()]
    assert execs, "empty executions.jsonl"
    for e in execs:
        raw_p = V / e["output"]
        assert raw_p.exists(), f"missing raw log {e['output']}"
        assert sha(raw_p) == e["raw_sha256"], f"raw log digest mismatch: {e['output']}"
        assert e["exit"] == 0, f"non-zero exit for {e['name']}: {e['exit']}"

    # 3. Independently map expected test selections from frozen expected.json
    expected_map = {
        "sidecar": expand_expected(plan, ["TestDiagnosticSidecarIntegrity"]),
        "observers": expand_expected(plan, ["TestOpenObserversDoNotCreateOrMutate"]),
        "q01": expand_expected(plan, ["TestOwnershipIdentity"]),
    }
    for k, t in enumerate(plan["synchronized"]):
        expected_map[f"focused-{k+1}"] = expand_expected(plan, [t])
    for pkg, top in plan["independent"].items():
        expected_map[f"independent-{pkg}"] = expand_expected(plan, top)
    for race in (False, True):
        for pkg, top in plan["full"].items():
            expected_map[("race-" if race else "full-") + pkg] = expand_expected(plan, top)

    # 4. Independently parse RUN and PASS directly from raw Go test logs
    bin_ledger = {}
    for line in (V / "binaries.tsv").read_text().splitlines():
        if not line.strip():
            continue
        _, bname, bsha = line.split("\t")
        bin_ledger[bname] = bsha

    executed_bins = set()
    all_top = set()
    all_sub = set()
    helper_hits = set()
    raw_test_invocations = 0

    for e in execs:
        name = e["name"]
        if name not in expected_map:
            continue
        raw_test_invocations += 1
        text = (V / e["output"]).read_text(errors="replace")
        assert "--- FAIL:" not in text, f"FAIL in {name}"
        assert "--- SKIP:" not in text, f"SKIP in {name}"
        assert "no tests to run" not in text, f"empty run in {name}"
        assert "WARNING: DATA RACE" not in text, f"data race in {name}"
        assert re.search(r"^PASS$", text, re.M), f"missing PASS footer in {name}"

        starts = re.findall(r"^=== RUN\s+(\S+)", text, re.M)
        passes = re.findall(r"^\s*--- PASS: (\S+)", text, re.M)
        assert len(starts) == len(set(starts)), f"duplicate RUN in {name}"
        assert len(passes) == len(set(passes)), f"duplicate PASS in {name}"
        assert sorted(starts) == sorted(passes) == expected_map[name], f"selection mismatch in {name}"

        # Binary provenance reconciliation
        bname = Path(e["argv"][0]).name
        assert bname in bin_ledger, f"unrecorded binary {bname}"
        assert e["before"] == bin_ledger[bname], f"pre-run binary hash mismatch for {name}"
        assert e["after"] == bin_ledger[bname], f"post-run binary hash mismatch for {name}"
        executed_bins.add(bname)

        for t in passes:
            if "/" in t:
                all_sub.add(t)
            elif t in helpers:
                helper_hits.add(t)
            else:
                all_top.add(t)

    assert raw_test_invocations == len(expected_map), f"invocation count mismatch: {raw_test_invocations} != {len(expected_map)}"

    # 5. Distinguish executed macOS binaries vs unexecuted Linux amd64 cross-compile
    unexecuted_bins = sorted(set(bin_ledger.keys()) - executed_bins)
    assert unexecuted_bins == ["linux-amd64-storage.test"], f"unexpected unexecuted binaries: {unexecuted_bins}"
    for e in execs:
        if e["name"] != "build-linux-amd64-storage":
            assert not any("linux-amd64-storage.test" in a for a in e["argv"]), "linux binary unexpectedly referenced"

    # 6. Reconcile processes.jsonl & cleanup.txt
    procs = [json.loads(l) for l in (V / "processes.jsonl").read_text().splitlines() if l.strip()]
    assert len(procs) == len(execs), "processes.jsonl count != executions.jsonl count"
    for p in procs:
        assert p["pid"] == p["pgid"] and p["exit"] == 0 and p["post_wait_pgid_esrch"] is True, f"bad proc entry: {p}"
    cleanup_txt = (V / "cleanup.txt").read_text()
    assert f"pgid_count={len(execs)}" in cleanup_txt
    assert "alive_pgids=[]" in cleanup_txt
    assert "fixtures=[]" in cleanup_txt
    assert "scratch_removed=True" in cleanup_txt
    assert "runner_exit=0" in cleanup_txt

    # 7. Optional final manifest check
    manifest_entries = 0
    if check_manifest:
        for line in (V / "manifest.sha256").read_text().splitlines():
            exp, fn = line.split("  ", 1)
            assert sha(V / fn) == exp, f"manifest mismatch: {fn}"
            manifest_entries += 1

    lines = [
        f"frozen_entries_verified={frozen_cnt}",
        f"commands_total={len(execs)}",
        f"commands_exit_0={len(execs)}",
        f"raw_logs_digest_verified={len(execs)}",
        f"test_invocations_independently_verified={raw_test_invocations}",
        f"binaries_built={len(bin_ledger)}",
        f"binaries_executed_macos={len(executed_bins)}",
        f"binaries_unexecuted_linux_cross={len(unexecuted_bins)} ({','.join(unexecuted_bins)})",
        f"distinct_behavioral_top_tests={len(all_top)}",
        f"distinct_behavioral_subtests={len(all_sub)}",
        f"distinct_inert_helper_entrypoints={len(helper_hits)} (0 behavioral credit)",
        f"process_groups_esrch_verified={len(procs)}",
        "cleanup_verified=PASS",
        "reconcile_status=PASS",
    ]
    if check_manifest:
        lines.append(f"manifest_entries_verified={manifest_entries}")
    out = "\n".join(lines) + "\n"
    if not check_manifest:
        (V / "reconciliation.txt").write_text(out)
    print(out, end="")


if __name__ == "__main__":
    main()
