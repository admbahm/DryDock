#!/usr/bin/env python3
"""Dormant Q03 R7 baseline, provenance, capacity, three-device isolation, ownership, and cleanup checks (R6-01, R6-02, R6-05)."""
import errno
import hashlib
import json
import os
import re
import struct
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
ISO_UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)$")


class CalibrationError(ValueError):
    """Raised on calibration failure with exact accounting of any resources created before failure (R6-05)."""

    def __init__(
        self,
        message: str,
        created_paths: Optional[List[str]] = None,
        removed_paths: Optional[List[str]] = None,
        remaining_paths: Optional[List[str]] = None,
    ) -> None:
        super().__init__(message)
        self.created_paths = list(created_paths or [])
        self.removed_paths = list(removed_paths or [])
        self.remaining_paths = list(remaining_paths or [])


def is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_manifest_lines(text: str) -> Dict[str, Any]:
    """Parse a sha256sum-style manifest, rejecting malformed lines or duplicate entries (R6-01, R6-03)."""
    entries: Dict[str, str] = {}
    errors: List[str] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        if "  " not in line:
            errors.append(f"line {lineno}: malformed manifest entry {line!r}")
            continue
        digest, rel = line.split("  ", 1)
        if not HEX64_RE.match(digest):
            errors.append(f"line {lineno}: invalid sha256 digest {digest!r} for {rel}")
            continue
        if rel in entries:
            errors.append(f"line {lineno}: duplicate manifest entry {rel}")
            continue
        entries[rel] = digest
    return {"entries": entries, "errors": errors}


def verify_directory_manifest(target_dir: Path, manifest_name: str = "manifest.sha256") -> List[str]:
    """Independently verify manifest existence, syntax, exact membership, and every file digest (R6-03)."""
    manifest = target_dir / manifest_name
    if not manifest.exists():
        return [f"missing {manifest_name}"]
    try:
        raw = manifest.read_text()
    except OSError as exc:
        return [f"unreadable {manifest_name}: {exc}"]
    if not raw.strip():
        return [f"empty {manifest_name}"]
    parsed = parse_manifest_lines(raw)
    errors = list(parsed["errors"])
    entries = parsed["entries"]
    actual = sorted(
        str(p.relative_to(target_dir))
        for p in target_dir.rglob("*")
        if p.is_file() and p.name != manifest_name
    )
    if sorted(entries.keys()) != actual:
        missing = sorted(set(actual) - set(entries.keys()))
        extra = sorted(set(entries.keys()) - set(actual))
        errors.append(f"manifest membership mismatch: missing={missing} extra={extra}")
    for rel, want in entries.items():
        p = target_dir / rel
        if not p.exists():
            errors.append(f"manifest missing file: {rel}")
        elif sha256_file(p) != want:
            errors.append(f"manifest digest mismatch: {rel}")
    return errors


def verify_manifest_against_blob_reader(
    manifest_text: str,
    expected_count: int,
    read_blob: Callable[[str], bytes],
) -> List[str]:
    """Verify a pin manifest (source.sha256 / candidate.sha256) against a Git object or blob reader (R6-01)."""
    parsed = parse_manifest_lines(manifest_text)
    errors = list(parsed["errors"])
    entries = parsed["entries"]
    if len(entries) != expected_count:
        errors.append(f"manifest entry count {len(entries)} != expected {expected_count}")
    for rel, want in entries.items():
        try:
            blob = read_blob(rel)
        except Exception as exc:
            errors.append(f"missing/unreadable object {rel}: {exc}")
            continue
        got = sha256_bytes(blob)
        if got != want:
            errors.append(f"digest mismatch on {rel}: got {got}, want {want}")
    return errors


def verify_elf64_x86_64_static(path: Path) -> Dict[str, Any]:
    data = path.read_bytes()
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ValueError("not an ELF binary")
    ei_class, ei_data = data[4], data[5]
    if ei_class != 2 or ei_data != 1:
        raise ValueError(f"expected ELF64 little-endian, got class={ei_class} data={ei_data}")
    e_type, e_machine, _e_ver, e_entry, e_phoff, _e_shoff, _e_flags, _e_ehsize, e_phentsize, e_phnum = struct.unpack_from(
        "<HHIQQQIHHH", data, 16
    )
    if e_type != 2 or e_machine != 62:
        raise ValueError(f"expected ET_EXEC x86_64, got type={e_type} machine={e_machine}")
    segments = []
    for i in range(e_phnum):
        p_type = struct.unpack_from("<I", data, e_phoff + i * e_phentsize)[0]
        segments.append(p_type)
        if p_type in (2, 3):
            raise ValueError(f"forbidden dynamic segment p_type={p_type}")
    return {"format": "ELF64-x86_64-ET_EXEC", "entry": e_entry, "segments": segments, "size": len(data), "sha256": sha256_bytes(data)}


