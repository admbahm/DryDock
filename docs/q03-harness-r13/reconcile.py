#!/usr/bin/env python3
"""Dormant Q03 R7 strict type-safe independent mechanical reconciler (R6-01..R6-05).

- Enforces R6-02 fixture-sizes.json provenance (recipe, ISO-8601 UTC timestamp, measurement_policy, source_sha256)
  and Row E env propagation (DD_Q03_MEASURED_MAIN, DD_Q03_MEASURED_WAL, DD_Q03_SIZE_TOLERANCE).
- Enforces R6-03 external evidence preservation (manifest existence/membership/digests, external_evidence_check, exit status).
- Enforces R6-04 explicit bidirectional kind <-> cmd_id <-> case <-> helper-role attribution AND PID attribution.
- Enforces R6-05 helper process-group accounting and cleanup completeness (surviving_helper_groups == []).
"""
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Dict, Any, List, Set

import checks

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
VOLATILE_COLS = {"applied_at", "authorized_at", "admitted_at", "created_at", "updated_at"}
ALLOWED_KINDS = {
    "cell-result", "snapshot", "barrier", "helper-wait", "checkpoint",
    "generation", "wal-residency", "shm-attribution", "exhaustion",
    "copy-obs", "files", "denial",
}
REQUIRED_STAGES = ("stage1_scratch_mkdir", "stage2_partial_main_copy", "stage3_partial_wal_copy")
PARITY_ALLOWED_KINDS = {"cell-result", "snapshot", "files", "generation", "wal-residency", "shm-attribution"}
COPY_OBS_ALLOWED_KINDS = {"copy-obs", "helper-wait"}


def is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_manifest(evidence_dir: Path) -> List[str]:
    return checks.verify_directory_manifest(evidence_dir, "manifest.sha256")


def verify_outer_launch(outer_dir: Path, evidence_dir: Path) -> List[str]:
    errors: List[str] = []
    for name in ("q03-launch.json", "q03-exit.json", "q03.out", "q03.err"):
        if not (outer_dir / name).exists():
            errors.append(f"missing outer record: {name}")
    if errors:
        return errors
    try:
        ex = json.loads((outer_dir / "q03-exit.json").read_text())
    except (OSError, json.JSONDecodeError) as exc:
        return [f"invalid q03-exit.json: {exc}"]
    if ex.get("exit") != 0 or ex.get("interrupted") or not ex.get("group_absent") or ex.get("cleanup_errors"):
        errors.append(f"outer exit failed/interrupted/surviving group: {ex}")
    if sha256_file(outer_dir / "q03.out") != ex.get("stdout") or sha256_file(outer_dir / "q03.err") != ex.get("stderr"):
        errors.append("outer stdout/stderr digest mismatch")
    if (outer_dir / "q03.err").stat().st_size != 0:
        errors.append("outer stderr non-empty")
    # R6-03: verify external evidence preservation record agrees with actual manifest.sha256 and exit status.
    ext = ex.get("external_evidence_check")
    if ext is not None:
        if not isinstance(ext, dict) or ext.get("ok") is not True or ext.get("runner_exit") != 0:
            errors.append(f"R6-03 external_evidence_check failed: {ext}")
        else:
            mf = evidence_dir / "manifest.sha256"
            if not mf.exists() or ext.get("actual_manifest_sha256") != sha256_file(mf):
                errors.append("R6-03 external_evidence_check manifest sha256 disagreement")
    return errors


