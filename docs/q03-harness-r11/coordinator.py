#!/usr/bin/env python3
"""Q03 Harness Revision 011 Operational Coordinator (R10-02, R10-03, R10-04, R10-05, Section 9).

Single, complete, reviewable operational entry point connecting all approved components through
a 14-step controlled lifecycle. Default mode is `validate_only` (execution disabled).

Lifecycle order (separating reversible validation & preparation from irreversible attempt consumption):
   1. Authorization verification (`preflight.validate_approval_semantics`)
   2. Baseline and frozen harness verification (`preflight.verify_harness_freeze`, `validate_specifications`)
   3. Approved input, provenance, and immutable measurement staging verification (`R10-04`)
   4. Operational path isolation (`preflight.validate_path_isolation`)
   5. Persistent attempt-consumption inspection (`attempt_ledger.inspect_attempt`)
      [validate_only stops here — never provisions, mutates, consumes an attempt, or dispatches]
   6. Approved 3-device APFS resource preparation (`apfs_prepare_fn` via `apfs_lifecycle`)
   7. Filesystem eligibility verification (3 distinct non-host APFS devices, empty pre-mutation, <= 16 MiB)
   8. Final continuity verification + atomic persistent attempt reservation (`RESERVED`) + argv contract validation
   9. Exactly one launcher handoff (`launcher_exec_fn` -> `launch.py ... --evidence-dir ... -- runner.py run <approval.json>`)
  10. Runner & launcher outcome interpretation (distinguishing launcher exit, runner exit, runner verdict, exceptions)
  11. Independent external evidence verification (`external_verify_fn`) and reconciliation (`reconcile_fn`)
  12. Bounded reverse-order owned-resource APFS cleanup (`apfs_cleanup_fn`, always executed in `finally` if owned)
  13. Final coordinator evidence preservation & sealing (`final_seal_fn`)
  14. Definitive terminal disposition (preserving earliest substantive failure; zero exit never alone establishes PASS)
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import apfs_lifecycle as apfs
import attempt_ledger as ledger
import launch
import preflight
import reconcile


def default_launcher_exec(argv: List[str], _verified_inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Reviewed production-facing launcher handler (NEVER invoked during R11 preparation or validate_only)."""
    proc = subprocess.run(argv, capture_output=True, text=True)
    return {
        "launcher_exit": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


def default_external_verify(evidence_dir: Path, outer_dir: Path, attempt_id: str) -> Dict[str, Any]:
    """Reviewed production-facing external evidence verifier using launch.verify_external_evidence."""
    exit_path = outer_dir / f"{attempt_id}-exit.json"
    out_path = outer_dir / f"{attempt_id}.out"
    if not exit_path.exists() or not out_path.exists():
        return {
            "ok": False,
            "runner_exit": None,
            "errors": [f"R10-03 missing outer launcher evidence ({exit_path} / {out_path})"],
        }
    exit_obj = json.loads(exit_path.read_text(encoding="utf-8"))
    runner_exit = exit_obj.get("exit")
    ext = launch.verify_external_evidence(evidence_dir, int(runner_exit) if isinstance(runner_exit, int) else 1, out_path.read_bytes())
    ext["wrapper_exit_record"] = exit_obj
    return ext


def default_reconcile(harness_dir: Path, evidence_dir: Path, outer_dir: Path) -> Dict[str, Any]:
    """Reviewed production-facing reconciler delegating to R11 reconcile.reconcile."""
    return reconcile.reconcile(harness_dir / "cases.json", harness_dir / "matrix.json", evidence_dir, outer_dir)


def default_final_seal(evidence_dir: Path, summary_record: Dict[str, Any]) -> Dict[str, Any]:
    """Reviewed production-facing coordinator summary preservation."""
    out_p = evidence_dir / "coordinator-disposition.json"
    out_p.write_text(json.dumps(summary_record, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "path": str(out_p), "sha256": preflight.sha256_file(out_p), "errors": []}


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
    """R10-02 & R10-03: definitive terminal disposition preserving earliest substantive failure.

    A zero process exit code NEVER alone establishes PASS.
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
    if runner_verdict == "FAIL":
        return {"classification": "RUNNER_BEHAVIORAL_FAIL", "verdict": "FAIL", "first_substantive_failure": first_substantive_failure}
    if runner_verdict == "INCONCLUSIVE":
        return {"classification": "RUNNER_INCONCLUSIVE", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if runner_exit is not None and runner_exit != 0:
        return {"classification": "RUNNER_NONZERO_EXIT", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
    if launcher_exit != 0:
        return {"classification": "LAUNCHER_NONZERO_EXIT", "verdict": "INCONCLUSIVE", "first_substantive_failure": first_substantive_failure}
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
    """R10-02: Complete reviewable operational coordinator with full dependency injection."""

    def __init__(
        self,
        *,
        apfs_prepare_fn: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None,
        apfs_cleanup_fn: Optional[Callable[[List[Dict[str, Any]], Optional[str]], Dict[str, Any]]] = None,
        launcher_exec_fn: Optional[Callable[[List[str], Dict[str, Any]], Dict[str, Any]]] = None,
        external_verify_fn: Optional[Callable[[Path, Path, str], Dict[str, Any]]] = None,
        reconcile_fn: Optional[Callable[[Path, Path, Path], Dict[str, Any]]] = None,
        final_seal_fn: Optional[Callable[[Path, Dict[str, Any]], Dict[str, Any]]] = None,
        argv_builder_fn: Optional[Callable[..., List[str]]] = None,
        pre_dispatch_hook: Optional[Callable[[], None]] = None,
        post_reserve_hook: Optional[Callable[[], None]] = None,
        use_production_defaults: bool = False,
    ) -> None:
        self.apfs_prepare_fn = apfs_prepare_fn
        self.apfs_cleanup_fn = apfs_cleanup_fn
        self.launcher_exec_fn = launcher_exec_fn or (default_launcher_exec if use_production_defaults else None)
        self.external_verify_fn = external_verify_fn or (default_external_verify if use_production_defaults else None)
        self.reconcile_fn = reconcile_fn or (default_reconcile if use_production_defaults else None)
        self.final_seal_fn = final_seal_fn or (default_final_seal if use_production_defaults else None)
        self.argv_builder_fn = argv_builder_fn or preflight.build_launcher_argv
        self.pre_dispatch_hook = pre_dispatch_hook
        self.post_reserve_hook = post_reserve_hook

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
        first_substantive: Optional[str] = None

        def record_failure(msg: str) -> None:
            nonlocal first_substantive
            errors.append(msg)
            if first_substantive is None:
                first_substantive = msg

        # Steps 1-4: Authorization, frozen harness, provenance, path isolation (strictly read-only)
        trace.append("STEP_1_4_PREFLIGHT")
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
                "errors": errors, **disp,
            }

        approval = json.loads(approval_path.read_text(encoding="utf-8"))
        attempt_id = approval["attempt_id"]
        evidence_dir = Path(approval["evidence_dir"])
        verified_inputs = pf["verified_inputs"]

        # Re-check execution_authorized strictly when mode == "execute"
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
                "errors": errors, **disp,
            }

        # Step 3b: Immutable measurement staging verification (R10-04) when provenance/staging provided or in execute mode
        staging_ok = True
        if mode == "execute" or measurement_staging_path is not None:
            trace.append("STEP_3B_MEASUREMENT_STAGING")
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
                "errors": errors, **disp,
            }

        # Step 5: Persistent attempt-consumption inspection (read-only)
        trace.append("STEP_5_ATTEMPT_INSPECT")
        att_info = ledger.inspect_attempt(ledger_dir, attempt_id, outer_dir=outer_dir)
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
                "errors": errors, **disp,
            }

        # Validate-only stops here: never provisions, consumes an attempt, or dispatches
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
            }

        # Execute mode requires explicit handlers
        if self.apfs_prepare_fn is None or self.apfs_cleanup_fn is None or self.launcher_exec_fn is None or self.external_verify_fn is None or self.reconcile_fn is None or self.final_seal_fn is None:
            record_failure("R10-02 incomplete operational handlers for execute mode")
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
                "errors": errors, **disp,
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

        try:
            # Steps 6-7: APFS 3-device resource preparation & eligibility verification
            trace.append("STEP_6_7_APFS_PREPARE")
            prep_res = self.apfs_prepare_fn(approval)
            owned_resources = list(prep_res.get("owned_resources", []))
            if not prep_res.get("ok"):
                for e in prep_res.get("errors", ["APFS preparation failed"]):
                    record_failure(e)
            else:
                apfs_prep_ok = True

            # Step 8: Final continuity verification + argv contract + atomic persistent attempt reservation
            if apfs_prep_ok:
                trace.append("STEP_8_FINAL_CONTINUITY_AND_RESERVE")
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
                # Re-verify immutable measurement staging at final handoff (R10-04)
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

            if continuity_ok:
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

            if argv_ok:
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

            # Step 9-10: Exactly one launcher handoff & outcome interpretation
            if attempt_state == ledger.ATTEMPT_RESERVED:
                trace.append("STEP_9_10_LAUNCHER_HANDOFF")
                dispatched = True
                ledger.transition_attempt(ledger_dir, attempt_id, ledger.ATTEMPT_CONSUMED, note="launcher handoff dispatched")
                attempt_state = ledger.ATTEMPT_CONSUMED
                try:
                    lres = self.launcher_exec_fn(launcher_argv, verified_inputs)
                    launcher_exit = lres.get("launcher_exit")
                    runner_exit = lres.get("runner_exit")
                    runner_verdict = lres.get("runner_verdict")
                    if runner_verdict in ("FAIL", "INCONCLUSIVE"):
                        record_failure(f"runner reported behavioral verdict {runner_verdict}")
                    elif runner_exit is not None and runner_exit != 0:
                        record_failure(f"runner exited nonzero ({runner_exit})")
                    elif launcher_exit != 0:
                        record_failure(f"launcher exited nonzero ({launcher_exit})")
                except Exception as exc:
                    launcher_exception = str(exc)
                    record_failure(f"launcher handoff raised exception: {exc}")
                    ledger.transition_attempt(ledger_dir, attempt_id, ledger.ATTEMPT_INTERRUPTED, note=f"launcher exception: {exc}")
                    attempt_state = ledger.ATTEMPT_INTERRUPTED

            # Step 11: Independent external evidence verification & reconciliation
            if dispatched and launcher_exception is None:
                trace.append("STEP_11_EXTERNAL_VERIFY_AND_RECONCILE")
                ext = self.external_verify_fn(evidence_dir, outer_dir, attempt_id)
                external_evidence_ok = bool(ext.get("ok"))
                if runner_exit is None and ext.get("runner_exit") is not None:
                    runner_exit = ext.get("runner_exit")
                if not external_evidence_ok:
                    for e in ext.get("errors", ["external evidence verification failed"]):
                        record_failure(e)
                else:
                    rec = self.reconcile_fn(harness_dir, evidence_dir, outer_dir)
                    reconcile_ok = bool(rec.get("ok"))
                    if not reconcile_ok:
                        for e in rec.get("errors", ["reconciliation failed"]):
                            record_failure(e)
        finally:
            # Step 12: Bounded reverse-order APFS cleanup whenever resources were owned
            if owned_resources:
                trace.append("STEP_12_APFS_CLEANUP")
                cl = self.apfs_cleanup_fn(owned_resources, first_substantive)
                cleanup_ok = bool(cl.get("ok"))
                outstanding_obligations = list(cl.get("outstanding_obligations", []))
                if not cleanup_ok or outstanding_obligations:
                    for e in cl.get("errors", ["APFS cleanup failed"]):
                        record_failure(e)

        # Step 13: Final coordinator evidence preservation & sealing (when dispatched)
        if dispatched:
            trace.append("STEP_13_FINAL_SEAL")
            pre_seal_disp = determine_terminal_disposition(
                preflight_ok=True, staging_ok=True, attempt_available=True, apfs_prep_ok=apfs_prep_ok,
                continuity_ok=continuity_ok, argv_ok=argv_ok, dispatched=dispatched,
                launcher_exception=launcher_exception, launcher_exit=launcher_exit,
                runner_exit=runner_exit, runner_verdict=runner_verdict,
                external_evidence_ok=external_evidence_ok, reconcile_ok=reconcile_ok,
                cleanup_ok=cleanup_ok, outstanding_obligations=outstanding_obligations,
                sealing_ok=True, first_substantive_failure=first_substantive,
            )
            seal_res = self.final_seal_fn(evidence_dir, pre_seal_disp)
            sealing_ok = bool(seal_res.get("ok"))
            if not sealing_ok:
                for e in seal_res.get("errors", ["final sealing failed"]):
                    record_failure(e)

        # Step 14: Definitive terminal disposition & persistent attempt ledger finalization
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
            ledger.transition_attempt(
                ledger_dir, attempt_id, final_att_state,
                note=f"terminal classification={disp['classification']}",
                terminal_verdict=disp["verdict"],
            )
            attempt_state = final_att_state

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
            "attempt_state": attempt_state,
            "errors": errors,
            **disp,
        }


def build_cli_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="coordinator.py", description="Q03 R11 Operational Coordinator (disabled by default).")
    p.add_argument("--mode", default="validate_only", choices=("validate_only", "execute"))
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


def main(argv: Optional[Sequence[str]] = None) -> int:
    ns = build_cli_parser().parse_args(list(argv) if argv is not None else None)
    # Default CLI does NOT enable production handlers unless explicitly wired by an authorized Gate C1-B invocation
    coord = OperationalCoordinator(use_production_defaults=False)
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