def verify_macho_arm64(path: Path) -> Dict[str, Any]:
    data = path.read_bytes()
    if len(data) < 32:
        raise ValueError("file too small for Mach-O")
    magic, cputype = struct.unpack_from("<II", data, 0)
    if magic != 0xFEEDFACF or cputype != 0x0100000C:
        raise ValueError(f"expected Mach-O 64-bit arm64, got magic={hex(magic)} cpu={hex(cputype)}")
    return {"format": "Mach-O-64-arm64", "size": len(data), "sha256": sha256_bytes(data)}


def check_host_reserve(
    host_paths: List[Path],
    min_free_bytes: int = 2147483648,
    stat_fn: Callable[[Any], Any] = os.stat,
    statvfs_fn: Callable[[Any], Any] = os.statvfs,
) -> Dict[str, Any]:
    """R5-01/R6-02: enforce >= 2 GiB free space on every host fixture/evidence filesystem before Row E."""
    if not host_paths:
        raise ValueError("R5-01 refusal: empty host_paths")
    records = []
    for hp in host_paths:
        st_stat = stat_fn(hp)
        st = statvfs_fn(hp)
        avail_bytes = st.f_bavail * st.f_frsize
        if avail_bytes < min_free_bytes:
            raise ValueError(
                f"R5-01 refusal: host reserve on {hp} avail_bytes={avail_bytes} < min_free_bytes={min_free_bytes}"
            )
        records.append({
            "path": str(hp),
            "dev": st_stat.st_dev,
            "avail_bytes": avail_bytes,
            "frsize": st.f_frsize,
            "min_free_bytes": min_free_bytes,
        })
    return {"min_free_bytes": min_free_bytes, "paths": records}


def verify_separate_device(
    cap_path: Path,
    host_paths: List[Path],
    max_cap_bytes: int = 16777216,
    stat_fn: Callable[[Any], Any] = os.stat,
    statvfs_fn: Callable[[Any], Any] = os.statvfs,
) -> Dict[str, Any]:
    """R5-01/R6-02: verify eligible non-symlink capped directory on a distinct non-host device <= 16 MiB."""
    if cap_path.is_symlink() or not cap_path.is_dir():
        raise ValueError(f"R5-01 refusal: capped scratch mount {cap_path} must be a non-symlink directory")
    cap_dev = stat_fn(cap_path).st_dev
    st = statvfs_fn(cap_path)
    total_bytes = st.f_blocks * st.f_frsize
    if total_bytes <= 0 or total_bytes > max_cap_bytes:
        raise ValueError(
            f"R5-01 refusal: capped scratch {cap_path} total_bytes={total_bytes} outside (0, {max_cap_bytes}]"
        )
    for hp in host_paths:
        if stat_fn(hp).st_dev == cap_dev:
            raise ValueError(f"R5-01/QP-02 refusal: capped scratch {cap_path} shares device {cap_dev} with {hp}")
    return {
        "cap_path": str(cap_path),
        "cap_dev": cap_dev,
        "total_bytes": total_bytes,
        "frsize": st.f_frsize,
        "bsize": st.f_bsize,
    }


def verify_three_distinct_mounts(
    stage_mounts: List[Path],
    host_paths: List[Path],
    max_cap_bytes: int = 16777216,
    stat_fn: Callable[[Any], Any] = os.stat,
    statvfs_fn: Callable[[Any], Any] = os.statvfs,
) -> Dict[str, Any]:
    """R5-01: require exactly 3 distinct, independently capped non-host st_dev filesystems."""
    if len(stage_mounts) != 3:
        raise ValueError(f"R5-01 refusal: expected 3 stage mounts, got {len(stage_mounts)}")
    mounts = []
    devs = []
    for m in stage_mounts:
        info = verify_separate_device(m, host_paths, max_cap_bytes=max_cap_bytes, stat_fn=stat_fn, statvfs_fn=statvfs_fn)
        mounts.append(info)
        devs.append(info["cap_dev"])
    if len(set(devs)) != 3:
        raise ValueError(f"R5-01 refusal: stage mounts do not have 3 distinct st_dev values: {devs}")
    return {
        "stage_devs": devs,
        "distinct_devices": True,
        "mounts": mounts,
    }