def verify_calibration_and_sizes(
    sizes: Any,
    cal: Any,
    policy: Dict[str, Any],
) -> List[str]:
    """R6-02/R5-01: substantive reconciliation of fixture-sizes.json and calibration.json."""
    errors: List[str] = []
    if not isinstance(sizes, dict) or not isinstance(cal, dict):
        return ["R6-02 fixture-sizes.json or calibration.json is not a JSON object"]

    try:
        validated = checks.validate_fixture_sizes(sizes, policy=policy)
        ms = validated["measured_main_size"]
        ws = validated["measured_wal_size"]
    except ValueError as exc:
        errors.append(str(exc))
        ms = sizes.get("measured_main_size")
        ws = sizes.get("measured_wal_size")

    max_cap = policy["max_cap_bytes"]
    min_host = policy["min_host_free_bytes"]

    hr = cal.get("host_reserve")
    host_devs: Set[int] = set()
    if not isinstance(hr, dict) or not isinstance(hr.get("paths"), list) or len(hr["paths"]) < 2:
        errors.append("R5-01 missing/malformed host_reserve in calibration.json")
    else:
        for hp in hr["paths"]:
            if not isinstance(hp, dict) or not is_int(hp.get("dev")) or not is_int(hp.get("avail_bytes")):
                errors.append(f"R5-01 malformed host_reserve entry: {hp!r}")
                continue
            host_devs.add(hp["dev"])
            if hp["avail_bytes"] < min_host:
                errors.append(f"R5-01 host reserve insufficient on {hp.get('path')}: {hp['avail_bytes']} < {min_host}")

    iso = cal.get("stage_isolation")
    if not isinstance(iso, dict) or iso.get("distinct_devices") is not True:
        errors.append("R5-01 stage_isolation.distinct_devices is not True")
    else:
        sdevs = iso.get("stage_devs")
        mounts = iso.get("mounts")
        if not isinstance(sdevs, list) or len(sdevs) != 3 or not all(is_int(d) for d in sdevs) or len(set(sdevs)) != 3:
            errors.append(f"R5-01 stage_devs must be 3 distinct integers: {sdevs!r}")
        elif any(d in host_devs for d in sdevs):
            errors.append(f"R5-01 stage device overlaps host_devs: {sdevs} vs {sorted(host_devs)}")
        if not isinstance(mounts, list) or len(mounts) != 3:
            errors.append("R5-01 stage_isolation.mounts must have 3 entries")
        else:
            for m in mounts:
                tb = m.get("total_bytes") if isinstance(m, dict) else None
                if not is_int(tb) or tb <= 0 or tb > max_cap:
                    errors.append(f"R5-01 mount total_bytes outside (0, {max_cap}]: {m!r}")

    stages = cal.get("stages")
    sdevs_list = iso.get("stage_devs") if isinstance(iso, dict) and isinstance(iso.get("stage_devs"), list) else []
    mounts_list = iso.get("mounts") if isinstance(iso, dict) and isinstance(iso.get("mounts"), list) else []
    if not isinstance(stages, list) or len(stages) != 3:
        errors.append("R5-01 calibration.json stages must have exactly 3 entries")
    else:
        seen_stages: List[str] = []
        by_stage: Dict[str, Dict[str, Any]] = {}
        for idx, srec in enumerate(stages):
            if not isinstance(srec, dict) or not isinstance(srec.get("stage"), str):
                errors.append(f"R5-01 malformed stage record at index {idx}: {srec!r}")
                continue
            st_name = srec["stage"]
            if st_name not in REQUIRED_STAGES:
                errors.append(f"C1A3-06 unknown calibration stage {st_name!r}")
                continue
            if st_name in by_stage:
                errors.append(f"C1A3-06 duplicate calibration stage {st_name!r}")
                continue
            seen_stages.append(st_name)
            by_stage[st_name] = srec
        if tuple(seen_stages) != REQUIRED_STAGES:
            errors.append(f"R5-01/C1A3-06 calibration stages order/set mismatch: {seen_stages}")
        for idx, st_name in enumerate(REQUIRED_STAGES):
            srec = by_stage.get(st_name)
            if not isinstance(srec, dict):
                continue
            if srec.get("measured_main_size") != ms or srec.get("measured_wal_size") != ws:
                errors.append(f"R5-01 calibration measured sizes do not match fixture-sizes.json on {st_name}")

            # C1A3-06: require raw filesystem observations & validate allocation block size independently
            f_fr = srec.get("f_frsize")
            f_bs = srec.get("f_bsize")
            sbs = srec.get("block_size")
            alloc_bs = srec.get("allocation_block_size", sbs)
            pref_io = srec.get("preferred_io_size", f_bs)
            if f_fr is None or f_bs is None:
                errors.append(f"C1A3-06 missing raw filesystem observations (f_frsize/f_bsize) on {st_name}")
                continue
            try:
                fs_norm = checks.validate_allocation_block_size(f_fr, f_bs)
            except ValueError as exc:
                errors.append(f"C1A3-02/C1A3-06 {st_name}: {exc}")
                continue
            want_bs = fs_norm["allocation_block_size"]
            want_io = fs_norm["preferred_io_size"]
            if sbs != want_bs or alloc_bs != want_bs:
                errors.append(
                    f"C1A3-02/C1A3-06 inconsistent allocation block size on {st_name}: block_size={sbs!r} allocation_block_size={alloc_bs!r} want f_frsize={want_bs}"
                )
            if pref_io != want_io:
                errors.append(
                    f"C1A3-06 inconsistent preferred_io_size on {st_name}: got {pref_io!r}, want f_bsize={want_io}"
                )

            # Device identity consistency with stage_isolation
            if idx < len(sdevs_list):
                if srec.get("cap_dev") != sdevs_list[idx]:
                    errors.append(
                        f"C1A3-06 stage {st_name} cap_dev={srec.get('cap_dev')!r} != stage_isolation.stage_devs[{idx}]={sdevs_list[idx]!r}"
                    )
            if idx < len(mounts_list) and isinstance(mounts_list[idx], dict):
                m_fr = mounts_list[idx].get("frsize")
                m_bs = mounts_list[idx].get("bsize")
                if m_fr is not None and m_fr != want_bs:
                    errors.append(f"C1A3-06 stage {st_name} f_frsize={want_bs} != mount.frsize={m_fr}")
                if m_bs is not None and m_bs != want_io:
                    errors.append(f"C1A3-06 stage {st_name} f_bsize={want_io} != mount.bsize={m_bs}")

            # Capacity & before/after consistency
            ab = srec.get("avail_before")
            aa = srec.get("avail_after")
            if not is_int(ab) or ab < 0:
                errors.append(f"C1A3-06 invalid or negative avail_before={ab!r} on {st_name}")
            if not is_int(aa) or aa < 0:
                errors.append(f"C1A3-06 invalid or negative avail_after={aa!r} on {st_name}")
                continue
            if is_int(ab) and ab >= 0 and aa > ab:
                errors.append(f"C1A3-06 inconsistent capacities on {st_name}: avail_after={aa} > avail_before={ab}")

            # Independently reconstruct bounds from policy, fixture sizes, and f_frsize
            if not (is_int(ms) and is_int(ws)):
                continue
            try:
                rec_bounds = checks.stage_capacity_bounds(st_name, ms, ws, want_bs)
            except ValueError as exc:
                errors.append(f"C1A3-06 impossible interval on {st_name}: {exc}")
                continue
            bmin, bmax = rec_bounds["bound_min"], rec_bounds["bound_max"]
            if srec.get("bound_min") != bmin or srec.get("bound_max") != bmax:
                errors.append(
                    f"C1A3-06 contradictory recorded bounds on {st_name}: recorded=[{srec.get('bound_min')}, {srec.get('bound_max')}] reconstructed=[{bmin}, {bmax}]"
                )
            if st_name == "stage1_scratch_mkdir":
                if not (bmin <= aa <= bmax) or srec.get("stage1_mkdir_errno") not in ("ENOSPC", "EDQUOT"):
                    errors.append(f"R5-01 Stage 1 post-calibration check failed: avail_after={aa} errno={srec.get('stage1_mkdir_errno')!r}")
            elif not (bmin <= aa <= bmax):
                errors.append(f"R5-01 {st_name} avail_after={aa} outside reconstructed [{bmin}, {bmax}]")

    if not isinstance(cal.get("owned_resources"), list) or not cal["owned_resources"]:
        errors.append("R5-02 calibration.json missing non-empty owned_resources inventory")

    return errors


def is_substantive_files_map(fmap: Any) -> bool:
    if not isinstance(fmap, dict) or not fmap:
        return False
    required_keys = {"main", "main-wal", "main-shm", "main-journal", "main.owner.lock"}
    if not required_keys.issubset(set(fmap.keys())):
        return False
    for _k, v in fmap.items():
        if not isinstance(v, dict) or not isinstance(v.get("exists"), bool) or not isinstance(v.get("type"), str):
            return False
        if v["exists"]:
            for attr in ("dev", "ino", "links", "size", "mtime_ns"):
                if not is_int(v.get(attr)):
                    return False
            if not isinstance(v.get("mode"), str) or len(v["mode"]) != 4:
                return False
            if v["type"] == "regular" and not HEX64_RE.match(str(v.get("sha256", ""))):
                return False
            if v["type"] == "symlink" and not isinstance(v.get("target"), str):
                return False
    return True


