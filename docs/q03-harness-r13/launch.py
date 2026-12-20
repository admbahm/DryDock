#!/usr/bin/env python3
"""Dormant Q03 R7 outer process-group launcher with independent external evidence preservation checks (R6-03)."""
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable

import checks

SEAL_LINE_RE = re.compile(r"^q03\s+([0-9a-f]{64})$", re.M)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def group_absent(pgid: int, killpg_fn: Callable[[int, int], None] = os.killpg) -> bool:
    try:
        killpg_fn(pgid, 0)
        return False
    except ProcessLookupError:
        return True
    except PermissionError:
        return False


def verify_external_evidence(evidence_dir: Path, runner_exit: int, runner_stdout: bytes) -> Dict[str, Any]:
    """R6-03: independently verify manifest existence, digest, exact membership, and runner stdout seal."""
    errors: List[str] = []
    manifest = evidence_dir / "manifest.sha256"
    actual_manifest_sha = ""
    reported_manifest_sha = ""

    if not evidence_dir.exists() or not evidence_dir.is_dir():
        errors.append(f"evidence_dir missing: {evidence_dir}")
    else:
        errors.extend(checks.verify_directory_manifest(evidence_dir, "manifest.sha256"))
        if manifest.exists():
            try:
                actual_manifest_sha = checks.sha256_file(manifest)
            except OSError as exc:
                errors.append(f"failed reading manifest.sha256: {exc}")

    stdout_text = runner_stdout.decode("utf-8", errors="replace")
    matches = SEAL_LINE_RE.findall(stdout_text)
    if len(matches) != 1:
        errors.append(f"expected exactly 1 runner seal line on stdout, got {len(matches)}")
    else:
        reported_manifest_sha = matches[0]
        if actual_manifest_sha and reported_manifest_sha != actual_manifest_sha:
            errors.append(
                f"runner reported manifest sha256 {reported_manifest_sha} != actual {actual_manifest_sha}"
            )

    if runner_exit != 0:
        errors.append(f"runner exited nonzero ({runner_exit})")

    return {
        "ok": not errors,
        "runner_exit": runner_exit,
        "actual_manifest_sha256": actual_manifest_sha,
        "reported_manifest_sha256": reported_manifest_sha,
        "errors": errors,
    }


def run_external(
    prefix: Path,
    timeout_sec: float,
    argv: List[str],
    evidence_dir: Optional[Path] = None,
    popen_fn: Callable[..., Any] = subprocess.Popen,
    killpg_fn: Callable[[int, int], None] = os.killpg,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> int:
    launch_path = prefix.parent / f"{prefix.name}-launch.json"
    exit_path = prefix.parent / f"{prefix.name}-exit.json"
    if launch_path.exists() or exit_path.exists():
        sys.stderr.write("HB-06 refusal: outer launch/exit record already exists\n")
        return 2

    start_utc = datetime.now(timezone.utc).isoformat()
    t0 = time.monotonic()
    proc = popen_fn(
        argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    pgid = proc.pid
    launch_path.write_text(
        json.dumps({"argv": argv, "pid": proc.pid, "pgid": pgid, "start": start_utc}, indent=2) + "\n"
    )
    interrupted = False
    cleanup_errors: List[str] = []
    try:
        out, err = proc.communicate(timeout=timeout_sec)
    except subprocess.TimeoutExpired:
        interrupted = True
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                killpg_fn(pgid, sig)
            except ProcessLookupError:
                break
            except OSError as exc:
                cleanup_errors.append(str(exc))
            if sig == signal.SIGTERM:
                sleep_fn(1.0)
        out, err = proc.communicate()

    elapsed = time.monotonic() - t0
    absent = group_absent(pgid, killpg_fn=killpg_fn)
    if not absent:
        cleanup_errors.append(f"process group {pgid} survived termination")
    (prefix.parent / f"{prefix.name}.out").write_bytes(out)
    (prefix.parent / f"{prefix.name}.err").write_bytes(err)

    ext_check: Optional[Dict[str, Any]] = None
    if evidence_dir is not None:
        ext_check = verify_external_evidence(evidence_dir, proc.returncode, out)

    exit_ok = (
        proc.returncode == 0
        and not interrupted
        and absent
        and not cleanup_errors
        and (ext_check is None or ext_check["ok"])
    )
    exit_path.write_text(
        json.dumps(
            {
                "wrapper_pid": os.getpid(),
                "child_pid": proc.pid,
                "child_pgid": pgid,
                "exit": proc.returncode,
                "interrupted": interrupted,
                "group_absent": absent,
                "cleanup_errors": cleanup_errors,
                "external_evidence_check": ext_check,
                "elapsed": elapsed,
                "end": datetime.now(timezone.utc).isoformat(),
                "stdout": sha256_bytes(out),
                "stderr": sha256_bytes(err),
            },
            indent=2,
        )
        + "\n"
    )
    return 0 if exit_ok else 1


def main() -> int:
    if len(sys.argv) < 5:
        sys.stderr.write("usage: launch.py <record_prefix> <timeout_sec> [--evidence-dir <dir>] -- <argv...>\n")
        return 2
    prefix = Path(sys.argv[1])
    timeout_sec = float(sys.argv[2])
    idx = 3
    evidence_dir: Optional[Path] = None
    if idx + 1 < len(sys.argv) and sys.argv[idx] == "--evidence-dir":
        evidence_dir = Path(sys.argv[idx + 1])
        idx += 2
    if idx >= len(sys.argv) or sys.argv[idx] != "--":
        sys.stderr.write("missing -- separator\n")
        return 2
    argv = sys.argv[idx + 1 :]
    return run_external(prefix, timeout_sec, argv, evidence_dir=evidence_dir)


if __name__ == "__main__":
    raise SystemExit(main())