def validate_fixture_sizes(
    sizes: Any,
    policy: Optional[Dict[str, Any]] = None,
    expected_source_sha256: Optional[str] = None,
) -> Dict[str, Any]:
    """R6-02: validate fixture-sizes.json provenance, recipe, strict ISO-8601 UTC timestamp, policy, and source digest."""
    if not isinstance(sizes, dict):
        raise ValueError("R6-02 refusal: fixture-sizes.json must be a JSON object")

    min_main = int((policy or {}).get("min_main_bytes", 262144))
    min_wal = int((policy or {}).get("min_wal_bytes", 262144))
    max_tol = int((policy or {}).get("max_size_tolerance_bytes", 65536))
    approved_recipe = (policy or {}).get(
        "approved_fixture_recipe",
        "q03PrepareRowEFixture:seed_v2+70_main_events+truncate+70_wal_events",
    )
    approved_policy = (policy or {}).get("approved_measurement_policy", "q03-r7-three-device-v1")
    approved_src_sha = expected_source_sha256 or (policy or {}).get("approved_measurement_source_sha256")

    ms = sizes.get("measured_main_size")
    ws = sizes.get("measured_wal_size")
    bs = sizes.get("block_size")
    tol = sizes.get("tolerance_bytes")
    recipe = sizes.get("fixture_recipe")
    ts = sizes.get("measured_utc")
    src_sha = sizes.get("source_sha256")
    meas_pol = sizes.get("measurement_policy")

    if not is_int(ms) or ms < min_main:
        raise ValueError(f"R6-02 refusal: measured_main_size={ms!r} < {min_main}")
    if not is_int(ws) or ws < min_wal:
        raise ValueError(f"R6-02 refusal: measured_wal_size={ws!r} < {min_wal}")
    if not is_int(bs) or bs <= 0 or bs > max_tol:
        raise ValueError(f"R6-02 refusal: block_size={bs!r} outside (0, {max_tol}]")
    if not is_int(tol) or tol < bs or tol > max_tol:
        raise ValueError(f"R6-02 refusal: tolerance_bytes={tol!r} outside [{bs}, {max_tol}]")
    if not isinstance(meas_pol, str) or meas_pol != approved_policy:
        raise ValueError(f"R6-02 refusal: unsupported measurement_policy={meas_pol!r}, want {approved_policy!r}")
    if not isinstance(recipe, str) or recipe != approved_recipe:
        raise ValueError(f"R6-02 refusal: unapproved fixture_recipe={recipe!r}, want {approved_recipe!r}")
    if not isinstance(ts, str) or not ISO_UTC_RE.match(ts):
        raise ValueError(f"R6-02 refusal: malformed or non-UTC measured_utc={ts!r}")
    try:
        datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"R6-02 refusal: invalid calendar date in measured_utc={ts!r}: {exc}") from exc
    if not isinstance(src_sha, str) or not HEX64_RE.match(src_sha):
        raise ValueError(f"R6-02 refusal: invalid source_sha256={src_sha!r}")
    if approved_src_sha and src_sha != approved_src_sha:
        raise ValueError(f"R6-02 refusal: source_sha256={src_sha} does not match approved {approved_src_sha}")

    return {
        "measured_main_size": ms,
        "measured_wal_size": ws,
        "block_size": bs,
        "tolerance_bytes": tol,
        "measurement_policy": meas_pol,
        "fixture_recipe": recipe,
        "measured_utc": ts,
        "source_sha256": src_sha,
    }


def check_fixture_size_drift(
    actual_main: int,
    actual_wal: int,
    measured_main: int,
    measured_wal: int,
    tolerance_bytes: int,
) -> Dict[str, Any]:
    """R6-02: compare actual generated main/WAL sizes against approved tolerances (<= tolerance passes; +1 byte fails)."""
    if not all(is_int(x) for x in (actual_main, actual_wal, measured_main, measured_wal, tolerance_bytes)):
        raise ValueError("R6-02 refusal: non-integer fixture size comparison input")
    if tolerance_bytes <= 0:
        raise ValueError(f"R6-02 refusal: tolerance_bytes={tolerance_bytes} must be positive")
    main_drift = abs(actual_main - measured_main)
    wal_drift = abs(actual_wal - measured_wal)
    if main_drift > tolerance_bytes:
        raise ValueError(f"R6-02 refusal: main size drift {main_drift} exceeds tolerance {tolerance_bytes} ({actual_main} vs {measured_main})")
    if wal_drift > tolerance_bytes:
        raise ValueError(f"R6-02 refusal: WAL size drift {wal_drift} exceeds tolerance {tolerance_bytes} ({actual_wal} vs {measured_wal})")
    return {"main_drift": main_drift, "wal_drift": wal_drift, "tolerance_bytes": tolerance_bytes, "within_tolerance": True}


