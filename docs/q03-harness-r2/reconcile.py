#!/usr/bin/env python3
"""Dormant Q03 R2 fail-closed independent mechanical reconciler (HB-03).

Enforces every frozen obligation in cases.json["obligations"]. Rejects empty
traces, zero snapshots, missing/duplicate/unexpected cells or subtests, missing
parity/generation/checkpoint/exhaustion/helper/barrier/file/cleanup/launch
evidence, and wrong executable identities.
"""
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, Any, List, Set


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
    launch_p = outer_dir / "q03-launch.json"
    exit_p = outer_dir / "q03-exit.json"
    out_p = outer_dir / "q03.out"
    err_p = outer_dir / "q03.err"
    for p in (launch_p, exit_p, out_p, err_p):
        if not p.exists():
            errors.append(f"missing outer record: {p.name}")
    if errors:
        return errors
    ex = json.loads(exit_p.read_text())
    if ex.get("exit") != 0 or ex.get("interrupted") or not ex.get("group_absent") or ex.get("cleanup_errors"):
        errors.append(f"outer exit failed/interrupted/surviving group: {ex}")
    if sha256_file(out_p) != ex.get("stdout") or sha256_file(err_p) != ex.get("stderr"):
        errors.append("outer stdout/stderr digest mismatch")
    if err_p.stat().st_size != 0:
        errors.append("outer stderr non-empty")
    return errors


