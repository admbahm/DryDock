#!/usr/bin/env python3
"""Q03 Harness Revision 011 Persistent Single-Attempt Accounting Ledger (R10-05).

Provides an inspectable persistent record of authorization consumption across independent
coordinator instances, using atomic O_CREAT|O_EXCL reservation BEFORE operational handoff.

Explicit 6 states:
  - UNUSED
  - RESERVED
  - CONSUMED
  - INTERRUPTED
  - COMPLETED
  - UNRESOLVED_REQUIRES_OWNER
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ATTEMPT_UNUSED = "UNUSED"
ATTEMPT_RESERVED = "RESERVED"
ATTEMPT_CONSUMED = "CONSUMED"
ATTEMPT_INTERRUPTED = "INTERRUPTED"
ATTEMPT_COMPLETED = "COMPLETED"
ATTEMPT_UNRESOLVED = "UNRESOLVED_REQUIRES_OWNER"

ALL_ATTEMPT_STATES = frozenset({
    ATTEMPT_UNUSED,
    ATTEMPT_RESERVED,
    ATTEMPT_CONSUMED,
    ATTEMPT_INTERRUPTED,
    ATTEMPT_COMPLETED,
    ATTEMPT_UNRESOLVED,
})

REUSE_BLOCKING_STATES = frozenset({
    ATTEMPT_RESERVED,
    ATTEMPT_CONSUMED,
    ATTEMPT_INTERRUPTED,
    ATTEMPT_COMPLETED,
    ATTEMPT_UNRESOLVED,
})


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def ledger_file_for_attempt(ledger_dir: Path, attempt_id: str) -> Path:
    return ledger_dir / f"{attempt_id}.attempt.json"


def inspect_attempt(ledger_dir: Path, attempt_id: str, outer_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Inspect persistent attempt state without mutating disk.

    Detects pre-existing attempt records, malformed/incomplete records, and pre-existing
    outer launcher records (`<attempt_id>-launch.json` or `<attempt_id>-exit.json`).
    """
    rec_path = ledger_file_for_attempt(ledger_dir, attempt_id)
    launch_exists = False
    exit_exists = False
    if outer_dir is not None:
        launch_exists = (outer_dir / f"{attempt_id}-launch.json").exists()
        exit_exists = (outer_dir / f"{attempt_id}-exit.json").exists()

    if not rec_path.exists():
        if launch_exists or exit_exists:
            return {
                "ok": False,
                "state": ATTEMPT_UNRESOLVED,
                "reusable": False,
                "record_path": str(rec_path),
                "record": None,
                "reason": (
                    f"R10-05 pre-existing outer launcher record without attempt ledger "
                    f"(launch={launch_exists}, exit={exit_exists}); owner disposition required"
                ),
            }
        return {
            "ok": True,
            "state": ATTEMPT_UNUSED,
            "reusable": True,
            "record_path": str(rec_path),
            "record": None,
            "reason": None,
        }

    try:
        raw = rec_path.read_text(encoding="utf-8")
        obj = json.loads(raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {
            "ok": False,
            "state": ATTEMPT_UNRESOLVED,
            "reusable": False,
            "record_path": str(rec_path),
            "record": None,
            "reason": f"R10-05 malformed or unreadable attempt record {rec_path}: {exc}",
        }

    required = ("attempt_id", "state", "approval_sha256", "reserved_utc", "history")
    if (
        not isinstance(obj, dict)
        or any(k not in obj for k in required)
        or obj.get("attempt_id") != attempt_id
        or obj.get("state") not in ALL_ATTEMPT_STATES
        or not isinstance(obj.get("history"), list)
    ):
        return {
            "ok": False,
            "state": ATTEMPT_UNRESOLVED,
            "reusable": False,
            "record_path": str(rec_path),
            "record": obj if isinstance(obj, dict) else None,
            "reason": f"R10-05 incomplete or invalid attempt record {rec_path}; owner disposition required",
        }

    st = obj["state"]
    if st == ATTEMPT_RESERVED and not launch_exists:
        return {
            "ok": False,
            "state": ATTEMPT_INTERRUPTED,
            "reusable": False,
            "record_path": str(rec_path),
            "record": obj,
            "reason": (
                f"R10-05 attempt {attempt_id} was RESERVED at {obj.get('reserved_utc')} with no launcher record "
                f"(interrupted initialization); automatic reuse refused, owner disposition required"
            ),
        }

    return {
        "ok": False,
        "state": st,
        "reusable": False,
        "record_path": str(rec_path),
        "record": obj,
        "reason": f"R10-05 attempt {attempt_id} already in non-reusable state {st}; automatic reuse refused",
    }


def reserve_attempt(
    ledger_dir: Path,
    attempt_id: str,
    approval_sha256: str,
    harness_manifest_sha256: str,
    outer_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Atomically reserve an UNUSED attempt via O_CREAT|O_EXCL before operational handoff."""
    pre = inspect_attempt(ledger_dir, attempt_id, outer_dir=outer_dir)
    if not pre["reusable"]:
        return {
            "ok": False,
            "state": pre["state"],
            "record_path": pre["record_path"],
            "error": pre["reason"],
        }

    ledger_dir.mkdir(parents=True, exist_ok=True)
    rec_path = ledger_file_for_attempt(ledger_dir, attempt_id)
    now = _now_utc()
    record = {
        "attempt_id": attempt_id,
        "state": ATTEMPT_RESERVED,
        "approval_sha256": approval_sha256,
        "harness_manifest_sha256": harness_manifest_sha256,
        "reserved_utc": now,
        "updated_utc": now,
        "terminal_verdict": None,
        "notes": [],
        "history": [{"state": ATTEMPT_RESERVED, "utc": now, "note": "atomic O_EXCL reservation before handoff"}],
    }
    payload = (json.dumps(record, indent=2) + "\n").encode("utf-8")
    try:
        fd = os.open(str(rec_path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            os.write(fd, payload)
            os.fsync(fd)
        finally:
            os.close(fd)
    except FileExistsError:
        return {
            "ok": False,
            "state": ATTEMPT_UNRESOLVED,
            "record_path": str(rec_path),
            "error": f"R10-05 competing reservation detected for attempt {attempt_id} ({rec_path} already exists)",
        }
    except OSError as exc:
        return {
            "ok": False,
            "state": ATTEMPT_UNRESOLVED,
            "record_path": str(rec_path),
            "error": f"R10-05 failed writing attempt reservation {rec_path}: {exc}",
        }

    return {
        "ok": True,
        "state": ATTEMPT_RESERVED,
        "record_path": str(rec_path),
        "record": record,
        "error": None,
    }


def transition_attempt(
    ledger_dir: Path,
    attempt_id: str,
    new_state: str,
    note: str = "",
    terminal_verdict: Optional[str] = None,
) -> Dict[str, Any]:
    """Persist a state transition on an existing attempt ledger record."""
    if new_state not in ALL_ATTEMPT_STATES:
        raise ValueError(f"R10-05 invalid attempt state: {new_state!r}")
    rec_path = ledger_file_for_attempt(ledger_dir, attempt_id)
    if not rec_path.exists():
        return {"ok": False, "error": f"R10-05 cannot transition missing attempt record {rec_path}"}
    try:
        obj = json.loads(rec_path.read_text(encoding="utf-8"))
        now = _now_utc()
        obj["state"] = new_state
        obj["updated_utc"] = now
        if terminal_verdict is not None:
            obj["terminal_verdict"] = terminal_verdict
        if note:
            obj.setdefault("notes", []).append(note)
        obj.setdefault("history", []).append({"state": new_state, "utc": now, "note": note})
        tmp_path = rec_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
        os.replace(str(tmp_path), str(rec_path))
        return {"ok": True, "state": new_state, "record": obj, "error": None}
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "error": f"R10-05 failed updating attempt record {rec_path}: {exc}"}
