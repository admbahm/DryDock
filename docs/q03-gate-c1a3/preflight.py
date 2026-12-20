#!/usr/bin/env python3
"""Gate C1-A3 Mandatory Administrative Preflight (external to frozen R9, C1-A, and C1-A2; resolves C1A2-02 & C1A2-05).

- Explicit mode separation: 'validate_only' vs 'execute'.
- Strict boolean execution_authorized (True required for dispatch; False/None/non-bool blocks dispatch).
- Strict boolean serial_recalibration (must be explicitly present and False).
- Strict approved operational validation namespace (^opval-macos-c1b-[a-z0-9-]+$).
- Non-overlapping directory-level AND individual artifact-level path isolation (C1A2-05):
  - fixture_sizes_path and measurement_provenance_path must resolve inside measurement_dir.
  - Both binaries must resolve inside explicit binaries_dir.
  - build_provenance_path must resolve inside binaries_dir (or approved non-disposable op_root scope).
  - approval_path must resolve inside op_root outside all disposable and fresh-target directories.
  - No preserved record may reside inside disposable fixtures_dir or capped_scratch_mount.
- Independent expected identities (C1A2-02 & C1A2-05):
  - Loads independent build_provenance and measurement_provenance JSON records via CLI and API.
  - Verifies provenance file digests against approved expected digests before trusting their contents.
  - Verifies fixture-sizes.json against BOTH approval.approved_fixture_sizes_sha256 and measurement_provenance.fixture_sizes_sha256
    (never self-computed from an unverified measurement file).
  - Verifies built binaries against BOTH approval.approved_binary_sha256 and build_provenance digests.
- Verified input continuity recheck immediately before authorized dispatch.
- Strict distinction between structural validation success, dispatch success, and nonzero dispatch outcome.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable, Sequence

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
OPVAL_ID_RE = re.compile(r"^opval-macos-c1b-[a-z0-9][a-z0-9-]*$")

APPROVED_CANDIDATE_COMMIT = "ecfc0e5004d780156f4c25be1798c59a1641cd08"
APPROVED_R9_MANIFEST_SHA256 = "e44fc80ef00946cbb43e77f3523f1b2fd50465499b1970604d47608104424f53"
APPROVED_PRESERVE_MANIFEST_SHA256 = "d4e8791bb0d48318e34a347e74e442d44123e6ced62e5f50ff0909b0a1bcc2e3"
APPROVED_OVERLAY_SHA256 = "9b1dd1b2669f5b96f6661d1b2885860b768ffdbf35e8fe2315baa46bf5481c81"
APPROVED_UNINST_SHIM_SHA256 = "b4ff2f564f0486086877f2661dcbbe3bb72aeeb5c88068ff5af02d3c13392d75"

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
    "binaries_dir",
    "matrix_path",
    "cases_path",
    "fixture_sizes_path",
    "measurement_provenance_path",
    "build_provenance_path",
    "binaries",
    "approved_binary_sha256",
    "approved_fixture_sizes_sha256",
    "approved_measurement_provenance_sha256",
    "approved_build_provenance_sha256",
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
    """Check whether path or any component below stop_at is a symlink."""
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
    """True if a == b or either is an ancestor of the other."""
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


def _is_strictly_inside(child: Path, parent: Path) -> bool:
    """True if child resolves strictly beneath parent (child != parent)."""
    if child == parent:
        return False
    try:
        child.relative_to(parent)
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
    fixture_sizes_path: Path,
    measurement_provenance_path: Path,
    build_provenance_path: Path,
    binary_uninstrumented_path: Path,
    binary_instrumented_path: Path,
) -> List[str]:
    """C1A-03 & C1A2-05: verify directory-level AND individual artifact-level path isolation."""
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
        rp = p.resolve()
        try:
            rp.relative_to(op_root_res)
        except ValueError:
            errors.append(f"C1A-03 {name} ({rp}) resolves outside approved operational root ({op_root_res})")
            continue
        if _has_symlink_component(p, op_root):
            errors.append(f"C1A-03 unexpected symlink in {name}: {p}")
            continue
        resolved_dirs[name] = rp

    # Pairwise non-overlap across all 6 operational directories
    names = list(resolved_dirs.keys())
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            ni, nj = names[i], names[j]
            if _paths_overlap(resolved_dirs[ni], resolved_dirs[nj]):
                errors.append(f"C1A-03 overlapping operational paths: {ni} ({resolved_dirs[ni]}) vs {nj} ({resolved_dirs[nj]})")

    # Individual artifact checks (C1A2-05)
    def check_file_artifact(label: str, p: Path, required_parent_dir_key: Optional[str]) -> Optional[Path]:
        if not p.is_absolute() or ".." in p.parts:
            errors.append(f"C1A2-05 invalid artifact path for {label}: {p}")
            return None
        rp = p.resolve()
        if not _is_strictly_inside(rp, op_root_res):
            errors.append(f"C1A2-05 {label} ({rp}) resolves outside approved operational scope ({op_root_res})")
            return None
        if _has_symlink_component(p, op_root):
            errors.append(f"C1A2-05 unexpected symlink in artifact {label}: {p}")
            return None
        # No preserved artifact may reside inside disposable cleanup scopes
        for disp_name in ("fixtures_dir", "capped_scratch_mount"):
            if disp_name in resolved_dirs and _paths_overlap(rp, resolved_dirs[disp_name]):
                errors.append(f"C1A2-05 preserved artifact {label} ({rp}) resides inside disposable {disp_name}")
        if required_parent_dir_key is not None and required_parent_dir_key in resolved_dirs:
            if not _is_strictly_inside(rp, resolved_dirs[required_parent_dir_key]):
                errors.append(
                    f"C1A2-05 {label} ({rp}) does not resolve inside approved {required_parent_dir_key} ({resolved_dirs[required_parent_dir_key]})"
                )
        return rp

    ap_res = check_file_artifact("approval_path", approval_path, None)
    if ap_res is not None:
        for fresh_name in ("evidence_dir", "outer_dir", "fixtures_dir", "capped_scratch_mount"):
            if fresh_name in resolved_dirs and _paths_overlap(ap_res, resolved_dirs[fresh_name]):
                errors.append(f"C1A2-05 approval_path overlaps {fresh_name}")

    check_file_artifact("fixture_sizes_path", fixture_sizes_path, "measurement_dir")
    check_file_artifact("measurement_provenance_path", measurement_provenance_path, "measurement_dir")
    check_file_artifact("build_provenance_path", build_provenance_path, "binaries_dir")
    u_res = check_file_artifact("binaries.uninstrumented", binary_uninstrumented_path, "binaries_dir")
    i_res = check_file_artifact("binaries.instrumented", binary_instrumented_path, "binaries_dir")
    if u_res is not None and i_res is not None and u_res == i_res:
        errors.append("C1A2-05 uninstrumented and instrumented binary paths must be distinct")

    # Fresh target directories must not contain existing unrelated/unattributed material
    for fresh_name in ("evidence_dir", "outer_dir", "fixtures_dir"):
        p = named_dirs[fresh_name]
        if p.exists():
            if not p.is_dir():
                errors.append(f"C1A-03 {fresh_name} exists as non-directory: {p}")
            elif any(p.iterdir()):
                errors.append(f"C1A-03 {fresh_name} contains existing unrelated material: {p}")

    return errors


def load_verified_build_provenance(
    path: Path,
    expected_sha256: str,
    expected_r9_manifest_sha256: str = APPROVED_R9_MANIFEST_SHA256,
) -> Dict[str, Any]:
    """C1A2-02: load and independently verify build provenance JSON record."""
    if not HEX64_RE.match(expected_sha256 or ""):
        return {"ok": False, "errors": [f"C1A2-02 invalid expected build_provenance sha256: {expected_sha256!r}"]}
    if not path.exists() or not path.is_file():
        return {"ok": False, "errors": [f"C1A2-02 missing build_provenance record: {path}"]}
    try:
        raw = path.read_bytes()
        got_sha = sha256_bytes(raw)
        obj = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {"ok": False, "errors": [f"C1A2-02 unreadable/malformed build_provenance {path}: {exc}"]}
    errors: List[str] = []
    if got_sha != expected_sha256:
        errors.append(f"C1A2-02 build_provenance digest mismatch: got {got_sha}, want {expected_sha256}")
    if not isinstance(obj, dict):
        return {"ok": False, "errors": errors + ["C1A2-02 build_provenance must be a JSON object"]}
    for bk in ("uninstrumented", "instrumented"):
        if not isinstance(obj.get(bk), str) or not HEX64_RE.match(obj[bk]):
            errors.append(f"C1A2-02 build_provenance invalid {bk} digest: {obj.get(bk)!r}")
    if obj.get("uninstrumented") == obj.get("instrumented"):
        errors.append("C1A2-02 build_provenance binary digests must be distinct")
    if obj.get("candidate_commit") != APPROVED_CANDIDATE_COMMIT:
        errors.append(f"C1A2-02 build_provenance candidate_commit mismatch: {obj.get('candidate_commit')!r}")
    if obj.get("r9_manifest_sha256") != expected_r9_manifest_sha256:
        errors.append(f"C1A2-02 build_provenance r9_manifest_sha256 mismatch: {obj.get('r9_manifest_sha256')!r}")
    return {"ok": not errors, "record": obj, "sha256": got_sha, "errors": errors}


def load_verified_measurement_provenance(
    path: Path,
    expected_sha256: str,
) -> Dict[str, Any]:
    """C1A2-02 & C1A2-05: load and independently verify measurement provenance JSON record."""
    if not HEX64_RE.match(expected_sha256 or ""):
        return {"ok": False, "errors": [f"C1A2-05 invalid expected measurement_provenance sha256: {expected_sha256!r}"]}
    if not path.exists() or not path.is_file():
        return {"ok": False, "errors": [f"C1A2-05 missing measurement_provenance record: {path}"]}
    try:
        raw = path.read_bytes()
        got_sha = sha256_bytes(raw)
        obj = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {"ok": False, "errors": [f"C1A2-05 unreadable/malformed measurement_provenance {path}: {exc}"]}
    errors: List[str] = []
    if got_sha != expected_sha256:
        errors.append(f"C1A2-05 measurement_provenance digest mismatch: got {got_sha}, want {expected_sha256}")
    if not isinstance(obj, dict):
        return {"ok": False, "errors": errors + ["C1A2-05 measurement_provenance must be a JSON object"]}
    if not isinstance(obj.get("fixture_sizes_sha256"), str) or not HEX64_RE.match(obj["fixture_sizes_sha256"]):
        errors.append(f"C1A2-05 measurement_provenance invalid fixture_sizes_sha256: {obj.get('fixture_sizes_sha256')!r}")
    if not isinstance(obj.get("adapter_sha256"), str) or not HEX64_RE.match(obj["adapter_sha256"]):
        errors.append(f"C1A2-05 measurement_provenance invalid adapter_sha256: {obj.get('adapter_sha256')!r}")
    if obj.get("overlay_sha256") != APPROVED_OVERLAY_SHA256:
        errors.append(f"C1A2-05 measurement_provenance overlay_sha256 mismatch: {obj.get('overlay_sha256')!r}")
    if obj.get("uninstrumented_shim_sha256") != APPROVED_UNINST_SHIM_SHA256:
        errors.append(f"C1A2-05 measurement_provenance uninstrumented_shim_sha256 mismatch: {obj.get('uninstrumented_shim_sha256')!r}")
    if obj.get("candidate_commit") != APPROVED_CANDIDATE_COMMIT:
        errors.append(f"C1A2-05 measurement_provenance candidate_commit mismatch: {obj.get('candidate_commit')!r}")
    return {"ok": not errors, "record": obj, "sha256": got_sha, "errors": errors}


def validate_approval_semantics(
    *,
    approval_path: Path,
    expected_cases_path: Path,
    expected_matrix_path: Path,
    outer_dir: Path,
    op_root: Path,
    mode: str,
) -> Dict[str, Any]:
    """C1A-02, C1A-03 & C1A2-05: validate approval.json schema, strict boolean authorization, namespace, and artifact isolation."""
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

    path_keys = (
        "evidence_dir",
        "fixtures_dir",
        "capped_scratch_mount",
        "measurement_dir",
        "binaries_dir",
        "matrix_path",
        "cases_path",
        "fixture_sizes_path",
        "measurement_provenance_path",
        "build_provenance_path",
    )
    for pkey in path_keys:
        if not isinstance(approval[pkey], str) or not approval[pkey].strip():
            errors.append(f"C1A-03 invalid string path for {pkey}: {approval[pkey]!r}")

    for skey in (
        "approved_fixture_sizes_sha256",
        "approved_measurement_provenance_sha256",
        "approved_build_provenance_sha256",
    ):
        if not isinstance(approval[skey], str) or not HEX64_RE.match(approval[skey]):
            errors.append(f"C1A2-05 invalid 64-hex digest for {skey}: {approval[skey]!r}")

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

    for bk in ("uninstrumented", "instrumented"):
        if not isinstance(bins.get(bk), str) or not bins[bk].strip():
            errors.append(f"C1A-04 missing binary path for {bk}")
        if not isinstance(shas.get(bk), str) or not HEX64_RE.match(shas[bk]):
            errors.append(f"C1A-04 invalid approved_binary_sha256 for {bk}")
    if shas.get("uninstrumented") == shas.get("instrumented"):
        errors.append("C1A-04 uninstrumented and instrumented binary digests must be distinct")

    if not errors:
        errors.extend(
            validate_path_isolation(
                op_root=op_root,
                evidence_dir=Path(approval["evidence_dir"]),
                outer_dir=outer_dir,
                fixtures_dir=Path(approval["fixtures_dir"]),
                capped_scratch_mount=Path(approval["capped_scratch_mount"]),
                measurement_dir=Path(approval["measurement_dir"]),
                binaries_dir=Path(approval["binaries_dir"]),
                approval_path=approval_path,
                fixture_sizes_path=Path(approval["fixture_sizes_path"]),
                measurement_provenance_path=Path(approval["measurement_provenance_path"]),
                build_provenance_path=Path(approval["build_provenance_path"]),
                binary_uninstrumented_path=Path(bins["uninstrumented"]),
                binary_instrumented_path=Path(bins["instrumented"]),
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
    build_provenance_path: Optional[Path],
    measurement_provenance_path: Optional[Path],
    expected_build_provenance_sha256: str,
    expected_measurement_provenance_sha256: str,
    expected_r9_manifest_sha256: str = APPROVED_R9_MANIFEST_SHA256,
) -> List[str]:
    """C1A-04, C1A2-02 & C1A2-05: recheck all verified inputs, independent provenance records, measurement record, and built binaries immediately before dispatch."""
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

    # Independent measurement provenance & fixture-sizes.json verification (never self-computed)
    if measurement_provenance_path is None:
        errors.append("C1A2-05 missing independent measurement_provenance_path")
    else:
        if measurement_provenance_path.resolve() != Path(approval["measurement_provenance_path"]).resolve():
            errors.append("C1A2-05 measurement_provenance_path does not match approval record")
        mp_res = load_verified_measurement_provenance(measurement_provenance_path, expected_measurement_provenance_sha256)
        if not mp_res["ok"]:
            errors.extend(mp_res["errors"])
        else:
            mp = mp_res["record"]
            want_sizes_app = approval["approved_fixture_sizes_sha256"]
            want_sizes_mp = mp["fixture_sizes_sha256"]
            if want_sizes_mp != want_sizes_app:
                errors.append(
                    f"C1A2-05 fixture-sizes.json provenance mismatch: measurement_provenance={want_sizes_mp} approval={want_sizes_app}"
                )
            sizes_p = Path(approval["fixture_sizes_path"])
            if not sizes_p.exists() or not sizes_p.is_file():
                errors.append(f"C1A-04 missing mandatory measurement record: {sizes_p}")
            else:
                got_sizes_sha = sha256_file(sizes_p)
                if got_sizes_sha != want_sizes_app or got_sizes_sha != want_sizes_mp:
                    errors.append(f"C1A2-05 measurement record digest mismatch on {sizes_p}: got {got_sizes_sha}, want {want_sizes_app}")

    # Independent build provenance & built binaries verification
    if build_provenance_path is None:
        errors.append("C1A2-02 missing independent build_provenance_path")
    else:
        if build_provenance_path.resolve() != Path(approval["build_provenance_path"]).resolve():
            errors.append("C1A2-02 build_provenance_path does not match approval record")
        bp_res = load_verified_build_provenance(
            build_provenance_path,
            expected_build_provenance_sha256,
            expected_r9_manifest_sha256=expected_r9_manifest_sha256,
        )
        if not bp_res["ok"]:
            errors.extend(bp_res["errors"])
        else:
            bp_rec = bp_res["record"]
            for bk in ("uninstrumented", "instrumented"):
                bp = Path(approval["binaries"][bk])
                want_app = approval["approved_binary_sha256"][bk]
                want_build = bp_rec.get(bk)
                if not want_build or want_build != want_app:
                    errors.append(f"C1A-04 binary provenance mismatch for {bk}: build={want_build} approval={want_app}")
                elif not bp.exists() or not bp.is_file():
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
    """C1A-04 & C1A2-02: explicit outcome classification distinguishing preflight, launcher exit, child exit, FAIL, and INCONCLUSIVE."""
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
    build_provenance_path: Optional[Path] = None,
    measurement_provenance_path: Optional[Path] = None,
    expected_build_provenance_sha256: Optional[str] = None,
    expected_measurement_provenance_sha256: Optional[str] = None,
    pre_dispatch_hook: Optional[Callable[[], None]] = None,
    dispatch_fn: Optional[Callable[[Dict[str, Any]], int]] = None,
) -> Dict[str, Any]:
    """Run C1-A3 mandatory preflight; dispatch ONLY in mode='execute' with execution_authorized=True and verified independent provenance."""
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
        return {
            "ok": False,
            "status": "PREFLIGHT_REFUSAL",
            "verdict": "INCONCLUSIVE",
            "mode": mode,
            "dispatched": False,
            "dispatch_rc": None,
            "execution_authorized_result": False,
            "errors": errors,
        }

    approval = app_res["approval"]
    exp_bp_sha = expected_build_provenance_sha256 or approval["approved_build_provenance_sha256"]
    exp_mp_sha = expected_measurement_provenance_sha256 or approval["approved_measurement_provenance_sha256"]

    verified_inputs = {
        "preflight_sha256": sha256_file(Path(__file__).resolve()),
        "r9_manifest_sha256": freeze_res["manifest_sha256"],
        "cases_sha256": spec_res["cases_sha256"],
        "matrix_sha256": spec_res["matrix_sha256"],
        "preserve_manifest_sha256": got_pres_sha,
        "approval_sha256": app_res["approval_sha256"],
        "approved_fixture_sizes_sha256": approval["approved_fixture_sizes_sha256"],
        "approved_measurement_provenance_sha256": exp_mp_sha,
        "approved_build_provenance_sha256": exp_bp_sha,
        "per_cmd_helper_counts": spec_res["per_cmd_helper_counts"],
        "total_helpers": spec_res["total_helpers"],
        "regression_count": spec_res["regression_count"],
        "attempt_id": approval["attempt_id"],
    }

    if mode == "validate_only":
        return {
            "ok": True,
            "status": "STRUCTURAL_VALIDATION_PASS",
            "verdict": "STRUCTURAL_VALIDATION_ONLY",
            "mode": mode,
            "dispatched": False,
            "dispatch_rc": None,
            "execution_authorized_result": False,
            "verified_inputs": verified_inputs,
            "errors": [],
        }

    # mode == "execute": allow optional hook (for unit testing TOCTOU drift) then enforce independent provenance & continuity
    if pre_dispatch_hook is not None:
        pre_dispatch_hook()

    cont_errs = verify_handoff_continuity(
        verified_inputs=verified_inputs,
        r9_dir=r9_dir,
        approval_path=approval_path,
        approval=approval,
        build_provenance_path=build_provenance_path,
        measurement_provenance_path=measurement_provenance_path,
        expected_build_provenance_sha256=exp_bp_sha,
        expected_measurement_provenance_sha256=exp_mp_sha,
        expected_r9_manifest_sha256=expected_r9_manifest_sha256,
    )
    if cont_errs:
        return {
            "ok": False,
            "status": "CONTINUITY_REFUSAL",
            "verdict": "INCONCLUSIVE",
            "mode": mode,
            "dispatched": False,
            "dispatch_rc": None,
            "execution_authorized_result": False,
            "errors": cont_errs,
        }

    if dispatch_fn is None:
        return {
            "ok": False,
            "status": "NO_DISPATCH_HANDLER",
            "verdict": "INCONCLUSIVE",
            "mode": mode,
            "dispatched": False,
            "dispatch_rc": None,
            "execution_authorized_result": False,
            "verified_inputs": verified_inputs,
            "errors": ["C1A2-02 execute mode requires an explicit authorized dispatch_fn; operational launcher not invoked"],
        }

    dispatch_rc = dispatch_fn(verified_inputs)
    if dispatch_rc != 0:
        return {
            "ok": False,
            "status": "DISPATCH_NONZERO",
            "verdict": "INCONCLUSIVE",
            "mode": mode,
            "dispatched": True,
            "dispatch_rc": dispatch_rc,
            "execution_authorized_result": False,
            "verified_inputs": verified_inputs,
            "errors": [f"C1A2-02 dispatched handler returned nonzero exit code: {dispatch_rc}"],
        }

    return {
        "ok": True,
        "status": "DISPATCH_PASS",
        "verdict": "PASS",
        "mode": mode,
        "dispatched": True,
        "dispatch_rc": 0,
        "execution_authorized_result": True,
        "verified_inputs": verified_inputs,
        "errors": [],
    }


def build_cli_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="preflight.py",
        description="Gate C1-A3 administrative preflight for Q03 macOS operational validation (C1A2-02, C1A2-05).",
    )
    p.add_argument("--mode", required=True, choices=("validate_only", "execute"))
    p.add_argument("--r9-dir", required=True, type=Path)
    p.add_argument("--approval", required=True, type=Path)
    p.add_argument("--outer-dir", required=True, type=Path)
    p.add_argument("--op-root", required=True, type=Path)
    p.add_argument("--preserve-manifest", required=True, type=Path)
    p.add_argument("--build-provenance", type=Path, default=None)
    p.add_argument("--measurement-provenance", type=Path, default=None)
    p.add_argument("--expected-build-provenance-sha256", type=str, default=None)
    p.add_argument("--expected-measurement-provenance-sha256", type=str, default=None)
    return p


def run_cli(
    argv: Sequence[str],
    *,
    dispatch_fn: Optional[Callable[[Dict[str, Any]], int]] = None,
    pre_dispatch_hook: Optional[Callable[[], None]] = None,
) -> Dict[str, Any]:
    parser = build_cli_parser()
    try:
        ns = parser.parse_args(list(argv))
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 2
        return {
            "ok": False,
            "status": "CLI_ARGUMENT_ERROR",
            "verdict": "INCONCLUSIVE",
            "dispatched": False,
            "exit_code": code,
            "errors": [f"C1A2-02 CLI argument error (exit {code})"],
        }

    if ns.mode == "execute":
        missing = []
        if ns.build_provenance is None:
            missing.append("--build-provenance")
        if ns.measurement_provenance is None:
            missing.append("--measurement-provenance")
        if missing:
            return {
                "ok": False,
                "status": "CLI_MISSING_PROVENANCE",
                "verdict": "INCONCLUSIVE",
                "mode": ns.mode,
                "dispatched": False,
                "exit_code": 2,
                "errors": [f"C1A2-02 execute mode requires mandatory CLI arguments: {', '.join(missing)}"],
            }

    try:
        preserve_bytes = ns.preserve_manifest.read_bytes()
    except OSError as exc:
        return {
            "ok": False,
            "status": "PREFLIGHT_REFUSAL",
            "verdict": "INCONCLUSIVE",
            "mode": ns.mode,
            "dispatched": False,
            "exit_code": 1,
            "errors": [f"R9-01 unreadable preserve manifest {ns.preserve_manifest}: {exc}"],
        }

    res = run_preflight(
        r9_dir=ns.r9_dir,
        approval_path=ns.approval,
        outer_dir=ns.outer_dir,
        op_root=ns.op_root,
        preserve_manifest_bytes=preserve_bytes,
        mode=ns.mode,
        build_provenance_path=ns.build_provenance,
        measurement_provenance_path=ns.measurement_provenance,
        expected_build_provenance_sha256=ns.expected_build_provenance_sha256,
        expected_measurement_provenance_sha256=ns.expected_measurement_provenance_sha256,
        pre_dispatch_hook=pre_dispatch_hook,
        dispatch_fn=dispatch_fn,
    )
    if res["ok"]:
        res["exit_code"] = 0
    elif res["status"] == "DISPATCH_NONZERO":
        res["exit_code"] = res["dispatch_rc"] if isinstance(res["dispatch_rc"], int) and res["dispatch_rc"] != 0 else 1
    elif res["status"] == "NO_DISPATCH_HANDLER":
        res["exit_code"] = 2
    else:
        res["exit_code"] = 1
    return res


def main(argv: Optional[Sequence[str]] = None) -> int:
    res = run_cli(sys.argv[1:] if argv is None else argv)
    sys.stdout.write(json.dumps(res, indent=2) + "\n")
    return int(res.get("exit_code", 1))


if __name__ == "__main__":
    raise SystemExit(main())