def stat_equal(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    keys = ("exists", "type", "dev", "ino", "links", "mode", "size", "mtime_ns", "sha256", "target")
    return all(a.get(k) == b.get(k) for k in keys)


def verify_raw_shm_attribution(d: Any) -> List[str]:
    if not isinstance(d, dict):
        return ["malformed shm-attribution record"]
    errs: List[str] = []
    eb, ea = d.get("exam_before"), d.get("exam_after")
    cb, ca = d.get("ctrl_before"), d.get("ctrl_after")
    for label, fmap in (("exam_before", eb), ("exam_after", ea), ("ctrl_before", cb), ("ctrl_after", ca)):
        if not is_substantive_files_map(fmap):
            errs.append(f"non-substantive {label} map")
    if errs:
        return errs
    for k in set(eb) | set(ea):
        if k.startswith("extra:"):
            errs.append(f"unexpected extra entry in examined dir: {k}")
    for k in set(cb) | set(ca):
        if k.startswith("extra:"):
            errs.append(f"unexpected extra entry in control dir: {k}")
    for k in ("main", "main-wal", "main-journal", "main.owner.lock"):
        if not stat_equal(eb[k], ea[k]):
            errs.append(f"forbidden observer change on {k}")
    for k in ("main", "main-wal", "main-shm", "main-journal", "main.owner.lock"):
        if not stat_equal(cb[k], ca[k]):
            errs.append(f"paired control drifted on {k}")
    if not stat_equal(eb["main-shm"], ea["main-shm"]):
        shm = ea["main-shm"]
        if not (
            shm.get("exists") is True
            and shm.get("type") == "regular"
            and is_int(shm.get("size"))
            and shm["size"] >= 32768
            and shm.get("mode") == "0600"
            and HEX64_RE.match(str(shm.get("sha256", "")))
        ):
            errs.append(f"unexplained observer SHM state (INCONCLUSIVE): {shm}")
    return errs


def normalize_tables(tables: Dict[str, Any]) -> Dict[str, Any]:
    norm = {}
    for tname, tdata in sorted(tables.items()):
        cols = tdata.get("columns") if isinstance(tdata, dict) else []
        rows = tdata.get("rows") if isinstance(tdata, dict) else []
        if not isinstance(cols, list) or not isinstance(rows, list):
            return {"__invalid__": True}
        keep_idx = [i for i, c in enumerate(cols) if c not in VOLATILE_COLS]
        norm[tname] = {
            "columns": [cols[i] for i in keep_idx],
            "rows": [[row[i] for i in keep_idx] for row in rows],
        }
    return norm


def reconcile(cases_path: Path, matrix_path: Path, evidence_dir: Path, outer_dir: Path) -> Dict[str, Any]:
    cases = json.loads(cases_path.read_text())
    matrix = json.loads(matrix_path.read_text())
    ob = cases["obligations"]
    counts = cases["counts"]
    policy = ob["calibration_policy"]
    errors: List[str] = []

    if matrix.get("commands") != ob.get("commands"):
        errors.append("matrix.json commands do not match cases.json obligations")
    if matrix.get("candidate") != cases.get("candidate"):
        errors.append("matrix.json candidate mismatch")
    if matrix.get("binaries", {}).get("instrumented", {}).get("open_go_sha256") != cases.get("instrumentation", {}).get("patched_sha256"):
        errors.append("matrix.json instrumented open.go hash mismatch")
    if matrix.get("calibration_policy") != policy or policy.get("serial_recalibration_allowed") is not False:
        errors.append("R5-01 calibration_policy mismatch or serial_recalibration not disabled")

    errors.extend(verify_manifest(evidence_dir))
    errors.extend(verify_outer_launch(outer_dir, evidence_dir))
    if (evidence_dir / "STOP.json").exists():
        errors.append("STOP.json present: stopped qualification attempt")

    for req_name in ("approval.json", "before-removal.json", "cleanup.json", "calibration.json", "fixture-sizes.json", "executions.jsonl", "processes.jsonl", "helper-groups.jsonl"):
        p = evidence_dir / req_name
        if not p.exists():
            errors.append(f"missing required evidence file: {req_name}")
        elif p.stat().st_size == 0:
            errors.append(f"R6-03/R7-01 empty required evidence file: {req_name}")
    if errors:
        return {"ok": False, "errors": errors}

    approval = json.loads((evidence_dir / "approval.json").read_text())
    if approval.get("serial_recalibration", False):
        errors.append("R5-01 approval.json has prohibited serial_recalibration=True")
    approved_bins = approval.get("approved_binary_sha256", {})
    if not approved_bins.get("uninstrumented") or not approved_bins.get("instrumented"):
        errors.append("missing approved_binary_sha256 entries")
    elif approved_bins["uninstrumented"] == approved_bins["instrumented"]:
        errors.append("uninstrumented and instrumented binary hashes must be distinct")

    before_rem = json.loads((evidence_dir / "before-removal.json").read_text())
    for k in ("uninstrumented", "instrumented"):
        if before_rem.get(k, {}).get("sha256") != approved_bins.get(k):
            errors.append(f"before-removal.json digest mismatch for {k}")

    sizes = json.loads((evidence_dir / "fixture-sizes.json").read_text())
    cal = json.loads((evidence_dir / "calibration.json").read_text())
    errors.extend(verify_calibration_and_sizes(sizes, cal, policy))

    cleanup = json.loads((evidence_dir / "cleanup.json").read_text())
    if (
        not cleanup.get("completed")
        or cleanup.get("errors")
        or cleanup.get("preservation_errors")
        or not cleanup.get("fixtures_absent")
        or cleanup.get("scratch_absent") is not True
        or cleanup.get("scratch_remaining")
        or cleanup.get("unresolved_ownership")
        or cleanup.get("outstanding_obligations")
        or cleanup.get("partial_calibration_remaining")
        or cleanup.get("surviving_groups")
        or cleanup.get("surviving_helper_groups")
        or cleanup.get("helper_accounting_errors")
    ):
        errors.append(f"R6-05/R5-02 cleanup verification failed: {cleanup}")

    # 1. Exact per-command argv[0], full argv, full effective env, binary, mode, order (10 commands)
    execs = [json.loads(l) for l in (evidence_dir / "executions.jsonl").read_text().splitlines() if l.strip()]
    procs = [json.loads(l) for l in (evidence_dir / "processes.jsonl").read_text().splitlines() if l.strip()]
    expected_cmds = matrix["commands"]
    if len(execs) != len(expected_cmds) or len(procs) != len(expected_cmds):
        errors.append(f"command/process count mismatch: execs={len(execs)} procs={len(procs)} expected={len(expected_cmds)}")

    cmd_pids: Dict[str, int] = {}
    reg_passes: Set[str] = set()
    timeout_flag = f"-test.timeout={matrix['deadlines_sec']['go_test_internal']}s"
    meas_main = sizes.get("measured_main_size")
    meas_wal = sizes.get("measured_wal_size")
    size_tol = sizes.get("tolerance_bytes")

    for e, p, spec in zip(execs, procs, expected_cmds):
        cid = spec["id"]
        if e.get("id") != cid or p.get("id") != cid or e.get("pid") != p.get("pid") or e.get("pgid") != p.get("pgid"):
            errors.append(f"exec/proc identity mismatch on {cid}")
        if is_int(e.get("pid")) and e["pid"] > 0:
            cmd_pids[cid] = e["pid"]
        else:
            errors.append(f"R6-04 invalid command pid on {cid}: {e.get('pid')!r}")
        if e.get("binary") != spec["binary"] or bool(e.get("instrumented")) != bool(spec["instrumented"]) or bool(e.get("hooks_nil")) != bool(spec["hooks_nil"]):
            errors.append(f"wrong binary/mode on {cid}")
        expected_bin_path = str(approval.get("binaries", {}).get(spec["binary"], ""))
        expected_argv = [expected_bin_path, "-test.v", "-test.failfast", "-test.parallel=1", "-test.count=1", timeout_flag, f"-test.run={spec['run']}"]
        if e.get("argv") != expected_argv:
            errors.append(f"exact full argv mismatch on {cid}: got {e.get('argv')} want {expected_argv}")
        env = e.get("env")
        if not isinstance(env, dict):
            errors.append(f"missing env dict on {cid}")
        else:
            req_env = {
                "PATH": "/usr/bin:/bin",
                "TZ": "UTC",
                "LC_ALL": "C",
                "DD_Q03_FIXTURES": str(approval.get("fixtures_dir", "")),
                "DD_Q03_TRACE": str(approval.get("evidence_dir", "")),
                "DD_Q03_CMD_ID": cid,
                "DD_Q03_HELPER_GROUPS": str(Path(approval.get("evidence_dir", "")) / "helper-groups.jsonl"),
                "TMPDIR": str(approval.get("fixtures_dir", "")),
            }
            if spec.get("isolated_tmpdir_child"):
                req_env["DD_Q03_CAP_TMPDIR"] = str(approval.get("capped_scratch_mount", ""))
                req_env["DD_Q03_MEASURED_MAIN"] = str(meas_main)
                req_env["DD_Q03_MEASURED_WAL"] = str(meas_wal)
                req_env["DD_Q03_SIZE_TOLERANCE"] = str(size_tol)
            if env != req_env:
                errors.append(f"exact effective env mismatch on {cid}: got {env} want {req_env}")
        if e.get("exit") != 0 or e.get("interrupted") or not e.get("gone") or e.get("cleanup_errors") or e.get("verdict") != "PASS":
            errors.append(f"command {cid} non-PASS / failed / surviving group")
        exp_sha = approved_bins.get(spec["binary"])
        if e.get("before") != exp_sha or e.get("after") != exp_sha or e.get("expected_binary") != exp_sha:
            errors.append(f"wrong or drifted executable digest on {cid}")
        log_p = evidence_dir / f"{cid}.log"
        if not log_p.exists() or sha256_file(log_p) != e.get("sha256"):
            errors.append(f"log digest mismatch on {cid}")
        else:
            txt = log_p.read_text()
            if re.search(r"(--- FAIL:|FAIL\b|SKIP|DATA RACE|panic:|Q03_VERDICT=FAIL|Q03_VERDICT=INCONCLUSIVE)", txt):
                errors.append(f"failure/inconclusive/skip/race/panic marker in {cid}.log")
            if cid in ("REG1", "REG2"):
                for m in re.findall(r"^\s*--- PASS:\s+(\S+)\s+\(", txt, re.M):
                    reg_passes.add(m)

    missing_regs = sorted(set(ob["required_regression_tests"]) - reg_passes)
    if missing_regs:
        errors.append(f"missing preserved regression passes: {missing_regs}")

    # 1b. R7-01: Independent helper-groups.jsonl registration ledger reconciliation (44 required helpers)
    expected_helper_keys: Set[tuple] = set()
    for cid, role in ob["per_cell_helpers"].items():
        expected_helper_keys.add((ob["per_cell_cmd_id"][cid], cid, role))
    for cid, role in ob["per_cell_ctrl_helpers"].items():
        expected_helper_keys.add((ob["per_cell_cmd_id"][cid], cid, role))
    for cid in ob["per_cell_copy_obs"]:
        expected_helper_keys.add(("ROW_E_COPY_OBS", cid, "row_e_copy_obs"))

    reg_by_key: Dict[tuple, Dict[str, Any]] = {}
    registered_helper_pids_by_cmd: Dict[str, Set[int]] = {}
    registered_pgids: Set[int] = set()
    hg_lines = [l for l in (evidence_dir / "helper-groups.jsonl").read_text().splitlines() if l.strip()]
    for lineno, line in enumerate(hg_lines, 1):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"R7-01 malformed JSON in helper-groups.jsonl line {lineno}: {exc}")
            continue
        if not isinstance(rec, dict):
            errors.append(f"R7-01 non-object helper-groups.jsonl line {lineno}")
            continue
        h_cmd = rec.get("cmd_id")
        h_case = rec.get("case")
        h_role = rec.get("role")
        h_pid = rec.get("pid")
        h_pgid = rec.get("pgid")
        if (
            not isinstance(h_cmd, str) or not h_cmd
            or not isinstance(h_case, str) or not h_case
            or not isinstance(h_role, str) or not h_role
            or not is_int(h_pid) or h_pid <= 0
            or not is_int(h_pgid) or h_pgid <= 0
            or h_pgid != h_pid
        ):
            errors.append(f"R7-01 invalid helper registration line {lineno}: {rec!r}")
            continue
        key = (h_cmd, h_case, h_role)
        if key in reg_by_key:
            errors.append(f"R7-01 duplicate helper registration for {key}")
            continue
        reg_by_key[key] = rec
        registered_helper_pids_by_cmd.setdefault(h_cmd, set()).add(h_pid)
        registered_pgids.add(h_pgid)

    if set(reg_by_key.keys()) != expected_helper_keys:
        missing_reg = sorted(expected_helper_keys - set(reg_by_key.keys()))
        extra_reg = sorted(set(reg_by_key.keys()) - expected_helper_keys)
        errors.append(f"R7-01 helper registration set mismatch: missing={len(missing_reg)} extra={len(extra_reg)} sample_missing={missing_reg[:2]} sample_extra={extra_reg[:2]}")

    cleanup_hg = cleanup.get("helper_groups")
    if not isinstance(cleanup_hg, list) or not all(is_int(g) for g in cleanup_hg) or set(cleanup_hg) != registered_pgids:
        errors.append(f"R7-01 cleanup.json helper_groups does not match registered PGIDs: cleanup={cleanup_hg!r} registered_count={len(registered_pgids)}")

    # 2. Parse all trace-*.jsonl files with strict type guards, bidirectional attribution & independent PID check (R6-04, R7-01)
    trace_files = sorted(evidence_dir.glob("trace-*.jsonl"))
    if not trace_files:
        errors.append("no trace-*.jsonl files found")
        return {"ok": False, "errors": errors}

    events: List[Dict[str, Any]] = []
    for tf in trace_files:
        lines = [l for l in tf.read_text().splitlines() if l.strip()]
        if not lines:
            errors.append(f"empty trace file: {tf.name}")
        for l in lines:
            try:
                obj = json.loads(l)
            except json.JSONDecodeError as exc:
                errors.append(f"invalid JSON in {tf.name}: {exc}")
                continue
            if not isinstance(obj, dict):
                errors.append(f"non-object trace line in {tf.name}")
                continue
            events.append(obj)
    if not events:
        errors.append("zero trace events recorded")
        return {"ok": False, "errors": errors}

    required_tables = set(cases["tables"])
    per_cell_cmd = ob["per_cell_cmd_id"]
    parity_set = set(ob["required_parity_cell_ids"])
    copy_obs_set = set(ob["per_cell_copy_obs"].keys())
    exhaustion_set = set(ob["per_cell_exhaustion"].keys())
    denial_set = set(ob["per_cell_denials"].keys())
    valid_cmd_ids = {c["id"] for c in expected_cmds}

    # R7-01: Establish allowed helper PIDs independently from helper-groups.jsonl (NOT from helper-wait trace)
    helper_pids_by_cmd: Dict[str, Set[int]] = registered_helper_pids_by_cmd

    cell_outcomes: Dict[str, List[str]] = {}
    parity_outcomes: Dict[str, List[str]] = {}
    ord_snaps: Dict[str, List[Dict[str, Any]]] = {}
    par_snaps: Dict[str, List[Dict[str, Any]]] = {}
    cell_barriers: Dict[str, List[str]] = {}
    cell_helpers: Dict[str, List[Dict[str, Any]]] = {}
    ctrl_helpers: Dict[str, List[Dict[str, Any]]] = {}
    copy_obs_helpers: Dict[str, List[Dict[str, Any]]] = {}
    cell_checkpoints: Dict[str, int] = {}
    cell_wal_res: Dict[str, List[Dict[str, Any]]] = {}
    cell_shm_attr: Dict[str, List[Dict[str, Any]]] = {}
    cell_gens: Dict[str, List[str]] = {}
    cell_exhaustion: Dict[str, List[Dict[str, Any]]] = {}
    cell_copy_obs: Dict[str, List[Dict[str, Any]]] = {}
    cell_denials: Dict[str, List[Dict[str, Any]]] = {}
    files_by_case: Dict[str, Dict[str, int]] = {}
    cell_result_ts: Dict[str, int] = {}
    barrier_ts: Dict[str, int] = {}

    for ev in events:
        kind = ev.get("kind")
        if not isinstance(kind, str) or kind not in ALLOWED_KINDS:
            errors.append(f"R6-04 missing or unknown trace kind: {kind!r}")
            continue
        d = ev.get("data")
        if not isinstance(d, dict):
            errors.append(f"R6-04 non-dict data payload for kind={kind}")
            continue
        cmd_id = ev.get("cmd_id")
        if not isinstance(cmd_id, str) or cmd_id not in valid_cmd_ids:
            errors.append(f"R6-04 missing/unknown cmd_id={cmd_id!r} on kind={kind}")
            continue
        ev_pid = ev.get("pid")
        if not is_int(ev_pid) or ev_pid <= 0:
            errors.append(f"R6-04 invalid trace pid={ev_pid!r} on cmd_id={cmd_id} kind={kind}")
            continue
        allowed_pids = set()
        if cmd_id in cmd_pids:
            allowed_pids.add(cmd_pids[cmd_id])
        allowed_pids.update(helper_pids_by_cmd.get(cmd_id, set()))
        if ev_pid not in allowed_pids:
            errors.append(f"R6-04 unattributed trace pid={ev_pid} on cmd_id={cmd_id} kind={kind} (allowed={sorted(allowed_pids)})")
            continue
        ts = ev.get("elapsed_ns")
        if not is_int(ts) or ts < 0:
            errors.append(f"invalid elapsed_ns on kind={kind}: {ts!r}")
            continue
        cid = d.get("case")
        if not isinstance(cid, str) or not cid:
            errors.append(f"missing/non-string case on kind={kind}")
            continue
        if cid not in per_cell_cmd:
            errors.append(f"R6-04 unknown case ID {cid!r} on kind={kind}")
            continue

        # R6-04: explicit bidirectional kind <-> cmd_id <-> case checks
        if kind == "copy-obs" and (cmd_id != "ROW_E_COPY_OBS" or cid not in copy_obs_set):
            errors.append(f"R6-04 copy-obs record forbidden outside ROW_E_COPY_OBS: cmd_id={cmd_id} case={cid}")
            continue
        if kind == "exhaustion" and (cmd_id != "ROW_E" or cid not in exhaustion_set):
            errors.append(f"R6-04 exhaustion record forbidden outside ROW_E: cmd_id={cmd_id} case={cid}")
            continue
        if kind == "denial" and (cmd_id != "ROW_B" or cid not in denial_set):
            errors.append(f"R6-04 denial record forbidden outside ROW_B: cmd_id={cmd_id} case={cid}")
            continue

        expected_cmd = per_cell_cmd[cid]
        if cmd_id == "ROW_A_PARITY":
            if cid not in parity_set or kind not in PARITY_ALLOWED_KINDS:
                errors.append(f"R6-04 unexpected ROW_A_PARITY record kind={kind} for cell {cid}")
                continue
        elif cmd_id == "ROW_E_COPY_OBS":
            if cid not in copy_obs_set or kind not in COPY_OBS_ALLOWED_KINDS:
                errors.append(f"R6-04 unexpected ROW_E_COPY_OBS record kind={kind} on {cid}")
                continue
        elif cmd_id != expected_cmd:
            errors.append(f"R6-04 cmd_id mismatch on {cid} ({kind}): got {cmd_id!r}, want {expected_cmd!r}")
            continue

        if kind == "cell-result":
            out_v = d.get("outcome")
            if not isinstance(out_v, str):
                errors.append(f"non-string outcome on {cid}")
            elif cmd_id == "ROW_A_PARITY":
                parity_outcomes.setdefault(cid, []).append(out_v)
            else:
                cell_outcomes.setdefault(cid, []).append(out_v)
                cell_result_ts[cid] = ts
        elif kind == "denial":
            if not isinstance(d.get("err"), str) or not isinstance(d.get("expected_substr"), str):
                errors.append(f"R6-04 malformed denial record on {cid}: {d}")
            else:
                cell_denials.setdefault(cid, []).append(d)
        elif kind == "snapshot":
            tbls = d.get("tables")
            if not isinstance(tbls, dict) or set(tbls.keys()) != required_tables:
                errors.append(f"incomplete/malformed 11-table snapshot on {cid}")
                continue
            for tname, td in tbls.items():
                if not isinstance(td, dict) or not isinstance(td.get("columns"), list) or not isinstance(td.get("rows"), list):
                    errors.append(f"null/non-list columns or rows on {cid}/{tname}")
            if d.get("integrity") != [["ok"]]:
                errors.append(f"integrity_check failed on {cid}")
            if not isinstance(d.get("foreign_keys"), list) or len(d["foreign_keys"]) != 0:
                errors.append(f"foreign_keys non-empty or non-list on {cid}")
            if cmd_id == "ROW_A_PARITY":
                par_snaps.setdefault(cid, []).append(tbls)
            else:
                ord_snaps.setdefault(cid, []).append(tbls)
        elif kind == "barrier":
            hk = d.get("hook")
            if not isinstance(hk, str):
                errors.append(f"non-string hook on {cid}")
            else:
                cell_barriers.setdefault(cid, []).append(hk)
                barrier_ts[cid] = ts
        elif kind == "helper-wait":
            role = d.get("role")
            if not isinstance(role, str) or d.get("exit") != 0 or d.get("gone") is not True or d.get("err") != "":
                errors.append(f"helper-wait failed/malformed on {cid}: {d}")
            if role == "row_e_copy_obs":
                if cmd_id != "ROW_E_COPY_OBS":
                    errors.append(f"R6-04 row_e_copy_obs helper emitted under wrong cmd_id={cmd_id} on {cid}")
                    continue
                copy_obs_helpers.setdefault(cid, []).append(d)
            elif role == "row_d_ctrl_owner_hold":
                if cmd_id != expected_cmd:
                    errors.append(f"R6-04 row_d_ctrl_owner_hold helper emitted under wrong cmd_id={cmd_id} on {cid}")
                    continue
                ctrl_helpers.setdefault(cid, []).append(d)
            else:
                if cmd_id != expected_cmd:
                    errors.append(f"R6-04 helper role={role} emitted under wrong cmd_id={cmd_id} on {cid}")
                    continue
                cell_helpers.setdefault(cid, []).append(d)
        elif kind == "checkpoint":
            if d.get("busy") != 0 or not is_int(d.get("log")) or not is_int(d.get("checkpointed")):
                errors.append(f"checkpoint failed/malformed on {cid}: {d}")
            else:
                cell_checkpoints[cid] = cell_checkpoints.get(cid, 0) + 1
        elif kind == "generation":
            if cmd_id != "ROW_A_PARITY":
                obs = d.get("observed")
                if not isinstance(obs, str):
                    errors.append(f"non-string generation on {cid}")
                else:
                    cell_gens.setdefault(cid, []).append(obs)
        elif kind == "wal-residency":
            if cmd_id != "ROW_A_PARITY":
                cell_wal_res.setdefault(cid, []).append(d)
        elif kind == "shm-attribution":
            if cmd_id != "ROW_A_PARITY":
                cell_shm_attr.setdefault(cid, []).append(d)
                shm_errs = verify_raw_shm_attribution(d)
                if shm_errs:
                    errors.append(f"SHM raw verification failed on {cid}: {shm_errs}")
        elif kind == "exhaustion":
            cell_exhaustion.setdefault(cid, []).append(d)
        elif kind == "copy-obs":
            cell_copy_obs.setdefault(cid, []).append(d)
        elif kind == "files":
            if d.get("phase") not in ("live", "quiescent"):
                errors.append(f"invalid files phase on {cid}")
            elif not is_substantive_files_map(d.get("files")):
                errors.append(f"non-substantive files map on {cid}/{d.get('label')}")
            elif cmd_id != "ROW_A_PARITY":
                lb = d.get("label")
                if isinstance(lb, str):
                    files_by_case.setdefault(cid, {})[lb] = ts

    # 3. Exact per-cell expected outcome & multiplicity == 1 (173)
    exp_outcomes = ob["per_cell_expected_outcome"]
    if set(cell_outcomes.keys()) != set(exp_outcomes.keys()):
        errors.append(f"cell set mismatch: missing={len(set(exp_outcomes) - set(cell_outcomes))} extra={len(set(cell_outcomes) - set(exp_outcomes))}")
    for cid, want_out in exp_outcomes.items():
        if cell_outcomes.get(cid) != [want_out]:
            errors.append(f"cell outcome/multiplicity error on {cid}")

    # 3b. Exact Row B denial reconciliation (102 cells, multiplicity == 1, exact boundary substring)
    exp_denials = ob["per_cell_denials"]
    if set(cell_denials.keys()) != set(exp_denials.keys()):
        errors.append(f"R6-04 denial set mismatch: missing={len(set(exp_denials) - set(cell_denials))} extra={len(set(cell_denials) - set(exp_denials))}")
    for cid, want_sub in exp_denials.items():
        dlist = cell_denials.get(cid, [])
        if len(dlist) != 1:
            errors.append(f"R6-04 denial multiplicity error on {cid}: got {len(dlist)}")
            continue
        dr = dlist[0]
        if dr.get("expected_substr") != want_sub or want_sub not in dr.get("err", ""):
            errors.append(f"R6-04 denial boundary mismatch on {cid}: got {dr!r}, want {want_sub!r}")

    # 4. Exact parity multiplicity == 1, outcome match, AND normalized 11-table logical equality
    req_parity = ob["required_parity_cell_ids"]
    if set(parity_outcomes.keys()) != set(req_parity):
        errors.append("parity cell set mismatch")
    for cid in req_parity:
        if parity_outcomes.get(cid) != [exp_outcomes.get(cid)]:
            errors.append(f"parity outcome/multiplicity error on {cid}")
    for cid in ob["required_parity_snapshot_ids"]:
        if len(ord_snaps.get(cid, [])) != 1 or len(par_snaps.get(cid, [])) != 1:
            errors.append(f"parity snapshot multiplicity error on {cid}")
        elif normalize_tables(ord_snaps[cid][0]) != normalize_tables(par_snaps[cid][0]):
            errors.append(f"normalized logical parity mismatch on {cid}")

    # 5. Exact snapshot membership & total == 46 (37 ordinary + 9 parity)
    if set(ord_snaps.keys()) != set(ob["required_ordinary_snapshot_ids"]) or any(len(v) != 1 for v in ord_snaps.values()):
        errors.append("ordinary snapshot membership/multiplicity mismatch")
    if set(par_snaps.keys()) != set(ob["required_parity_snapshot_ids"]) or any(len(v) != 1 for v in par_snaps.values()):
        errors.append("parity snapshot membership/multiplicity mismatch")
    total_snaps = sum(len(v) for v in ord_snaps.values()) + sum(len(v) for v in par_snaps.values())
    if total_snaps != counts["total_snapshots"] or total_snaps == 0:
        errors.append(f"total snapshot count {total_snaps} != {counts['total_snapshots']}")

    # 6. Per-cell barriers & causal ordering (30)
    if set(cell_barriers.keys()) != set(ob["per_cell_barriers"].keys()):
        errors.append("per-cell barrier set mismatch")
    for cid, want_hook in ob["per_cell_barriers"].items():
        if cell_barriers.get(cid) != [want_hook]:
            errors.append(f"barrier identity/multiplicity mismatch on {cid}")
        elif barrier_ts.get(cid, 1 << 60) > cell_result_ts.get(cid, -1):
            errors.append(f"causal order violation: barrier after cell-result on {cid}")

    # 7. Exact role & multiplicity == 1 for ALL 44 helpers (24 standard + 18 Option B + 2 control)
    if set(cell_helpers.keys()) != set(ob["per_cell_helpers"].keys()):
        errors.append("per-cell helper set mismatch")
    for cid, want_role in ob["per_cell_helpers"].items():
        hlist = cell_helpers.get(cid, [])
        if len(hlist) != 1 or hlist[0].get("role") != want_role:
            errors.append(f"R6-04 helper role/multiplicity mismatch on {cid}")
    if set(copy_obs_helpers.keys()) != set(ob["per_cell_copy_obs"].keys()):
        errors.append("R6-04 copy-obs helper set mismatch")
    for cid in ob["per_cell_copy_obs"]:
        hlist = copy_obs_helpers.get(cid, [])
        if len(hlist) != 1 or hlist[0].get("role") != "row_e_copy_obs":
            errors.append(f"R6-04 copy-obs helper role/multiplicity mismatch on {cid}")
    if set(ctrl_helpers.keys()) != set(ob["per_cell_ctrl_helpers"].keys()):
        errors.append("R6-04 control helper set mismatch")
    for cid, want_role in ob["per_cell_ctrl_helpers"].items():
        hlist = ctrl_helpers.get(cid, [])
        if len(hlist) != 1 or hlist[0].get("role") != want_role:
            errors.append(f"R6-04 control helper role/multiplicity mismatch on {cid}")
    total_helpers = (
        sum(len(v) for v in cell_helpers.values())
        + sum(len(v) for v in copy_obs_helpers.values())
        + sum(len(v) for v in ctrl_helpers.values())
    )
    if total_helpers != counts["total_helpers_with_controls"]:
        errors.append(f"R6-04 total helper count {total_helpers} != {counts['total_helpers_with_controls']}")

    # 7b. R7-01: One-to-one agreement between helper-groups.jsonl registrations and helper-wait completions
    wait_pid_by_key: Dict[tuple, int] = {}
    for cid, hlist in cell_helpers.items():
        if len(hlist) == 1:
            wait_pid_by_key[(ob["per_cell_cmd_id"][cid], cid, hlist[0].get("role"))] = hlist[0].get("pid")
    for cid, hlist in ctrl_helpers.items():
        if len(hlist) == 1:
            wait_pid_by_key[(ob["per_cell_cmd_id"][cid], cid, hlist[0].get("role"))] = hlist[0].get("pid")
    for cid, hlist in copy_obs_helpers.items():
        if len(hlist) == 1:
            wait_pid_by_key[("ROW_E_COPY_OBS", cid, hlist[0].get("role"))] = hlist[0].get("pid")
    for key in sorted(expected_helper_keys):
        reg = reg_by_key.get(key)
        wpid = wait_pid_by_key.get(key)
        if reg is None or wpid is None:
            errors.append(f"R7-01 registration/completion missing pair for {key}: reg={reg is not None} wait={wpid is not None}")
        elif reg.get("pid") != wpid:
            errors.append(f"R7-01 registration vs completion PID mismatch for {key}: reg_pid={reg.get('pid')} wait_pid={wpid}")

    # 8. Exact multiplicity == 1 for generations, checkpoints, WAL residency, SHM attribution
    for cid, allowed_gens in ob["per_cell_permitted_generations"].items():
        glist = cell_gens.get(cid, [])
        if len(glist) != 1 or glist[0] not in allowed_gens:
            errors.append(f"generation multiplicity/value error on {cid}")
    for cid in ob["required_checkpoint_ids"]:
        if cell_checkpoints.get(cid, 0) != 1:
            errors.append(f"checkpoint multiplicity error on {cid}")
    for cid, wspec in ob["per_cell_wal_residency"].items():
        wlist = cell_wal_res.get(cid, [])
        if len(wlist) != 1:
            errors.append(f"wal-residency multiplicity error on {cid}")
            continue
        w = wlist[0]
        if w.get("main_schema_ver") != wspec["main_schema_ver"] or w.get("wal_schema_ver") != wspec["wal_schema_ver"] or not (is_int(w.get("wal_bytes")) and w["wal_bytes"] > 0):
            errors.append(f"wal-residency schema/size mismatch on {cid}")
        if wspec["require_distinct_gen"] and w.get("main_only_gen") == w.get("wal_gen"):
            errors.append(f"wal-residency gen not distinct on {cid}")
    if set(cell_shm_attr.keys()) != set(ob["required_shm_attribution_ids"]):
        errors.append("SHM attribution set mismatch")
    for cid in ob["required_shm_attribution_ids"]:
        if len(cell_shm_attr.get(cid, [])) != 1:
            errors.append(f"SHM attribution multiplicity error on {cid}")

    # 9. Uninstrumented Row E exhaustion (18) + Option B copy-obs (18) with full paired & tolerance checks
    for cid, spec in ob["per_cell_exhaustion"].items():
        elist = cell_exhaustion.get(cid, [])
        if len(elist) != 1:
            errors.append(f"exhaustion multiplicity error on {cid}")
            continue
        d = elist[0]
        if d.get("stage") != spec["stage"] or d.get("api") != spec["api"] or d.get("errno") not in ("ENOSPC", "EDQUOT"):
            errors.append(f"exhaustion stage/api/errno mismatch on {cid}")
        if d.get("fail_op") != spec["fail_op"] or not str(d.get("fail_path", "")).endswith(spec["fail_path_suffix"]):
            errors.append(f"exhaustion fail_op/path mismatch on {cid}")
        if not isinstance(d.get("source_path"), str) or not d["source_path"] or not isinstance(d.get("err"), str) or not d["err"]:
            errors.append(f"exhaustion missing source_path or err on {cid}")
        if d.get("device_isolated") is not True or d.get("scratch_clean") is not True:
            errors.append(f"exhaustion isolation/cleanup failed on {cid}")
        ms, ws = d.get("main_size"), d.get("wal_size")
        if not is_int(ms) or not is_int(ws) or ms < policy["min_main_bytes"] or ws < policy["min_wal_bytes"]:
            errors.append(f"R6-02 exhaustion main_size/wal_size invalid on {cid}")
        elif is_int(meas_main) and is_int(meas_wal) and is_int(size_tol):
            if abs(ms - meas_main) > size_tol or abs(ws - meas_wal) > size_tol:
                errors.append(f"R6-02 exhaustion fixture sizes ({ms}, {ws}) exceed tolerance {size_tol} from ({meas_main}, {meas_wal}) on {cid}")

    for cid, spec in ob["per_cell_copy_obs"].items():
        clist = cell_copy_obs.get(cid, [])
        if len(clist) != 1:
            errors.append(f"copy-obs multiplicity error on {cid}")
            continue
        c = clist[0]
        evts = c.get("copy_events")
        if not isinstance(evts, list):
            errors.append(f"copy_events is not a JSON array on {cid}: {type(evts).__name__}")
            continue
        ms, ws = c.get("main_size"), c.get("wal_size")
        if not is_int(ms) or not is_int(ws) or ms < policy["min_main_bytes"] or ws < policy["min_wal_bytes"]:
            errors.append(f"R6-02 copy-obs invalid main_size/wal_size on {cid}")
            continue
        if is_int(meas_main) and is_int(meas_wal) and is_int(size_tol):
            if abs(ms - meas_main) > size_tol or abs(ws - meas_wal) > size_tol:
                errors.append(f"R6-02 copy-obs fixture sizes ({ms}, {ws}) exceed tolerance {size_tol} from ({meas_main}, {meas_wal}) on {cid}")
        if not isinstance(c.get("source_path"), str) or not c["source_path"] or not isinstance(c.get("err"), str) or not c["err"]:
            errors.append(f"copy-obs missing source_path or returned err on {cid}")
        if c.get("stage") != spec["stage"] or c.get("api") != spec["api"] or c.get("errno") not in ("ENOSPC", "EDQUOT"):
            errors.append(f"copy-obs stage/api/errno mismatch on {cid}")
        if c.get("fail_op") != spec["fail_op"] or not str(c.get("fail_path", "")).endswith(spec["fail_path_suffix"]):
            errors.append(f"copy-obs fail_op/path mismatch on {cid}")
        if c.get("device_isolated") is not True or c.get("scratch_clean") is not True:
            errors.append(f"copy-obs isolation/cleanup failed on {cid}")

        st = spec["stage"]
        if st == "stage1_scratch_mkdir":
            if len(evts) != 0 or c.get("fail_op") != "mkdir":
                errors.append(f"Stage 1 expected [] copy_events & mkdir on {cid}")
        elif st == "stage2_partial_main_copy":
            if (
                len(evts) != 1
                or not isinstance(evts[0], dict)
                or evts[0].get("suffix") != ""
                or not is_int(evts[0].get("copied"))
                or not (0 < evts[0]["copied"] < ms)
                or not isinstance(evts[0].get("err"), str)
                or not evts[0]["err"]
            ):
                errors.append(f"Stage 2 partial main-copy invalid on {cid}: {evts}")
        elif st == "stage3_partial_wal_copy":
            if (
                len(evts) != 2
                or not isinstance(evts[0], dict)
                or not isinstance(evts[1], dict)
                or evts[0].get("suffix") != ""
                or evts[0].get("copied") != ms
                or evts[0].get("err") != ""
                or evts[1].get("suffix") != "-wal"
                or not is_int(evts[1].get("copied"))
                or not (0 < evts[1]["copied"] < ws)
                or not isinstance(evts[1].get("err"), str)
                or not evts[1]["err"]
            ):
                errors.append(f"Stage 3 full main + partial WAL copy invalid on {cid}: {evts}")

        uninst_list = cell_exhaustion.get(cid, [])
        if len(uninst_list) == 1:
            u = uninst_list[0]
            if (
                u.get("stage") != c.get("stage")
                or u.get("api") != c.get("api")
                or u.get("fail_op") != c.get("fail_op")
                or u.get("errno") != c.get("errno")
                or not str(u.get("fail_path", "")).endswith(spec["fail_path_suffix"])
                or not str(c.get("fail_path", "")).endswith(spec["fail_path_suffix"])
                or (is_int(u.get("main_size")) and is_int(size_tol) and abs(u["main_size"] - ms) > size_tol)
                or (is_int(u.get("wal_size")) and is_int(size_tol) and abs(u["wal_size"] - ws) > size_tol)
            ):
                errors.append(f"R6-04 paired copy-obs vs uninstrumented ROW_E mismatch on {cid}")

    # 10. Substantive before/after file observations & causal order
    for cid in exp_outcomes:
        fmap_ts = files_by_case.get(cid, {})
        if "before" not in fmap_ts:
            errors.append(f"missing before files on {cid}")
            continue
        after_labels = [lb for lb in ("after", "after-live", "after-rejection") if lb in fmap_ts]
        if not after_labels:
            errors.append(f"missing after files on {cid}")
        elif fmap_ts["before"] > min(fmap_ts[lb] for lb in after_labels):
            errors.append(f"causal order violation: before files after after-files on {cid}")

    return {
        "ok": not errors,
        "commands_verified": len(execs),
        "cells_verified": len(cell_outcomes),
        "denials_verified": len(cell_denials),
        "parity_verified": len(parity_outcomes),
        "ordinary_snapshots_verified": sum(len(v) for v in ord_snaps.values()),
        "parity_snapshots_verified": sum(len(v) for v in par_snaps.values()),
        "total_snapshots_verified": total_snaps,
        "total_helpers_verified": total_helpers,
        "helper_registrations_verified": len(reg_by_key),
        "copy_obs_verified": len(cell_copy_obs),
        "errors": errors,
    }


def main() -> int:
    if len(sys.argv) != 5:
        sys.stderr.write("usage: reconcile.py <cases.json> <matrix.json> <evidence_dir> <outer_dir>\n")
        return 2
    res = reconcile(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    sys.stdout.write(json.dumps(res, indent=2) + "\n")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
