#!/usr/bin/env python3
"""Dormant Q03 execution runner (Gate B static proposal only).

Refuses execution unless an explicit owner-approved JSON authorization file
with execution_authorized=true is supplied at Gate C or Gate D.
"""
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List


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


def run_matrix(approval_path: Path) -> int:
    approval = json.loads(approval_path.read_text())
    if not approval.get("execution_authorized", False):
        sys.stderr.write("STOP: execution_authorized is false\n")
        return 2
    matrix_path = Path(approval["matrix_path"])
    matrix = json.loads(matrix_path.read_text())
    evidence_dir = Path(approval["evidence_dir"])
    evidence_dir.mkdir(parents=True, exist_ok=True)
    fixtures_dir = Path(approval["fixtures_dir"])
    fixtures_dir.mkdir(parents=True, exist_ok=True)

    exec_ledger = evidence_dir / "executions.jsonl"
    proc_ledger = evidence_dir / "processes.jsonl"
    first_stop: Dict[str, Any] = {}

    for cmd_spec in matrix["commands"]:
        cid = cmd_spec["id"]
        bin_key = cmd_spec["binary"]
        bin_path = Path(approval["binaries"][bin_key])
        before_sha = sha256_file(bin_path)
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
        interrupted = False
        try:
            out, _ = proc.communicate(timeout=matrix["deadlines_sec"]["outer_command"])
        except subprocess.TimeoutExpired:
            interrupted = True
            try:
                os.killpg(pgid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            time.sleep(1.0)
            try:
                os.killpg(pgid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            out, _ = proc.communicate()

        elapsed_ns = int((time.monotonic() - t0) * 1e9)
        log_path = evidence_dir / f"{cid}.log"
        log_path.write_bytes(out)
        after_sha = sha256_file(bin_path)
        gone = group_absent(pgid)

        exec_rec = {
            "id": cid,
            "binary": bin_key,
            "instrumented": bool(cmd_spec.get("instrumented", False)),
            "hooks_nil": bool(cmd_spec.get("hooks_nil", False)),
            "argv": argv,
            "before": before_sha,
            "after": after_sha,
            "exit": proc.returncode,
            "interrupted": interrupted,
            "gone": gone,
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
        }
        with exec_ledger.open("a") as f:
            f.write(json.dumps(exec_rec, sort_keys=True) + "\n")
        with proc_ledger.open("a") as f:
            f.write(json.dumps(proc_rec, sort_keys=True) + "\n")

        if proc.returncode != 0 or interrupted or not gone or before_sha != after_sha:
            first_stop = {"id": cid, "exit": proc.returncode, "interrupted": interrupted, "gone": gone}
            (evidence_dir / "STOP.json").write_text(json.dumps(first_stop, indent=2) + "\n")
            break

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
