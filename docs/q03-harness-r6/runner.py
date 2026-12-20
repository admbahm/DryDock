#!/usr/bin/env python3
"""Dormant Q03 R6 execution runner (Gate B static proposal only; R5-01, R5-02, R5-03).

- Pre-launch verification of ALL approved binary SHA-256s before any subprocess.
- Requires 3 distinct independently capped non-host filesystems (serial_recalibration removed; R5-01).
- Validates host reserve (>= 2 GiB) and authenticated fixture-sizes.json provenance before Row E (R5-01).
- Registers cleanup eligibility ONLY in in-memory owned_resources after successful current-run calibration (R5-02).
- Separate bounded try/except for cleanup and manifest sealing; cleanup errors never overwrite an earlier FAIL (R5-02).
- Records full effective env in executions.jsonl.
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
from typing import Dict, Any, List

import checks


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def group_absent(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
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


def run_matrix(approval_path: Path) -> int:
    approval = json.loads(approval_path.read_text())
    if not approval.get("execution_authorized", False):
        sys.stderr.write("STOP: execution_authorized is false\n")
        return 2
    if approval.get("serial_recalibration", False):
        sys.stderr.write("R5-01 STOP: serial_recalibration is prohibited in Q03 R6\n")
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

    matrix = json.loads(Path(approval["matrix_path"]).read_text())
    approved_bins = approval["approved_binary_sha256"]
    (evidence_dir / "approval.json").write_text(json.dumps(approval, sort_keys=True, indent=2) + "\n")

    exec_ledger = evidence_dir / "executions.jsonl"
    proc_ledger = evidence_dir / "processes.jsonl"
    groups: List[int] = []
    stage_mounts: List[Path] = []
    owned_resources: List[Path] = []
    first_stop: Dict[str, Any] = {}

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
                (evidence_dir / "STOP.json").write_text(json.dumps(first_stop, indent=2) + "\n")
                break

            # R5-01 / R5-02: validate fixture-sizes.json provenance, host reserve, 3 distinct non-host mounts, and register in-memory owned_resources.
            if cmd_spec.get("isolated_tmpdir_child") and not calibrated:
                sizes_path = Path(approval["fixture_sizes_path"])
                sizes = checks.validate_fixture_sizes(json.loads(sizes_path.read_text()))
                measured_main = sizes["measured_main_size"]
                measured_wal = sizes["measured_wal_size"]
                (evidence_dir / "fixture-sizes.json").write_text(json.dumps(sizes, sort_keys=True, indent=2) + "\n")

                host_paths = [fixtures_dir, evidence_dir]
                host_reserve = checks.check_host_reserve(host_paths)
                cap_root = Path(approval["capped_scratch_mount"])
                stage_mounts = [
                    cap_root / s
                    for s in ("stage1_scratch_mkdir", "stage2_partial_main_copy", "stage3_partial_wal_copy")
                ]
                cap_check = checks.verify_three_distinct_mounts(stage_mounts, host_paths=host_paths)

                cal_records = []
                for st_name, st_mount in zip(
                    ("stage1_scratch_mkdir", "stage2_partial_main_copy", "stage3_partial_wal_copy"),
                    stage_mounts,
                ):
                    rec = checks.calibrate_stage_dir(
                        st_mount,
                        st_name,
                        attempt_id=attempt_id,
                        measured_main_size=measured_main,
                        measured_wal_size=measured_wal,
                        host_paths=host_paths,
                    )
                    # R5-02: register cleanup eligibility ONLY after successful current-run ownership establishment.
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
                "TMPDIR": str(fixtures_dir),
            }
            if cmd_spec.get("isolated_tmpdir_child"):
                env["DD_Q03_CAP_TMPDIR"] = str(approval["capped_scratch_mount"])

            start_utc = datetime.now(timezone.utc).isoformat()
            t0 = time.monotonic()
            proc = subprocess.Popen(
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
                for sig in (signal.SIGTERM, signal.SIGKILL):
                    try:
                        os.killpg(pgid, sig)
                    except ProcessLookupError:
                        break
                    except OSError as exc:
                        cleanup_errors.append(str(exc))
                    if sig == signal.SIGTERM:
                        time.sleep(1.0)
                out, _ = proc.communicate()

            elapsed_ns = int((time.monotonic() - t0) * 1e9)
            log_path = evidence_dir / f"{cid}.log"
            log_path.write_bytes(out)
            after_sha = sha256_file(bin_path)
            gone = group_absent(pgid)
            if not gone:
                cleanup_errors.append(f"process group {pgid} survived")
            hash_ok = (before_sha == expected_sha) and (after_sha == expected_sha)
            log_text = out.decode("utf-8", errors="replace")
            verdict = classify_verdict(log_text, proc.returncode, interrupted, gone, hash_ok)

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
                }
                (evidence_dir / "STOP.json").write_text(json.dumps(first_stop, indent=2) + "\n")
                break
    except Exception as exc:
        if not first_stop:
            first_stop = {"id": "RUNNER_EXCEPTION", "verdict": "INCONCLUSIVE", "error": str(exc)}
            (evidence_dir / "STOP.json").write_text(json.dumps(first_stop, indent=2) + "\n")
    finally:
        # R5-02: separate bounded try/except for cleanup so exceptions never bypass sealing or overwrite an earlier FAIL.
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

        surviving_groups = [g for g in groups if not group_absent(g)]
        if surviving_groups:
            clean_errs.append(f"surviving groups: {surviving_groups}")

        try:
            cleanup_rec = {
                "completed": not clean_errs,
                "errors": clean_errs,
                "fixtures_absent": not fixtures_dir.exists(),
                "owned_resources": [str(p) for p in owned_resources],
                "removed_scratch": scratch_res.get("removed", []),
                "scratch_absent": bool(scratch_res.get("scratch_absent", False)),
                "scratch_remaining": scratch_res.get("remaining", []),
                "unresolved_ownership": scratch_res.get("unresolved_ownership", []),
                "groups": groups,
                "surviving_groups": surviving_groups,
            }
            (evidence_dir / "cleanup.json").write_text(json.dumps(cleanup_rec, sort_keys=True, indent=2) + "\n")
            if clean_errs and not first_stop:
                first_stop = {"id": "CLEANUP", "verdict": "INCONCLUSIVE", "errors": clean_errs}
                (evidence_dir / "STOP.json").write_text(json.dumps(first_stop, indent=2) + "\n")
        except Exception as exc:
            sys.stderr.write(f"cleanup record write error: {exc}\n")

        try:
            seal = seal_directory(evidence_dir)
            sys.stdout.write(f"q03 {seal}\n")
        except Exception as exc:
            sys.stderr.write(f"seal error: {exc}\n")

    return 1 if first_stop else 0


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] != "run":
        sys.stderr.write("usage: runner.py run <approval.json>\n")
        return 2
    return run_matrix(Path(sys.argv[2]))


if __name__ == "__main__":
    raise SystemExit(main())
