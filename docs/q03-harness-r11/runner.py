#!/usr/bin/env python3
"""Dormant Q03 R7 execution runner (Gate B proposal + isolated unit-test target; R6-02, R6-03, R6-05).

- Validates fixture-sizes.json provenance, host reserve (>= 2 GiB), and 3 distinct non-host devices (R6-02).
- Supplies verified DD_Q03_MEASURED_MAIN / DD_Q03_MEASURED_WAL / DD_Q03_SIZE_TOLERANCE to Row E commands (R6-02).
- Tracks every independently grouped helper via DD_Q03_HELPER_GROUPS and verifies absence of all outer & helper PGIDs (R6-05).
- Records partial calibration cleanup accounting on calibration failure (R6-05).
- Mandatory evidence-preservation failures (STOP.json, cleanup.json, manifest.sha256 seal or readback) NEVER return exit 0 (R6-03).
"""
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable

import checks


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def group_absent(pgid: int, killpg_fn: Callable[[int, int], None] = os.killpg) -> bool:
    try:
        killpg_fn(pgid, 0)
        return False
    except ProcessLookupError:
        return True
    except PermissionError:
        return False


def seal_directory(evidence_dir: Path) -> str:
    entries = []
    for p in sorted(evidence_dir.rglob("*")):
        if p.is_file() and p.name != "manifest.sha256":
            rel = str(p.relative_to(evidence_dir))
            entries.append(f"{sha256_file(p)}  {rel}")
    manifest = evidence_dir / "manifest.sha256"
    manifest.write_text("\n".join(entries) + "\n")
    # R6-03: independent readback verification of manifest.sha256 immediately after sealing.
    errs = checks.verify_directory_manifest(evidence_dir, "manifest.sha256")
    if errs:
        raise RuntimeError(f"R6-03 manifest readback verification failed: {errs}")
    return sha256_file(manifest)


def classify_verdict(log_text: str, exit_code: int, interrupted: bool, gone: bool, hash_ok: bool) -> str:
    verdicts = re.findall(r"Q03_VERDICT=(FAIL|INCONCLUSIVE)", log_text)
    if "FAIL" in verdicts:
        return "FAIL"
    if "INCONCLUSIVE" in verdicts:
        return "INCONCLUSIVE"
    if re.search(r"(panic:|DATA RACE)", log_text):
        return "FAIL"
    if interrupted or not gone or not hash_ok or exit_code != 0:
        return "INCONCLUSIVE"
    return "PASS"


def read_helper_groups(helper_groups_path: Path) -> Dict[str, Any]:
    """R6-05/R7-01/R7-03: parse helper-groups.jsonl; validate mandatory fields (cmd_id, case, role, pid, pgid == pid)."""
    records: List[Dict[str, Any]] = []
    pgids: List[int] = []
    errors: List[str] = []
    if not helper_groups_path.exists():
        return {"records": records, "pgids": pgids, "errors": errors}
    try:
        raw_lines = helper_groups_path.read_text().splitlines()
    except OSError as exc:
        return {"records": records, "pgids": pgids, "errors": [f"read helper-groups.jsonl: {exc}"]}
    for lineno, line in enumerate(raw_lines, 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"helper-groups.jsonl line {lineno}: invalid JSON: {exc}")
            continue
        if not isinstance(obj, dict):
            errors.append(f"helper-groups.jsonl line {lineno}: non-object record")
            continue
        cmd_id = obj.get("cmd_id")
        case_id = obj.get("case")
        role = obj.get("role")
        pid = obj.get("pid")
        pgid = obj.get("pgid")
        if (
            not isinstance(cmd_id, str) or not cmd_id
            or not isinstance(case_id, str) or not case_id
            or not isinstance(role, str) or not role
            or not checks.is_int(pid) or pid <= 0
            or not checks.is_int(pgid) or pgid <= 0
            or pgid != pid
        ):
            errors.append(f"helper-groups.jsonl line {lineno}: missing/invalid mandatory field(s): {obj!r}")
            continue
        records.append(obj)
        if pgid not in pgids:
            pgids.append(pgid)
    return {"records": records, "pgids": pgids, "errors": errors}


