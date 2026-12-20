#!/usr/bin/env python3
"""Dormant Q03 R5 strict type-safe independent mechanical reconciler (R4-01..R4-07).

- Strict runtime type validation on all JSON fields (never crashes with TypeError on None/null).
- Rejects unknown trace event kinds and unexpected cell IDs (R4-07).
- Verifies exact argv[0], full argv, full effective env, all 10 governed file metadata fields (R4-07).
- Tightened SHM attribution (size >= 32768, mode == "0600", valid 64-hex SHA-256, control stability)
  and matched control helper accounting (R4-02).
- Full copy-obs reconciliation cross-checked against uninstrumented ROW_E exhaustion (R4-03).
"""
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Dict, Any, List, Set

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
VOLATILE_COLS = {"applied_at", "authorized_at", "admitted_at", "created_at", "updated_at"}
ALLOWED_KINDS = {
    "cell-result", "snapshot", "barrier", "helper-wait", "checkpoint",
    "generation", "wal-residency", "shm-attribution", "exhaustion",
    "copy-obs", "files", "denial",
}
GOVERNED_FILE_KEYS = ("exists", "type", "dev", "ino", "links", "mode", "size", "mtime_ns")


def is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_manifest(evidence_dir: Path) -> List[str]:
    errors: List[str] = []
    manifest = evidence_dir / "manifest.sha256"
    if not manifest.exists():
        return ["missing manifest.sha256"]
    entries: Dict[str, str] = {}
    for line in manifest.read_text().splitlines():
        if not line.strip():
            continue
        digest, rel = line.split("  ", 1)
        if rel in entries:
            errors.append(f"duplicate manifest entry: {rel}")
        entries[rel] = digest
    actual = sorted(
        str(p.relative_to(evidence_dir))
        for p in evidence_dir.rglob("*")
        if p.is_file() and p.name != "manifest.sha256"
    )
    if sorted(entries.keys()) != actual:
        errors.append("manifest membership mismatch")
    for rel, h in entries.items():
        p = evidence_dir / rel
        if not p.exists() or sha256_file(p) != h:
            errors.append(f"manifest digest mismatch: {rel}")
    return errors


def verify_outer_launch(outer_dir: Path) -> List[str]:
    errors: List[str] = []
    for name in ("q03-launch.json", "q03-exit.json", "q03.out", "q03.err"):
        if not (outer_dir / name).exists():
            errors.append(f"missing outer record: {name}")
    if errors:
        return errors
    ex = json.loads((outer_dir / "q03-exit.json").read_text())
    if ex.get("exit") != 0 or ex.get("interrupted") or not ex.get("group_absent") or ex.get("cleanup_errors"):
        errors.append(f"outer exit failed/interrupted/surviving group: {ex}")
    if sha256_file(outer_dir / "q03.out") != ex.get("stdout") or sha256_file(outer_dir / "q03.err") != ex.get("stderr"):
        errors.append("outer stdout/stderr digest mismatch")
    if (outer_dir / "q03.err").stat().st_size != 0:
        errors.append("outer stderr non-empty")
    return errors


