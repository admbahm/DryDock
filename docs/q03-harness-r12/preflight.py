#!/usr/bin/env python3
"""Q03 Harness Revision 010 Administrative Preflight & Operational Handoff (C1A3-03, C1A3-04).

- Default execution disabled (`validate_only` never dispatches).
- Authoritative approval record (`approval.json`): optional CLI `--expected-*-sha256` flags may
  strengthen verification, and MUST equal the authoritative approval digests (conflicts are rejected).
- Explicitly distinguishes historical measurement-only provenance (`provenance_kind='measurement_only'`)
  from future operational qualification build provenance (`provenance_kind='operational_binaries'`),
  refusing any attempt to substitute a measurement binary as an operational binary.
- Supports an optional verified staging record (`measurement_staging_path`) binding immutable C1-A3
  measurement evidence (`67d2a514...`) to an operational staging path without modifying C1-A3.
- Non-self-referential R10 manifest verification: expected R10 `frozen.sha256` digest is supplied
  externally via `approval.approved_harness_manifest_sha256` (and optional matching CLI flag).
- Complete reviewable operational handoff (`OperationalHandoff` / `build_launcher_argv`) connecting
  verified preflight to `launch.py`, enforcing single-handoff per attempt, zero automatic retries,
  and clear distinction between external launcher status, internal runner verdict, and dispatch exceptions.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Set

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
OPVAL_ID_RE = re.compile(r"^opval-macos-c1b-[a-z0-9][a-z0-9-]*$")

APPROVED_CANDIDATE_COMMIT = "ecfc0e5004d780156f4c25be1798c59a1641cd08"
APPROVED_ADMIN_HEAD = "37ccbc10780270beb38ca3d45d57a69fd0fbe2d4"
APPROVED_PRESERVE_MANIFEST_SHA256 = "d4e8791bb0d48318e34a347e74e442d44123e6ced62e5f50ff0909b0a1bcc2e3"
APPROVED_OVERLAY_SHA256 = "9b1dd1b2669f5b96f6661d1b2885860b768ffdbf35e8fe2315baa46bf5481c81"
APPROVED_UNINST_SHIM_SHA256 = "b4ff2f564f0486086877f2661dcbbe3bb72aeeb5c88068ff5af02d3c13392d75"
APPROVED_INST_SHIM_SHA256 = "52ddffd159e87fd6e8076bfbacd28e5f2a93027ae78521e8ed0f58ff8ccee109"
APPROVED_OPEN_GO_SHA256 = "b05e4f12efe6ddb1447e642f1ad9807e3007b657f8e7cf346f2af95570ddefa8"
APPROVED_C1A3_ADAPTER_SHA256 = "6cced777ceaed302e976c7f80e725fb6c7e493f4788c5a0731fb8f601b0f398b"
APPROVED_C1A3_FIXTURE_SIZES_SHA256 = "67d2a514f03b9a89cd8b74138bbe627711d19af16d4c1048d23c8ad14943bdfd"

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
    "candidate_commit",
    "admin_head",
    "approved_harness_manifest_sha256",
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


def verify_harness_freeze(harness_dir: Path, expected_manifest_sha256: str) -> Dict[str, Any]:
    """Non-self-referential verification of the frozen R10 harness manifest against externally supplied digest."""
    if not HEX64_RE.match(expected_manifest_sha256 or ""):
        return {"ok": False, "entries": {}, "errors": [f"C1A3-04 invalid expected harness manifest sha256: {expected_manifest_sha256!r}"]}
    errors: List[str] = []
    mf = harness_dir / "frozen.sha256"
    if not mf.exists():
        return {"ok": False, "entries": {}, "errors": [f"missing harness frozen.sha256 at {mf}"]}
    try:
        got_mf_sha = sha256_file(mf)
        raw = mf.read_text()
    except OSError as exc:
        return {"ok": False, "entries": {}, "errors": [f"inaccessible harness frozen.sha256: {exc}"]}
    if got_mf_sha != expected_manifest_sha256:
        errors.append(f"C1A3-04 harness frozen.sha256 mismatch: got {got_mf_sha}, want {expected_manifest_sha256}")
    parsed = parse_manifest(raw, str(mf))
    errors.extend(parsed["errors"])
    entries = parsed["entries"]
    actual = sorted(
        str(p.relative_to(harness_dir))
        for p in harness_dir.rglob("*")
        if p.is_file() and p.name != "frozen.sha256"
    )
    if sorted(entries.keys()) != actual:
        errors.append(
            f"harness frozen membership mismatch: missing={sorted(set(actual) - set(entries))} extra={sorted(set(entries) - set(actual))}"
        )
    for rel, want in entries.items():
        p = harness_dir / rel
        try:
            got = sha256_file(p)
        except OSError as exc:
            errors.append(f"inaccessible harness entry {rel}: {exc}")
            continue
        if got != want:
            errors.append(f"harness entry digest mismatch on {rel}: got {got}, want {want}")
    # Verify immutable inherited Go inputs inside harness_dir
    for rel, want_pin in (
        ("overlay.go.txt", APPROVED_OVERLAY_SHA256),
        ("hooks_uninstrumented.go.txt", APPROVED_UNINST_SHIM_SHA256),
        ("hooks_instrumented.go.txt", APPROVED_INST_SHIM_SHA256),
    ):
        if entries.get(rel) != want_pin:
            errors.append(f"C1A3-04 inherited Go input pin mismatch on {rel}: got {entries.get(rel)!r}, want {want_pin}")
    return {"ok": not errors, "manifest_sha256": got_mf_sha, "entries": entries, "errors": errors}


def validate_specifications(cases_path: Path, matrix_path: Path, harness_entries: Dict[str, str]) -> Dict[str, Any]:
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
        want_sha = harness_entries.get(key)
        if not want_sha or got_sha != want_sha:
            errors.append(f"R9-01 {label} digest {got_sha} != frozen harness pin {want_sha}")
    if errors:
        return {"ok": False, "errors": errors}

    try:
        cases = json.loads(cases_path.read_text())
        matrix = json.loads(matrix_path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "errors": [f"R9-01 malformed specification JSON: {exc}"]}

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
        "cases_sha256": harness_entries.get("cases.json", ""),
        "matrix_sha256": harness_entries.get("matrix.json", ""),
        "per_cmd_helper_counts": {k: len(v) for k, v in per_cmd_helpers.items()},
        "total_helpers": total_helpers,
        "regression_count": len(reg_tests) if isinstance(reg_tests, list) else 0,
        "errors": errors,
    }


def _has_symlink_component(path: Path, stop_at: Path) -> bool:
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

    names = list(resolved_dirs.keys())
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            ni, nj = names[i], names[j]
            if _paths_overlap(resolved_dirs[ni], resolved_dirs[nj]):
                errors.append(f"C1A-03 overlapping operational paths: {ni} ({resolved_dirs[ni]}) vs {nj} ({resolved_dirs[nj]})")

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

    for fresh_name in ("evidence_dir", "outer_dir", "fixtures_dir"):
        p = named_dirs[fresh_name]
        if p.exists():
            if not p.is_dir():
                errors.append(f"C1A-03 {fresh_name} exists as non-directory: {p}")
            elif any(p.iterdir()):
                errors.append(f"C1A-03 {fresh_name} contains existing unrelated material: {p}")

    return errors


def reconcile_expected_digest(
    label: str,
    approval_digest: str,
    cli_digest: Optional[str],
) -> Dict[str, Any]:
    """C1A3-04: approval record is authoritative; optional CLI expected digest must match (never override)."""
    if not isinstance(approval_digest, str) or not HEX64_RE.match(approval_digest):
        return {"ok": False, "digest": "", "error": f"C1A3-04 invalid authoritative approval digest for {label}: {approval_digest!r}"}
    if cli_digest is not None:
        if not isinstance(cli_digest, str) or not HEX64_RE.match(cli_digest):
            return {"ok": False, "digest": "", "error": f"C1A3-04 invalid CLI expected digest for {label}: {cli_digest!r}"}
        if cli_digest != approval_digest:
            return {
                "ok": False,
                "digest": "",
                "error": f"C1A3-04 conflicting expected digest for {label}: cli={cli_digest} != approval={approval_digest}",
            }
    return {"ok": True, "digest": approval_digest, "error": None}


def load_verified_build_provenance(
    path: Path,
    expected_sha256: str,
    expected_harness_manifest_sha256: str,
) -> Dict[str, Any]:
    """C1A3-04: load and independently verify operational-binary build provenance (distinct from measurement-only provenance)."""
    if not HEX64_RE.match(expected_sha256 or ""):
        return {"ok": False, "errors": [f"C1A3-04 invalid expected build_provenance sha256: {expected_sha256!r}"]}
    if not path.exists() or not path.is_file():
        return {"ok": False, "errors": [f"C1A3-04 missing build_provenance record: {path}"]}
    try:
        raw = path.read_bytes()
        got_sha = sha256_bytes(raw)
        obj = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {"ok": False, "errors": [f"C1A3-04 unreadable/malformed build_provenance {path}: {exc}"]}
    errors: List[str] = []
    if got_sha != expected_sha256:
        errors.append(f"C1A3-04 build_provenance digest mismatch: got {got_sha}, want {expected_sha256}")
    if not isinstance(obj, dict):
        return {"ok": False, "errors": errors + ["C1A3-04 build_provenance must be a JSON object"]}
    if obj.get("provenance_kind") != "operational_binaries":
        errors.append(
            f"C1A3-04 build_provenance must have provenance_kind='operational_binaries', got {obj.get('provenance_kind')!r}"
        )
    for bk in ("uninstrumented", "instrumented"):
        if not isinstance(obj.get(bk), str) or not HEX64_RE.match(obj[bk]):
            errors.append(f"C1A3-04 build_provenance invalid {bk} digest: {obj.get(bk)!r}")
    if obj.get("uninstrumented") == obj.get("instrumented"):
        errors.append("C1A3-04 build_provenance binary digests must be distinct")
    if obj.get("candidate_commit") != APPROVED_CANDIDATE_COMMIT:
        errors.append(f"C1A3-04 build_provenance candidate_commit mismatch: {obj.get('candidate_commit')!r}")
    if obj.get("admin_head") != APPROVED_ADMIN_HEAD:
        errors.append(f"C1A3-04 build_provenance admin_head mismatch: {obj.get('admin_head')!r}")
    if obj.get("harness_manifest_sha256") != expected_harness_manifest_sha256:
        errors.append(
            f"C1A3-04 build_provenance harness_manifest_sha256 mismatch: got {obj.get('harness_manifest_sha256')!r}, want {expected_harness_manifest_sha256}"
        )
    if obj.get("overlay_sha256") != APPROVED_OVERLAY_SHA256:
        errors.append(f"C1A3-04 build_provenance overlay_sha256 mismatch: {obj.get('overlay_sha256')!r}")
    if obj.get("open_go_sha256") != APPROVED_OPEN_GO_SHA256:
        errors.append(f"C1A3-04 build_provenance open_go_sha256 mismatch: {obj.get('open_go_sha256')!r}")
    return {"ok": not errors, "record": obj, "sha256": got_sha, "errors": errors}


def load_verified_measurement_provenance(
    path: Path,
    expected_sha256: str,
    expected_adapter_sha256: str = APPROVED_C1A3_ADAPTER_SHA256,
) -> Dict[str, Any]:
    """C1A3-04: load and independently verify measurement-only provenance record."""
    if not HEX64_RE.match(expected_sha256 or ""):
        return {"ok": False, "errors": [f"C1A3-04 invalid expected measurement_provenance sha256: {expected_sha256!r}"]}
    if not path.exists() or not path.is_file():
        return {"ok": False, "errors": [f"C1A3-04 missing measurement_provenance record: {path}"]}
    try:
        raw = path.read_bytes()
        got_sha = sha256_bytes(raw)
        obj = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {"ok": False, "errors": [f"C1A3-04 unreadable/malformed measurement_provenance {path}: {exc}"]}
    errors: List[str] = []
    if got_sha != expected_sha256:
        errors.append(f"C1A3-04 measurement_provenance digest mismatch: got {got_sha}, want {expected_sha256}")
    if not isinstance(obj, dict):
        return {"ok": False, "errors": errors + ["C1A3-04 measurement_provenance must be a JSON object"]}
    if obj.get("provenance_kind") != "measurement_only":
        errors.append(
            f"C1A3-04 measurement_provenance must have provenance_kind='measurement_only', got {obj.get('provenance_kind')!r}"
        )
    if not isinstance(obj.get("fixture_sizes_sha256"), str) or not HEX64_RE.match(obj["fixture_sizes_sha256"]):
        errors.append(f"C1A3-04 measurement_provenance invalid fixture_sizes_sha256: {obj.get('fixture_sizes_sha256')!r}")
    if obj.get("adapter_sha256") != expected_adapter_sha256:
        errors.append(
            f"C1A3-04 measurement_provenance adapter_sha256 mismatch: got {obj.get('adapter_sha256')!r}, want {expected_adapter_sha256}"
        )
    if obj.get("overlay_sha256") != APPROVED_OVERLAY_SHA256:
        errors.append(f"C1A3-04 measurement_provenance overlay_sha256 mismatch: {obj.get('overlay_sha256')!r}")
    if obj.get("uninstrumented_shim_sha256") != APPROVED_UNINST_SHIM_SHA256:
        errors.append(f"C1A3-04 measurement_provenance uninstrumented_shim_sha256 mismatch: {obj.get('uninstrumented_shim_sha256')!r}")
    if obj.get("open_go_sha256") != APPROVED_OPEN_GO_SHA256:
        errors.append(f"C1A3-04 measurement_provenance open_go_sha256 mismatch: {obj.get('open_go_sha256')!r}")
    if obj.get("candidate_commit") != APPROVED_CANDIDATE_COMMIT:
        errors.append(f"C1A3-04 measurement_provenance candidate_commit mismatch: {obj.get('candidate_commit')!r}")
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

    if approval.get("candidate_commit") != APPROVED_CANDIDATE_COMMIT:
        errors.append(f"C1A3-04 approval candidate_commit mismatch: {approval.get('candidate_commit')!r}")
    if approval.get("admin_head") != APPROVED_ADMIN_HEAD:
        errors.append(f"C1A3-04 approval admin_head mismatch: {approval.get('admin_head')!r}")

    for pkey in (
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
    ):
        if not isinstance(approval[pkey], str) or not approval[pkey].strip():
            errors.append(f"C1A-03 invalid string path for {pkey}: {approval[pkey]!r}")

    for skey in (
        "approved_harness_manifest_sha256",
        "approved_fixture_sizes_sha256",
        "approved_measurement_provenance_sha256",
        "approved_build_provenance_sha256",
    ):
        if not isinstance(approval[skey], str) or not HEX64_RE.match(approval[skey]):
            errors.append(f"C1A3-04 invalid 64-hex digest for {skey}: {approval[skey]!r}")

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
    harness_dir: Path,
    approval_path: Path,
    approval: Dict[str, Any],
    build_provenance_path: Optional[Path],
    measurement_provenance_path: Optional[Path],
    expected_build_provenance_sha256: str,
    expected_measurement_provenance_sha256: str,
    expected_harness_manifest_sha256: str,
) -> List[str]:
    errors: List[str] = []
    checks_map = [
        ("harness_manifest_sha256", harness_dir / "frozen.sha256"),
        ("cases_sha256", harness_dir / "cases.json"),
        ("matrix_sha256", harness_dir / "matrix.json"),
        ("approval_sha256", approval_path),
    ]
    for key, p in checks_map:
        if not p.exists() or sha256_file(p) != verified_inputs.get(key):
            errors.append(f"C1A-04 continuity drift on {key} ({p})")

    if measurement_provenance_path is None:
        errors.append("C1A3-04 missing independent measurement_provenance_path")
    else:
        if measurement_provenance_path.resolve() != Path(approval["measurement_provenance_path"]).resolve():
            errors.append("C1A3-04 measurement_provenance_path does not match approval record")
        mp_res = load_verified_measurement_provenance(measurement_provenance_path, expected_measurement_provenance_sha256)
        if not mp_res["ok"]:
            errors.extend(mp_res["errors"])
        else:
            mp = mp_res["record"]
            want_sizes_app = approval["approved_fixture_sizes_sha256"]
            want_sizes_mp = mp["fixture_sizes_sha256"]
            if want_sizes_mp != want_sizes_app:
                errors.append(
                    f"C1A3-04 fixture-sizes.json provenance mismatch: measurement_provenance={want_sizes_mp} approval={want_sizes_app}"
                )
            sizes_p = Path(approval["fixture_sizes_path"])
            if not sizes_p.exists() or not sizes_p.is_file():
                errors.append(f"C1A-04 missing mandatory measurement record: {sizes_p}")
            else:
                got_sizes_sha = sha256_file(sizes_p)
                if got_sizes_sha != want_sizes_app or got_sizes_sha != want_sizes_mp:
                    errors.append(f"C1A3-04 measurement record digest mismatch on {sizes_p}: got {got_sizes_sha}, want {want_sizes_app}")

            # Ensure historical measurement binary is NEVER supplied as an operational binary
            meas_bin_sha = mp.get("executable_sha256")
            if meas_bin_sha:
                for bk in ("uninstrumented", "instrumented"):
                    if approval["approved_binary_sha256"].get(bk) == meas_bin_sha:
                        errors.append(f"C1A3-04 refusal: historical measurement executable supplied as operational binary {bk}")

    if build_provenance_path is None:
        errors.append("C1A3-04 missing independent build_provenance_path")
    else:
        if build_provenance_path.resolve() != Path(approval["build_provenance_path"]).resolve():
            errors.append("C1A3-04 build_provenance_path does not match approval record")
        bp_res = load_verified_build_provenance(
            build_provenance_path,
            expected_build_provenance_sha256,
            expected_harness_manifest_sha256=expected_harness_manifest_sha256,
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


def validate_measurement_staging(
    *,
    staging_record_path: Path,
    staged_fixture_sizes_path: Path,
    approval: Dict[str, Any],
    measurement_provenance: Dict[str, Any],
    expected_immutable_original_sha256: str = APPROVED_C1A3_FIXTURE_SIZES_SHA256,
    expected_original_path: Optional[Path] = None,
) -> List[str]:
    """R10-04: verify immutable C1-A3 measurement continuity and byte-for-byte staged equality.

    Refuses mutually consistent approval and provenance records if they disagree with the
    approved immutable original digest (expected_immutable_original_sha256).
    """
    errors: List[str] = []
    if not HEX64_RE.match(expected_immutable_original_sha256 or ""):
        return [f"R10-04 invalid expected_immutable_original_sha256: {expected_immutable_original_sha256!r}"]

    if approval.get("approved_fixture_sizes_sha256") != expected_immutable_original_sha256:
        errors.append(
            f"R10-04 approval approved_fixture_sizes_sha256={approval.get('approved_fixture_sizes_sha256')!r} "
            f"disagrees with approved immutable original {expected_immutable_original_sha256}"
        )
    if measurement_provenance.get("fixture_sizes_sha256") != expected_immutable_original_sha256:
        errors.append(
            f"R10-04 measurement_provenance fixture_sizes_sha256={measurement_provenance.get('fixture_sizes_sha256')!r} "
            f"disagrees with approved immutable original {expected_immutable_original_sha256}"
        )

    if not staging_record_path.exists() or not staging_record_path.is_file():
        return errors + [f"R10-04 missing measurement staging record: {staging_record_path}"]
    try:
        stg = json.loads(staging_record_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return errors + [f"R10-04 malformed measurement staging record {staging_record_path}: {exc}"]
    if not isinstance(stg, dict):
        return errors + ["R10-04 measurement staging record must be a JSON object"]

    req_fields = (
        "original_path",
        "original_sha256",
        "staged_path",
        "staged_sha256",
        "candidate_commit",
        "adapter_sha256",
        "overlay_sha256",
        "uninstrumented_shim_sha256",
        "attempt_id",
    )
    for k in req_fields:
        if not isinstance(stg.get(k), str) or not stg[k].strip():
            errors.append(f"R10-04 staging record missing/invalid field: {k}")
    if errors:
        return errors

    orig_p = Path(stg["original_path"])
    staged_p = Path(stg["staged_path"])
    if expected_original_path is not None and orig_p.resolve() != expected_original_path.resolve():
        errors.append(f"R10-04 staging original_path {orig_p} != expected {expected_original_path}")
    if staged_p.resolve() != staged_fixture_sizes_path.resolve():
        errors.append(f"R10-04 staging staged_path {staged_p} != approval fixture_sizes_path {staged_fixture_sizes_path}")
    if stg["original_sha256"] != expected_immutable_original_sha256:
        errors.append(f"R10-04 staging original_sha256 {stg['original_sha256']} != immutable {expected_immutable_original_sha256}")
    if stg["staged_sha256"] != expected_immutable_original_sha256:
        errors.append(f"R10-04 staging staged_sha256 {stg['staged_sha256']} != immutable {expected_immutable_original_sha256}")
    if stg["candidate_commit"] != APPROVED_CANDIDATE_COMMIT:
        errors.append(f"R10-04 staging candidate_commit mismatch: {stg['candidate_commit']!r}")
    if stg["adapter_sha256"] != APPROVED_C1A3_ADAPTER_SHA256:
        errors.append(f"R10-04 staging adapter_sha256 mismatch: {stg['adapter_sha256']!r}")
    if stg["overlay_sha256"] != APPROVED_OVERLAY_SHA256:
        errors.append(f"R10-04 staging overlay_sha256 mismatch: {stg['overlay_sha256']!r}")
    if stg["uninstrumented_shim_sha256"] != APPROVED_UNINST_SHIM_SHA256:
        errors.append(f"R10-04 staging uninstrumented_shim_sha256 mismatch: {stg['uninstrumented_shim_sha256']!r}")
    if stg["attempt_id"] != approval.get("attempt_id"):
        errors.append(f"R10-04 staging attempt_id {stg['attempt_id']!r} != approval attempt_id {approval.get('attempt_id')!r}")

    if not orig_p.exists() or not orig_p.is_file():
        errors.append(f"R10-04 original immutable measurement artifact missing: {orig_p}")
    else:
        got_orig = sha256_file(orig_p)
        if got_orig != expected_immutable_original_sha256:
            errors.append(f"R10-04 original immutable measurement digest mismatch: got {got_orig}, want {expected_immutable_original_sha256}")

    if not staged_fixture_sizes_path.exists() or not staged_fixture_sizes_path.is_file():
        errors.append(f"R10-04 staged fixture-sizes.json missing: {staged_fixture_sizes_path}")
    else:
        got_staged = sha256_file(staged_fixture_sizes_path)
        if got_staged != expected_immutable_original_sha256:
            errors.append(f"R10-04 staged fixture-sizes.json digest mismatch: got {got_staged}, want {expected_immutable_original_sha256}")

    return errors


def build_launcher_argv(
    *,
    harness_dir: Path,
    outer_dir: Path,
    evidence_dir: Path,
    approval_path: Path,
    attempt_id: str,
    timeout_sec: int = 900,
    python_bin: str = sys.executable,
) -> List[str]:
    """R10-01 & R10-03: construct exact consumer-verified argv connecting preflight -> launch.py -> runner.py run <approval.json>."""
    launch_py = harness_dir / "launch.py"
    runner_py = harness_dir / "runner.py"
    prefix = outer_dir / attempt_id
    return [
        python_bin,
        "-B",
        str(launch_py),
        str(prefix),
        str(timeout_sec),
        "--evidence-dir",
        str(evidence_dir),
        "--",
        python_bin,
        "-B",
        str(runner_py),
        "run",
        str(approval_path),
    ]


def validate_launcher_argv_contract(
    argv: Sequence[str],
    *,
    harness_dir: Path,
    outer_dir: Path,
    evidence_dir: Path,
    approval_path: Path,
    attempt_id: str,
    timeout_sec: int = 900,
    python_bin: str = sys.executable,
) -> List[str]:
    """R10-01 & R10-03: independently validate complete generated argv against launch.py and runner.py consumer contracts."""
    errors: List[str] = []
    expected = [
        python_bin,
        "-B",
        str(harness_dir / "launch.py"),
        str(outer_dir / attempt_id),
        str(timeout_sec),
        "--evidence-dir",
        str(evidence_dir),
        "--",
        python_bin,
        "-B",
        str(harness_dir / "runner.py"),
        "run",
        str(approval_path),
    ]
    if len(argv) != 13:
        errors.append(f"R10-01/R10-03 launcher argv length {len(argv)} != 13: {list(argv)}")
        return errors
    labels = (
        "outer_python", "outer_-B", "launch.py", "record_prefix", "timeout_sec",
        "--evidence-dir", "evidence_dir", "-- separator",
        "runner_python", "runner_-B", "runner.py", "runner_subcommand_run", "approval_path",
    )
    for idx, (label, got, want) in enumerate(zip(labels, argv, expected)):
        if got != want:
            errors.append(f"R10-01/R10-03 argv[{idx}] ({label}) mismatch: got {got!r}, want {want!r}")
    return errors


class OperationalHandoff:
    """C1A3-03: single-use authorized handoff coordinator preventing repeated invocation or automatic retries."""

    def __init__(self, launcher_fn: Optional[Callable[[List[str], Dict[str, Any]], int]] = None) -> None:
        self._launcher_fn = launcher_fn
        self._dispatched_attempts: Set[str] = set()

    def dispatch(self, verified_inputs: Dict[str, Any], launcher_argv: List[str], outer_dir: Path) -> Dict[str, Any]:
        attempt_id = str(verified_inputs.get("attempt_id", ""))
        if not attempt_id:
            return {"ok": False, "status": "HANDOFF_REFUSAL", "dispatched": False, "launcher_exit": None, "error": "missing attempt_id"}
        if attempt_id in self._dispatched_attempts:
            return {
                "ok": False,
                "status": "REPEATED_HANDOFF_REFUSED",
                "dispatched": False,
                "launcher_exit": None,
                "error": f"C1A3-03 repeated handoff refused for attempt_id={attempt_id} (exactly one handoff permitted)",
            }
        launch_record = outer_dir / f"{attempt_id}-launch.json"
        if launch_record.exists():
            return {
                "ok": False,
                "status": "REPEATED_HANDOFF_REFUSED",
                "dispatched": False,
                "launcher_exit": None,
                "error": f"C1A3-03 outer launch record already exists: {launch_record}",
            }
        if self._launcher_fn is None:
            return {
                "ok": False,
                "status": "NO_DISPATCH_HANDLER",
                "dispatched": False,
                "launcher_exit": None,
                "error": "C1A3-03 no operational launcher handler configured",
            }
        self._dispatched_attempts.add(attempt_id)
        try:
            rc = self._launcher_fn(launcher_argv, verified_inputs)
        except Exception as exc:
            return {
                "ok": False,
                "status": "DISPATCH_EXCEPTION",
                "dispatched": True,
                "launcher_exit": None,
                "error": f"C1A3-03 launcher handoff raised exception: {exc}",
            }
        if rc != 0:
            return {
                "ok": False,
                "status": "DISPATCH_NONZERO",
                "dispatched": True,
                "launcher_exit": rc,
                "error": f"C1A3-03 launcher returned nonzero exit code: {rc}",
            }
        return {
            "ok": True,
            "status": "DISPATCH_PASS",
            "dispatched": True,
            "launcher_exit": 0,
            "error": None,
        }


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
    harness_dir: Path,
    approval_path: Path,
    outer_dir: Path,
    op_root: Path,
    preserve_manifest_bytes: bytes,
    mode: str = "validate_only",
    expected_harness_manifest_sha256: Optional[str] = None,
    expected_preserve_sha256: str = APPROVED_PRESERVE_MANIFEST_SHA256,
    build_provenance_path: Optional[Path] = None,
    measurement_provenance_path: Optional[Path] = None,
    expected_build_provenance_sha256: Optional[str] = None,
    expected_measurement_provenance_sha256: Optional[str] = None,
    pre_dispatch_hook: Optional[Callable[[], None]] = None,
    handoff: Optional[OperationalHandoff] = None,
) -> Dict[str, Any]:
    """Run R10 mandatory preflight; dispatch ONLY in mode='execute' with verified independent provenance and single-use OperationalHandoff."""
    errors: List[str] = []
    got_pres_sha = sha256_bytes(preserve_manifest_bytes)
    if got_pres_sha != expected_preserve_sha256:
        errors.append(f"R9-01 authoritative preserve.sha256 mismatch: got {got_pres_sha}, want {expected_preserve_sha256}")

    cases_path = harness_dir / "cases.json"
    matrix_path = harness_dir / "matrix.json"

    app_res = validate_approval_semantics(
        approval_path=approval_path,
        expected_cases_path=cases_path,
        expected_matrix_path=matrix_path,
        outer_dir=outer_dir,
        op_root=op_root,
        mode=mode,
    )
    errors.extend(app_res["errors"])

    approval = app_res.get("approval") if isinstance(app_res.get("approval"), dict) else {}

    # Reconcile authoritative approval digests against optional CLI expected digests (C1A3-04)
    hm_rec = reconcile_expected_digest(
        "harness_manifest_sha256",
        approval.get("approved_harness_manifest_sha256", ""),
        expected_harness_manifest_sha256,
    )
    bp_rec = reconcile_expected_digest(
        "build_provenance_sha256",
        approval.get("approved_build_provenance_sha256", ""),
        expected_build_provenance_sha256,
    )
    mp_rec = reconcile_expected_digest(
        "measurement_provenance_sha256",
        approval.get("approved_measurement_provenance_sha256", ""),
        expected_measurement_provenance_sha256,
    )
    for r in (hm_rec, bp_rec, mp_rec):
        if not r["ok"]:
            errors.append(r["error"])

    freeze_res: Dict[str, Any] = {"ok": False, "entries": {}, "errors": []}
    spec_res: Dict[str, Any] = {"ok": False, "errors": []}
    if hm_rec["ok"]:
        freeze_res = verify_harness_freeze(harness_dir, expected_manifest_sha256=hm_rec["digest"])
        errors.extend(freeze_res["errors"])
        if freeze_res["ok"]:
            spec_res = validate_specifications(cases_path, matrix_path, freeze_res["entries"])
            errors.extend(spec_res["errors"])

    if errors:
        return {
            "ok": False,
            "status": "PREFLIGHT_REFUSAL",
            "verdict": "INCONCLUSIVE",
            "mode": mode,
            "dispatched": False,
            "launcher_exit": None,
            "execution_authorized_result": False,
            "errors": errors,
        }

    verified_inputs = {
        "preflight_sha256": sha256_file(Path(__file__).resolve()),
        "harness_manifest_sha256": freeze_res["manifest_sha256"],
        "cases_sha256": spec_res["cases_sha256"],
        "matrix_sha256": spec_res["matrix_sha256"],
        "preserve_manifest_sha256": got_pres_sha,
        "approval_sha256": app_res["approval_sha256"],
        "approved_fixture_sizes_sha256": approval["approved_fixture_sizes_sha256"],
        "approved_measurement_provenance_sha256": mp_rec["digest"],
        "approved_build_provenance_sha256": bp_rec["digest"],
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
            "launcher_exit": None,
            "execution_authorized_result": False,
            "verified_inputs": verified_inputs,
            "errors": [],
        }

    if pre_dispatch_hook is not None:
        pre_dispatch_hook()

    cont_errs = verify_handoff_continuity(
        verified_inputs=verified_inputs,
        harness_dir=harness_dir,
        approval_path=approval_path,
        approval=approval,
        build_provenance_path=build_provenance_path,
        measurement_provenance_path=measurement_provenance_path,
        expected_build_provenance_sha256=bp_rec["digest"],
        expected_measurement_provenance_sha256=mp_rec["digest"],
        expected_harness_manifest_sha256=hm_rec["digest"],
    )
    if cont_errs:
        return {
            "ok": False,
            "status": "CONTINUITY_REFUSAL",
            "verdict": "INCONCLUSIVE",
            "mode": mode,
            "dispatched": False,
            "launcher_exit": None,
            "execution_authorized_result": False,
            "errors": cont_errs,
        }

    if handoff is None:
        return {
            "ok": False,
            "status": "NO_DISPATCH_HANDLER",
            "verdict": "INCONCLUSIVE",
            "mode": mode,
            "dispatched": False,
            "launcher_exit": None,
            "execution_authorized_result": False,
            "verified_inputs": verified_inputs,
            "errors": ["C1A3-03 execute mode requires an explicit OperationalHandoff handler"],
        }

    launcher_argv = build_launcher_argv(
        harness_dir=harness_dir,
        outer_dir=outer_dir,
        evidence_dir=Path(approval["evidence_dir"]),
        approval_path=approval_path,
        attempt_id=approval["attempt_id"],
    )
    argv_errs = validate_launcher_argv_contract(
        launcher_argv,
        harness_dir=harness_dir,
        outer_dir=outer_dir,
        evidence_dir=Path(approval["evidence_dir"]),
        approval_path=approval_path,
        attempt_id=approval["attempt_id"],
    )
    if argv_errs:
        return {
            "ok": False,
            "status": "INVALID_LAUNCHER_ARGV",
            "verdict": "INCONCLUSIVE",
            "mode": mode,
            "dispatched": False,
            "launcher_exit": None,
            "launcher_argv": launcher_argv,
            "execution_authorized_result": False,
            "verified_inputs": verified_inputs,
            "errors": argv_errs,
        }
    hd = handoff.dispatch(verified_inputs, launcher_argv, outer_dir)
    if not hd["ok"]:
        return {
            "ok": False,
            "status": hd["status"],
            "verdict": "INCONCLUSIVE",
            "mode": mode,
            "dispatched": hd["dispatched"],
            "launcher_exit": hd["launcher_exit"],
            "launcher_argv": launcher_argv,
            "execution_authorized_result": False,
            "verified_inputs": verified_inputs,
            "errors": [hd["error"]],
        }

    return {
        "ok": True,
        "status": "DISPATCH_PASS",
        "verdict": "PASS",
        "mode": mode,
        "dispatched": True,
        "launcher_exit": 0,
        "launcher_argv": launcher_argv,
        "execution_authorized_result": True,
        "verified_inputs": verified_inputs,
        "errors": [],
    }


def build_cli_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="preflight.py",
        description="Q03 R10 administrative preflight & operational handoff (C1A3-03, C1A3-04).",
    )
    p.add_argument("--mode", default="validate_only", choices=("validate_only", "execute"))
    p.add_argument("--harness-dir", required=True, type=Path)
    p.add_argument("--approval", required=True, type=Path)
    p.add_argument("--outer-dir", required=True, type=Path)
    p.add_argument("--op-root", required=True, type=Path)
    p.add_argument("--preserve-manifest", required=True, type=Path)
    p.add_argument("--build-provenance", type=Path, default=None)
    p.add_argument("--measurement-provenance", type=Path, default=None)
    p.add_argument("--expected-harness-manifest-sha256", type=str, default=None)
    p.add_argument("--expected-build-provenance-sha256", type=str, default=None)
    p.add_argument("--expected-measurement-provenance-sha256", type=str, default=None)
    return p


def run_cli(
    argv: Sequence[str],
    *,
    handoff: Optional[OperationalHandoff] = None,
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
            "errors": [f"C1A3-03 CLI argument error (exit {code})"],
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
                "errors": [f"C1A3-03 execute mode requires mandatory CLI arguments: {', '.join(missing)}"],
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
        harness_dir=ns.harness_dir,
        approval_path=ns.approval,
        outer_dir=ns.outer_dir,
        op_root=ns.op_root,
        preserve_manifest_bytes=preserve_bytes,
        mode=ns.mode,
        expected_harness_manifest_sha256=ns.expected_harness_manifest_sha256,
        build_provenance_path=ns.build_provenance,
        measurement_provenance_path=ns.measurement_provenance,
        expected_build_provenance_sha256=ns.expected_build_provenance_sha256,
        expected_measurement_provenance_sha256=ns.expected_measurement_provenance_sha256,
        pre_dispatch_hook=pre_dispatch_hook,
        handoff=handoff,
    )
    if res["ok"]:
        res["exit_code"] = 0
    elif res["status"] == "DISPATCH_NONZERO":
        rc = res.get("launcher_exit")
        res["exit_code"] = rc if isinstance(rc, int) and rc != 0 else 1
    elif res["status"] in ("NO_DISPATCH_HANDLER", "REPEATED_HANDOFF_REFUSED"):
        res["exit_code"] = 2
    else:
        res["exit_code"] = 1
    return res


def main(argv: Optional[Sequence[str]] = None) -> int:
    # CLI entry point keeps default execution disabled unless an explicit OperationalHandoff is supplied.
    res = run_cli(sys.argv[1:] if argv is None else argv)
    sys.stdout.write(json.dumps(res, indent=2) + "\n")
    return int(res.get("exit_code", 1))


if __name__ == "__main__":
    raise SystemExit(main())
