#!/usr/bin/env python3
"""Dormant Q03 independent mechanical reconciler (Gate B static proposal only)."""
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Dict, Any, List


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_manifest(evidence_dir: Path) -> Dict[str, Any]:
    manifest = evidence_dir / "manifest.sha256"
    if not manifest.exists():
        return {"ok": False, "error": "missing manifest.sha256"}
    entries: Dict[str, str] = {}
    for line in manifest.read_text().splitlines():
        if not line.strip():
            continue
        digest, rel = line.split("  ", 1)
        entries[rel] = digest
    actual = sorted(
        str(p.relative_to(evidence_dir))
        for p in evidence_dir.rglob("*")
        if p.is_file() and p.name != "manifest.sha256"
    )
    if sorted(entries.keys()) != actual:
        return {"ok": False, "error": "manifest membership mismatch"}
    mismatches = [rel for rel, h in entries.items() if sha256_file(evidence_dir / rel) != h]
    return {"ok": not mismatches, "entries": len(entries), "mismatches": mismatches}


def reconcile(cases_path: Path, matrix_path: Path, evidence_dir: Path) -> Dict[str, Any]:
    cases = json.loads(cases_path.read_text())
    matrix = json.loads(matrix_path.read_text())
    errors: List[str] = []

    mres = verify_manifest(evidence_dir)
    if not mres.get("ok"):
        errors.append(f"manifest: {mres}")

    if (evidence_dir / "STOP.json").exists():
        errors.append("STOP.json present: stopped attempt")

    exec_path = evidence_dir / "executions.jsonl"
    proc_path = evidence_dir / "processes.jsonl"
    if not exec_path.exists() or not proc_path.exists():
        errors.append("missing executions.jsonl or processes.jsonl")
        return {"ok": False, "errors": errors}

    execs = [json.loads(l) for l in exec_path.read_text().splitlines() if l.strip()]
    procs = [json.loads(l) for l in proc_path.read_text().splitlines() if l.strip()]
    expected_ids = [c["id"] for c in matrix["commands"]]
    if [e["id"] for e in execs] != expected_ids:
        errors.append(f"command order/set mismatch: {[e['id'] for e in execs]} != {expected_ids}")
    if len(execs) != len(procs):
        errors.append(f"exec/proc count mismatch: {len(execs)} != {len(procs)}")

    for e, p in zip(execs, procs):
        if e["id"] != p["id"] or e["pid"] != p["pid"] or e["pgid"] != p["pgid"]:
            errors.append(f"exec/proc identity mismatch for {e['id']}")
        if e["exit"] != 0 or e["interrupted"] or not e["gone"]:
            errors.append(f"command {e['id']} failed/interrupted/surviving group")
        if e["before"] != e["after"]:
            errors.append(f"binary digest changed during {e['id']}")
        log_path = evidence_dir / f"{e['id']}.log"
        if not log_path.exists() or sha256_file(log_path) != e["sha256"]:
            errors.append(f"log digest mismatch for {e['id']}")
        else:
            txt = log_path.read_text()
            if re.search(r"(--- FAIL:|FAIL\b|SKIP|DATA RACE|panic:)", txt):
                errors.append(f"failure/skip/panic marker in {e['id']}.log")

    required_tables = set(cases["tables"])
    snap_count = 0
    for tf in sorted(evidence_dir.glob("trace-*.jsonl")):
        for line in tf.read_text().splitlines():
            if not line.strip():
                continue
            ev = json.loads(line)
            if ev.get("kind") == "snapshot":
                snap_count += 1
                data = ev.get("data", {})
                if set(data.get("tables", {}).keys()) != required_tables:
                    errors.append(f"incomplete tables in {tf.name}")
                if data.get("integrity") != [["ok"]]:
                    errors.append(f"integrity_check failed in {tf.name}")
                if data.get("foreign_keys"):
                    errors.append(f"foreign_key_check non-empty in {tf.name}")
            elif ev.get("kind") == "files":
                phase = ev.get("data", {}).get("phase")
                if phase not in ("live", "quiescent"):
                    errors.append(f"invalid files phase {phase} in {tf.name}")

    return {
        "ok": not errors,
        "commands_verified": len(execs),
        "snapshots_verified": snap_count,
        "errors": errors,
    }


def main() -> int:
    if len(sys.argv) != 4:
        sys.stderr.write("usage: reconcile.py <cases.json> <matrix.json> <evidence_dir>\n")
        return 2
    res = reconcile(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
    sys.stdout.write(json.dumps(res, indent=2) + "\n")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