def is_substantive_files_map(fmap: Any) -> bool:
    """R4-07: require all 5 canonical keys, all 10 governed metadata attributes on existing files, and 64-hex SHA-256 on regular files."""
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
    """R4-02: strict paired-control raw SHM attribution (size >= 32768, mode == 0600, valid digest, control stability)."""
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
    errors: List[str] = []

    if matrix.get("commands") != ob.get("commands"):
        errors.append("matrix.json commands do not match cases.json obligations")
    if matrix.get("candidate") != cases.get("candidate"):
        errors.append("matrix.json candidate mismatch")
    if matrix.get("binaries", {}).get("instrumented", {}).get("open_go_sha256") != cases.get("instrumentation", {}).get("patched_sha256"):
        errors.append("matrix.json instrumented open.go hash mismatch")

    errors.extend(verify_manifest(evidence_dir))
    errors.extend(verify_outer_launch(outer_dir))
    if (evidence_dir / "STOP.json").exists():
        errors.append("STOP.json present: stopped qualification attempt")

    for req_name in ("approval.json", "before-removal.json", "cleanup.json", "calibration.json", "fixture-sizes.json", "executions.jsonl", "processes.jsonl"):
        if not (evidence_dir / req_name).exists():
            errors.append(f"missing required evidence file: {req_name}")
    if errors:
        return {"ok": False, "errors": errors}

    approval = json.loads((evidence_dir / "approval.json").read_text())
    approved_bins = approval.get("approved_binary_sha256", {})
    if not approved_bins.get("uninstrumented") or not approved_bins.get("instrumented"):
        errors.append("missing approved_binary_sha256 entries")
    elif approved_bins["uninstrumented"] == approved_bins["instrumented"]:
        errors.append("uninstrumented and instrumented binary hashes must be distinct")

    before_rem = json.loads((evidence_dir / "before-removal.json").read_text())
    for k in ("uninstrumented", "instrumented"):
        if before_rem.get(k, {}).get("sha256") != approved_bins.get(k):
            errors.append(f"before-removal.json digest mismatch for {k}")

    cleanup = json.loads((evidence_dir / "cleanup.json").read_text())
    if (
        not cleanup.get("completed")
        or cleanup.get("errors")
        or not cleanup.get("fixtures_absent")
        or cleanup.get("scratch_absent") is not True
        or cleanup.get("scratch_remaining")
        or cleanup.get("surviving_groups")
    ):
        errors.append(f"cleanup verification failed: {cleanup}")

    # 1. Exact per-command argv[0], full argv, full effective env, binary, mode, order (10 commands)
    execs = [json.loads(l) for l in (evidence_dir / "executions.jsonl").read_text().splitlines() if l.strip()]
    procs = [json.loads(l) for l in (evidence_dir / "processes.jsonl").read_text().splitlines() if l.strip()]
    expected_cmds = matrix["commands"]
    if len(execs) != len(expected_cmds) or len(procs) != len(expected_cmds):
        errors.append(f"command/process count mismatch: execs={len(execs)} procs={len(procs)} expected={len(expected_cmds)}")

    reg_passes: Set[str] = set()
    timeout_flag = f"-test.timeout={matrix['deadlines_sec']['go_test_internal']}s"
    for e, p, spec in zip(execs, procs, expected_cmds):
        cid = spec["id"]
        if e.get("id") != cid or p.get("id") != cid or e.get("pid") != p.get("pid") or e.get("pgid") != p.get("pgid"):
            errors.append(f"exec/proc identity mismatch on {cid}")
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
                "TMPDIR": str(approval.get("fixtures_dir", "")),
            }
            if spec.get("isolated_tmpdir_child"):
                req_env["DD_Q03_CAP_TMPDIR"] = str(approval.get("capped_scratch_mount", ""))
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

    # 2. Parse all trace-*.jsonl files with strict type guards (R4-01, R4-07)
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
            obj = json.loads(l)
            if not isinstance(obj, dict):
                errors.append(f"non-object trace line in {tf.name}")
                continue
            events.append(obj)
    if not events:
        errors.append("zero trace events recorded")
        return {"ok": False, "errors": errors}

    required_tables = set(cases["tables"])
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
    files_by_case: Dict[str, Dict[str, int]] = {}
    cell_result_ts: Dict[str, int] = {}
    barrier_ts: Dict[str, int] = {}

    for ev in events:
        kind = ev.get("kind")
        if kind not in ALLOWED_KINDS:
            errors.append(f"R4-07 unexpected trace kind: {kind!r}")
            continue
        d = ev.get("data")
        if not isinstance(d, dict):
            errors.append(f"R4-01 non-dict data payload for kind={kind}")
            continue
        cmd_id = ev.get("cmd_id", "")
        ts = ev.get("elapsed_ns")
        if not is_int(ts) or ts < 0:
            errors.append(f"R4-01 invalid elapsed_ns on kind={kind}: {ts!r}")
            continue
        cid = d.get("case")
        if not isinstance(cid, str) or not cid:
            errors.append(f"R4-01 missing/non-string case on kind={kind}")
            continue

        if kind == "cell-result":
            out_v = d.get("outcome")
            if not isinstance(out_v, str):
                errors.append(f"R4-01 non-string outcome on {cid}")
            elif cmd_id == "ROW_A_PARITY":
                parity_outcomes.setdefault(cid, []).append(out_v)
            elif cmd_id != "ROW_E_COPY_OBS":
                cell_outcomes.setdefault(cid, []).append(out_v)
                cell_result_ts[cid] = ts
        elif kind == "snapshot":
            tbls = d.get("tables")
            if not isinstance(tbls, dict) or set(tbls.keys()) != required_tables:
                errors.append(f"incomplete/malformed 11-table snapshot on {cid}")
                continue
            for tname, td in tbls.items():
                if not isinstance(td, dict) or not isinstance(td.get("columns"), list) or not isinstance(td.get("rows"), list):
                    errors.append(f"R4-01 null/non-list columns or rows on {cid}/{tname}")
            if d.get("integrity") != [["ok"]]:
                errors.append(f"integrity_check failed on {cid}")
            if not isinstance(d.get("foreign_keys"), list) or len(d["foreign_keys"]) != 0:
                errors.append(f"R4-01/integrity foreign_keys non-empty or non-list on {cid}")
            if cmd_id == "ROW_A_PARITY":
                par_snaps.setdefault(cid, []).append(tbls)
            else:
                ord_snaps.setdefault(cid, []).append(tbls)
        elif kind == "barrier":
            hk = d.get("hook")
            if not isinstance(hk, str):
                errors.append(f"R4-01 non-string hook on {cid}")
            else:
                cell_barriers.setdefault(cid, []).append(hk)
                barrier_ts[cid] = ts
        elif kind == "helper-wait":
            role = d.get("role")
            if not isinstance(role, str) or d.get("exit") != 0 or d.get("gone") is not True or d.get("err") != "":
                errors.append(f"helper-wait failed/malformed on {cid}: {d}")
            if role == "row_e_copy_obs":
                copy_obs_helpers.setdefault(cid, []).append(d)
            elif role == "row_d_ctrl_owner_hold":
                ctrl_helpers.setdefault(cid, []).append(d)
            else:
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
                    errors.append(f"R4-01 non-string generation on {cid}")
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
                    errors.append(f"R4-02 SHM raw verification failed on {cid}: {shm_errs}")
        elif kind == "exhaustion":
            cell_exhaustion.setdefault(cid, []).append(d)
        elif kind == "copy-obs":
            cell_copy_obs.setdefault(cid, []).append(d)
        elif kind == "files":
            if d.get("phase") not in ("live", "quiescent"):
                errors.append(f"invalid files phase on {cid}")
            elif not is_substantive_files_map(d.get("files")):
                errors.append(f"non-substantive files map on {cid}/{d.get('label')}")
            elif cmd_id not in ("ROW_A_PARITY", "ROW_E_COPY_OBS"):
                lb = d.get("label")
                if isinstance(lb, str):
                    files_by_case.setdefault(cid, {})[lb] = ts

    # 3. Exact per-cell expected outcome & multiplicity == 1
    exp_outcomes = ob["per_cell_expected_outcome"]
    if set(cell_outcomes.keys()) != set(exp_outcomes.keys()):
        errors.append(f"cell set mismatch: missing={len(set(exp_outcomes) - set(cell_outcomes))} extra={len(set(cell_outcomes) - set(exp_outcomes))}")
    for cid, want_out in exp_outcomes.items():
        if cell_outcomes.get(cid) != [want_out]:
            errors.append(f"cell outcome/multiplicity error on {cid}")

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

    # 6. Per-cell barriers & causal ordering
    if set(cell_barriers.keys()) != set(ob["per_cell_barriers"].keys()):
        errors.append("per-cell barrier set mismatch")
    for cid, want_hook in ob["per_cell_barriers"].items():
        if cell_barriers.get(cid) != [want_hook]:
            errors.append(f"barrier identity/multiplicity mismatch on {cid}")
        elif barrier_ts.get(cid, 1 << 60) > cell_result_ts.get(cid, -1):
            errors.append(f"causal order violation: barrier after cell-result on {cid}")

    # 7. Per-cell helpers (24 standard + 18 Option B + 2 control = 44)
    if set(cell_helpers.keys()) != set(ob["per_cell_helpers"].keys()):
        errors.append("per-cell helper set mismatch")
    for cid, want_role in ob["per_cell_helpers"].items():
        hlist = cell_helpers.get(cid, [])
        if len(hlist) != 1 or hlist[0].get("role") != want_role:
            errors.append(f"helper role/multiplicity mismatch on {cid}")
    if set(copy_obs_helpers.keys()) != set(ob["per_cell_copy_obs"].keys()):
        errors.append("copy-obs helper set mismatch")
    if set(ctrl_helpers.keys()) != set(ob["per_cell_ctrl_helpers"].keys()):
        errors.append("R4-02 control helper set mismatch")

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

    # 9. Uninstrumented Row E exhaustion (18) + Option B copy-obs (18) cross-checked (R4-01, R4-03)
    for cid, spec in ob["per_cell_exhaustion"].items():
        elist = cell_exhaustion.get(cid, [])
        if len(elist) != 1:
            errors.append(f"exhaustion multiplicity error on {cid}")
            continue
        d = elist[0]
        if d.get("stage") != spec["stage"] or d.get("errno") not in ("ENOSPC", "EDQUOT"):
            errors.append(f"exhaustion stage/errno mismatch on {cid}")
        if d.get("fail_op") != spec["fail_op"] or not str(d.get("fail_path", "")).endswith(spec["fail_path_suffix"]):
            errors.append(f"exhaustion fail_op/path mismatch on {cid}")
        if d.get("device_isolated") is not True or d.get("scratch_clean") is not True:
            errors.append(f"exhaustion isolation/cleanup failed on {cid}")

    for cid, spec in ob["per_cell_copy_obs"].items():
        clist = cell_copy_obs.get(cid, [])
        if len(clist) != 1:
            errors.append(f"R4-03 copy-obs multiplicity error on {cid}")
            continue
        c = clist[0]
        evts = c.get("copy_events")
        # R4-01: reject None/null or non-list copy_events cleanly (no TypeError!)
        if not isinstance(evts, list):
            errors.append(f"R4-01 copy_events is not a JSON array on {cid}: {type(evts).__name__}")
            continue
        ms, ws = c.get("main_size"), c.get("wal_size")
        if not is_int(ms) or not is_int(ws) or ms < 262144:
            errors.append(f"R4-03 invalid main_size/wal_size on {cid}")
            continue
        if not isinstance(c.get("source_path"), str) or not c["source_path"] or not isinstance(c.get("err"), str) or not c["err"]:
            errors.append(f"R4-03 missing source_path or returned err on {cid}")
        if c.get("stage") != spec["stage"] or c.get("errno") not in ("ENOSPC", "EDQUOT"):
            errors.append(f"R4-03 copy-obs stage/errno mismatch on {cid}")
        if c.get("fail_op") != spec["fail_op"] or not str(c.get("fail_path", "")).endswith(spec["fail_path_suffix"]):
            errors.append(f"R4-03 copy-obs fail_op/path mismatch on {cid}")
        if c.get("device_isolated") is not True or c.get("scratch_clean") is not True:
            errors.append(f"R4-03 copy-obs isolation/cleanup failed on {cid}")

        st = spec["stage"]
        if st == "stage1_scratch_mkdir":
            if len(evts) != 0 or c.get("fail_op") != "mkdir":
                errors.append(f"R4-03 Stage 1 expected [] copy_events & mkdir on {cid}")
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
                errors.append(f"R4-03 Stage 2 partial main-copy invalid on {cid}: {evts}")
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
                errors.append(f"R4-03 Stage 3 full main + partial WAL copy invalid on {cid}: {evts}")

        # R4-03: cross-check copy-obs against matching uninstrumented ROW_E exhaustion control.
        uninst_list = cell_exhaustion.get(cid, [])
        if len(uninst_list) == 1:
            u = uninst_list[0]
            if u.get("stage") != c.get("stage") or u.get("fail_op") != c.get("fail_op") or u.get("errno") != c.get("errno"):
                errors.append(f"R4-03 copy-obs vs uninstrumented ROW_E mismatch on {cid}")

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
        "parity_verified": len(parity_outcomes),
        "ordinary_snapshots_verified": sum(len(v) for v in ord_snaps.values()),
        "parity_snapshots_verified": sum(len(v) for v in par_snaps.values()),
        "total_snapshots_verified": total_snaps,
        "core_helpers_verified": sum(len(v) for v in cell_helpers.values()) + sum(len(v) for v in copy_obs_helpers.values()),
        "ctrl_helpers_verified": sum(len(v) for v in ctrl_helpers.values()),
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
