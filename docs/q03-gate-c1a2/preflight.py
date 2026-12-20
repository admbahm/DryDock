#!/usr/bin/env python3
"""Gate C1-A2 Mandatory Administrative Preflight (external to frozen R9 & C1-A; resolves C1A-02, C1A-03, C1A-04).

- Explicit mode separation: 'validate_only' vs 'execute'.
- Strict boolean execution_authorized (True required for dispatch; False/None/non-bool blocks dispatch).
- Strict boolean serial_recalibration (must be explicitly present and False).
- Strict approved operational validation namespace (^opval-macos-c1b-[a-z0-9-]+$).
- Non-overlapping path isolation across all 8 operational paths (no identical, ancestor/descendant,
  symlink, out-of-root, or non-empty target collisions).
- Verified input continuity recheck immediately before authorized dispatch (R9 freeze, cases.json,
  matrix.json, approval.json, fixture-sizes.json, and both built binaries).
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
OPVAL_ID_RE = re.compile(r"^opval-macos-c1b-[a-z0-9][a-z0-9-]*$")

APPROVED_R9_MANIFEST_SHA256 = "e44fc80ef00946cbb43e77f3523f1b2fd50465499b1970604d47608104424f53"
APPROVED_PRESERVE_MANIFEST_SHA256 = "d4e8791bb0d48318e34a347e74e442d44123e6ced62e5f50ff0909b0a1bcc2e3"

EXPECTED_PER_CMD_HELPER_COUNTS = {
    "REG1": 0,
    "REG2": 0,
    "ROW_A": 0,
    "ROW_A_PARITY": 0,
    "ROW_B": 0,
    "ROW_C": 0,
    "ROW_D_OBS": 4,
    "ROW_D_OWN": 4,
    "ROW_E": 18,
    "ROW_E_COPY_OBS": 18,
}
EXPECTED_TOTAL_HELPERS = 44
EXPECTED_REGRESSION_COUNT = 6

REQUIRED_APPROVAL_KEYS = (
    "execution_authorized",
    "serial_recalibration",
    "attempt_id",
    "evidence_dir",
    "fixtures_dir",
    "capped_scratch_mount",
    "measurement_dir",
    "matrix_path",
    "cases_path",
    "fixture_sizes_path",
    "binaries",
    "approved_binary_sha256",
)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_manifest(raw: str, label: str) -> Dict[str, Any]:
    entries: Dict[str, str] = {}
    errors: List[str] = []
    for lineno, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        if "  " not in line:
            errors.append(f"{label} line {lineno}: malformed manifest line")
            continue
        dig, rel = line.split("  ", 1)
        if not HEX64_RE.match(dig):
            errors.append(f"{label} line {lineno}: invalid digest {dig!r}")
            continue
        if rel in entries:
            errors.append(f"{label} line {lineno}: duplicate manifest entry {rel}")
            continue
        entries[rel] = dig
    return {"entries": entries, "errors": errors}


def verify_r9_freeze(r9_dir: Path, expected_manifest_sha256: str = APPROVED_R9_MANIFEST_SHA256) -> Dict[str, Any]:
    errors: List[str] = []
    mf = r9_dir / "frozen.sha256"
    if not mf.exists():
        return {"ok": False, "entries": {}, "errors": [f"missing R9 frozen.sha256 at {mf}"]}
    try:
        got_mf_sha = sha256_file(mf)
        raw = mf.read_text()
    except OSError as exc:
        return {"ok": False, "entries": {}, "errors": [f"inaccessible R9 frozen.sha256: {exc}"]}
    if got_mf_sha != expected_manifest_sha256:
        errors.append(f"R9 frozen.sha256 mismatch: got {got_mf_sha}, want {expected_manifest_sha256}")
    parsed = parse_manifest(raw, "docs/q03-harness-r9/frozen.sha256")
    errors.extend(parsed["errors"])
    entries = parsed["entries"]
    actual = sorted(
        str(p.relative_to(r9_dir))
        for p in r9_dir.rglob("*")
        if p.is_file() and p.name != "frozen.sha256"
    )
    if sorted(entries.keys()) != actual:
        errors.append(
            f"R9 frozen membership mismatch: missing={sorted(set(actual) - set(entries))} extra={sorted(set(entries) - set(actual))}"
        )
    for rel, want in entries.items():
        p = r9_dir / rel
        try:
            got = sha256_file(p)
        except OSError as exc:
            errors.append(f"inaccessible R9 entry {rel}: {exc}")
            continue
        if got != want:
            errors.append(f"R9 entry digest mismatch on {rel}: got {got}, want {want}")
    return {"ok": not errors, "manifest_sha256": got_mf_sha, "entries": entries, "errors": errors}


def validate_specifications(cases_path: Path, matrix_path: Path, r9_entries: Dict[str, str]) -> Dict[str, Any]:
    errors: List[str] = []
    for label, p, key in (("cases.json", cases_path, "cases.json"), ("matrix.json", matrix_path, "matrix.json")):
        if not p.exists():
            errors.append(f"R9-01 missing mandatory specification: {p}")
            continue
        try:
            got_sha = sha256_file(p)
        except OSError as exc:
            errors.append(f"R9-01 inaccessible specification {label}: {exc}")
            continue
        want_sha = r9_entries.get(key)
        if not want_sha or got_sha != want_sha:
            errors.append(f"R9-01 {label} digest {got_sha} != frozen R9 pin {want_sha}")
    if errors:
        return {"ok": False, "errors": errors}

    try:
        cases = json.loads(cases_path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "errors": [f"R9-01 malformed cases.json: {exc}"]}
    try:
        matrix = json.loads(matrix_path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "errors": [f"R9-01 malformed matrix.json: {exc}"]}

    if not isinstance(cases, dict) or not isinstance(cases.get("obligations"), dict):
        return {"ok": False, "errors": ["R9-01 cases.json missing mandatory 'obligations' object"]}
    if not isinstance(matrix, dict) or not isinstance(matrix.get("commands"), list):
        return {"ok": False, "errors": ["R9-01 matrix.json missing mandatory 'commands' list"]}

    ob = cases["obligations"]
    if matrix.get("commands") != ob.get("commands"):
        errors.append("R9-01 matrix.json commands do not match cases.json obligations.commands")

    reg_tests = ob.get("required_regression_tests")
    if not isinstance(reg_tests, list) or len(reg_tests) != EXPECTED_REGRESSION_COUNT or not all(isinstance(x, str) and x for x in reg_tests):
        errors.append(f"R9-01 missing or invalid required_regression_tests (expected {EXPECTED_REGRESSION_COUNT})")

    per_cell_cmd = ob.get("per_cell_cmd_id")
    per_cell_out = ob.get("per_cell_expected_outcome")
    if not isinstance(per_cell_cmd, dict) or not isinstance(per_cell_out, dict) or set(per_cell_cmd.keys()) != set(per_cell_out.keys()) or len(per_cell_cmd) != 173:
        errors.append("R9-01 inconsistent or incomplete 173-cell case inventory")

    valid_cmds = {c["id"] for c in matrix["commands"] if isinstance(c, dict) and isinstance(c.get("id"), str)}
    per_cmd_helpers: Dict[str, List[Dict[str, str]]] = {cid: [] for cid in EXPECTED_PER_CMD_HELPER_COUNTS}
    seen_keys = set()

    def add_helper(cmd_id: Any, case_id: Any, role: Any, src_label: str) -> None:
        if not isinstance(cmd_id, str) or cmd_id not in valid_cmds or cmd_id not in per_cmd_helpers:
            errors.append(f"R9-01 invalid helper command identity {cmd_id!r} in {src_label}")
            return
        if not isinstance(case_id, str) or not case_id or (isinstance(per_cell_cmd, dict) and case_id not in per_cell_cmd):
            errors.append(f"R9-01 invalid helper case identity {case_id!r} in {src_label}")
            return
        if not isinstance(role, str) or not role:
            errors.append(f"R9-01 invalid helper role identity {role!r} in {src_label}")
            return
        key = (cmd_id, case_id, role)
        if key in seen_keys:
            errors.append(f"R9-01 duplicate helper relationship {key}")
            return
        seen_keys.add(key)
        per_cmd_helpers[cmd_id].append({"case": case_id, "role": role})

    for cid, role in (ob.get("per_cell_helpers") or {}).items():
        add_helper((per_cell_cmd or {}).get(cid), cid, role, "per_cell_helpers")
    for cid, role in (ob.get("per_cell_ctrl_helpers") or {}).items():
        add_helper((per_cell_cmd or {}).get(cid), cid, role, "per_cell_ctrl_helpers")
    for cid in (ob.get("per_cell_copy_obs") or {}):
        add_helper("ROW_E_COPY_OBS", cid, "row_e_copy_obs", "per_cell_copy_obs")

    total_helpers = sum(len(v) for v in per_cmd_helpers.values())
    if total_helpers != EXPECTED_TOTAL_HELPERS:
        errors.append(f"R9-01 total helper obligation count {total_helpers} != {EXPECTED_TOTAL_HELPERS}")

    for cmd_id, want_n in EXPECTED_PER_CMD_HELPER_COUNTS.items():
        got_n = len(per_cmd_helpers.get(cmd_id, []))
        if got_n != want_n:
            errors.append(f"R9-01 per-command helper count mismatch on {cmd_id}: got {got_n}, want {want_n}")

    for c in matrix["commands"]:
        if c.get("expected_helpers") != EXPECTED_PER_CMD_HELPER_COUNTS.get(c.get("id")):
            errors.append(f"R9-01 matrix.json expected_helpers mismatch on {c.get('id')}")

    return {
        "ok": not errors,
        "cases_sha256": r9_entries.get("cases.json", ""),
        "matrix_sha256": r9_entries.get("matrix.json", ""),
        "per_cmd_helper_counts": {k: len(v) for k, v in per_cmd_helpers.items()},
        "total_helpers": total_helpers,
        "regression_count": len(reg_tests) if isinstance(reg_tests, list) else 0,
        "errors": errors,
    }


def _has_symlink_component(path: Path, stop_at: Path) -> bool:
    """Check whether path or any component below stop_at is a symlink (C1A-03)."""
    cur = path
    stop_res = stop_at.resolve()
    while True:
        if cur.is_symlink():
            return True
        if cur == stop_at or cur == cur.parent:
            break
        try:
            if cur.resolve() == stop_res:
                break
        except OSError:
            pass
        cur = cur.parent
    return False


def _paths_overlap(a: Path, b: Path) -> bool:
    """True if a == b or either is an ancestor of the other (C1A-03)."""
    if a == b:
        return True
    try:
        a.relative_to(b)
        return True
    except ValueError:
        pass
    try:
        b.relative_to(a)
        return True
    except ValueError:
        return False


def validate_path_isolation(
    *,
    op_root: Path,
    evidence_dir: Path,
    outer_dir: Path,
    fixtures_dir: Path,
    capped_scratch_mount: Path,
    measurement_dir: Path,
    binaries_dir: Path,
    approval_path: Path,
) -> List[str]:
    """C1A-03: verify all operational paths stay within op_root, have no symlinks, do not overlap, and fresh targets are empty."""
    errors: List[str] = []
    if not op_root.is_absolute():
        return [f"C1A-03 op_root must be absolute: {op_root}"]
    op_root_res = op_root.resolve()

    named_dirs = {
        "evidence_dir": evidence_dir,
        "outer_dir": outer_dir,
        "fixtures_dir": fixtures_dir,
        "capped_scratch_mount": capped_scratch_mount,
        "measurement_dir": measurement_dir,
        "binaries_dir": binaries_dir,
    }
    resolved_dirs: Dict[str, Path] = {}

    for name, p in named_dirs.items():
        if not p.is_absolute() or ".." in p.parts:
            errors.append(f"C1A-03 invalid path value for {name}: {p}")
            continue
        if _has_symlink_component(p, op_root):
            errors.append(f"C1A-03 unexpected symlink in {name}: {p}")
            continue
        rp = p.resolve()
        try:
            rp.relative_to(op_root_res)
        except ValueError:
            errors.append(f"C1A-03 {name} ({rp}) resolves outside approved operational root ({op_root_res})")
            continue
        resolved_dirs[name] = rp

    # Approval path must not reside inside disposable fixtures_dir or capped_scratch_mount
    if not approval_path.is_absolute() or _has_symlink_component(approval_path, op_root):
        errors.append(f"C1A-03 invalid or symlinked approval_path: {approval_path}")
    else:
        ap_res = approval_path.resolve()
        for disp_name in ("fixtures_dir", "capped_scratch_mount"):
            if disp_name in resolved_dirs and _paths_overlap(ap_res, resolved_dirs[disp_name]):
                errors.append(f"C1A-03 approval_path overlaps disposable {disp_name}")

    # Pairwise non-overlap across all 6 operational directories
    names = list(resolved_dirs.keys())
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            ni, nj = names[i], names[j]
            if _paths_overlap(resolved_dirs[ni], resolved_dirs[nj]):
                errors.append(f"C1A-03 overlapping operational paths: {ni} ({resolved_dirs[ni]}) vs {nj} ({resolved_dirs[nj]})")

    # Fresh target directories must not contain existing unrelated/unattributed material
    for fresh_name in ("evidence_dir", "outer_dir", "fixtures_dir"):
        p = named_dirs[fresh_name]
        if p.exists():
            if not p.is_dir():
                errors.append(f"C1A-03 {fresh_name} exists as non-directory: {p}")
            elif any(p.iterdir()):
                errors.append(f"C1A-03 {fresh_name} contains existing unrelated material: {p}")

    return errors


def validate_approval_semantics(
    *,
    approval_path: Path,
    expected_cases_path: Path,
    expected_matrix_path: Path,
    outer_dir: Path,
    op_root: Path,
    mode: str,
) -> Dict[str, Any]:
    """C1A-02 & C1A-03: validate approval.json schema, strict boolean authorization, namespace, and path isolation."""
    if mode not in ("validate_only", "execute"):
        return {"ok": False, "errors": [f"C1A-02 unsupported preflight mode: {mode!r}"]}
    if not approval_path.exists():
        return {"ok": False, "errors": [f"C1A-02 missing approval.json at {approval_path}"]}
    try:
        raw_bytes = approval_path.read_bytes()
        approval = json.loads(raw_bytes.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {"ok": False, "errors": [f"C1A-02 malformed approval.json: {exc}"]}
    if not isinstance(approval, dict):
        return {"ok": False, "errors": ["C1A-02 approval.json must be a JSON object"]}

    errors: List[str] = []
    for k in REQUIRED_APPROVAL_KEYS:
        if k not in approval:
            errors.append(f"C1A-02 missing mandatory approval.json field: {k}")
    if errors:
        return {"ok": False, "errors": errors}

    # Strict boolean checks
    exec_auth = approval["execution_authorized"]
    if not isinstance(exec_auth, bool):
        errors.append(f"C1A-02 execution_authorized must be a JSON boolean, got {type(exec_auth).__name__}")
    elif mode == "execute" and exec_auth is not True:
        errors.append("C1A-02 execution_authorized is false; operational dispatch refused")

    ser_recal = approval["serial_recalibration"]
    if not isinstance(ser_recal, bool) or ser_recal is not False:
        errors.append(f"C1A-02 serial_recalibration must be boolean false, got {ser_recal!r}")

    attempt_id = approval["attempt_id"]
    if not isinstance(attempt_id, str) or not OPVAL_ID_RE.match(attempt_id):
        errors.append(f"C1A-02 attempt_id {attempt_id!r} outside approved operational namespace (^opval-macos-c1b-...)")

    for pkey in ("evidence_dir", "fixtures_dir", "capped_scratch_mount", "measurement_dir", "matrix_path", "cases_path", "fixture_sizes_path"):
        if not isinstance(approval[pkey], str) or not approval[pkey].strip():
            errors.append(f"C1A-03 invalid string path for {pkey}: {approval[pkey]!r}")
    if errors:
        return {"ok": False, "errors": errors}

    if Path(approval["cases_path"]).resolve() != expected_cases_path.resolve():
        errors.append(f"C1A-04 approval cases_path != approved {expected_cases_path}")
    if Path(approval["matrix_path"]).resolve() != expected_matrix_path.resolve():
        errors.append(f"C1A-04 approval matrix_path != approved {expected_matrix_path}")

    bins = approval["binaries"]
    shas = approval["approved_binary_sha256"]
    if not isinstance(bins, dict) or not isinstance(shas, dict):
        errors.append("C1A-04 binaries and approved_binary_sha256 must be dicts")
        return {"ok": False, "errors": errors}

    bin_dirs = set()
    for bk in ("uninstrumented", "instrumented"):
        if not isinstance(bins.get(bk), str) or not bins[bk].strip():
            errors.append(f"C1A-04 missing binary path for {bk}")
        else:
            bin_dirs.add(Path(bins[bk]).parent)
        if not isinstance(shas.get(bk), str) or not HEX64_RE.match(shas[bk]):
            errors.append(f"C1A-04 invalid approved_binary_sha256 for {bk}")
    if shas.get("uninstrumented") == shas.get("instrumented"):
        errors.append("C1A-04 uninstrumented and instrumented binary digests must be distinct")
    if len(bin_dirs) != 1:
        errors.append("C1A-03 both binaries must reside in a single dedicated binaries directory")

    if not errors:
        binaries_dir = next(iter(bin_dirs))
        errors.extend(
            validate_path_isolation(
                op_root=op_root,
                evidence_dir=Path(approval["evidence_dir"]),
                outer_dir=outer_dir,
                fixtures_dir=Path(approval["fixtures_dir"]),
                capped_scratch_mount=Path(approval["capped_scratch_mount"]),
                measurement_dir=Path(approval["measurement_dir"]),
                binaries_dir=binaries_dir,
                approval_path=approval_path,
            )
        )

    return {
        "ok": not errors,
        "approval": approval,
        "approval_sha256": sha256_bytes(raw_bytes),
        "execution_authorized": exec_auth if isinstance(exec_auth, bool) else False,
        "errors": errors,
    }


def verify_handoff_continuity(
    *,
    verified_inputs: Dict[str, Any],
    r9_dir: Path,
    approval_path: Path,
    approval: Dict[str, Any],
    build_provenance: Optional[Dict[str, str]] = None,
) -> List[str]:
    """C1A-04: recheck all verified inputs, measurement record, and built binaries immediately before dispatch."""
    errors: List[str] = []
    checks_map = [
        ("r9_manifest_sha256", r9_dir / "frozen.sha256"),
        ("cases_sha256", r9_dir / "cases.json"),
        ("matrix_sha256", r9_dir / "matrix.json"),
        ("approval_sha256", approval_path),
    ]
    for key, p in checks_map:
        if not p.exists() or sha256_file(p) != verified_inputs.get(key):
            errors.append(f"C1A-04 continuity drift on {key} ({p})")

    # Mandatory measurement record must exist and match verified digest
    sizes_p = Path(approval["fixture_sizes_path"])
    if not sizes_p.exists():
        errors.append(f"C1A-04 missing mandatory measurement record: {sizes_p}")
    elif verified_inputs.get("fixture_sizes_sha256") and sha256_file(sizes_p) != verified_inputs["fixture_sizes_sha256"]:
        errors.append(f"C1A-04 measurement record drift on {sizes_p}")

    # Recheck built binaries against both approval.json and independent build_provenance
    if not isinstance(build_provenance, dict):
        errors.append("C1A-04 missing independent build_provenance for binaries")
    else:
        for bk in ("uninstrumented", "instrumented"):
            bp = Path(approval["binaries"][bk])
            want_app = approval["approved_binary_sha256"][bk]
            want_build = build_provenance.get(bk)
            if not want_build or want_build != want_app:
                errors.append(f"C1A-04 binary provenance mismatch for {bk}: build={want_build} approval={want_app}")
            elif not bp.exists():
                errors.append(f"C1A-04 missing executable for {bk}: {bp}")
            elif sha256_file(bp) != want_build:
                errors.append(f"C1A-04 actual executable digest mismatch for {bk}: {bp}")

    return errors


def classify_operational_outcome(
    *,
    preflight_ok: bool,
    launcher_exit: Optional[int],
    child_exit: Optional[int],
    stop_verdict: Optional[str],
    launcher_interrupted: bool,
    cleanup_ok: bool,
    manifest_ok: bool,
    reconcile_ok: bool,
) -> Dict[str, Any]:
    """C1A-04: explicit outcome classification distinguishing launcher exit, child exit, FAIL, and INCONCLUSIVE."""
    if not preflight_ok:
        return {"classification": "PREFLIGHT_REFUSAL", "verdict": "INCONCLUSIVE"}
    if launcher_exit == 2:
        return {"classification": "LAUNCHER_REFUSAL", "verdict": "INCONCLUSIVE"}
    if child_exit == 2:
        return {"classification": "RUNNER_REFUSAL", "verdict": "INCONCLUSIVE"}
    if stop_verdict == "FAIL":
        return {"classification": "COMMAND_FAIL", "verdict": "FAIL"}
    if launcher_interrupted:
        return {"classification": "LAUNCHER_TIMEOUT", "verdict": "INCONCLUSIVE"}
    if stop_verdict == "INCONCLUSIVE":
        return {"classification": "COMMAND_INCONCLUSIVE", "verdict": "INCONCLUSIVE"}
    if not manifest_ok:
        return {"classification": "SEALING_FAILURE", "verdict": "INCONCLUSIVE"}
    if not cleanup_ok:
        return {"classification": "CLEANUP_FAILURE", "verdict": "INCONCLUSIVE"}
    if child_exit != 0 or launcher_exit != 0:
        return {"classification": "NONZERO_EXIT", "verdict": "INCONCLUSIVE"}
    if not reconcile_ok:
        return {"classification": "RECONCILIATION_FAILURE", "verdict": "FAIL"}
    return {"classification": "OPERATIONAL_VALIDATION_PASS", "verdict": "PASS"}


def run_preflight(
    *,
    r9_dir: Path,
    approval_path: Path,
    outer_dir: Path,
    op_root: Path,
    preserve_manifest_bytes: bytes,
    mode: str = "validate_only",
    expected_r9_manifest_sha256: str = APPROVED_R9_MANIFEST_SHA256,
    expected_preserve_sha256: str = APPROVED_PRESERVE_MANIFEST_SHA256,
    build_provenance: Optional[Dict[str, str]] = None,
    pre_dispatch_hook: Optional[Callable[[], None]] = None,
    dispatch_fn: Optional[Callable[[Dict[str, Any]], int]] = None,
) -> Dict[str, Any]:
    """Run C1-A2 mandatory preflight; dispatch ONLY in mode='execute' with execution_authorized=True and verified continuity."""
    errors: List[str] = []
    got_pres_sha = sha256_bytes(preserve_manifest_bytes)
    if got_pres_sha != expected_preserve_sha256:
        errors.append(f"R9-01 authoritative preserve.sha256 mismatch: got {got_pres_sha}, want {expected_preserve_sha256}")

    freeze_res = verify_r9_freeze(r9_dir, expected_manifest_sha256=expected_r9_manifest_sha256)
    errors.extend(freeze_res["errors"])

    cases_path = r9_dir / "cases.json"
    matrix_path = r9_dir / "matrix.json"
    spec_res = {"ok": False, "errors": []}
    if freeze_res["ok"]:
        spec_res = validate_specifications(cases_path, matrix_path, freeze_res["entries"])
        errors.extend(spec_res["errors"])

    app_res = validate_approval_semantics(
        approval_path=approval_path,
        expected_cases_path=cases_path,
        expected_matrix_path=matrix_path,
        outer_dir=outer_dir,
        op_root=op_root,
        mode=mode,
    )
    errors.extend(app_res["errors"])

    if errors:
        return {"ok": False, "verdict": "INCONCLUSIVE", "mode": mode, "dispatched": False, "errors": errors}

    sizes_p = Path(app_res["approval"]["fixture_sizes_path"])
    sizes_sha = sha256_file(sizes_p) if sizes_p.exists() and sizes_p.is_file() else ""
    verified_inputs = {
        "preflight_sha256": sha256_file(Path(__file__).resolve()),
        "r9_manifest_sha256": freeze_res["manifest_sha256"],
        "cases_sha256": spec_res["cases_sha256"],
        "matrix_sha256": spec_res["matrix_sha256"],
        "preserve_manifest_sha256": got_pres_sha,
        "approval_sha256": app_res["approval_sha256"],
        "fixture_sizes_sha256": sizes_sha,
        "per_cmd_helper_counts": spec_res["per_cmd_helper_counts"],
        "total_helpers": spec_res["total_helpers"],
        "regression_count": spec_res["regression_count"],
        "attempt_id": app_res["approval"]["attempt_id"],
    }

    if mode == "validate_only":
        return {
            "ok": True,
            "verdict": "PASS",
            "mode": mode,
            "dispatched": False,
            "verified_inputs": verified_inputs,
            "errors": [],
        }

    # mode == "execute": allow optional hook (for unit testing TOCTOU drift) then enforce continuity before dispatch
    if pre_dispatch_hook is not None:
        pre_dispatch_hook()

    cont_errs = verify_handoff_continuity(
        verified_inputs=verified_inputs,
        r9_dir=r9_dir,
        approval_path=approval_path,
        approval=app_res["approval"],
        build_provenance=build_provenance,
    )
    if cont_errs:
        return {"ok": False, "verdict": "INCONCLUSIVE", "mode": mode, "dispatched": False, "errors": cont_errs}

    dispatch_rc = None
    dispatched = False
    if dispatch_fn is not None:
        dispatched = True
        dispatch_rc = dispatch_fn(verified_inputs)
    return {
        "ok": True,
        "verdict": "PASS",
        "mode": mode,
        "dispatched": dispatched,
        "dispatch_rc": dispatch_rc,
        "verified_inputs": verified_inputs,
        "errors": [],
    }


def main() -> int:
    if len(sys.argv) != 7 or sys.argv[1] not in ("validate_only", "execute"):
        sys.stderr.write("usage: preflight.py <validate_only|execute> <r9_dir> <approval.json> <outer_dir> <op_root> <preserve.sha256>\n")
        return 2
    res = run_preflight(
        mode=sys.argv[1],
        r9_dir=Path(sys.argv[2]),
        approval_path=Path(sys.argv[3]),
        outer_dir=Path(sys.argv[4]),
        op_root=Path(sys.argv[5]),
        preserve_manifest_bytes=Path(sys.argv[6]).read_bytes(),
    )
    sys.stdout.write(json.dumps(res, indent=2) + "\n")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
