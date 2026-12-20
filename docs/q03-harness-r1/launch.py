#!/usr/bin/env python3
"""Dormant Q03 outer process-group launcher (Gate B static proposal only)."""
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def group_absent(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
        return False
    except ProcessLookupError:
        return True
    except PermissionError:
        return False


def main() -> int:
    if len(sys.argv) < 5:
        sys.stderr.write("usage: launch.py <record_prefix> <timeout_sec> -- <argv...>\n")
        return 2
    prefix = Path(sys.argv[1])
    timeout_sec = float(sys.argv[2])
    if sys.argv[3] != "--":
        sys.stderr.write("missing -- separator\n")
        return 2
    argv = sys.argv[4:]
    start_utc = datetime.now(timezone.utc).isoformat()
    t0 = time.monotonic()
    proc = subprocess.Popen(
        argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    pgid = proc.pid
    (prefix.parent / f"{prefix.name}-launch.json").write_text(
        json.dumps({"argv": argv, "pid": proc.pid, "pgid": pgid, "start": start_utc}, indent=2) + "\n"
    )
    interrupted = False
    try:
        out, err = proc.communicate(timeout=timeout_sec)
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
        out, err = proc.communicate()

    elapsed = time.monotonic() - t0
    (prefix.parent / f"{prefix.name}.out").write_bytes(out)
    (prefix.parent / f"{prefix.name}.err").write_bytes(err)
    (prefix.parent / f"{prefix.name}-exit.json").write_text(
        json.dumps(
            {
                "wrapper_pid": os.getpid(),
                "child_pid": proc.pid,
                "child_pgid": pgid,
                "exit": proc.returncode,
                "interrupted": interrupted,
                "group_absent": group_absent(pgid),
                "elapsed": elapsed,
                "end": datetime.now(timezone.utc).isoformat(),
                "stdout": sha256_bytes(out),
                "stderr": sha256_bytes(err),
            },
            indent=2,
        )
        + "\n"
    )
    return 0 if (proc.returncode == 0 and not interrupted and group_absent(pgid)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
