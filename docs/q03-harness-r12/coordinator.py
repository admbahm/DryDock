#!/usr/bin/env python3
"""Q03 Harness Revision 012 Operational Coordinator (R11-01, R11-02, R11-03, R11-04).

Single, complete, reviewable operational entry point connecting all approved components through
a 14-step controlled, exception-safe lifecycle. Default mode is `validate_only` (disabled).

Key R12 architectural guarantees:
- R11-01: Complete production-facing operational binding via `build_coordinator_for_cli(ns)` when
  explicitly authorized (`--mode execute --enable-operational-handlers`), including default APFS
  preparation & cleanup adapters bound to `apfs_lifecycle.py`, launcher, external verifier,
  reconciler, and outer evidence sealer.
- R11-02: Strict immutability of the sealed inner runner evidence directory (`evidence_dir`).
  Coordinator records, outer manifest (`outer-manifest.sha256`), and external post-seal record
  (`<op_root>/<attempt_id>-outer-post-seal.json`) live strictly OUTSIDE `evidence_dir`.
  Inner `evidence_dir/manifest.sha256` is verified BOTH immediately after runner completion AND
  after coordinator reporting, cleanup, and outer sealing; both digests must match.
- R11-03: Authoritative runner behavioral outcome extracted from verified runner evidence
  (`outer_dir/<attempt_id>-exit.json`, `evidence_dir/STOP.json`, `evidence_dir/executions.jsonl`)
  rather than synthetic launcher return fields. Affirmative verified PASS is mandatory;
  demonstrated behavioral FAIL is preserved even when cleanup or sealing also fails.
- R11-04: Incremental ownership registration (`owned_sink`) and exception-safe handling across
  every phase boundary, with best-effort emergency disposition preservation when outer_dir fails.
"""
import argparse
import inspect
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import apfs_lifecycle as apfs
import attempt_ledger as ledger
import checks
import launch
import preflight
import reconcile


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_run_cmd(_step: str, argv: List[str]) -> Tuple[int, str, str]:
    proc = subprocess.run(argv, capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def default_apfs_prepare(
    approval: Dict[str, Any],
    owned_sink: List[Dict[str, Any]],
    *,
    run_cmd_fn: Callable[[str, List[str]], Tuple[int, str, str]] = _default_run_cmd,
    stat_fn: Callable[[Any], Any] = os.stat,
    statvfs_fn: Callable[[Any], Any] = os.statvfs,
    iterdir_fn: Callable[[Path], Sequence[str]] = lambda p: sorted(e.name for e in p.iterdir()),
    mkdir_fn: Callable[[Path], None] = lambda p: p.mkdir(parents=True, exist_ok=True),
    host_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """R11-01 & R11-04: Reviewed production-facing 3-device APFS preparation adapter with incremental ownership."""
    cap_root = Path(approval["capped_scratch_mount"])
    attempt_id = str(approval["attempt_id"])
    stage_names = ("stage1_scratch_mkdir", "stage2_partial_main_copy", "stage3_partial_wal_copy")
    errors: List[str] = []

    mb_rc, mb_out, mb_err = run_cmd_fn("MOUNT_BEFORE", ["/sbin/mount"])
    hb_rc, hb_out, hb_err = run_cmd_fn("HDIUTIL_INFO_BEFORE", ["/usr/bin/hdiutil", "info"])
    if mb_rc != 0:
        return {"ok": False, "owned_resources": owned_sink, "errors": [f"pre-mount inventory failed rc={mb_rc}: {mb_err}"]}
    if hb_rc != 0:
        return {"ok": False, "owned_resources": owned_sink, "errors": [f"pre-hdiutil inventory failed rc={hb_rc}: {hb_err}"]}

    hp = host_path if host_path is not None else Path(approval["evidence_dir"]).parent
    host_st = stat_fn(hp)
    host_vfs = statvfs_fn(hp)
    host_avail = host_vfs.f_bavail * host_vfs.f_frsize

    mkdir_fn(cap_root)
    prior_devs: List[int] = []
    stage_obs: List[Dict[str, Any]] = []

    for idx, sname in enumerate(stage_names, 1):
        img = cap_root / f"{attempt_id}-stage{idx}.dmg"
        mnt = cap_root / sname
        mkdir_fn(mnt)
        canon_mnt = mnt.resolve()
        # Register ownership INCREMENTALLY BEFORE image creation (R11-04)
        res = apfs.new_owned_resource(idx, img, mnt, canonical_mount_path=canon_mnt)
        res["mounts_before_rc"] = mb_rc
        res["mounts_before_stdout"] = mb_out
        res["hdi_before_rc"] = hb_rc
        res["hdi_before_stdout"] = hb_out
        owned_sink.append(res)

        c_rc, c_out, c_err = run_cmd_fn(
            f"CREATE_STAGE_{idx}",
            ["/usr/sbin/diskutil", "image", "create", "blank", "--format", "RAW", "--size", "16MiB", "--volumeName", f"DDR12_S{idx}", "-fs", "APFS", str(img)],
        )
        if c_rc != 0:
            errors.append(f"stage {idx} image create failed rc={c_rc}: {(c_err or c_out).strip()}")
            break

        a_rc, a_out, a_err = run_cmd_fn(
            f"ATTACH_STAGE_{idx}",
            ["/usr/sbin/diskutil", "image", "attach", "--nobrowse", "--mountPoint", str(mnt), str(img)],
        )
        apfs.record_attach_outcome(res, a_rc)
        if a_rc != 0:
            errors.append(f"stage {idx} image attach failed rc={a_rc} (state={res['state']}): {(a_err or a_out).strip()}")
            break

        m_rc, m_out, _ = run_cmd_fn(f"MOUNT_STAGE_{idx}", ["/sbin/mount"])
        st = stat_fn(canon_mnt)
        vfs = statvfs_fn(canon_mnt)
        elig = apfs.evaluate_stage_eligibility(
            stage=idx,
            mount_path=mnt,
            canonical_mount_path=canon_mnt,
            mount_cmd_rc=m_rc,
            mount_stdout=m_out,
            st_dev=st.st_dev,
            host_st_dev=host_st.st_dev,
            prior_stage_devs=prior_devs,
            total_bytes=vfs.f_blocks * vfs.f_frsize,
            avail_bytes=vfs.f_bavail * vfs.f_frsize,
            f_frsize=vfs.f_frsize,
            f_bsize=vfs.f_bsize,
            host_avail_bytes=host_avail,
            directory_entries=iterdir_fn(canon_mnt),
        )
        stage_obs.append(elig)
        if not elig["ok"]:
            errors.extend(elig["errors"])
            break
        prior_devs.append(st.st_dev)

    return {
        "ok": not errors and len(stage_obs) == 3,
        "owned_resources": owned_sink,
        "stages": stage_obs,
        "mounts_before": (mb_rc, mb_out),
        "hdi_before": (hb_rc, hb_out),
        "errors": errors,
    }


def default_apfs_cleanup(
    owned_resources: List[Dict[str, Any]],
    substantive_failure: Optional[str],
    *,
    scratch_root: Optional[Path] = None,
    run_cmd_fn: Callable[[str, List[str]], Tuple[int, str, str]] = _default_run_cmd,
    unlink_fn: Callable[[Path], None] = lambda p: p.unlink(),
    rmdir_fn: Callable[[Path], None] = lambda p: p.rmdir(),
    exists_fn: Callable[[Path], bool] = lambda p: p.exists(),
) -> Dict[str, Any]:
    """R11-01: Reviewed production-facing reverse-order APFS cleanup adapter bound to apfs_lifecycle."""
    mb_rc = owned_resources[0].get("mounts_before_rc", 0) if owned_resources else 0
    mb_out = owned_resources[0].get("mounts_before_stdout", "") if owned_resources else ""
    hb_rc = owned_resources[0].get("hdi_before_rc", 0) if owned_resources else 0
    hb_out = owned_resources[0].get("hdi_before_stdout", "") if owned_resources else ""
    sroot = scratch_root if scratch_root is not None else (Path(owned_resources[0]["mount_path"]).parent if owned_resources else Path("/nonexistent"))
    return apfs.cleanup_owned_resources(
        owned_resources=owned_resources,
        scratch_root=sroot,
        mounts_before_rc=mb_rc,
        mounts_before_stdout=mb_out,
        hdi_before_rc=hb_rc,
        hdi_before_stdout=hb_out,
        run_cmd_fn=run_cmd_fn,
        unlink_fn=unlink_fn,
        rmdir_fn=rmdir_fn,
        exists_fn=exists_fn,
        substantive_failure=substantive_failure,
    )


def default_launcher_exec(
    argv: List[str],
    _verified_inputs: Dict[str, Any],
    *,
    run_fn: Callable[..., Any] = subprocess.run,
) -> Dict[str, Any]:
    """R11-03: Reviewed production-facing launcher handler returning ONLY actual process fields (no synthetic verdict)."""
    proc = run_fn(argv, capture_output=True, text=True)
    return {
        "launcher_exit": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


def verify_inner_manifest(evidence_dir: Path) -> Dict[str, Any]:
    """R11-02: Verify sealed inner runner evidence directory manifest & exact membership without mutating it."""
    if not evidence_dir.exists() or not evidence_dir.is_dir():
        return {"ok": False, "manifest_sha256": "", "errors": [f"R11-02 inner evidence_dir missing: {evidence_dir}"]}
    errs = checks.verify_directory_manifest(evidence_dir, "manifest.sha256")
    mf = evidence_dir / "manifest.sha256"
    mf_sha = preflight.sha256_file(mf) if mf.exists() and mf.is_file() else ""
    return {"ok": not errs and bool(mf_sha), "manifest_sha256": mf_sha, "errors": errs}


def default_external_verify(evidence_dir: Path, outer_dir: Path, attempt_id: str) -> Dict[str, Any]:
    """R11-02 & R11-03: Independent external evidence verifier using launch.verify_external_evidence + inner manifest."""
    exit_path = outer_dir / f"{attempt_id}-exit.json"
    out_path = outer_dir / f"{attempt_id}.out"
    if not exit_path.exists() or not out_path.exists():
        return {
            "ok": False,
            "runner_exit": None,
            "inner_manifest_sha256": "",
            "errors": [f"R10-03 missing outer launcher evidence ({exit_path} / {out_path})"],
        }
    try:
        exit_obj = json.loads(exit_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "runner_exit": None, "inner_manifest_sha256": "", "errors": [f"R11-03 malformed exit.json: {exc}"]}
    runner_exit = exit_obj.get("exit")
    if not isinstance(runner_exit, int) or isinstance(runner_exit, bool):
        return {"ok": False, "runner_exit": None, "inner_manifest_sha256": "", "errors": [f"R11-03 missing/invalid runner exit in {exit_path}"]}
    ext = launch.verify_external_evidence(evidence_dir, runner_exit, out_path.read_bytes())
    ext["wrapper_exit_record"] = exit_obj
    ext["inner_manifest_sha256"] = ext.get("actual_manifest_sha256", "")
    return ext


def extract_authoritative_runner_outcome(
    evidence_dir: Path,
    outer_dir: Path,
    attempt_id: str,
    external_verify_result: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """R11-03: Authoritatively derive runner_exit and runner_verdict from actual runner evidence (NEVER exit code alone)."""
    errors: List[str] = []
    runner_exit: Optional[int] = None
    if isinstance(external_verify_result, dict) and isinstance(external_verify_result.get("runner_exit"), int):
        runner_exit = external_verify_result["runner_exit"]
    else:
        exit_p = outer_dir / f"{attempt_id}-exit.json"
        if exit_p.exists():
            try:
                eobj = json.loads(exit_p.read_text(encoding="utf-8"))
                if isinstance(eobj.get("exit"), int) and not isinstance(eobj.get("exit"), bool):
                    runner_exit = eobj["exit"]
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f"R11-03 unreadable exit record {exit_p}: {exc}")

    # 1. Check STOP.json first (authoritative preserved behavioral FAIL or INCONCLUSIVE)
    stop_p = evidence_dir / "STOP.json"
    if stop_p.exists():
        try:
            stop_obj = json.loads(stop_p.read_text(encoding="utf-8"))
            sv = stop_obj.get("verdict") if isinstance(stop_obj, dict) else None
            if sv in ("FAIL", "INCONCLUSIVE"):
                return {
                    "runner_exit": runner_exit,
                    "runner_verdict": sv,
                    "source": "STOP.json",
                    "stop_record": stop_obj,
                    "errors": errors,
                }
            errors.append(f"R11-03 malformed STOP.json verdict: {sv!r}")
            return {"runner_exit": runner_exit, "runner_verdict": "MALFORMED", "source": "STOP.json", "errors": errors}
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"R11-03 malformed STOP.json: {exc}")
            return {"runner_exit": runner_exit, "runner_verdict": "MALFORMED", "source": "STOP.json", "errors": errors}

    # 2. Without STOP.json, require affirmative verified PASS in executions.jsonl
    exec_p = evidence_dir / "executions.jsonl"
    if not exec_p.exists():
        errors.append(f"R11-03 missing behavioral evidence {exec_p}")
        return {"runner_exit": runner_exit, "runner_verdict": "MISSING", "source": "executions.jsonl", "errors": errors}
    try:
        lines = [l for l in exec_p.read_text(encoding="utf-8").splitlines() if l.strip()]
        if not lines:
            errors.append("R11-03 empty executions.jsonl")
            return {"runner_exit": runner_exit, "runner_verdict": "MALFORMED", "source": "executions.jsonl", "errors": errors}
        recs = [json.loads(l) for l in lines]
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"R11-03 malformed executions.jsonl: {exc}")
        return {"runner_exit": runner_exit, "runner_verdict": "MALFORMED", "source": "executions.jsonl", "errors": errors}

    for r in recs:
        if not isinstance(r, dict):
            errors.append("R11-03 non-object record in executions.jsonl")
            return {"runner_exit": runner_exit, "runner_verdict": "MALFORMED", "source": "executions.jsonl", "errors": errors}
        rv = r.get("verdict")
        if rv == "FAIL":
            return {"runner_exit": runner_exit, "runner_verdict": "FAIL", "source": "executions.jsonl", "errors": errors}
        if rv == "INCONCLUSIVE":
            return {"runner_exit": runner_exit, "runner_verdict": "INCONCLUSIVE", "source": "executions.jsonl", "errors": errors}
        if rv != "PASS" or r.get("exit") != 0:
            errors.append(f"R11-03 non-PASS execution record: id={r.get('id')!r} verdict={rv!r} exit={r.get('exit')!r}")
            return {"runner_exit": runner_exit, "runner_verdict": "MALFORMED", "source": "executions.jsonl", "errors": errors}

    return {"runner_exit": runner_exit, "runner_verdict": "PASS", "source": "executions.jsonl", "errors": errors}


def default_reconcile(harness_dir: Path, evidence_dir: Path, outer_dir: Path) -> Dict[str, Any]:
    return reconcile.reconcile(harness_dir / "cases.json", harness_dir / "matrix.json", evidence_dir, outer_dir)


def default_outer_seal(
    outer_dir: Path,
    evidence_dir: Path,
    post_seal_path: Path,
    coordinator_record: Dict[str, Any],
    inner_manifest_before_sha256: str,
) -> Dict[str, Any]:
    """R11-02: Seal outer administrative evidence packet WITHOUT touching sealed inner evidence_dir.

    Writes coordinator-record.json (marked PRELIMINARY_UNSEALED) into outer_dir, generates
    outer-manifest.sha256, verifies outer-manifest.sha256, re-verifies inner evidence_dir/manifest.sha256
    matches inner_manifest_before_sha256, and writes an external post-seal record outside both directories.
    """
    errors: List[str] = []
    outer_dir.mkdir(parents=True, exist_ok=True)
    rec = dict(coordinator_record)
    rec["sealing_status"] = "PRELIMINARY_UNSEALED"
    rec["recorded_utc"] = _now_utc()

    coord_rec_path = outer_dir / "coordinator-record.json"
    coord_rec_path.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")

    # Build outer-manifest.sha256 (non-self-referential: excludes outer-manifest.sha256)
    outer_files = sorted(p for p in outer_dir.rglob("*") if p.is_file() and p.name != "outer-manifest.sha256")
    outer_mf = outer_dir / "outer-manifest.sha256"
    outer_mf.write_text(
        "\n".join(f"{preflight.sha256_file(p)}  {p.relative_to(outer_dir)}" for p in outer_files) + "\n",
        encoding="utf-8",
    )
    outer_mf_sha = preflight.sha256_file(outer_mf)

    # Verify outer manifest
    outer_chk_errs = checks.verify_directory_manifest(outer_dir, "outer-manifest.sha256")
    errors.extend(outer_chk_errs)

    # Re-verify inner runner manifest immutability AFTER outer sealing
    inner_after = verify_inner_manifest(evidence_dir)
    if inner_manifest_before_sha256:
        if not inner_after["ok"]:
            errors.extend(inner_after["errors"])
        elif inner_after["manifest_sha256"] != inner_manifest_before_sha256:
            errors.append(
                f"R11-02 inner manifest mutated during coordinator lifecycle: "
                f"before={inner_manifest_before_sha256} after={inner_after['manifest_sha256']}"
            )

    post_seal_obj = {
        "verified_utc": _now_utc(),
        "outer_dir": str(outer_dir),
        "outer_manifest_sha256": outer_mf_sha,
        "outer_entries": len(outer_files),
        "outer_manifest_ok": not outer_chk_errs,
        "inner_evidence_dir": str(evidence_dir),
        "inner_manifest_before_sha256": inner_manifest_before_sha256,
        "inner_manifest_after_sha256": inner_after["manifest_sha256"],
        "inner_manifest_unchanged": bool(inner_manifest_before_sha256) and (inner_after["manifest_sha256"] == inner_manifest_before_sha256) and inner_after["ok"],
        "post_seal_verified": not errors,
        "errors": errors,
    }
    post_seal_path.write_text(json.dumps(post_seal_obj, indent=2) + "\n", encoding="utf-8")
    return {
        "ok": not errors,
        "outer_manifest_sha256": outer_mf_sha,
        "post_seal_path": str(post_seal_path),
        "post_seal_sha256": preflight.sha256_file(post_seal_path),
        "inner_manifest_after_sha256": inner_after["manifest_sha256"],
        "inner_manifest_unchanged": post_seal_obj["inner_manifest_unchanged"],
        "errors": errors,
    }


def determine_terminal_disposition(
    *,
    preflight_ok: bool,
    staging_ok: bool,
    attempt_available: bool,
    apfs_prep_ok: bool,
    continuity_ok: bool,
    argv_ok: bool,
    dispatched: bool,
    launcher_exception: Optional[str],
    launcher_exit: Optional[int],
    runner_exit: Optional[int],
    runner_verdict: Optional[str],
    external_evidence_ok: Optional[bool],
    reconcile_ok: Optional[bool],
    cleanup_ok: bool,
    outstanding_obligations: List[Any],
    sealing_ok: Optional[bool],
    first_substantive_failure: Optional[str],
) -> Dict[str, Any]:
    """R11-03: Definitive terminal disposition precedence table.

    - Preserves demonstrated behavioral FAIL even when launcher, cleanup, or sealing also fails.
    - Requires affirmative runner_verdict == 'PASS' alongside zero exits, external evidence,
      reconciliation, cleanup, and outer/inner sealing before declaring PASS.
    """
    if not preflight_ok:
        return {"classification": "PREFLIGHT_REFUSAL", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if not staging_ok:
        return {"classification": "MEASUREMENT_STAGING_REFUSAL", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if not attempt_available:
        return {"classification": "ATTEMPT_REUSE_REFUSED", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if not apfs_prep_ok:
        return {"classification": "APFS_PREPARATION_FAILURE", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if not continuity_ok:
        return {"classification": "CONTINUITY_REFUSAL", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if not argv_ok:
        return {"classification": "INVALID_LAUNCHER_ARGV", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if not dispatched:
        return {"classification": "HANDOFF_REFUSAL", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if launcher_exception is not None:
        return {"classification": "LAUNCHER_EXCEPTION", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    # Demonstrated behavioral FAIL ALWAYS takes precedence over wrapper/cleanup/sealing errors (R11-03)
    if runner_verdict == "FAIL":
        return {"classification": "RUNNER_BEHAVIORAL_FAIL", "verdict": "FAIL", "first_substantive_failure": first_substantive_failure}
    if runner_verdict == "INCONCLUSIVE":
        return {"classification": "RUNNER_INCONCLUSIVE", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if runner_exit is None:
        return {"classification": "MISSING_RUNNER_EXIT", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if runner_exit != 0:
        return {"classification": "RUNNER_NONZERO_EXIT", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if launcher_exit != 0:
        return {"classification": "LAUNCHER_NONZERO_EXIT", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if runner_verdict != "PASS":
        return {"classification": "MISSING_OR_MALFORMED_RUNNER_VERDICT", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if external_evidence_ok is not True:
        return {"classification": "EXTERNAL_EVIDENCE_FAILURE", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if reconcile_ok is not True:
        return {"classification": "RECONCILIATION_FAILURE", "verdict": "FAIL", "first_substantive_failure": first_substantive_failure}
    if not cleanup_ok or outstanding_obligations:
        return {"classification": "CLEANUP_FAILURE", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if sealing_ok is not True:
        return {"classification": "SEALING_FAILURE", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    return {"classification": "OPERATIONAL_VALIDATION_PASS", "verdict": "PASS", "first_substantive_failure": None}


class OperationalCoordinator:
    """R11-01..R11-04: Complete exception-safe operational coordinator with full DI & reviewed defaults."""

    def __init__(
        self,
        *,
        apfs_prepare_fn: Optional[Callable[..., Dict[str, Any]]] = None,
        apfs_cleanup_fn: Optional[Callable[[List[Dict[str, Any]], Optional[str]], Dict[str, Any]]] = None,
        launcher_exec_fn: Optional[Callable[[List[str], Dict[str, Any]], Dict[str, Any]]] = None,
        external_verify_fn: Optional[Callable[[Path, Path, str], Dict[str, Any]]] = None,
        reconcile_fn: Optional[Callable[[Path, Path, Path], Dict[str, Any]]] = None,
        final_seal_fn: Optional[Callable[..., Dict[str, Any]]] = None,
        argv_builder_fn: Optional[Callable[..., List[str]]] = None,
        pre_dispatch_hook: Optional[Callable[[], None]] = None,
        post_reserve_hook: Optional[Callable[[], None]] = None,
        use_production_defaults: bool = False,
    ) -> None:
        self.use_production_defaults = use_production_defaults
        self.apfs_prepare_fn = apfs_prepare_fn or (default_apfs_prepare if use_production_defaults else None)
        self.apfs_cleanup_fn = apfs_cleanup_fn or (default_apfs_cleanup if use_production_defaults else None)
        self.launcher_exec_fn = launcher_exec_fn or (default_launcher_exec if use_production_defaults else None)
        self.external_verify_fn = external_verify_fn or (default_external_verify if use_production_defaults else None)
        self.reconcile_fn = reconcile_fn or (default_reconcile if use_production_defaults else None)
        self.final_seal_fn = final_seal_fn or (default_outer_seal if use_production_defaults else None)
        self.argv_builder_fn = argv_builder_fn or preflight.build_launcher_argv
        self.pre_dispatch_hook = pre_dispatch_hook
        self.post_reserve_hook = post_reserve_hook

    def bound_handlers_summary(self) -> Dict[str, bool]:
        return {
            "apfs_prepare": self.apfs_prepare_fn is not None,
            "apfs_cleanup": self.apfs_cleanup_fn is not None,
            "launcher_exec": self.launcher_exec_fn is not None,
            "external_verify": self.external_verify_fn is not None,
            "reconcile": self.reconcile_fn is not None,
            "final_seal": self.final_seal_fn is not None,
        }

    def run(
        self,
        *,
        mode: str = "validate_only",
        harness_dir: Path,
        approval_path: Path,
        outer_dir: Path,
        op_root: Path,
        ledger_dir: Path,
        preserve_manifest_bytes: bytes,
        build_provenance_path: Optional[Path] = None,
        measurement_provenance_path: Optional[Path] = None,
        measurement_staging_path: Optional[Path] = None,
        expected_immutable_measurement_sha256: str = preflight.APPROVED_C1A3_FIXTURE_SIZES_SHA256,
        expected_original_measurement_path: Optional[Path] = None,
        expected_harness_manifest_sha256: Optional[str] = None,
        expected_build_provenance_sha256: Optional[str] = None,
        expected_measurement_provenance_sha256: Optional[str] = None,
        timeout_sec: int = 900,
    ) -> Dict[str, Any]:
        trace: List[str] = []
        errors: List[str] = []
        secondary_errors: List[str] = []
        first_substantive: Optional[str] = None

        def record_failure(msg: str, secondary: bool = False) -> None:
            nonlocal first_substantive
            if secondary:
                secondary_errors.append(msg)
            errors.append(msg)
            if first_substantive is None:
                first_substantive = msg

        # Steps 1-4: Preflight (exception-safe)
        trace.append("STEP_1_4_PREFLIGHT")
        try:
            pf = preflight.run_preflight(
                harness_dir=harness_dir,
                approval_path=approval_path,
                outer_dir=outer_dir,
                op_root=op_root,
                preserve_manifest_bytes=preserve_manifest_bytes,
                mode="validate_only",
                expected_harness_manifest_sha256=expected_harness_manifest_sha256,
                build_provenance_path=build_provenance_path,
                measurement_provenance_path=measurement_provenance_path,
                expected_build_provenance_sha256=expected_build_provenance_sha256,
                expected_measurement_provenance_sha256=expected_measurement_provenance_sha256,
            )
        except Exception as exc:
            pf = {"ok": False, "errors": [f"R11-04 preflight raised exception: {exc}"]}

        if not pf["ok"]:
            for e in pf["errors"]:
                record_failure(e)
            disp = determine_terminal_disposition(
                preflight_ok=False, staging_ok=False, attempt_available=False, apfs_prep_ok=False,
                continuity_ok=False, argv_ok=False, dispatched=False, launcher_exception=None,
                launcher_exit=None, runner_exit=None, runner_verdict=None, external_evidence_ok=None,
                reconcile_ok=None, cleanup_ok=True, outstanding_obligations=[], sealing_ok=None,
                first_substantive_failure=first_substantive,
            )
            return {
                "ok": False, "mode": mode, "trace": trace, "dispatched": False,
                "attempt_state": ledger.ATTEMPT_UNUSED, "cleanup_ok": True, "outstanding_obligations": [],
                "errors": errors, "secondary_errors": secondary_errors, **disp,
            }

        approval = json.loads(approval_path.read_text(encoding="utf-8"))
        attempt_id = approval["attempt_id"]
        evidence_dir = Path(approval["evidence_dir"])
        verified_inputs = pf["verified_inputs"]

        if mode == "execute" and approval.get("execution_authorized") is not True:
            record_failure("C1A-02 execution_authorized is false; operational dispatch refused")
            disp = determine_terminal_disposition(
                preflight_ok=False, staging_ok=False, attempt_available=False, apfs_prep_ok=False,
                continuity_ok=False, argv_ok=False, dispatched=False, launcher_exception=None,
                launcher_exit=None, runner_exit=None, runner_verdict=None, external_evidence_ok=None,
                reconcile_ok=None, cleanup_ok=True, outstanding_obligations=[], sealing_ok=None,
                first_substantive_failure=first_substantive,
            )
            return {
                "ok": False, "mode": mode, "trace": trace, "dispatched": False,
                "attempt_state": ledger.ATTEMPT_UNUSED, "cleanup_ok": True, "outstanding_obligations": [],
                "errors": errors, "secondary_errors": secondary_errors, **disp,
            }

        # Step 3b: Immutable measurement staging verification (R10-04)
        staging_ok = True
        if mode == "execute" or measurement_staging_path is not None:
            trace.append("STEP_3B_MEASUREMENT_STAGING")
            try:
                if measurement_provenance_path is None or measurement_staging_path is None:
                    staging_ok = False
                    record_failure("R10-04 execute mode requires both measurement_provenance_path and measurement_staging_path")
                else:
                    mp_res = preflight.load_verified_measurement_provenance(
                        measurement_provenance_path, verified_inputs["approved_measurement_provenance_sha256"]
                    )
                    if not mp_res["ok"]:
                        staging_ok = False
                        for e in mp_res["errors"]:
                            record_failure(e)
                    else:
                        stg_errs = preflight.validate_measurement_staging(
                            staging_record_path=measurement_staging_path,
                            staged_fixture_sizes_path=Path(approval["fixture_sizes_path"]),
                            approval=approval,
                            measurement_provenance=mp_res["record"],
                            expected_immutable_original_sha256=expected_immutable_measurement_sha256,
                            expected_original_path=expected_original_measurement_path,
                        )
                        if stg_errs:
                            staging_ok = False
                            for e in stg_errs:
                                record_failure(e)
            except Exception as exc:
                staging_ok = False
                record_failure(f"R11-04 measurement staging verification raised exception: {exc}")

        if not staging_ok:
            disp = determine_terminal_disposition(
                preflight_ok=True, staging_ok=False, attempt_available=False, apfs_prep_ok=False,
                continuity_ok=False, argv_ok=False, dispatched=False, launcher_exception=None,
                launcher_exit=None, runner_exit=None, runner_verdict=None, external_evidence_ok=None,
                reconcile_ok=None, cleanup_ok=True, outstanding_obligations=[], sealing_ok=None,
                first_substantive_failure=first_substantive,
            )
            return {
                "ok": False, "mode": mode, "trace": trace, "dispatched": False,
                "attempt_state": ledger.ATTEMPT_UNUSED, "cleanup_ok": True, "outstanding_obligations": [],
                "errors": errors, "secondary_errors": secondary_errors, **disp,
            }

        # Step 5: Persistent attempt-consumption inspection
        trace.append("STEP_5_ATTEMPT_INSPECT")
        try:
            att_info = ledger.inspect_attempt(ledger_dir, attempt_id, outer_dir=outer_dir)
        except Exception as exc:
            att_info = {"reusable": False, "state": ledger.ATTEMPT_UNRESOLVED, "reason": f"R11-04 attempt inspect exception: {exc}"}

        if not att_info["reusable"]:
            record_failure(att_info["reason"] or f"R10-05 attempt {attempt_id} not reusable ({att_info['state']})")
            disp = determine_terminal_disposition(
                preflight_ok=True, staging_ok=True, attempt_available=False, apfs_prep_ok=False,
                continuity_ok=False, argv_ok=False, dispatched=False, launcher_exception=None,
                launcher_exit=None, runner_exit=None, runner_verdict=None, external_evidence_ok=None,
                reconcile_ok=None, cleanup_ok=True, outstanding_obligations=[], sealing_ok=None,
                first_substantive_failure=first_substantive,
            )
            return {
                "ok": False, "mode": mode, "trace": trace, "dispatched": False,
                "attempt_state": att_info["state"], "cleanup_ok": True, "outstanding_obligations": [],
                "errors": errors, "secondary_errors": secondary_errors, **disp,
            }

        if mode == "validate_only":
            trace.append("VALIDATE_ONLY_STOP")
            return {
                "ok": True,
                "mode": mode,
                "classification": "STRUCTURAL_VALIDATION_PASS",
                "verdict": "STRUCTURAL_VALIDATION_ONLY",
                "first_substantive_failure": None,
                "trace": trace,
                "dispatched": False,
                "attempt_state": ledger.ATTEMPT_UNUSED,
                "cleanup_ok": True,
                "outstanding_obligations": [],
                "verified_inputs": verified_inputs,
                "errors": [],
                "secondary_errors": [],
            }

        # Verify all 6 operational handlers are bound before any resource mutation (R11-01)
        missing_handlers = [k for k, ok in self.bound_handlers_summary().items() if not ok]
        if missing_handlers:
            record_failure(f"R11-01 missing required operational handlers: {', '.join(missing_handlers)}")
            disp = determine_terminal_disposition(
                preflight_ok=True, staging_ok=True, attempt_available=True, apfs_prep_ok=False,
                continuity_ok=False, argv_ok=False, dispatched=False, launcher_exception=None,
                launcher_exit=None, runner_exit=None, runner_verdict=None, external_evidence_ok=None,
                reconcile_ok=None, cleanup_ok=True, outstanding_obligations=[], sealing_ok=None,
                first_substantive_failure=first_substantive,
            )
            return {
                "ok": False, "mode": mode, "trace": trace, "dispatched": False,
                "attempt_state": ledger.ATTEMPT_UNUSED, "cleanup_ok": True, "outstanding_obligations": [],
                "errors": errors, "secondary_errors": secondary_errors, **disp,
            }

        owned_resources: List[Dict[str, Any]] = []
        apfs_prep_ok = False
        continuity_ok = False
        argv_ok = False
        dispatched = False
        launcher_exception: Optional[str] = None
        launcher_exit: Optional[int] = None
        runner_exit: Optional[int] = None
        runner_verdict: Optional[str] = None
        external_evidence_ok: Optional[bool] = None
        reconcile_ok: Optional[bool] = None
        sealing_ok: Optional[bool] = None
        cleanup_ok = True
        outstanding_obligations: List[Any] = []
        attempt_state = ledger.ATTEMPT_UNUSED
        launcher_argv: Optional[List[str]] = None
        inner_manifest_before_sha = ""
        outer_seal_res: Optional[Dict[str, Any]] = None

        try:
            # Steps 6-7: Incremental-ownership APFS preparation (R11-04)
            trace.append("STEP_6_7_APFS_PREPARE")
            try:
                sig = inspect.signature(self.apfs_prepare_fn)
                if len(sig.parameters) >= 2:
                    prep_res = self.apfs_prepare_fn(approval, owned_resources)
                else:
                    prep_res = self.apfs_prepare_fn(approval)
                    for r in prep_res.get("owned_resources", []):
                        if r not in owned_resources:
                            owned_resources.append(r)
                if not prep_res.get("ok"):
                    for e in prep_res.get("errors", ["APFS preparation failed"]):
                        record_failure(e)
                else:
                    apfs_prep_ok = True
            except Exception as exc:
                record_failure(f"R11-04 APFS preparation raised exception: {exc}")

            # Step 8: Final continuity + argv contract + atomic persistent reservation
            if apfs_prep_ok:
                trace.append("STEP_8_FINAL_CONTINUITY_AND_RESERVE")
                try:
                    if self.pre_dispatch_hook is not None:
                        self.pre_dispatch_hook()
                    cont_errs = preflight.verify_handoff_continuity(
                        verified_inputs=verified_inputs,
                        harness_dir=harness_dir,
                        approval_path=approval_path,
                        approval=approval,
                        build_provenance_path=build_provenance_path,
                        measurement_provenance_path=measurement_provenance_path,
                        expected_build_provenance_sha256=verified_inputs["approved_build_provenance_sha256"],
                        expected_measurement_provenance_sha256=verified_inputs["approved_measurement_provenance_sha256"],
                        expected_harness_manifest_sha256=verified_inputs["harness_manifest_sha256"],
                    )
                    mp_final = preflight.load_verified_measurement_provenance(
                        measurement_provenance_path, verified_inputs["approved_measurement_provenance_sha256"]
                    )
                    if not mp_final["ok"]:
                        cont_errs.extend(mp_final["errors"])
                    else:
                        cont_errs.extend(
                            preflight.validate_measurement_staging(
                                staging_record_path=measurement_staging_path,
                                staged_fixture_sizes_path=Path(approval["fixture_sizes_path"]),
                                approval=approval,
                                measurement_provenance=mp_final["record"],
                                expected_immutable_original_sha256=expected_immutable_measurement_sha256,
                                expected_original_path=expected_original_measurement_path,
                            )
                        )
                    if cont_errs:
                        for e in cont_errs:
                            record_failure(e)
                    else:
                        continuity_ok = True
                except Exception as exc:
                    record_failure(f"R11-04 final continuity raised exception: {exc}")

            if continuity_ok:
                try:
                    launcher_argv = self.argv_builder_fn(
                        harness_dir=harness_dir,
                        outer_dir=outer_dir,
                        evidence_dir=evidence_dir,
                        approval_path=approval_path,
                        attempt_id=attempt_id,
                        timeout_sec=timeout_sec,
                    )
                    argv_errs = preflight.validate_launcher_argv_contract(
                        launcher_argv,
                        harness_dir=harness_dir,
                        outer_dir=outer_dir,
                        evidence_dir=evidence_dir,
                        approval_path=approval_path,
                        attempt_id=attempt_id,
                        timeout_sec=timeout_sec,
                    )
                    if argv_errs:
                        for e in argv_errs:
                            record_failure(e)
                    else:
                        argv_ok = True
                except Exception as exc:
                    record_failure(f"R11-04 argv validation raised exception: {exc}")

            if argv_ok:
                try:
                    res_att = ledger.reserve_attempt(
                        ledger_dir,
                        attempt_id,
                        approval_sha256=verified_inputs["approval_sha256"],
                        harness_manifest_sha256=verified_inputs["harness_manifest_sha256"],
                        outer_dir=outer_dir,
                    )
                    if not res_att["ok"]:
                        attempt_state = res_att["state"]
                        record_failure(res_att["error"])
                    else:
                        attempt_state = ledger.ATTEMPT_RESERVED
                        if self.post_reserve_hook is not None:
                            try:
                                self.post_reserve_hook()
                            except Exception as exc:
                                attempt_state = ledger.ATTEMPT_INTERRUPTED
                                ledger.transition_attempt(
                                    ledger_dir, attempt_id, ledger.ATTEMPT_INTERRUPTED, note=f"interrupted before handoff: {exc}"
                                )
                                record_failure(f"R10-05 interrupted between reservation and launcher handoff: {exc}")
                except Exception as exc:
                    attempt_state = ledger.ATTEMPT_UNRESOLVED
                    record_failure(f"R11-04 attempt reservation raised exception: {exc}")

            # Steps 9-10: Single launcher handoff
            if attempt_state == ledger.ATTEMPT_RESERVED:
                trace.append("STEP_9_10_LAUNCHER_HANDOFF")
                dispatched = True
                ledger.transition_attempt(ledger_dir, attempt_id, ledger.ATTEMPT_CONSUMED, note="launcher handoff dispatched")
                attempt_state = ledger.ATTEMPT_CONSUMED
                try:
                    lres = self.launcher_exec_fn(launcher_argv, verified_inputs)
                    if not isinstance(lres, dict) or "launcher_exit" not in lres:
                        raise ValueError(f"R11-03 incompatible launcher result schema: {lres!r}")
                    launcher_exit = lres.get("launcher_exit")
                    # Optional injected-test fields preserved ONLY if actual evidence files do not exist
                    if "runner_exit" in lres:
                        runner_exit = lres.get("runner_exit")
                    if "runner_verdict" in lres:
                        runner_verdict = lres.get("runner_verdict")
                except Exception as exc:
                    launcher_exception = str(exc)
                    record_failure(f"launcher handoff raised exception: {exc}")
                    ledger.transition_attempt(ledger_dir, attempt_id, ledger.ATTEMPT_INTERRUPTED, note=f"launcher exception: {exc}")
                    attempt_state = ledger.ATTEMPT_INTERRUPTED

            # Step 11: Independent external evidence verification, authoritative runner outcome & reconciliation
            if dispatched and launcher_exception is None:
                trace.append("STEP_11_EXTERNAL_VERIFY_AND_RECONCILE")
                ext: Dict[str, Any] = {"ok": False, "errors": ["external verifier not run"]}
                try:
                    ext = self.external_verify_fn(evidence_dir, outer_dir, attempt_id)
                    external_evidence_ok = bool(ext.get("ok"))
                    inner_manifest_before_sha = str(ext.get("inner_manifest_sha256") or ext.get("actual_manifest_sha256") or "")
                except Exception as exc:
                    external_evidence_ok = False
                    ext = {"ok": False, "errors": [f"R11-04 external verifier raised exception: {exc}"]}

                # Authoritatively extract runner_exit & runner_verdict from actual evidence when available (R11-03)
                if runner_verdict is None or (evidence_dir / "STOP.json").exists() or (evidence_dir / "executions.jsonl").exists():
                    auth = extract_authoritative_runner_outcome(evidence_dir, outer_dir, attempt_id, external_verify_result=ext)
                    if auth["runner_exit"] is not None:
                        runner_exit = auth["runner_exit"]
                    runner_verdict = auth["runner_verdict"]
                    for ae in auth["errors"]:
                        record_failure(ae)

                # Record substantive runner/launcher failures in proper precedence order
                if runner_verdict == "FAIL":
                    record_failure("runner reported behavioral verdict FAIL")
                elif runner_verdict == "INCONCLUSIVE":
                    record_failure("runner reported behavioral verdict INCONCLUSIVE")
                elif runner_exit is None:
                    record_failure("R11-03 missing authoritative runner_exit")
                elif runner_exit != 0:
                    record_failure(f"runner exited nonzero ({runner_exit})")
                elif launcher_exit != 0:
                    record_failure(f"launcher exited nonzero ({launcher_exit})")
                elif runner_verdict != "PASS":
                    record_failure(f"R11-03 missing or malformed runner behavioral verdict: {runner_verdict!r}")

                if not external_evidence_ok:
                    for e in ext.get("errors", ["external evidence verification failed"]):
                        record_failure(e)
                else:
                    try:
                        rec = self.reconcile_fn(harness_dir, evidence_dir, outer_dir)
                        reconcile_ok = bool(rec.get("ok"))
                        if not reconcile_ok:
                            for e in rec.get("errors", ["reconciliation failed"]):
                                record_failure(e)
                    except Exception as exc:
                        reconcile_ok = False
                        record_failure(f"R11-04 reconciler raised exception: {exc}")
        finally:
            # Step 12: Bounded reverse-order APFS cleanup whenever resources were owned (R11-04)
            if owned_resources:
                trace.append("STEP_12_APFS_CLEANUP")
                try:
                    cl = self.apfs_cleanup_fn(owned_resources, first_substantive)
                    cleanup_ok = bool(cl.get("ok"))
                    outstanding_obligations = list(cl.get("outstanding_obligations", []))
                    if not cleanup_ok or outstanding_obligations:
                        for e in cl.get("errors", ["APFS cleanup failed"]):
                            record_failure(e, secondary=(first_substantive is not None))
                except Exception as exc:
                    cleanup_ok = False
                    outstanding_obligations = [{"reason": f"cleanup exception: {exc}", "owned_count": len(owned_resources)}]
                    record_failure(f"R11-04 APFS cleanup raised exception: {exc}", secondary=(first_substantive is not None))

        # Step 13: Outer administrative evidence sealing & inner manifest immutability re-check (R11-02)
        if dispatched:
            trace.append("STEP_13_OUTER_SEAL_AND_INNER_RECHECK")
            pre_seal_disp = determine_terminal_disposition(
                preflight_ok=True, staging_ok=True, attempt_available=True, apfs_prep_ok=apfs_prep_ok,
                continuity_ok=continuity_ok, argv_ok=argv_ok, dispatched=dispatched,
                launcher_exception=launcher_exception, launcher_exit=launcher_exit,
                runner_exit=runner_exit, runner_verdict=runner_verdict,
                external_evidence_ok=external_evidence_ok, reconcile_ok=reconcile_ok,
                cleanup_ok=cleanup_ok, outstanding_obligations=outstanding_obligations,
                sealing_ok=True, first_substantive_failure=first_substantive,
            )
            post_seal_path = op_root / f"{attempt_id}-outer-post-seal.json"
            coord_record = {
                "attempt_id": attempt_id,
                "verified_inputs": verified_inputs,
                "launcher_exit": launcher_exit,
                "runner_exit": runner_exit,
                "runner_verdict": runner_verdict,
                "external_evidence_ok": external_evidence_ok,
                "reconcile_ok": reconcile_ok,
                "cleanup_ok": cleanup_ok,
                "outstanding_obligations": outstanding_obligations,
                "inner_manifest_before_sha256": inner_manifest_before_sha,
                "preliminary_disposition": pre_seal_disp,
            }
            try:
                sig = inspect.signature(self.final_seal_fn)
                if len(sig.parameters) >= 5:
                    outer_seal_res = self.final_seal_fn(
                        outer_dir, evidence_dir, post_seal_path, coord_record, inner_manifest_before_sha
                    )
                else:
                    outer_seal_res = self.final_seal_fn(evidence_dir, pre_seal_disp)
                sealing_ok = bool(outer_seal_res.get("ok"))
                if not sealing_ok:
                    for e in outer_seal_res.get("errors", ["outer sealing failed"]):
                        record_failure(e, secondary=(first_substantive is not None))
            except Exception as exc:
                sealing_ok = False
                record_failure(f"R11-04 outer sealing raised exception: {exc}", secondary=(first_substantive is not None))
                # Best-effort emergency preservation outside outer_dir (R11-04)
                try:
                    emerg = op_root / f"{attempt_id}-emergency-disposition.json"
                    emerg.write_text(json.dumps({"attempt_id": attempt_id, "errors": errors, "preliminary": pre_seal_disp}, indent=2) + "\n", encoding="utf-8")
                except OSError:
                    pass

        # Step 14: Definitive terminal disposition & persistent ledger finalization
        trace.append("STEP_14_TERMINAL_DISPOSITION")
        disp = determine_terminal_disposition(
            preflight_ok=True, staging_ok=True, attempt_available=True, apfs_prep_ok=apfs_prep_ok,
            continuity_ok=continuity_ok, argv_ok=argv_ok, dispatched=dispatched,
            launcher_exception=launcher_exception, launcher_exit=launcher_exit,
            runner_exit=runner_exit, runner_verdict=runner_verdict,
            external_evidence_ok=external_evidence_ok, reconcile_ok=reconcile_ok,
            cleanup_ok=cleanup_ok, outstanding_obligations=outstanding_obligations,
            sealing_ok=sealing_ok, first_substantive_failure=first_substantive,
        )
        if attempt_state == ledger.ATTEMPT_CONSUMED:
            final_att_state = ledger.ATTEMPT_COMPLETED if (cleanup_ok and sealing_ok and not outstanding_obligations) else ledger.ATTEMPT_UNRESOLVED
            try:
                tr_res = ledger.transition_attempt(
                    ledger_dir, attempt_id, final_att_state,
                    note=f"terminal classification={disp['classification']}",
                    terminal_verdict=disp["verdict"],
                )
                if tr_res["ok"]:
                    attempt_state = final_att_state
                else:
                    attempt_state = ledger.ATTEMPT_UNRESOLVED
                    record_failure(tr_res.get("error", "ledger transition failed"), secondary=True)
            except Exception as exc:
                attempt_state = ledger.ATTEMPT_UNRESOLVED
                record_failure(f"R11-04 ledger transition raised exception: {exc}", secondary=True)

        return {
            "ok": disp["verdict"] == "PASS",
            "mode": mode,
            "trace": trace,
            "dispatched": dispatched,
            "launcher_argv": launcher_argv,
            "launcher_exit": launcher_exit,
            "runner_exit": runner_exit,
            "runner_verdict": runner_verdict,
            "external_evidence_ok": external_evidence_ok,
            "reconcile_ok": reconcile_ok,
            "cleanup_ok": cleanup_ok,
            "outstanding_obligations": outstanding_obligations,
            "sealing_ok": sealing_ok,
            "outer_seal_result": outer_seal_res,
            "attempt_state": attempt_state,
            "errors": errors,
            "secondary_errors": secondary_errors,
            **disp,
        }


def build_cli_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="coordinator.py", description="Q03 R12 Operational Coordinator (disabled by default).")
    p.add_argument("--mode", default="validate_only", choices=("validate_only", "execute"))
    p.add_argument("--enable-operational-handlers", action="store_true", default=False, help="Explicitly bind production operational handlers in execute mode (never active in validate_only).")
    p.add_argument("--harness-dir", required=True, type=Path)
    p.add_argument("--approval", required=True, type=Path)
    p.add_argument("--outer-dir", required=True, type=Path)
    p.add_argument("--op-root", required=True, type=Path)
    p.add_argument("--ledger-dir", required=True, type=Path)
    p.add_argument("--preserve-manifest", required=True, type=Path)
    p.add_argument("--build-provenance", type=Path, default=None)
    p.add_argument("--measurement-provenance", type=Path, default=None)
    p.add_argument("--measurement-staging", type=Path, default=None)
    return p


def build_coordinator_for_cli(ns: argparse.Namespace) -> OperationalCoordinator:
    """R11-01: Reviewed CLI-to-handler binding. validate_only NEVER binds operational handlers."""
    bind_prod = (ns.mode == "execute") and bool(ns.enable_operational_handlers)
    return OperationalCoordinator(use_production_defaults=bind_prod)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ns = build_cli_parser().parse_args(list(argv) if argv is not None else None)
    coord = build_coordinator_for_cli(ns)
    res = coord.run(
        mode=ns.mode,
        harness_dir=ns.harness_dir,
        approval_path=ns.approval,
        outer_dir=ns.outer_dir,
        op_root=ns.op_root,
        ledger_dir=ns.ledger_dir,
        preserve_manifest_bytes=ns.preserve_manifest.read_bytes(),
        build_provenance_path=ns.build_provenance,
        measurement_provenance_path=ns.measurement_provenance,
        measurement_staging_path=ns.measurement_staging,
    )
    sys.stdout.write(json.dumps(res, indent=2) + "\n")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