MAX_ALLOCATION_BLOCK_SIZE = 65536


def validate_allocation_block_size(
    f_frsize: Any,
    f_bsize: Any,
    max_block_size: int = MAX_ALLOCATION_BLOCK_SIZE,
) -> Dict[str, int]:
    """C1A3-02 (Option A): validate fundamental allocation unit (f_frsize) and preferred I/O size (f_bsize) separately.

    Rejects missing, zero, negative, boolean, float, oversized (> 65536 B), or contradictory
    observations (f_bsize < f_frsize). Never silently substitutes 4096.
    """
    if not is_int(f_frsize) or f_frsize <= 0 or f_frsize > max_block_size:
        raise ValueError(
            f"C1A3-02 invalid allocation block size f_frsize={f_frsize!r} outside (0, {max_block_size}]"
        )
    if not is_int(f_bsize) or f_bsize <= 0:
        raise ValueError(f"C1A3-02 invalid preferred I/O size f_bsize={f_bsize!r} (must be positive int)")
    if f_bsize < f_frsize:
        raise ValueError(
            f"C1A3-02 contradictory filesystem observations: preferred_io_size f_bsize={f_bsize} < allocation_block_size f_frsize={f_frsize}"
        )
    return {
        "allocation_block_size": int(f_frsize),
        "preferred_io_size": int(f_bsize),
    }