TOP_TEST_RE = re.compile(r"^\^(Test[A-Za-z0-9_]+)\$$")


def expected_top_level_test(run_pattern: str) -> str:
    """R8-01: extract the exact anchored top-level Go test name from cmd_spec['run']."""
    if not isinstance(run_pattern, str):
        raise ValueError(f"R8-01 invalid run pattern type: {type(run_pattern).__name__}")
    m = TOP_TEST_RE.match(run_pattern.strip())
    if not m:
        raise ValueError(f"R8-01 run pattern must be an anchored top-level ^TestName$ selector: {run_pattern!r}")
    return m.group(1)


def derive_command_obligations(cases_obj: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """R8-01/R8-02: derive per-command helper obligations and required regression selections from cases.json."""
    per_cmd_helpers: Dict[str, List[Dict[str, str]]] = {}
    reg_tests: List[str] = []
    if not isinstance(cases_obj, dict) or not isinstance(cases_obj.get("obligations"), dict):
        return {"per_cmd_helpers": per_cmd_helpers, "required_regression_tests": reg_tests}
    ob = cases_obj["obligations"]
    per_cell_cmd = ob.get("per_cell_cmd_id", {})
    for cid, role in ob.get("per_cell_helpers", {}).items():
        cmd_id = per_cell_cmd.get(cid)
        if cmd_id:
            per_cmd_helpers.setdefault(cmd_id, []).append({"case": cid, "role": role})
    for cid, role in ob.get("per_cell_ctrl_helpers", {}).items():
        cmd_id = per_cell_cmd.get(cid)
        if cmd_id:
            per_cmd_helpers.setdefault(cmd_id, []).append({"case": cid, "role": role})
    for cid in ob.get("per_cell_copy_obs", {}):
        per_cmd_helpers.setdefault("ROW_E_COPY_OBS", []).append({"case": cid, "role": "row_e_copy_obs"})
    if isinstance(ob.get("required_regression_tests"), list):
        reg_tests = [str(x) for x in ob["required_regression_tests"]]
    return {"per_cmd_helpers": per_cmd_helpers, "required_regression_tests": reg_tests}


def evaluate_command_evidence(
    cid: str,
    cmd_spec: Dict[str, Any],
    log_text: str,
    exit_code: int,
    interrupted: bool,
    gone: bool,
    hash_ok: bool,
    cleanup_errors: List[str],
    helper_groups_path: Path,
    evidence_dir: Path,
    expected_helper_specs: Optional[List[Dict[str, str]]] = None,
    required_selections: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """R7-03/R8-01/R8-02: immediate command-level verdict evaluation before dispatching the next command."""
    reasons: List[str] = []
    base = classify_verdict(log_text, exit_code, interrupted, gone, hash_ok)
    if base == "FAIL":
        return {"verdict": "FAIL", "reasons": ["substantive FAIL/panic/data-race marker in command log"]}
    if base == "INCONCLUSIVE":
        reasons.append(f"command base verdict INCONCLUSIVE (exit={exit_code} interrupted={interrupted} gone={gone} hash_ok={hash_ok})")
        return {"verdict": "INCONCLUSIVE", "reasons": reasons}

    # R8-01: exact selected top-level test identity & required selections
    if not log_text.strip():
        reasons.append(f"R8-01 empty required command log on {cid}")
    if re.search(r"(^|\s)--- SKIP:|^\s*SKIP\b", log_text, re.M):
        reasons.append(f"R8-01 skipped required test or subtest detected in {cid}.log")
    if "testing: warning: no tests to run" in log_text:
        reasons.append(f"R8-01 no tests executed in {cid}.log")

    try:
        want_top = expected_top_level_test(cmd_spec.get("run", ""))
    except ValueError as exc:
        reasons.append(str(exc))
        want_top = ""

    if want_top:
        # Require exact unindented top-level --- PASS: <want_top> (
        top_pat = re.compile(rf"^--- PASS:\s+{re.escape(want_top)}\s+\(", re.M)
        if not top_pat.search(log_text):
            reasons.append(f"R8-01 required top-level test {want_top!r} did not pass in {cid}.log")
        if required_selections:
            for sel in required_selections:
                if sel == want_top or sel.startswith(want_top + "/"):
                    sel_pat = re.compile(rf"^\s*--- PASS:\s+{re.escape(sel)}\s+\(", re.M)
                    if not sel_pat.search(log_text):
                        reasons.append(f"R8-01 required regression selection {sel!r} missing in {cid}.log")

    if cleanup_errors:
        reasons.append(f"R8-02 unresolved command cleanup/survival errors on {cid}: {cleanup_errors}")

    # R8-02: immediate per-command helper registration & completion identity reconciliation
    hg = read_helper_groups(helper_groups_path)
    if hg["errors"]:
        reasons.append(f"R8-02 malformed helper-groups.jsonl during {cid}: {hg['errors']}")

    cmd_regs = [r for r in hg["records"] if r.get("cmd_id") == cid]
    specs = expected_helper_specs if expected_helper_specs is not None else cmd_spec.get("expected_helper_specs")
    exp_helpers = len(specs) if specs is not None else int(cmd_spec.get("expected_helpers", 0))
    want_keys = {(str(s["case"]), str(s["role"])) for s in specs} if specs is not None else None

    reg_by_key: Dict[tuple, Dict[str, Any]] = {}
    for r in cmd_regs:
        k = (r["case"], r["role"])
        if k in reg_by_key:
            reasons.append(f"R8-02 duplicate helper registration for {cid}/{k}")
        else:
            reg_by_key[k] = r

    # Collect & validate helper-wait completions for this command from trace-*.jsonl
    cmd_waits: List[Dict[str, Any]] = []
    wait_by_key: Dict[tuple, Dict[str, Any]] = {}
    for tf in sorted(evidence_dir.glob("trace-*.jsonl")):
        for lineno, line in enumerate(tf.read_text().splitlines(), 1):
            if not line.strip():
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                reasons.append(f"R8-02 malformed JSON in {tf.name} line {lineno} during {cid}")
                continue
            if not isinstance(ev, dict) or ev.get("kind") != "helper-wait" or ev.get("cmd_id") != cid:
                continue
            d = ev.get("data")
            if (
                not isinstance(d, dict)
                or not isinstance(d.get("case"), str) or not d["case"]
                or not isinstance(d.get("role"), str) or not d["role"]
                or not checks.is_int(d.get("pid")) or d["pid"] <= 0
                or d.get("exit") != 0
                or d.get("gone") is not True
                or d.get("err") != ""
            ):
                reasons.append(f"R8-02 malformed or failed helper-wait record on {cid} in {tf.name}:{lineno}: {d!r}")
                continue
            cmd_waits.append(d)
            wk = (d["case"], d["role"])
            if wk in wait_by_key:
                reasons.append(f"R8-02 duplicate helper-wait completion for {cid}/{wk}")
            else:
                wait_by_key[wk] = d

    if exp_helpers > 0:
        if not helper_groups_path.exists() or len(cmd_regs) != exp_helpers:
            reasons.append(f"R8-02 helper registration count mismatch on {cid}: got {len(cmd_regs)}, want {exp_helpers}")
        if len(cmd_waits) != exp_helpers:
            reasons.append(f"R8-02 helper-wait completion count mismatch on {cid}: got {len(cmd_waits)}, want {exp_helpers}")
        if want_keys is not None:
            if set(reg_by_key.keys()) != want_keys:
                reasons.append(
                    f"R8-02 helper registration identity mismatch on {cid}: missing={sorted(want_keys - set(reg_by_key))} extra={sorted(set(reg_by_key) - want_keys)}"
                )
            if set(wait_by_key.keys()) != want_keys:
                reasons.append(
                    f"R8-02 helper-wait completion identity mismatch on {cid}: missing={sorted(want_keys - set(wait_by_key))} extra={sorted(set(wait_by_key) - want_keys)}"
                )
        # 1:1 registration <-> completion key & PID agreement
        if set(reg_by_key.keys()) != set(wait_by_key.keys()):
            reasons.append(
                f"R8-02 registration vs completion key mismatch on {cid}: reg_only={sorted(set(reg_by_key) - set(wait_by_key))} wait_only={sorted(set(wait_by_key) - set(reg_by_key))}"
            )
        for k in sorted(set(reg_by_key.keys()) & set(wait_by_key.keys())):
            if reg_by_key[k]["pid"] != wait_by_key[k]["pid"]:
                reasons.append(
                    f"R8-02 registration vs completion PID mismatch on {cid}/{k}: reg_pid={reg_by_key[k]['pid']} wait_pid={wait_by_key[k]['pid']}"
                )
    else:
        if len(cmd_regs) > 0:
            reasons.append(f"R8-02 unexpected helper registration(s) on non-helper command {cid}: count={len(cmd_regs)}")
        if len(cmd_waits) > 0:
            reasons.append(f"R8-02 unexpected helper-wait completion(s) on non-helper command {cid}: count={len(cmd_waits)}")

    if reasons:
        return {"verdict": "INCONCLUSIVE", "reasons": reasons}
    return {"verdict": "PASS", "reasons": []}


def terminate_group(
    pgid: int,
    killpg_fn: Callable[[int, int], None] = os.killpg,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> List[str]:
    errs: List[str] = []
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            killpg_fn(pgid, sig)
        except ProcessLookupError:
            break
        except OSError as exc:
            errs.append(f"pgid {pgid} sig {sig}: {exc}")
        if sig == signal.SIGTERM:
            sleep_fn(1.0)
    return errs


def run_matrix(
    approval_path: Path,
    *,
    popen_fn: Callable[..., Any] = subprocess.Popen,
    killpg_fn: Callable[[int, int], None] = os.killpg,
    sleep_fn: Callable[[float], None] = time.sleep,
    stat_fn: Callable[[Any], Any] = os.stat,
    statvfs_fn: Callable[[Any], Any] = os.statvfs,
    stage1_probe_fn: Optional[Callable[[Path], None]] = None,
    seal_fn: Callable[[Path], str] = seal_directory,
    write_cleanup_fn: Optional[Callable[[Path, Dict[str, Any]], None]] = None,
    write_stop_fn: Optional[Callable[[Path, Dict[str, Any]], None]] = None,
) -> int:
    approval = json.loads(approval_path.read_text())
    if not approval.get("execution_authorized", False):
        sys.stderr.write("STOP: execution_authorized is false\n")
        return 2
    if approval.get("serial_recalibration", False):
        sys.stderr.write("R5-01 STOP: serial_recalibration is prohibited in Q03 R9\n")
        return 2

    attempt_id = str(approval.get("attempt_id", "")).strip()
    if not attempt_id:
        sys.stderr.write("STOP: missing attempt_id\n")
        return 2

    evidence_dir = Path(approval["evidence_dir"])
    if evidence_dir.exists() and any(evidence_dir.iterdir()):
        sys.stderr.write(f"HB-06 refusal: evidence_dir {evidence_dir} already exists and is non-empty\n")
        return 2
    evidence_dir.mkdir(parents=True, exist_ok=True)
    fixtures_dir = Path(approval["fixtures_dir"])
    if fixtures_dir.exists() and any(fixtures_dir.iterdir()):
        sys.stderr.write(f"HB-06 refusal: fixtures_dir {fixtures_dir} already exists and is non-empty\n")
        return 2
    fixtures_dir.mkdir(parents=True, exist_ok=True)

    matrix_path = Path(approval["matrix_path"])
    matrix = json.loads(matrix_path.read_text())
    cases_path = Path(approval["cases_path"]) if approval.get("cases_path") else (matrix_path.parent / "cases.json")
    cases_obj = json.loads(cases_path.read_text()) if cases_path.exists() else None
    cmd_obligations = derive_command_obligations(cases_obj)
    policy = matrix.get("calibration_policy", {})
    approved_bins = approval["approved_binary_sha256"]
    (evidence_dir / "approval.json").write_text(json.dumps(approval, sort_keys=True, indent=2) + "\n")

    exec_ledger = evidence_dir / "executions.jsonl"
    proc_ledger = evidence_dir / "processes.jsonl"
    helper_groups_path = evidence_dir / "helper-groups.jsonl"
    groups: List[int] = []
    stage_mounts: List[Path] = []
    owned_resources: List[Path] = []
    partial_calibration_remaining: List[str] = []
    preservation_errors: List[str] = []
    first_stop: Dict[str, Any] = {}
    measured_sizes: Optional[Dict[str, Any]] = None

    def _write_stop(stop_obj: Dict[str, Any]) -> None:
        stop_p = evidence_dir / "STOP.json"
        try:
            if write_stop_fn is not None:
                write_stop_fn(stop_p, stop_obj)
            else:
                stop_p.write_text(json.dumps(stop_obj, sort_keys=True, indent=2) + "\n")
        except Exception as exc:
            preservation_errors.append(f"write STOP.json failed: {exc}")

    try:
        if approved_bins.get("uninstrumented") == approved_bins.get("instrumented"):
            raise ValueError("uninstrumented and instrumented binary hashes must be distinct")
        for bk in ("uninstrumented", "instrumented"):
            bp = Path(approval["binaries"][bk])
            actual = sha256_file(bp)
            if actual != approved_bins[bk]:
                raise ValueError(f"pre-launch binary hash mismatch for {bk}: got {actual}, want {approved_bins[bk]}")

        calibrated = False
        for cmd_spec in matrix["commands"]:
            cid = cmd_spec["id"]
            bin_key = cmd_spec["binary"]
            bin_path = Path(approval["binaries"][bin_key])
            expected_sha = approved_bins[bin_key]
            before_sha = sha256_file(bin_path)
            if before_sha != expected_sha:
                first_stop = {"id": cid, "verdict": "INCONCLUSIVE", "reason": "pre-command binary digest mismatch"}
                _write_stop(first_stop)
                break

            # R6-02 / R6-05: validate fixture-sizes.json provenance, host reserve, 3 distinct non-host mounts.
            if cmd_spec.get("isolated_tmpdir_child") and not calibrated:
                sizes_path = Path(approval["fixture_sizes_path"])
                measured_sizes = checks.validate_fixture_sizes(
                    json.loads(sizes_path.read_text()),
                    policy=policy,
                )
                measured_main = measured_sizes["measured_main_size"]
                measured_wal = measured_sizes["measured_wal_size"]
                (evidence_dir / "fixture-sizes.json").write_text(
                    json.dumps(measured_sizes, sort_keys=True, indent=2) + "\n"
                )

                host_paths = [fixtures_dir, evidence_dir]
                host_reserve = checks.check_host_reserve(
                    host_paths,
                    min_free_bytes=int(policy.get("min_host_free_bytes", 2147483648)),
                    stat_fn=stat_fn,
                    statvfs_fn=statvfs_fn,
                )
                cap_root = Path(approval["capped_scratch_mount"])
                stage_mounts = [
                    cap_root / s
                    for s in ("stage1_scratch_mkdir", "stage2_partial_main_copy", "stage3_partial_wal_copy")
                ]
                cap_check = checks.verify_three_distinct_mounts(
                    stage_mounts,
                    host_paths=host_paths,
                    max_cap_bytes=int(policy.get("max_cap_bytes", 16777216)),
                    stat_fn=stat_fn,
                    statvfs_fn=statvfs_fn,
                )

                cal_records = []
                for st_name, st_mount in zip(
                    ("stage1_scratch_mkdir", "stage2_partial_main_copy", "stage3_partial_wal_copy"),
                    stage_mounts,
                ):
                    try:
                        rec = checks.calibrate_stage_dir(
                            st_mount,
                            st_name,
                            attempt_id=attempt_id,
                            measured_main_size=measured_main,
                            measured_wal_size=measured_wal,
                            host_paths=host_paths,
                            max_cap_bytes=int(policy.get("max_cap_bytes", 16777216)),
                            stat_fn=stat_fn,
                            statvfs_fn=statvfs_fn,
                            stage1_probe_fn=stage1_probe_fn,
                        )
                    except checks.CalibrationError as cal_exc:
                        partial_calibration_remaining.extend(cal_exc.remaining_paths)
                        raise
                    for p_str in rec["created_paths"]:
                        owned_resources.append(Path(p_str))
                    cal_records.append(rec)

                (evidence_dir / "calibration.json").write_text(
                    json.dumps(
                        {
                            "host_reserve": host_reserve,
                            "stage_isolation": cap_check,
                            "stages": cal_records,
                            "owned_resources": [str(p) for p in owned_resources],
                        },
                        sort_keys=True,
                        indent=2,
                    )
                    + "\n"
                )
                calibrated = True

            argv = [
                str(bin_path),
                "-test.v",
                "-test.failfast",
                "-test.parallel=1",
                "-test.count=1",
                f"-test.timeout={matrix['deadlines_sec']['go_test_internal']}s",
                f"-test.run={cmd_spec['run']}",
            ]
            env = {
                "PATH": "/usr/bin:/bin",
                "TZ": "UTC",
                "LC_ALL": "C",
                "DD_Q03_FIXTURES": str(fixtures_dir),
                "DD_Q03_TRACE": str(evidence_dir),
                "DD_Q03_CMD_ID": cid,
                "DD_Q03_HELPER_GROUPS": str(helper_groups_path),
                "TMPDIR": str(fixtures_dir),
            }
            if cmd_spec.get("isolated_tmpdir_child") and measured_sizes is not None:
                env["DD_Q03_CAP_TMPDIR"] = str(approval["capped_scratch_mount"])
                env["DD_Q03_MEASURED_MAIN"] = str(measured_sizes["measured_main_size"])
                env["DD_Q03_MEASURED_WAL"] = str(measured_sizes["measured_wal_size"])
                env["DD_Q03_SIZE_TOLERANCE"] = str(measured_sizes["tolerance_bytes"])

            start_utc = datetime.now(timezone.utc).isoformat()
            t0 = time.monotonic()
            proc = popen_fn(
                argv,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env=env,
                start_new_session=True,
            )
            pgid = proc.pid
            groups.append(pgid)
            interrupted = False
            cleanup_errors: List[str] = []
            try:
                out, _ = proc.communicate(timeout=matrix["deadlines_sec"]["outer_command"])
            except subprocess.TimeoutExpired:
                interrupted = True
                cleanup_errors.extend(terminate_group(pgid, killpg_fn=killpg_fn, sleep_fn=sleep_fn))
                # R6-05: also terminate any independently grouped helpers registered during this command.
                hg = read_helper_groups(helper_groups_path)
                cleanup_errors.extend(hg["errors"])
                for rec in hg["records"]:
                    if rec.get("cmd_id") == cid:
                        cleanup_errors.extend(
                            terminate_group(rec["pgid"], killpg_fn=killpg_fn, sleep_fn=sleep_fn)
                        )
                out, _ = proc.communicate()

            elapsed_ns = int((time.monotonic() - t0) * 1e9)
            log_path = evidence_dir / f"{cid}.log"
            log_path.write_bytes(out)
            after_sha = sha256_file(bin_path)
            gone = group_absent(pgid, killpg_fn=killpg_fn)
            if not gone:
                cleanup_errors.append(f"process group {pgid} survived")
            # R6-05: verify absence of any helper groups registered for this command.
            hg_after = read_helper_groups(helper_groups_path)
            cleanup_errors.extend(hg_after["errors"])
            surviving_cmd_helpers = [
                rec["pgid"]
                for rec in hg_after["records"]
                if rec.get("cmd_id") == cid and not group_absent(rec["pgid"], killpg_fn=killpg_fn)
            ]
            if surviving_cmd_helpers:
                gone = False
                cleanup_errors.append(f"helper process groups survived on {cid}: {surviving_cmd_helpers}")

            hash_ok = (before_sha == expected_sha) and (after_sha == expected_sha)
            log_text = out.decode("utf-8", errors="replace")
            exp_specs = cmd_obligations["per_cmd_helpers"].get(cid)
            if exp_specs is None:
                exp_specs = cmd_spec.get("expected_helper_specs")
            eval_res = evaluate_command_evidence(
                cid, cmd_spec, log_text, proc.returncode, interrupted, gone, hash_ok,
                cleanup_errors, helper_groups_path, evidence_dir,
                expected_helper_specs=exp_specs,
                required_selections=cmd_obligations["required_regression_tests"],
            )
            verdict = eval_res["verdict"]
            eval_reasons = eval_res["reasons"]

            exec_rec = {
                "id": cid,
                "binary": bin_key,
                "instrumented": bool(cmd_spec.get("instrumented", False)),
                "hooks_nil": bool(cmd_spec.get("hooks_nil", False)),
                "argv": argv,
                "env": dict(env),
                "expected_binary": expected_sha,
                "before": before_sha,
                "after": after_sha,
                "exit": proc.returncode,
                "interrupted": interrupted,
                "gone": gone,
                "cleanup_errors": cleanup_errors,
                "verdict": verdict,
                "pid": proc.pid,
                "pgid": pgid,
                "start": start_utc,
                "end": datetime.now(timezone.utc).isoformat(),
                "elapsed_ns": elapsed_ns,
                "sha256": sha256_file(log_path),
            }
            proc_rec = {
                "id": cid,
                "pid": proc.pid,
                "pgid": pgid,
                "exit": proc.returncode,
                "interrupted": interrupted,
                "gone": gone,
                "cleanup_errors": cleanup_errors,
            }
            with exec_ledger.open("a") as f:
                f.write(json.dumps(exec_rec, sort_keys=True) + "\n")
            with proc_ledger.open("a") as f:
                f.write(json.dumps(proc_rec, sort_keys=True) + "\n")

            if verdict != "PASS":
                first_stop = {
                    "id": cid,
                    "verdict": verdict,
                    "exit": proc.returncode,
                    "interrupted": interrupted,
                    "gone": gone,
                    "hash_ok": hash_ok,
                    "cleanup_errors": cleanup_errors,
                    "reasons": eval_reasons,
                }
                _write_stop(first_stop)
                break
    except Exception as exc:
        if not first_stop:
            first_stop = {"id": "RUNNER_EXCEPTION", "verdict": "INCONCLUSIVE", "error": str(exc)}
            _write_stop(first_stop)
    finally:
        clean_errs: List[str] = []
        scratch_res: Dict[str, Any] = {
            "scratch_absent": False,
            "removed": [],
            "remaining": [],
            "unresolved_ownership": [],
            "errors": [],
        }
        try:
            before_removal = {
                k: {"path": approval["binaries"][k], "sha256": sha256_file(Path(approval["binaries"][k]))}
                for k in ("uninstrumented", "instrumented")
                if Path(approval["binaries"][k]).exists()
            }
            (evidence_dir / "before-removal.json").write_text(json.dumps(before_removal, sort_keys=True, indent=2) + "\n")
        except Exception as exc:
            clean_errs.append(f"before-removal: {exc}")

        try:
            if fixtures_dir.exists():
                shutil.rmtree(fixtures_dir)
        except Exception as exc:
            clean_errs.append(f"fixtures_dir: {exc}")

        try:
            scratch_res = checks.cleanup_and_verify_scratch(stage_mounts, owned_resources)
            clean_errs.extend(scratch_res["errors"])
            if not scratch_res["scratch_absent"]:
                clean_errs.append(f"remaining scratch entries: {scratch_res['remaining']}")
        except Exception as exc:
            clean_errs.append(f"scratch_cleanup: {exc}")

        if partial_calibration_remaining:
            clean_errs.append(f"partial calibration remaining paths: {partial_calibration_remaining}")

        # R6-05: check absence of BOTH outer command groups AND all registered helper groups.
        surviving_groups = [g for g in groups if not group_absent(g, killpg_fn=killpg_fn)]
        if surviving_groups:
            clean_errs.append(f"surviving groups: {surviving_groups}")

        hg_final = read_helper_groups(helper_groups_path)
        helper_accounting_errors = list(hg_final["errors"])
        helper_groups = list(hg_final["pgids"])
        surviving_helper_groups = [g for g in helper_groups if not group_absent(g, killpg_fn=killpg_fn)]
        if helper_accounting_errors:
            clean_errs.extend(helper_accounting_errors)
        if surviving_helper_groups:
            clean_errs.append(f"surviving helper groups: {surviving_helper_groups}")

        if clean_errs and not first_stop:
            first_stop = {"id": "CLEANUP", "verdict": "INCONCLUSIVE", "errors": clean_errs}
            _write_stop(first_stop)

        cleanup_rec = {
            "completed": (not clean_errs and not preservation_errors),
            "errors": clean_errs,
            "preservation_errors": list(preservation_errors),
            "fixtures_absent": not fixtures_dir.exists(),
            "owned_resources": [str(p) for p in owned_resources],
            "removed_scratch": scratch_res.get("removed", []),
            "scratch_absent": bool(scratch_res.get("scratch_absent", False)),
            "scratch_remaining": scratch_res.get("remaining", []),
            "unresolved_ownership": scratch_res.get("unresolved_ownership", []),
            "partial_calibration_remaining": partial_calibration_remaining,
            "groups": groups,
            "surviving_groups": surviving_groups,
            "helper_groups": helper_groups,
            "surviving_helper_groups": surviving_helper_groups,
            "helper_accounting_errors": helper_accounting_errors,
        }
        try:
            cleanup_path = evidence_dir / "cleanup.json"
            if write_cleanup_fn is not None:
                write_cleanup_fn(cleanup_path, cleanup_rec)
            else:
                cleanup_path.write_text(json.dumps(cleanup_rec, sort_keys=True, indent=2) + "\n")
        except Exception as exc:
            # R6-03: mandatory cleanup.json write failure must never allow exit 0; preserve earlier FAIL.
            preservation_errors.append(f"write cleanup.json failed: {exc}")
            if not first_stop:
                first_stop = {"id": "EVIDENCE_PRESERVATION", "verdict": "INCONCLUSIVE", "errors": list(preservation_errors)}
                _write_stop(first_stop)

        try:
            seal = seal_fn(evidence_dir)
            sys.stdout.write(f"q03 {seal}\n")
        except Exception as exc:
            # R6-03: mandatory manifest.sha256 seal/readback failure must never allow exit 0; preserve earlier FAIL.
            preservation_errors.append(f"manifest seal/readback failed: {exc}")
            if not first_stop:
                first_stop = {"id": "EVIDENCE_PRESERVATION", "verdict": "INCONCLUSIVE", "errors": list(preservation_errors)}
                _write_stop(first_stop)
            sys.stderr.write(f"seal error: {exc}\n")

    return 1 if (first_stop or preservation_errors) else 0


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] != "run":
        sys.stderr.write("usage: runner.py run <approval.json>\n")
        return 2
    return run_matrix(Path(sys.argv[2]))


if __name__ == "__main__":
    raise SystemExit(main())
