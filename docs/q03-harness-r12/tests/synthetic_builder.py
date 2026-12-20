"""Synthetic evidence dataset builder for Q03 R7 isolated Python unit tests (Category G).

SYNTHETIC ONLY — never used as qualification evidence.
Independently constructs a complete 10-command, 173-cell, 102-denial, 44-helper,
46-snapshot, 30-barrier, 6-checkpoint, 9-wal-residency, 20-shm-attribution,
18-exhaustion, 18-copy-obs synthetic dataset in a disposable temp directory,
then supports isolated single-obligation mutations for negative reconciliation tests.
"""
import hashlib
import json
from pathlib import Path
from typing import Dict, Any, List, Tuple

R7_DIR = Path(__file__).resolve().parent.parent
CASES_PATH = R7_DIR / "cases.json"
MATRIX_PATH = R7_DIR / "matrix.json"
SYNTH_HEX_A = "a" * 64
SYNTH_HEX_B = "b" * 64
SYNTH_HEX_FILE = "c" * 64


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def make_substantive_files_map(shm_size: int = 32768, shm_sha: str = SYNTH_HEX_FILE) -> Dict[str, Any]:
    return {
        "main": {"exists": True, "type": "regular", "dev": 100, "ino": 1, "links": 1, "mode": "0600", "size": 327680, "mtime_ns": 1000, "sha256": SYNTH_HEX_FILE},
        "main-wal": {"exists": True, "type": "regular", "dev": 100, "ino": 2, "links": 1, "mode": "0600", "size": 327680, "mtime_ns": 1000, "sha256": SYNTH_HEX_FILE},
        "main-shm": {"exists": True, "type": "regular", "dev": 100, "ino": 3, "links": 1, "mode": "0600", "size": shm_size, "mtime_ns": 1000, "sha256": shm_sha},
        "main-journal": {"exists": False, "type": "absent", "dev": 0, "ino": 0, "links": 0, "mode": "", "size": 0, "mtime_ns": 0},
        "main.owner.lock": {"exists": False, "type": "absent", "dev": 0, "ino": 0, "links": 0, "mode": "", "size": 0, "mtime_ns": 0},
    }


def make_tables_snapshot(table_names: List[str]) -> Dict[str, Any]:
    return {t: {"columns": ["id", "val"], "rows": [["1", "synthetic"]]} for t in table_names}


def reseal_evidence_dir(evidence_dir: Path, outer_dir: Path) -> str:
    entries = []
    for p in sorted(evidence_dir.rglob("*")):
        if p.is_file() and p.name != "manifest.sha256":
            entries.append(f"{sha256_file(p)}  {p.relative_to(evidence_dir)}")
    mf = evidence_dir / "manifest.sha256"
    mf.write_text("\n".join(entries) + "\n")
    mf_sha = sha256_file(mf)
    out_bytes = f"q03 {mf_sha}\n".encode("utf-8")
    err_bytes = b""
    (outer_dir / "q03.out").write_bytes(out_bytes)
    (outer_dir / "q03.err").write_bytes(err_bytes)
    (outer_dir / "q03-launch.json").write_text(json.dumps({"argv": ["synthetic"], "pid": 9000, "pgid": 9000, "start": "2026-12-20T00:00:00Z"}) + "\n")
    (outer_dir / "q03-exit.json").write_text(
        json.dumps(
            {
                "wrapper_pid": 8999,
                "child_pid": 9000,
                "child_pgid": 9000,
                "exit": 0,
                "interrupted": False,
                "group_absent": True,
                "cleanup_errors": [],
                "external_evidence_check": {
                    "ok": True,
                    "runner_exit": 0,
                    "actual_manifest_sha256": mf_sha,
                    "reported_manifest_sha256": mf_sha,
                    "errors": [],
                },
                "elapsed": 1.0,
                "end": "2026-12-20T00:00:01Z",
                "stdout": sha256_bytes(out_bytes),
                "stderr": sha256_bytes(err_bytes),
            },
            indent=2,
        )
        + "\n"
    )
    return mf_sha


