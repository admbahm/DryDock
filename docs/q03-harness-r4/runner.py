#!/usr/bin/env python3
"""Dormant Q03 R4 execution runner (Gate B static proposal only).

- Pre-launch verification of ALL approved binary SHA-256s before any subprocess (R3-06).
- Bound calibration to actual measured fixture sizes with attempt-owned markers (R3-06).
- Bounded exception handling across calibration, launch, trace/log writes, and cleanup (R3-07).
- Structured Q03_VERDICT=FAIL|INCONCLUSIVE classification; preserves earlier direct FAIL (R2-05, R3-07).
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
    first_stop: Dict[str, Any] = {}

    try:
        # R3-06: verify ALL approved executable SHA-256s BEFORE launching any process.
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

            # R3-06: calibrate once using actual measured fixture sizes (no unverified defaults).
            if cmd_spec.get("isolated_tmpdir_child") and not calibrated:
                cap_root = Path(approval["capped_scratch_mount"])
                measured_main = int(approval["row_e_measured_main_size"])
                measured_wal = int(approval["row_e_measured_wal_size"])
                cal_records = []
                for st_name in ("stage1_scratch_mkdir", "stage2_partial_main_copy", "stage3_partial_wal_copy"):
                    st_mount = cap_root / st_name
                    stage_mounts.append(st_mount)
                    cal_records.append(
                        checks.calibrate_stage_dir(
                            st_mount,
                            st_name,
                            attempt_id=attempt_id,
                            measured_main_size=measured_main,
                            measured_wal_size=measured_wal,
                            host_paths=[fixtures_dir, evidence_dir],
                        )
                    )
                (evidence_dir / "calibration.json").write_text(json.dumps(cal_records, indent=2) + "\n")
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
                "env": {"TZ": env["TZ"], "LC_ALL": env["LC_ALL"], "DD_Q03_CMD_ID": env["DD_Q03_CMD_ID"]},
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
        # R3-07: bounded exceptional cleanup & partial evidence preservation.
        clean_errs: List[str] = []
        try:
            before_removal = {
                k: {"path": approval["binaries"][k], "sha256": sha256_file(Path(approval["binaries"][k]))}
                for k in ("uninstrumented", "instrumented")
                if Path(approval["binaries"][k]).exists()
            }
            (evidence_dir / "before-removal.json").write_text(json.dumps(before_removal, sort_keys=True, indent=2) + "\n")
        except OSError as exc:
            clean_errs.append(f"before-removal: {exc}")

        try:
            if fixtures_dir.exists():
                shutil.rmtree(fixtures_dir)
        except OSError as exc:
            clean_errs.append(f"fixtures_dir: {exc}")

        scratch_res = checks.cleanup_and_verify_scratch(stage_mounts, attempt_id)
        clean_errs.extend(scratch_res["errors"])
        if not scratch_res["scratch_absent"]:
            clean_errs.append(f"remaining scratch entries: {scratch_res['remaining']}")

        surviving_groups = [g for g in groups if not group_absent(g)]
        if surviving_groups:
            clean_errs.append(f"surviving groups: {surviving_groups}")

        cleanup_rec = {
            "completed": not clean_errs,
            "errors": clean_errs,
            "fixtures_absent": not fixtures_dir.exists(),
            "scratch_absent": scratch_res["scratch_absent"],
            "scratch_remaining": scratch_res["remaining"],
            "groups": groups,
            "surviving_groups": surviving_groups,
        }
        (evidence_dir / "cleanup.json").write_text(json.dumps(cleanup_rec, sort_keys=True, indent=2) + "\n")

        # Preserve earlier direct FAIL over later cleanup uncertainty.
        if clean_errs and not first_stop:
            first_stop = {"id": "CLEANUP", "verdict": "INCONCLUSIVE", "errors": clean_errs}
            (evidence_dir / "STOP.json").write_text(json.dumps(first_stop, indent=2) + "\n")

        seal = seal_directory(evidence_dir)
        sys.stdout.write(f"q03 {seal}\n")

    return 1 if first_stop else 0


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] != "run":
        sys.stderr.write("usage: runner.py run <approval.json>\n")
        return 2
    return run_matrix(Path(sys.argv[2]))


if __name__ == "__main__":
    raise SystemExit(main())