def first_aligned_in_interval(bound_min: int, bound_max: int, allocation_block_size: int) -> Optional[int]:
    """Return the smallest allocation_block_size-aligned multiple in [bound_min, bound_max], or None if none exists."""
    if not is_int(allocation_block_size) or allocation_block_size <= 0:
        return None
    if bound_min < 0 or bound_min > bound_max:
        return None
    first = ((bound_min + allocation_block_size - 1) // allocation_block_size) * allocation_block_size
    return first if first <= bound_max else None


def aligned_target_in_interval(
    bound_min: int,
    bound_max: int,
    desired: int,
    allocation_block_size: int,
) -> int:
    """Select a deterministic allocation-unit-aligned target inside [bound_min, bound_max], or raise ValueError."""
    first = first_aligned_in_interval(bound_min, bound_max, allocation_block_size)
    if first is None:
        raise ValueError(
            f"C1A3-02 no allocation-unit-aligned value (B={allocation_block_size}) exists in [{bound_min}, {bound_max}]"
        )
    last = (bound_max // allocation_block_size) * allocation_block_size
    clamped = max(first, min(last, (desired // allocation_block_size) * allocation_block_size))
    if not (bound_min <= clamped <= bound_max) or (clamped % allocation_block_size) != 0:
        clamped = first
    return clamped


def stage_capacity_bounds(stage: str, measured_main_size: int, measured_wal_size: int, block_size: int) -> Dict[str, int]:
    """R5-01/R6-02/C1A3-02: explicit post-calibration avail_after acceptance bounds using allocation block size.

    Fails closed on invalid block_size, empty intervals (bound_min > bound_max), or intervals
    containing no achievable allocation-unit-aligned value.
    """
    if not is_int(block_size) or block_size <= 0 or block_size > MAX_ALLOCATION_BLOCK_SIZE:
        raise ValueError(f"C1A3-02 invalid allocation block_size {block_size!r} outside (0, {MAX_ALLOCATION_BLOCK_SIZE}]")
    if stage == "stage1_scratch_mkdir":
        bmin, bmax = 0, block_size
    elif stage == "stage2_partial_main_copy":
        if not is_int(measured_main_size) or measured_main_size < 262144:
            raise ValueError(f"R5-01 measured_main_size {measured_main_size!r} < 256 KiB")
        bmin, bmax = block_size, measured_main_size - block_size
    elif stage == "stage3_partial_wal_copy":
        if not is_int(measured_main_size) or not is_int(measured_wal_size) or measured_main_size < 262144 or measured_wal_size < 262144:
            raise ValueError(f"R5-01 measured sizes too small: main={measured_main_size!r} wal={measured_wal_size!r}")
        bmin, bmax = measured_main_size + block_size, measured_main_size + measured_wal_size - block_size
    else:
        raise ValueError(f"unsupported calibration stage {stage}")

    if bmin > bmax:
        raise ValueError(
            f"C1A3-02 empty calibration interval on {stage}: [{bmin}, {bmax}] (allocation_block_size={block_size})"
        )
    first_aligned = first_aligned_in_interval(bmin, bmax, block_size)
    if first_aligned is None:
        raise ValueError(
            f"C1A3-02 no achievable {block_size}-byte aligned value inside {stage} interval [{bmin}, {bmax}]"
        )
    return {
        "bound_min": bmin,
        "bound_max": bmax,
        "allocation_block_size": block_size,
        "first_aligned_target": first_aligned,
    }


def provenance_meta_name(attempt_id: str) -> str:
    return f"q03-attempt-{attempt_id}.meta.json"


def _rollback_created_paths(created_paths: List[str]) -> Dict[str, List[str]]:
    """Best-effort rollback of paths created during a failed/aborted calibration call (R6-05)."""
    removed: List[str] = []
    remaining: List[str] = []
    for cp in reversed(created_paths):
        p = Path(cp)
        try:
            if p.is_symlink() or p.is_file():
                p.unlink()
                removed.append(cp)
            elif p.exists():
                remaining.append(cp)
        except OSError:
            if p.exists():
                remaining.append(cp)
    return {"removed": removed, "remaining": remaining}


def calibrate_stage_dir(
    stage_mount: Path,
    stage: str,
    attempt_id: str,
    measured_main_size: int,
    measured_wal_size: int,
    host_paths: List[Path],
    max_cap_bytes: int = 16777216,
    stat_fn: Callable[[Any], Any] = os.stat,
    statvfs_fn: Callable[[Any], Any] = os.statvfs,
    stage1_probe_fn: Optional[Callable[[Path], None]] = None,
) -> Dict[str, Any]:
    """R5-01/R5-02/R6-05: refuse non-empty mount untouched; calibrate filler; roll back partial resources on any exception."""
    if not attempt_id or "/" in attempt_id or ".." in attempt_id:
        raise ValueError(f"R5-02 invalid attempt_id: {attempt_id!r}")
    dev_info = verify_separate_device(
        stage_mount, host_paths, max_cap_bytes=max_cap_bytes, stat_fn=stat_fn, statvfs_fn=statvfs_fn
    )

    existing = sorted(e.name for e in stage_mount.iterdir())
    if existing:
        raise ValueError(f"R5-02 refusal: stage mount {stage_mount} is not empty before calibration (preserved untouched): {existing}")

    st = statvfs_fn(stage_mount)
    fs_sizes = validate_allocation_block_size(st.f_frsize, st.f_bsize)
    block_size = fs_sizes["allocation_block_size"]
    preferred_io_size = fs_sizes["preferred_io_size"]
    bounds = stage_capacity_bounds(stage, measured_main_size, measured_wal_size, block_size)

    avail_before_precheck = st.f_bavail * st.f_frsize
    if not is_int(avail_before_precheck) or avail_before_precheck < 0:
        raise ValueError(f"C1A3-02 invalid pre-calibration avail_before={avail_before_precheck!r} on {stage_mount}")
    if avail_before_precheck < bounds["bound_min"]:
        raise ValueError(
            f"C1A3-02 insufficient pre-calibration capacity on {stage}: avail_before={avail_before_precheck} < bound_min={bounds['bound_min']}"
        )

    if stage == "stage1_scratch_mkdir":
        target_leave = 0
    elif stage == "stage2_partial_main_copy":
        target_leave = aligned_target_in_interval(bounds["bound_min"], bounds["bound_max"], measured_main_size // 2, block_size)
    elif stage == "stage3_partial_wal_copy":
        target_leave = aligned_target_in_interval(
            bounds["bound_min"], bounds["bound_max"], measured_main_size + (measured_wal_size // 2), block_size
        )
    else:
        raise ValueError(f"unsupported calibration stage {stage}")

    created_paths: List[str] = []
    meta_path = stage_mount / provenance_meta_name(attempt_id)
    filler = stage_mount / "q03-filler.bin"
    meta_obj = {
        "attempt_id": attempt_id,
        "stage": stage,
        "cleanup_authority": "in_memory_owned_resources_only",
    }

    try:
        meta_path.write_text(json.dumps(meta_obj, sort_keys=True) + "\n")
        created_paths.append(str(meta_path))

        st_pre = statvfs_fn(stage_mount)
        avail_before = st_pre.f_bavail * st_pre.f_frsize
        write_bytes = max(0, avail_before - target_leave)
        written = 0
        chunk = b"\x00" * block_size
        try:
            with filler.open("wb") as f:
                created_paths.append(str(filler))
                while written < write_bytes:
                    n = min(len(chunk), write_bytes - written)
                    f.write(chunk[:n])
                    written += n
                f.flush()
                os.fsync(f.fileno())
        except OSError as exc:
            if exc.errno not in (errno.ENOSPC, errno.EDQUOT):
                raise

        stage1_mkdir_errno = ""
        if stage == "stage1_scratch_mkdir":
            probe_dir = stage_mount / "q03-stage1-probe"
            try:
                if stage1_probe_fn is not None:
                    stage1_probe_fn(probe_dir)
                else:
                    probe_dir.mkdir()
                    probe_dir.rmdir()
                raise ValueError(f"R6-05/R5-01 Stage 1 calibration failed: control mkdir succeeded on {stage_mount}")
            except OSError as exc:
                if exc.errno == errno.ENOSPC:
                    stage1_mkdir_errno = "ENOSPC"
                elif exc.errno == errno.EDQUOT:
                    stage1_mkdir_errno = "EDQUOT"
                else:
                    raise ValueError(f"R5-01 Stage 1 control mkdir returned non-exhaustion errno={exc.errno}: {exc}") from exc

        st_after = statvfs_fn(stage_mount)
        avail_after = st_after.f_bavail * st_after.f_frsize
        if not is_int(avail_after) or avail_after < 0:
            raise ValueError(f"C1A3-02 invalid post-calibration avail_after={avail_after!r} on {stage}")
        if not (bounds["bound_min"] <= avail_after <= bounds["bound_max"]):
            raise ValueError(
                f"R5-01 calibration bound violation on {stage}: avail_after={avail_after} outside [{bounds['bound_min']}, {bounds['bound_max']}]"
            )
    except Exception as exc:
        rb = _rollback_created_paths(created_paths)
        raise CalibrationError(
            str(exc),
            created_paths=created_paths,
            removed_paths=rb["removed"],
            remaining_paths=rb["remaining"],
        ) from exc

    return {
        "stage": stage,
        "attempt_id": attempt_id,
        "mount_path": str(stage_mount),
        "provenance_meta": meta_path.name,
        "cap_dev": dev_info["cap_dev"],
        "total_bytes": dev_info["total_bytes"],
        "f_frsize": block_size,
        "f_bsize": preferred_io_size,
        "allocation_block_size": block_size,
        "preferred_io_size": preferred_io_size,
        "block_size": block_size,
        "target_leave": target_leave,
        "filler_bytes": filler.stat().st_size if filler.exists() else 0,
        "avail_before": avail_before,
        "avail_after": avail_after,
        "bound_min": bounds["bound_min"],
        "bound_max": bounds["bound_max"],
        "measured_main_size": measured_main_size,
        "measured_wal_size": measured_wal_size,
        "stage1_mkdir_errno": stage1_mkdir_errno,
        "created_paths": created_paths,
    }


def cleanup_and_verify_scratch(stage_mounts: List[Path], owned_resources: List[Path]) -> Dict[str, Any]:
    """R5-02/R6-05: delete ONLY current-run in-memory owned_resources; preserve refused mounts and any surviving drydock-schema-* untouched."""
    errors: List[str] = []
    removed: List[str] = []
    remaining: List[str] = []
    unresolved_ownership: List[str] = []

    for res in owned_resources:
        try:
            if res.is_symlink() or res.is_file():
                res.unlink()
                removed.append(str(res))
            elif not res.exists():
                continue
            else:
                errors.append(f"R5-02 refusal: owned resource {res} is unexpected type (not regular file/symlink)")
        except OSError as exc:
            errors.append(f"remove owned resource {res}: {exc}")

    for mount in stage_mounts:
        if not mount.exists() or not mount.is_dir():
            continue
        for entry in sorted(mount.iterdir(), key=lambda p: p.name):
            s = str(entry)
            remaining.append(s)
            unresolved_ownership.append(s)
            errors.append(f"R5-02 unattributed or surviving scratch entry preserved untouched: {s}")

    return {
        "scratch_absent": (not errors and not remaining and not unresolved_ownership),
        "removed": removed,
        "remaining": remaining,
        "unresolved_ownership": unresolved_ownership,
        "errors": errors,
    }
