#!/usr/bin/env python3
"""Dormant Q03 R3 exact per-command and per-cell reconciler (R2-03, R2-06, R2-07).

Enforces exact binary/argv per command, exact expected outcome per cell,
multiplicity == 1 for cells/parity/snapshots (37 ordinary + 9 parity = 46),
per-cell barriers, per-cell helpers, per-cell checkpoints/generations/exhaustion/
SHM/WAL-residency, substantive non-empty file observations, and real cleanup/launch.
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
    for name in ("q03-launch.json", "q03-exit.json", "q03.out", "q03.err"):
        if not (outer_dir / name).exists():
            errors.append(f"missing outer record: {name}")
    if errors:
        return errors
    ex = json.loads((outer_dir / "q03-exit.json").read_text())
    if ex.get("exit") != 0 or ex.get("interrupted") or not ex.get("group_absent") or ex.get("cleanup_errors"):
        errors.append(f"outer exit failed/interrupted/surviving group: {ex}")
    if sha256_file(outer_dir / "q03.out") != ex.get("stdout") or sha256_file(outer_dir / "q03.err") != ex.get("stderr"):
        errors.append("outer stdout/stderr digest mismatch")
    if (outer_dir / "q03.err").stat().st_size != 0:
        errors.append("outer stderr non-empty")
    return errors


def is_substantive_files_map(fmap: Any) -> bool:
    if not isinstance(fmap, dict) or not fmap:
        return False
    required_keys = {"main", "main-wal", "main-shm", "main-journal", "main.owner.lock"}
    if not required_keys.issubset(set(fmap.keys())):
        return False
    for k in required_keys:
        v = fmap.get(k)
        if not isinstance(v, dict) or "exists" not in v or "type" not in v:
            return False
    return True


def reconcile(cases_path: Path, matrix_path: Path, evidence_dir: Path, outer_dir: Path) -> Dict[str, Any]:
    cases = json.loads(cases_path.read_text())
    ob = cases["obligations"]
    counts = cases["counts"]
    errors: List[str] = []

    errors.extend(verify_manifest(evidence_dir))
    errors.extend(verify_outer_launch(outer_dir))
    if (evidence_dir / "STOP.json").exists():
        errors.append("STOP.json present: stopped qualification attempt")

    for req_name in ("approval.json", "before-removal.json", "cleanup.json", "calibration.json", "executions.jsonl", "processes.jsonl"):
        if not (evidence_dir / req_name).exists():
            errors.append(f"missing required evidence file: {req_name}")
    if errors:
        return {"ok": False, "errors": errors}

    approval = json.loads((evidence_dir / "approval.json").read_text())
    approved_bins = approval.get("approved_binary_sha256", {})
    if not approved_bins.get("uninstrumented") or not approved_bins.get("instrumented"):
        errors.append("missing approved_binary_sha256 entries")
    elif approved_bins["uninstrumented"] == approved_bins["instrumented"]:
        errors.append("uninstrumented and instrumented binary hashes must be distinct")

    before_rem = json.loads((evidence_dir / "before-removal.json").read_text())
    for k in ("uninstrumented", "instrumented"):
        if before_rem.get(k, {}).get("sha256") != approved_bins.get(k):
            errors.append(f"before-removal.json digest mismatch for {k}")

    cleanup = json.loads((evidence_dir / "cleanup.json").read_text())
    if (
        not cleanup.get("completed")
        or cleanup.get("errors")
        or not cleanup.get("fixtures_absent")
        or cleanup.get("scratch_absent") is not True
        or cleanup.get("scratch_remaining")
        or cleanup.get("surviving_groups")
    ):
        errors.append(f"cleanup verification failed: {cleanup}")

    # 1. Exact per-command binary, hooks_nil, argv, and log verification (R2-03)
    execs = [json.loads(l) for l in (evidence_dir / "executions.jsonl").read_text().splitlines() if l.strip()]
    procs = [json.loads(l) for l in (evidence_dir / "processes.jsonl").read_text().splitlines() if l.strip()]
    expected_cmds = ob["commands"]
    if len(execs) != len(expected_cmds) or len(procs) != len(expected_cmds):
        errors.append(f"command/process count mismatch: execs={len(execs)} procs={len(procs)} expected={len(expected_cmds)}")

    reg_passes: Set[str] = set()
    for e, p, spec in zip(execs, procs, expected_cmds):
        cid = spec["id"]
        if e.get("id") != cid or p.get("id") != cid or e.get("pid") != p.get("pid") or e.get("pgid") != p.get("pgid"):
            errors.append(f"exec/proc identity mismatch on {cid}")
        if e.get("binary") != spec["binary"] or bool(e.get("instrumented")) != bool(spec["instrumented"]) or bool(e.get("hooks_nil")) != bool(spec["hooks_nil"]):
            errors.append(f"wrong binary or instrumentation mode assigned to {cid}: got {e.get('binary')}/{e.get('instrumented')}/{e.get('hooks_nil')}")
        expected_run_flag = f"-test.run={spec['run']}"
        if expected_run_flag not in e.get("argv", []):
            errors.append(f"wrong argv -test.run flag on {cid}: expected {expected_run_flag}")
        if e.get("exit") != 0 or e.get("interrupted") or not e.get("gone") or e.get("cleanup_errors") or e.get("verdict") != "PASS":
            errors.append(f"command {cid} failed/interrupted/surviving group/non-PASS verdict")
        exp_sha = approved_bins.get(spec["binary"])
        if e.get("before") != exp_sha or e.get("after") != exp_sha or e.get("expected_binary") != exp_sha:
            errors.append(f"wrong or drifted executable digest on {cid}")
        log_p = evidence_dir / f"{cid}.log"
        if not log_p.exists() or sha256_file(log_p) != e.get("sha256"):
            errors.append(f"log digest mismatch on {cid}")
        else:
            txt = log_p.read_text()
            if re.search(r"(--- FAIL:|FAIL\b|SKIP|DATA RACE|panic:|Q03_VERDICT=FAIL|Q03_VERDICT=INCONCLUSIVE)", txt):
                errors.append(f"failure/inconclusive/skip/race/panic marker in {cid}.log")
            if cid in ("REG1", "REG2"):
                for m in re.findall(r"^\s*--- PASS:\s+(\S+)\s+\(", txt, re.M):
                    reg_passes.add(m)

    missing_regs = sorted(set(ob["required_regression_tests"]) - reg_passes)
    if missing_regs:
        errors.append(f"missing preserved regression passes: {missing_regs}")

    # 2. Parse all trace-*.jsonl files (fail closed on empty traces)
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
    cell_outcomes: Dict[str, List[str]] = {}
    parity_outcomes: Dict[str, List[str]] = {}
    ord_snaps: Counter = Counter()
    par_snaps: Counter = Counter()
    cell_barriers: Dict[str, List[str]] = {}
    cell_helpers: Dict[str, List[Dict[str, Any]]] = {}
    cell_checkpoints: Dict[str, int] = {}
    cell_wal_res: Set[str] = set()
    cell_shm_attr: Dict[str, int] = {}
    cell_gens: Dict[str, List[str]] = {}
    cell_exhaustion: Dict[str, List[Dict[str, Any]]] = {}
    files_by_case: Dict[str, Set[str]] = {}

    for ev in events:
        kind = ev.get("kind")
        d = ev.get("data", {})
        cmd_id = ev.get("cmd_id", "")
        cid = d.get("case")
        if kind == "cell-result":
            if cmd_id == "ROW_A_PARITY":
                parity_outcomes.setdefault(cid, []).append(d.get("outcome"))
            else:
                cell_outcomes.setdefault(cid, []).append(d.get("outcome"))
        elif kind == "snapshot":
            if cmd_id == "ROW_A_PARITY":
                par_snaps[cid] += 1
            else:
                ord_snaps[cid] += 1
            if set(d.get("tables", {}).keys()) != required_tables:
                errors.append(f"incomplete 11-table snapshot on {cid}")
            if d.get("integrity") != [["ok"]]:
                errors.append(f"integrity_check failed on {cid}")
            if d.get("foreign_keys"):
                errors.append(f"foreign_key_check non-empty on {cid}")
        elif kind == "barrier":
            cell_barriers.setdefault(cid, []).append(d.get("hook"))
        elif kind == "helper-wait":
            cell_helpers.setdefault(cid, []).append(d)
            if d.get("exit") != 0 or not d.get("gone") or d.get("err"):
                errors.append(f"helper-wait failed on {cid}: {d}")
        elif kind == "checkpoint":
            if d.get("busy") != 0:
                errors.append(f"checkpoint busy != 0 on {cid}: {d}")
            else:
                cell_checkpoints[cid] = cell_checkpoints.get(cid, 0) + 1
        elif kind == "generation":
            cell_gens.setdefault(cid, []).append(d.get("observed"))
        elif kind == "wal-residency":
            if d.get("main_only_gen") == d.get("wal_gen") or not d.get("wal_bytes", 0) > 0:
                errors.append(f"ineffective WAL-only residency proof on {cid}: {d}")
            else:
                cell_wal_res.add(cid)
        elif kind == "shm-attribution":
            if not d.get("paired_control_verified") or not d.get("non_shm_equal"):
                errors.append(f"unexplained or failed SHM attribution on {cid}: {d}")
            else:
                cell_shm_attr[cid] = cell_shm_attr.get(cid, 0) + 1
        elif kind == "exhaustion":
            cell_exhaustion.setdefault(cid, []).append(d)
        elif kind == "files":
            if d.get("phase") not in ("live", "quiescent"):
                errors.append(f"invalid files phase on {cid}")
            if not is_substantive_files_map(d.get("files")):
                errors.append(f"empty or non-substantive files map on {cid}/{d.get('label')}")
            else:
                files_by_case.setdefault(cid, set()).add(d.get("label"))

    # 3. Exact per-cell expected outcome & multiplicity == 1 (R2-03)
    exp_outcomes = ob["per_cell_expected_outcome"]
    if set(cell_outcomes.keys()) != set(exp_outcomes.keys()):
        errors.append(f"cell set mismatch: missing={len(set(exp_outcomes) - set(cell_outcomes))} extra={len(set(cell_outcomes) - set(exp_outcomes))}")
    for cid, want_out in exp_outcomes.items():
        got_list = cell_outcomes.get(cid, [])
        if len(got_list) != 1 or got_list[0] != want_out:
            errors.append(f"cell outcome/multiplicity error on {cid}: got={got_list} want=[{want_out}]")

    # 4. Exact parity multiplicity == 1 and outcome match (R2-03)
    req_parity = ob["required_parity_cell_ids"]
    if set(parity_outcomes.keys()) != set(req_parity):
        errors.append(f"parity cell set mismatch: missing={sorted(set(req_parity) - set(parity_outcomes))}")
    for cid in req_parity:
        got_p = parity_outcomes.get(cid, [])
        if len(got_p) != 1 or got_p[0] != exp_outcomes.get(cid):
            errors.append(f"parity outcome/multiplicity error on {cid}: got={got_p} want=[{exp_outcomes.get(cid)}]")

    # 5. Exact snapshot membership, multiplicity == 1, and total == 46 (37 ordinary + 9 parity) (R2-03, R2-07)
    req_ord_snaps = ob["required_ordinary_snapshot_ids"]
    req_par_snaps = ob["required_parity_snapshot_ids"]
    if set(ord_snaps.keys()) != set(req_ord_snaps) or any(v != 1 for v in ord_snaps.values()):
        errors.append(f"ordinary snapshot membership/multiplicity mismatch: got_total={sum(ord_snaps.values())} expected={len(req_ord_snaps)}")
    if set(par_snaps.keys()) != set(req_par_snaps) or any(v != 1 for v in par_snaps.values()):
        errors.append(f"parity snapshot membership/multiplicity mismatch: got_total={sum(par_snaps.values())} expected={len(req_par_snaps)}")
    total_snaps = sum(ord_snaps.values()) + sum(par_snaps.values())
    if total_snaps != counts["total_snapshots"] or total_snaps == 0:
        errors.append(f"total snapshot count {total_snaps} != {counts['total_snapshots']}")

    # 6. Per-cell barrier identity (R2-03, R2-08)
    exp_barriers = ob["per_cell_barriers"]
    if set(cell_barriers.keys()) != set(exp_barriers.keys()):
        errors.append(f"per-cell barrier set mismatch: missing={sorted(set(exp_barriers) - set(cell_barriers))}")
    for cid, want_hook in exp_barriers.items():
        if cell_barriers.get(cid) != [want_hook]:
            errors.append(f"barrier identity/multiplicity mismatch on {cid}: got={cell_barriers.get(cid)} want=[{want_hook}]")

    # 7. Per-cell helper spawn/role/wait (R2-03)
    exp_helpers = ob["per_cell_helpers"]
    if set(cell_helpers.keys()) != set(exp_helpers.keys()):
        errors.append(f"per-cell helper set mismatch: missing={sorted(set(exp_helpers) - set(cell_helpers))}")
    for cid, want_role in exp_helpers.items():
        hlist = cell_helpers.get(cid, [])
        if len(hlist) != 1 or hlist[0].get("role") != want_role:
            errors.append(f"helper role/multiplicity mismatch on {cid}: got={hlist} want={want_role}")

    # 8. Per-cell permitted generations, checkpoints, WAL residency, SHM attribution (R2-03, R2-04, R2-06)
    for cid, allowed_gens in ob["per_cell_permitted_generations"].items():
        glist = cell_gens.get(cid, [])
        if not glist or any(g not in allowed_gens for g in glist):
            errors.append(f"unsupported or missing generation on {cid}: got={glist} allowed={allowed_gens}")
    for cid in ob["required_checkpoint_ids"]:
        if cell_checkpoints.get(cid, 0) != 1:
            errors.append(f"missing/duplicate checkpoint on {cid}: count={cell_checkpoints.get(cid, 0)}")
    if cell_wal_res != set(ob["required_wal_residency_ids"]):
        errors.append(f"WAL-residency mismatch: missing={sorted(set(ob['required_wal_residency_ids']) - cell_wal_res)}")
    for cid in ob["required_shm_attribution_ids"]:
        if cell_shm_attr.get(cid, 0) < 1:
            errors.append(f"missing SHM attribution on {cid}")

    # 9. Per-cell Row E exhaustion stage, fail_op, fail_path_suffix, isolation, reclamation (R2-02, R2-03)
    exp_exh = ob["per_cell_exhaustion"]
    if set(cell_exhaustion.keys()) != set(exp_exh.keys()):
        errors.append(f"exhaustion cell set mismatch: missing={sorted(set(exp_exh) - set(cell_exhaustion))}")
    for cid, spec in exp_exh.items():
        elist = cell_exhaustion.get(cid, [])
        if len(elist) != 1:
            errors.append(f"exhaustion multiplicity error on {cid}: count={len(elist)}")
            continue
        d = elist[0]
        if d.get("stage") != spec["stage"] or d.get("errno") not in ("ENOSPC", "EDQUOT"):
            errors.append(f"exhaustion stage/errno mismatch on {cid}: {d}")
        if d.get("fail_op") != spec["fail_op"] or not str(d.get("fail_path", "")).endswith(spec["fail_path_suffix"]):
            errors.append(f"exhaustion failing operation/path mismatch on {cid}: got op={d.get('fail_op')} path={d.get('fail_path')} want op={spec['fail_op']} suffix={spec['fail_path_suffix']}")
        if not d.get("device_isolated") or not d.get("scratch_clean"):
            errors.append(f"exhaustion isolation/cleanup failed on {cid}: {d}")
        ab, aa, ms, ws = d.get("avail_before_open", -1), d.get("avail_after_open", -1), d.get("main_size", 0), d.get("wal_size", 0)
        if aa < ab:
            errors.append(f"scratch space not reclaimed on {cid}: {d}")
        if spec["stage"] == "stage1_scratch_mkdir" and ab > 4096:
            errors.append(f"stage1 avail_before_open > 4096 on {cid}: {d}")
        elif spec["stage"] == "stage2_partial_main_copy" and not (0 < ab < ms):
            errors.append(f"stage2 avail_before_open outside (0, main_size) on {cid}: {d}")
        elif spec["stage"] == "stage3_partial_wal_copy" and not (ms < ab < ms + ws):
            errors.append(f"stage3 avail_before_open outside (main_size, main_size+wal_size) on {cid}: {d}")

    # 10. Substantive before/after file observations for every required cell
    for cid in exp_outcomes:
        lbs = files_by_case.get(cid, set())
        if "before" not in lbs or not (lbs & {"after", "after-live", "after-rejection"}):
            errors.append(f"missing substantive before/after file observations on {cid}")

    return {
        "ok": not errors,
        "commands_verified": len(execs),
        "cells_verified": len(cell_outcomes),
        "parity_verified": len(parity_outcomes),
        "ordinary_snapshots_verified": sum(ord_snaps.values()),
        "parity_snapshots_verified": sum(par_snaps.values()),
        "total_snapshots_verified": total_snaps,
        "barriers_verified": sum(len(v) for v in cell_barriers.values()),
        "helpers_verified": sum(len(v) for v in cell_helpers.values()),
        "exhaustion_verified": len(cell_exhaustion),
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