def build_valid_synthetic_dataset(tmp_root: Path) -> Tuple[Path, Path]:
    """Create a complete, internally consistent, clearly synthetic Q03 R7 evidence packet."""
    cases = json.loads(CASES_PATH.read_text())
    matrix = json.loads(MATRIX_PATH.read_text())
    ob = cases["obligations"]
    policy = ob["calibration_policy"]

    ev_dir = tmp_root / "synthetic-evidence"
    outer_dir = tmp_root / "synthetic-outer"
    fix_dir = tmp_root / "synthetic-fixtures"
    cap_dir = tmp_root / "synthetic-cap"
    ev_dir.mkdir(parents=True)
    outer_dir.mkdir(parents=True)

    meas_main = 327680
    meas_wal = 327680
    block_size = 4096
    tol = 8192

    approval = {
        "execution_authorized": True,
        "attempt_id": "synthetic-unit-test-only",
        "evidence_dir": str(ev_dir),
        "fixtures_dir": str(fix_dir),
        "capped_scratch_mount": str(cap_dir),
        "matrix_path": str(MATRIX_PATH),
        "fixture_sizes_path": str(ev_dir / "fixture-sizes.json"),
        "binaries": {
            "uninstrumented": "/synthetic/storage.uninstrumented.test",
            "instrumented": "/synthetic/storage.instrumented.test",
        },
        "approved_binary_sha256": {
            "uninstrumented": SYNTH_HEX_A,
            "instrumented": SYNTH_HEX_B,
        },
    }
    (ev_dir / "approval.json").write_text(json.dumps(approval, sort_keys=True, indent=2) + "\n")
    (ev_dir / "before-removal.json").write_text(
        json.dumps(
            {
                "uninstrumented": {"path": approval["binaries"]["uninstrumented"], "sha256": SYNTH_HEX_A},
                "instrumented": {"path": approval["binaries"]["instrumented"], "sha256": SYNTH_HEX_B},
            },
            sort_keys=True,
            indent=2,
        )
        + "\n"
    )

    sizes = {
        "measured_main_size": meas_main,
        "measured_wal_size": meas_wal,
        "block_size": block_size,
        "tolerance_bytes": tol,
        "measurement_policy": policy["approved_measurement_policy"],
        "fixture_recipe": policy["approved_fixture_recipe"],
        "measured_utc": "2026-12-20T00:00:00Z",
        "source_sha256": policy["approved_measurement_source_sha256"],
    }
    (ev_dir / "fixture-sizes.json").write_text(json.dumps(sizes, sort_keys=True, indent=2) + "\n")

    cal = {
        "host_reserve": {
            "min_free_bytes": policy["min_host_free_bytes"],
            "paths": [
                {"path": str(fix_dir), "dev": 10, "avail_bytes": policy["min_host_free_bytes"] + 1024, "frsize": 4096, "min_free_bytes": policy["min_host_free_bytes"]},
                {"path": str(ev_dir), "dev": 10, "avail_bytes": policy["min_host_free_bytes"] + 1024, "frsize": 4096, "min_free_bytes": policy["min_host_free_bytes"]},
            ],
        },
        "stage_isolation": {
            "distinct_devices": True,
            "stage_devs": [201, 202, 203],
            "mounts": [
                {"cap_path": str(cap_dir / "stage1_scratch_mkdir"), "cap_dev": 201, "total_bytes": 8388608, "frsize": 4096, "bsize": 4096},
                {"cap_path": str(cap_dir / "stage2_partial_main_copy"), "cap_dev": 202, "total_bytes": 8388608, "frsize": 4096, "bsize": 4096},
                {"cap_path": str(cap_dir / "stage3_partial_wal_copy"), "cap_dev": 203, "total_bytes": 8388608, "frsize": 4096, "bsize": 4096},
            ],
        },
        "stages": [
            {
                "stage": "stage1_scratch_mkdir",
                "cap_dev": 201,
                "f_frsize": block_size,
                "f_bsize": 4096,
                "allocation_block_size": block_size,
                "preferred_io_size": 4096,
                "measured_main_size": meas_main,
                "measured_wal_size": meas_wal,
                "block_size": block_size,
                "avail_before": 8000000,
                "avail_after": 0,
                "bound_min": 0,
                "bound_max": block_size,
                "stage1_mkdir_errno": "ENOSPC",
            },
            {
                "stage": "stage2_partial_main_copy",
                "cap_dev": 202,
                "f_frsize": block_size,
                "f_bsize": 4096,
                "allocation_block_size": block_size,
                "preferred_io_size": 4096,
                "measured_main_size": meas_main,
                "measured_wal_size": meas_wal,
                "block_size": block_size,
                "avail_before": 8000000,
                "avail_after": meas_main // 2,
                "bound_min": block_size,
                "bound_max": meas_main - block_size,
                "stage1_mkdir_errno": "",
            },
            {
                "stage": "stage3_partial_wal_copy",
                "cap_dev": 203,
                "f_frsize": block_size,
                "f_bsize": 4096,
                "allocation_block_size": block_size,
                "preferred_io_size": 4096,
                "measured_main_size": meas_main,
                "measured_wal_size": meas_wal,
                "block_size": block_size,
                "avail_before": 8000000,
                "avail_after": meas_main + (meas_wal // 2),
                "bound_min": meas_main + block_size,
                "bound_max": meas_main + meas_wal - block_size,
                "stage1_mkdir_errno": "",
            },
        ],
        "owned_resources": [str(cap_dir / "stage1_scratch_mkdir/q03-filler.bin")],
    }
    (ev_dir / "calibration.json").write_text(json.dumps(cal, sort_keys=True, indent=2) + "\n")

    cleanup = {
        "completed": True,
        "errors": [],
        "preservation_errors": [],
        "fixtures_absent": True,
        "owned_resources": cal["owned_resources"],
        "removed_scratch": cal["owned_resources"],
        "scratch_absent": True,
        "scratch_remaining": [],
        "unresolved_ownership": [],
        "partial_calibration_remaining": [],
        "groups": [1000 + i for i in range(len(matrix["commands"]))],
        "surviving_groups": [],
        "helper_groups": [2000 + i for i in range(44)],
        "surviving_helper_groups": [],
        "helper_accounting_errors": [],
    }
    (ev_dir / "cleanup.json").write_text(json.dumps(cleanup, sort_keys=True, indent=2) + "\n")

    timeout_flag = f"-test.timeout={matrix['deadlines_sec']['go_test_internal']}s"
    cmd_pids: Dict[str, int] = {}
    exec_lines = []
    proc_lines = []
    for i, spec in enumerate(matrix["commands"]):
        cid = spec["id"]
        pid = 1000 + i
        cmd_pids[cid] = pid
        if cid == "REG1":
            log_text = "\n".join(f"--- PASS: {t} (0.01s)" for t in ob["required_regression_tests"][:5]) + "\nPASS\n"
        elif cid == "REG2":
            log_text = f"--- PASS: {ob['required_regression_tests'][5]} (0.01s)\nPASS\n"
        else:
            log_text = f"=== RUN {cid}\nPASS\n"
        log_p = ev_dir / f"{cid}.log"
        log_p.write_text(log_text)
        env = {
            "PATH": "/usr/bin:/bin",
            "TZ": "UTC",
            "LC_ALL": "C",
            "DD_Q03_FIXTURES": str(fix_dir),
            "DD_Q03_TRACE": str(ev_dir),
            "DD_Q03_CMD_ID": cid,
            "DD_Q03_HELPER_GROUPS": str(ev_dir / "helper-groups.jsonl"),
            "TMPDIR": str(fix_dir),
        }
        if spec.get("isolated_tmpdir_child"):
            env["DD_Q03_CAP_TMPDIR"] = str(cap_dir)
            env["DD_Q03_MEASURED_MAIN"] = str(meas_main)
            env["DD_Q03_MEASURED_WAL"] = str(meas_wal)
            env["DD_Q03_SIZE_TOLERANCE"] = str(tol)
        exp_sha = approval["approved_binary_sha256"][spec["binary"]]
        exec_rec = {
            "id": cid,
            "binary": spec["binary"],
            "instrumented": bool(spec["instrumented"]),
            "hooks_nil": bool(spec["hooks_nil"]),
            "argv": [approval["binaries"][spec["binary"]], "-test.v", "-test.failfast", "-test.parallel=1", "-test.count=1", timeout_flag, f"-test.run={spec['run']}"],
            "env": env,
            "expected_binary": exp_sha,
            "before": exp_sha,
            "after": exp_sha,
            "exit": 0,
            "interrupted": False,
            "gone": True,
            "cleanup_errors": [],
            "verdict": "PASS",
            "pid": pid,
            "pgid": pid,
            "start": "2026-12-20T00:00:00Z",
            "end": "2026-12-20T00:00:01Z",
            "elapsed_ns": 1000,
            "sha256": sha256_file(log_p),
        }
        proc_rec = {"id": cid, "pid": pid, "pgid": pid, "exit": 0, "interrupted": False, "gone": True, "cleanup_errors": []}
        exec_lines.append(json.dumps(exec_rec, sort_keys=True))
        proc_lines.append(json.dumps(proc_rec, sort_keys=True))
    (ev_dir / "executions.jsonl").write_text("\n".join(exec_lines) + "\n")
    (ev_dir / "processes.jsonl").write_text("\n".join(proc_lines) + "\n")

    # Emit complete synthetic trace events AND complete helper-groups.jsonl (R7-01: 44 helpers)
    trace_events: List[Dict[str, Any]] = []
    helper_group_regs: List[Dict[str, Any]] = []
    ts_counter = [100]
    helper_pid_counter = [2000]

    def emit(cmd_id: str, kind: str, data: Dict[str, Any], pid_override: int = 0) -> None:
        ts_counter[0] += 10
        trace_events.append({
            "utc": "2026-12-20T00:00:00Z",
            "elapsed_ns": ts_counter[0],
            "pid": pid_override or cmd_pids[cmd_id],
            "cmd_id": cmd_id,
            "kind": kind,
            "data": data,
        })

    def register_helper(cmd_id: str, case_id: str, role: str) -> int:
        hpid = helper_pid_counter[0]
        helper_pid_counter[0] += 1
        helper_group_regs.append({
            "cmd_id": cmd_id,
            "case": case_id,
            "role": role,
            "pid": hpid,
            "pgid": hpid,
        })
        return hpid

    fmap = make_substantive_files_map()
    tbls = make_tables_snapshot(cases["tables"])

    for cid, want_out in ob["per_cell_expected_outcome"].items():
        cmd_id = ob["per_cell_cmd_id"][cid]
        emit(cmd_id, "files", {"case": cid, "label": "before", "phase": "quiescent", "files": fmap})
        if cid in ob["per_cell_barriers"]:
            emit(cmd_id, "barrier", {"case": cid, "hook": ob["per_cell_barriers"][cid]})
        if cid in ob["per_cell_helpers"]:
            role = ob["per_cell_helpers"][cid]
            hpid = register_helper(cmd_id, cid, role)
            emit(cmd_id, "helper-wait", {"case": cid, "role": role, "pid": hpid, "exit": 0, "gone": True, "err": ""})
        if cid in ob["per_cell_ctrl_helpers"]:
            role = ob["per_cell_ctrl_helpers"][cid]
            hpid = register_helper(cmd_id, cid, role)
            emit(cmd_id, "helper-wait", {"case": cid, "role": role, "pid": hpid, "exit": 0, "gone": True, "err": ""})
        if cid in ob["per_cell_denials"]:
            sub = ob["per_cell_denials"][cid]
            emit(cmd_id, "denial", {"case": cid, "err": f"synthetic error: {sub}", "expected_substr": sub})
        if cid in ob["required_checkpoint_ids"]:
            emit(cmd_id, "checkpoint", {"case": cid, "mode": "TRUNCATE", "busy": 0, "log": 4, "checkpointed": 4})
        if cid in ob["per_cell_wal_residency"]:
            ws = ob["per_cell_wal_residency"][cid]
            emit(cmd_id, "wal-residency", {
                "case": cid,
                "main_schema_ver": ws["main_schema_ver"],
                "wal_schema_ver": ws["wal_schema_ver"],
                "main_only_gen": '{"gen":"a"}',
                "wal_gen": '{"gen":"b"}',
                "wal_bytes": meas_wal,
            })
        if cid in ob["per_cell_permitted_generations"]:
            emit(cmd_id, "generation", {"case": cid, "observed": ob["per_cell_permitted_generations"][cid][0]})
        if cid in ob["required_shm_attribution_ids"]:
            emit(cmd_id, "shm-attribution", {"case": cid, "exam_before": fmap, "exam_after": fmap, "ctrl_before": fmap, "ctrl_after": fmap})
        if cid in ob["per_cell_exhaustion"]:
            espec = ob["per_cell_exhaustion"][cid]
            emit("ROW_E", "exhaustion", {
                "case": cid,
                "stage": espec["stage"],
                "api": espec["api"],
                "source_path": f"/synthetic/{cid}/e.db",
                "errno": "ENOSPC",
                "fail_op": espec["fail_op"],
                "fail_path": f"/cap/drydock-schema-1{espec['fail_path_suffix']}",
                "device_isolated": True,
                "scratch_clean": True,
                "main_size": meas_main,
                "wal_size": meas_wal,
                "avail_before_open": 1024,
                "avail_after_open": 1024,
                "err": "no space left on device",
            })
        if cid in ob["required_ordinary_snapshot_ids"]:
            emit(cmd_id, "snapshot", {"case": cid, "tables": tbls, "integrity": [["ok"]], "foreign_keys": []})
        emit(cmd_id, "files", {"case": cid, "label": "after", "phase": "quiescent", "files": fmap})
        emit(cmd_id, "cell-result", {"case": cid, "outcome": want_out})

    # Parity command ROW_A_PARITY (15 cells, 9 snapshots)
    for cid in ob["required_parity_cell_ids"]:
        emit("ROW_A_PARITY", "files", {"case": cid, "label": "before", "phase": "quiescent", "files": fmap})
        if cid in ob["required_parity_snapshot_ids"]:
            emit("ROW_A_PARITY", "snapshot", {"case": cid, "tables": tbls, "integrity": [["ok"]], "foreign_keys": []})
        emit("ROW_A_PARITY", "cell-result", {"case": cid, "outcome": ob["per_cell_expected_outcome"][cid]})

    # Option B ROW_E_COPY_OBS (18 copy-obs + 18 helpers)
    for cid, cspec in ob["per_cell_copy_obs"].items():
        hpid = register_helper("ROW_E_COPY_OBS", cid, "row_e_copy_obs")
        st = cspec["stage"]
        if st == "stage1_scratch_mkdir":
            cevts = []
        elif st == "stage2_partial_main_copy":
            cevts = [{"suffix": "", "copied": meas_main // 2, "err": "no space left on device"}]
        else:
            cevts = [
                {"suffix": "", "copied": meas_main, "err": ""},
                {"suffix": "-wal", "copied": meas_wal // 2, "err": "no space left on device"},
            ]
        emit("ROW_E_COPY_OBS", "helper-wait", {"case": cid, "role": "row_e_copy_obs", "pid": hpid, "exit": 0, "gone": True, "err": ""})
        emit("ROW_E_COPY_OBS", "copy-obs", {
            "case": cid,
            "stage": st,
            "api": cspec["api"],
            "source_path": f"/synthetic/{cid}/e-obs.db",
            "errno": "ENOSPC",
            "fail_op": cspec["fail_op"],
            "fail_path": f"/cap/drydock-schema-2{cspec['fail_path_suffix']}",
            "err": "no space left on device",
            "device_isolated": True,
            "scratch_clean": True,
            "main_size": meas_main,
            "wal_size": meas_wal,
            "copy_events": cevts,
        }, pid_override=hpid)

    (ev_dir / "helper-groups.jsonl").write_text("\n".join(json.dumps(r, sort_keys=True) for r in helper_group_regs) + "\n")
    (ev_dir / "trace-synthetic.jsonl").write_text("\n".join(json.dumps(e, sort_keys=True) for e in trace_events) + "\n")
    reseal_evidence_dir(ev_dir, outer_dir)
    return ev_dir, outer_dir