def reconcile(cases_path: Path, matrix_path: Path, evidence_dir: Path, outer_dir: Path) -> Dict[str, Any]:
    cases = json.loads(cases_path.read_text())
    matrix = json.loads(matrix_path.read_text())
    ob = cases["obligations"]
    errors: List[str] = []

    errors.extend(verify_manifest(evidence_dir))
    errors.extend(verify_outer_launch(outer_dir))

    if (evidence_dir / "STOP.json").exists():
        errors.append("STOP.json present: stopped qualification attempt")

    # 1. Approval, binaries, before-removal, and cleanup
    approval_p = evidence_dir / "approval.json"
    before_rem_p = evidence_dir / "before-removal.json"
    cleanup_p = evidence_dir / "cleanup.json"
    for req_p in (approval_p, before_rem_p, cleanup_p, evidence_dir / "executions.jsonl", evidence_dir / "processes.jsonl"):
        if not req_p.exists():
            errors.append(f"missing required evidence file: {req_p.name}")
    if errors:
        return {"ok": False, "errors": errors}

    approval = json.loads(approval_p.read_text())
    approved_bins = approval.get("approved_binary_sha256", {})
    if not approved_bins.get("uninstrumented") or not approved_bins.get("instrumented"):
        errors.append("missing approved_binary_sha256 entries in approval.json")
    elif approved_bins["uninstrumented"] == approved_bins["instrumented"]:
        errors.append("uninstrumented and instrumented binary hashes must be distinct")

    before_rem = json.loads(before_rem_p.read_text())
    for k in ("uninstrumented", "instrumented"):
        if before_rem.get(k, {}).get("sha256") != approved_bins.get(k):
            errors.append(f"before-removal.json digest mismatch for {k}")

    cleanup = json.loads(cleanup_p.read_text())
    if not cleanup.get("completed") or cleanup.get("errors") or not cleanup.get("fixtures_absent") or not cleanup.get("scratch_absent") or cleanup.get("surviving_groups"):
        errors.append(f"cleanup verification failed: {cleanup}")

    # 2. Executions, processes, binary provenance, and Go test log selections
    execs = [json.loads(l) for l in (evidence_dir / "executions.jsonl").read_text().splitlines() if l.strip()]
    procs = [json.loads(l) for l in (evidence_dir / "processes.jsonl").read_text().splitlines() if l.strip()]
    if [e["id"] for e in execs] != ob["required_command_ids"]:
        errors.append(f"command order/set mismatch: {[e['id'] for e in execs]} != {ob['required_command_ids']}")
    if len(execs) != len(procs):
        errors.append(f"exec/proc count mismatch: {len(execs)} != {len(procs)}")

    reg_passes: Set[str] = set()
    parity_cmd_ok = False
    for e, p in zip(execs, procs):
        cid = e["id"]
        if e["id"] != p["id"] or e["pid"] != p["pid"] or e["pgid"] != p["pgid"]:
            errors.append(f"exec/proc mismatch for {cid}")
        if e["exit"] != 0 or e["interrupted"] or not e["gone"] or e.get("cleanup_errors"):
            errors.append(f"command {cid} failed/interrupted/surviving group")
        exp_sha = approved_bins.get(e["binary"])
        if e["before"] != exp_sha or e["after"] != exp_sha or e.get("expected_binary") != exp_sha:
            errors.append(f"wrong or drifted executable digest on {cid}")
        if cid == "ROW_A_PARITY":
            if e.get("instrumented") is True and e.get("hooks_nil") is True and e["binary"] == "instrumented":
                parity_cmd_ok = True
            else:
                errors.append("ROW_A_PARITY did not run on instrumented binary with hooks_nil=true")
        log_p = evidence_dir / f"{cid}.log"
        if not log_p.exists() or sha256_file(log_p) != e["sha256"]:
            errors.append(f"log digest mismatch on {cid}")
        else:
            txt = log_p.read_text()
            if re.search(r"(--- FAIL:|FAIL\b|SKIP|DATA RACE|panic:)", txt):
                errors.append(f"failure/skip/race/panic marker in {cid}.log")
            if cid in ("REG1", "REG2"):
                for m in re.findall(r"^\s*--- PASS:\s+(\S+)\s+\(", txt, re.M):
                    reg_passes.add(m)

    if not parity_cmd_ok:
        errors.append("ROW_A_PARITY command verification missing")
    missing_regs = sorted(set(ob["required_regression_tests"]) - reg_passes)
    if missing_regs:
        errors.append(f"missing preserved regression passes: {missing_regs}")

    # 3. Parse all trace-*.jsonl files (fail closed on empty traces)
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
            events.append(json.loads(l))
    if not events:
        errors.append("zero trace events recorded")
        return {"ok": False, "errors": errors}

    required_tables = set(cases["tables"])
    seen_cells: Counter = Counter()
    seen_parity_cells: Counter = Counter()
    seen_snaps: Counter = Counter()
    seen_parity_snaps: Counter = Counter()
    seen_barriers: Counter = Counter()
    seen_helpers: Counter = Counter()
    seen_checkpoints: Set[str] = set()
    seen_wal_residency: Set[str] = set()
    seen_exhaustion: Dict[str, Dict[str, Any]] = {}
    files_by_case: Dict[str, Set[str]] = {}
    row_a_outcomes: Dict[str, str] = {}
    parity_outcomes: Dict[str, str] = {}

    for ev in events:
        kind = ev.get("kind")
        d = ev.get("data", {})
        cmd_id = ev.get("cmd_id", "")
        if kind == "cell-result":
            cid = d.get("case")
            outcome = d.get("outcome")
            if cmd_id == "ROW_A_PARITY":
                seen_parity_cells[cid] += 1
                parity_outcomes[cid] = outcome
            else:
                seen_cells[cid] += 1
                if cid and cid.startswith("A/"):
                    row_a_outcomes[cid] = outcome
        elif kind == "snapshot":
            cid = d.get("case")
            if cmd_id == "ROW_A_PARITY":
                seen_parity_snaps[cid] += 1
            else:
                seen_snaps[cid] += 1
            if set(d.get("tables", {}).keys()) != required_tables:
                errors.append(f"incomplete 11-table snapshot on {cid}")
            if d.get("integrity") != [["ok"]]:
                errors.append(f"integrity_check failed on {cid}")
            if d.get("foreign_keys"):
                errors.append(f"foreign_key_check non-empty on {cid}")
        elif kind == "barrier":
            seen_barriers[d.get("hook")] += 1
        elif kind == "helper-wait":
            role = d.get("role")
            seen_helpers[role] += 1
            if d.get("exit") != 0 or not d.get("gone") or d.get("err"):
                errors.append(f"helper-wait failed for {role}: {d}")
        elif kind == "checkpoint":
            if d.get("busy") != 0:
                errors.append(f"checkpoint busy != 0 on {d.get('case')}: {d}")
            else:
                seen_checkpoints.add(d.get("case"))
        elif kind == "wal-residency":
            if d.get("main_only_gen") == d.get("wal_gen") or not d.get("wal_bytes", 0) > 0:
                errors.append(f"ineffective WAL-only residency proof on {d.get('case')}: {d}")
            else:
                seen_wal_residency.add(d.get("case"))
        elif kind == "exhaustion":
            cid = d.get("case")
            if cid in seen_exhaustion:
                errors.append(f"duplicate exhaustion record for {cid}")
            seen_exhaustion[cid] = d
            if d.get("errno") not in ("ENOSPC", "EDQUOT"):
                errors.append(f"non-exhaustion errno on {cid}: {d}")
            if not d.get("device_isolated") or not d.get("scratch_clean"):
                errors.append(f"exhaustion isolation/cleanup failed on {cid}: {d}")
            st = d.get("stage")
            ab, aa = d.get("avail_before_open", -1), d.get("avail_after_open", -1)
            ms, ws = d.get("main_size", 0), d.get("wal_size", 0)
            if aa < ab:
                errors.append(f"scratch space not reclaimed after exhaustion on {cid}: {d}")
            if st == "stage1_scratch_mkdir" and ab > 4096:
                errors.append(f"stage1 avail_before_open too large on {cid}: {d}")
            elif st == "stage2_partial_main_copy" and not (0 < ab < ms):
                errors.append(f"stage2 avail_before_open outside (0, main_size) on {cid}: {d}")
            elif st == "stage3_partial_wal_copy" and not (ms < ab < ms + ws):
                errors.append(f"stage3 avail_before_open outside (main_size, main_size+wal_size) on {cid}: {d}")
        elif kind == "files":
            if d.get("phase") not in ("live", "quiescent"):
                errors.append(f"invalid files phase on {d.get('case')}")
            files_by_case.setdefault(d.get("case"), set()).add(d.get("label"))

    # 4. Exact membership & count enforcement against frozen obligations
    req_cells = set(ob["required_cell_ids"])
    if set(seen_cells.keys()) != req_cells:
        errors.append(f"cell set mismatch: missing={len(req_cells - set(seen_cells.keys()))} extra={len(set(seen_cells.keys()) - req_cells)}")
    dups = [k for k, v in seen_cells.items() if v != 1]
    if dups:
        errors.append(f"duplicate cell results: {dups[:5]}")

    req_parity = set(ob["required_parity_cell_ids"])
    if set(seen_parity_cells.keys()) != req_parity:
        errors.append(f"parity cell set mismatch: missing={sorted(req_parity - set(seen_parity_cells.keys()))}")
    for cid in req_parity:
        if row_a_outcomes.get(cid) != parity_outcomes.get(cid):
            errors.append(f"disabled-hook parity mismatch on {cid}: {row_a_outcomes.get(cid)} != {parity_outcomes.get(cid)}")

    req_snaps = set(ob["required_snapshot_cell_ids"])
    req_p_snaps = set(ob["required_parity_snapshot_cell_ids"])
    total_snaps = sum(seen_snaps.values()) + sum(seen_parity_snaps.values())
    if total_snaps == 0 or set(seen_snaps.keys()) != req_snaps or set(seen_parity_snaps.keys()) != req_p_snaps:
        errors.append(f"snapshot obligation mismatch: total={total_snaps} expected={ob['required_snapshot_total']}")

    for hook, exp_cnt in ob["required_barrier_counts"].items():
        if seen_barriers.get(hook, 0) < exp_cnt:
            errors.append(f"barrier {hook} count {seen_barriers.get(hook, 0)} < {exp_cnt}")

    for role, exp_cnt in ob["required_helper_wait_counts"].items():
        if seen_helpers.get(role, 0) != exp_cnt:
            errors.append(f"helper role {role} wait count {seen_helpers.get(role, 0)} != {exp_cnt}")

    if seen_checkpoints != set(ob["required_checkpoint_cell_ids"]):
        errors.append(f"checkpoint records mismatch: missing={sorted(set(ob['required_checkpoint_cell_ids']) - seen_checkpoints)}")

    if seen_wal_residency != set(ob["required_wal_residency_cell_ids"]):
        errors.append(f"WAL-residency proofs mismatch: missing={sorted(set(ob['required_wal_residency_cell_ids']) - seen_wal_residency)}")

    if set(seen_exhaustion.keys()) != set(ob["required_exhaustion_cell_ids"]):
        errors.append(f"exhaustion cells mismatch: missing={sorted(set(ob['required_exhaustion_cell_ids']) - set(seen_exhaustion.keys()))}")

    for cid in req_cells:
        lbs = files_by_case.get(cid, set())
        if "before" not in lbs or not (lbs & {"after", "after-live", "after-rejection"}):
            errors.append(f"missing before/after file observations on {cid}")

    return {
        "ok": not errors,
        "commands_verified": len(execs),
        "cells_verified": len(seen_cells),
        "parity_verified": len(seen_parity_cells),
        "snapshots_verified": total_snaps,
        "helpers_verified": sum(seen_helpers.values()),
        "barriers_verified": sum(seen_barriers.values()),
        "exhaustion_verified": len(seen_exhaustion),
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
