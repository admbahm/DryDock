#!/usr/bin/env python3
"""Gate C1-A Mandatory Operational Preflight (external to frozen R9; resolves R9-01).

Validates all mandatory frozen R9 inputs, specification structures, command inventories,
exact 44-helper per-command obligations, mandatory regression selections, approval.json
fields, path separation, and authoritative preservation provenance BEFORE any future
operational dispatch. Returns controlled INCONCLUSIVE (exit 1) on any defect.
"""
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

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
    "attempt_id",
    "evidence_dir",
    "fixtures_dir",
    "capped_scratch_mount",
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


def validate_specifications(
    cases_path: Path,
    matrix_path: Path,
    r9_entries: Dict[str, str],
) -> Dict[str, Any]:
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

    # Verify mandatory regression selections
    reg_tests = ob.get("required_regression_tests")
    if not isinstance(reg_tests, list) or len(reg_tests) != EXPECTED_REGRESSION_COUNT or not all(isinstance(x, str) and x for x in reg_tests):
        errors.append(f"R9-01 missing or invalid required_regression_tests (expected {EXPECTED_REGRESSION_COUNT})")

    # Verify per_cell_cmd_id and cell inventory consistency
    per_cell_cmd = ob.get("per_cell_cmd_id")
    per_cell_out = ob.get("per_cell_expected_outcome")
    if not isinstance(per_cell_cmd, dict) or not isinstance(per_cell_out, dict) or set(per_cell_cmd.keys()) != set(per_cell_out.keys()) or len(per_cell_cmd) != 173:
        errors.append("R9-01 inconsistent or incomplete 173-cell case inventory")

    # Derive and verify exact 44 helper obligations & per-command distribution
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


def validate_approval_and_paths(
    approval_path: Path,
    expected_cases_path: Path,
    expected_matrix_path: Path,
    outer_dir: Path,
    allow_formal_q03_id: bool = False,
) -> Dict[str, Any]:
    errors: List[str] = []
    if not approval_path.exists():
        return {"ok": False, "errors": [f"R9-01 missing approval.json at {approval_path}"]}
    try:
        approval = json.loads(approval_path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "errors": [f"R9-01 malformed approval.json: {exc}"]}
    if not isinstance(approval, dict):
        return {"ok": False, "errors": ["R9-01 approval.json must be a JSON object"]}

    for k in REQUIRED_APPROVAL_KEYS:
        if k not in approval:
            errors.append(f"R9-01 missing mandatory approval.json field: {k}")
    if errors:
        return {"ok": False, "errors": errors}

    if approval.get("serial_recalibration", False):
        errors.append("R9-01 prohibited serial_recalibration=true in approval.json")
    attempt_id = str(approval.get("attempt_id", "")).strip()
    if not attempt_id:
        errors.append("R9-01 empty attempt_id in approval.json")
    elif not allow_formal_q03_id and attempt_id.startswith(("i2-macos-q03-", "i2-linux-q03-")):
        errors.append(f"R9-01 formal Q03 qualification ID {attempt_id!r} forbidden in operational harness validation")

    if Path(approval["cases_path"]).resolve() != expected_cases_path.resolve():
        errors.append(f"R9-01 approval cases_path {approval['cases_path']} != approved {expected_cases_path}")
    if Path(approval["matrix_path"]).resolve() != expected_matrix_path.resolve():
        errors.append(f"R9-01 approval matrix_path {approval['matrix_path']} != approved {expected_matrix_path}")

    ev_dir = Path(approval["evidence_dir"]).resolve()
    fix_dir = Path(approval["fixtures_dir"]).resolve()
    cap_dir = Path(approval["capped_scratch_mount"]).resolve()
    out_dir = outer_dir.resolve()
    if len({ev_dir, fix_dir, cap_dir, out_dir}) != 4:
        errors.append("R9-01 evidence_dir, fixtures_dir, capped_scratch_mount, and outer_dir must be 4 distinct paths")

    bins = approval.get("binaries")
    shas = approval.get("approved_binary_sha256")
    if not isinstance(bins, dict) or not isinstance(shas, dict):
        errors.append("R9-01 approval binaries and approved_binary_sha256 must be dicts")
    else:
        for bk in ("uninstrumented", "instrumented"):
            if not isinstance(bins.get(bk), str) or not bins[bk]:
                errors.append(f"R9-01 missing binary path for {bk}")
            if not isinstance(shas.get(bk), str) or not HEX64_RE.match(shas[bk]):
                errors.append(f"R9-01 invalid approved_binary_sha256 for {bk}")
        if shas.get("uninstrumented") == shas.get("instrumented"):
            errors.append("R9-01 uninstrumented and instrumented binary digests must be distinct")

    return {"ok": not errors, "attempt_id": attempt_id, "errors": errors}


def run_preflight(
    *,
    r9_dir: Path,
    approval_path: Path,
    outer_dir: Path,
    preserve_manifest_bytes: bytes,
    expected_r9_manifest_sha256: str = APPROVED_R9_MANIFEST_SHA256,
    expected_preserve_sha256: str = APPROVED_PRESERVE_MANIFEST_SHA256,
    dispatch_fn: Optional[Callable[[Dict[str, Any]], int]] = None,
) -> Dict[str, Any]:
    """Run all R9-01 mandatory operational preflight checks; call dispatch_fn ONLY if all pass."""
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

    app_res = validate_approval_and_paths(approval_path, cases_path, matrix_path, outer_dir)
    errors.extend(app_res["errors"])

    if errors:
        return {
            "ok": False,
            "verdict": "INCONCLUSIVE",
            "dispatched": False,
            "errors": errors,
        }

    verified_inputs = {
        "r9_manifest_sha256": freeze_res["manifest_sha256"],
        "cases_sha256": spec_res["cases_sha256"],
        "matrix_sha256": spec_res["matrix_sha256"],
        "preserve_manifest_sha256": got_pres_sha,
        "per_cmd_helper_counts": spec_res["per_cmd_helper_counts"],
        "total_helpers": spec_res["total_helpers"],
        "regression_count": spec_res["regression_count"],
        "attempt_id": app_res["attempt_id"],
    }
    dispatch_rc = None
    dispatched = False
    if dispatch_fn is not None:
        dispatched = True
        dispatch_rc = dispatch_fn(verified_inputs)
    return {
        "ok": True,
        "verdict": "PASS",
        "dispatched": dispatched,
        "dispatch_rc": dispatch_rc,
        "verified_inputs": verified_inputs,
        "errors": [],
    }


def main() -> int:
    if len(sys.argv) != 5:
        sys.stderr.write("usage: preflight.py <r9_dir> <approval.json> <outer_dir> <preserve.sha256>\n")
        return 2
    res = run_preflight(
        r9_dir=Path(sys.argv[1]),
        approval_path=Path(sys.argv[2]),
        outer_dir=Path(sys.argv[3]),
        preserve_manifest_bytes=Path(sys.argv[4]).read_bytes(),
    )
    sys.stdout.write(json.dumps(res, indent=2) + "\n")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
