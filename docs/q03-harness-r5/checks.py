#!/usr/bin/env python3
"""Dormant Q03 R5 artifact, capacity, stage-isolation, empty-mount ownership, and cleanup checks."""
import errno
import hashlib
import json
import os
import shutil
import struct
from pathlib import Path
from typing import Dict, Any, List


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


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
    return {"format": "ELF64-x86_64-ET_EXEC", "entry": e_entry, "segments": segments, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def verify_macho_arm64(path: Path) -> Dict[str, Any]:
    data = path.read_bytes()
    if len(data) < 32:
        raise ValueError("file too small for Mach-O")
    magic, cputype = struct.unpack_from("<II", data, 0)
    if magic != 0xFEEDFACF or cputype != 0x0100000C:
        raise ValueError(f"expected Mach-O 64-bit arm64, got magic={hex(magic)} cpu={hex(cputype)}")
    return {"format": "Mach-O-64-arm64", "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def verify_separate_device(cap_path: Path, host_paths: List[Path], max_cap_bytes: int = 16777216) -> Dict[str, Any]:
    cap_dev = os.stat(cap_path).st_dev
    st = os.statvfs(cap_path)
    total_bytes = st.f_blocks * st.f_frsize
    if total_bytes > max_cap_bytes:
        raise ValueError(f"R4-04 refusal: capped scratch {cap_path} total_bytes={total_bytes} exceeds guard {max_cap_bytes}")
    for hp in host_paths:
        if os.stat(hp).st_dev == cap_dev:
            raise ValueError(f"R4-04/QP-02 refusal: capped scratch {cap_path} shares device {cap_dev} with {hp}")
    return {"cap_path": str(cap_path), "cap_dev": cap_dev, "total_bytes": total_bytes}


def verify_stage_capacities(
    stage_mounts: List[Path],
    host_paths: List[Path],
    serial_recalibration: bool,
    max_cap_bytes: int = 16777216,
) -> Dict[str, Any]:
    """R4-04: require 3 distinct non-host st_dev mounts OR explicit serial_recalibration=True."""
    devs = []
    for m in stage_mounts:
        info = verify_separate_device(m, host_paths, max_cap_bytes=max_cap_bytes)
        devs.append(info["cap_dev"])
    if not serial_recalibration and len(set(devs)) != len(stage_mounts):
        raise ValueError(f"R4-04 refusal: stage mounts share st_dev {devs} without serial_recalibration=True")
    return {"stage_devs": devs, "distinct_devices": len(set(devs)) == len(stage_mounts), "serial_recalibration": serial_recalibration}


def owner_marker_name(attempt_id: str) -> str:
    return f"q03-attempt-{attempt_id}.owner"


def calibrate_stage_dir(
    stage_mount: Path,
    stage: str,
    attempt_id: str,
    measured_main_size: int,
    measured_wal_size: int,
    host_paths: List[Path],
    max_cap_bytes: int = 16777216,
) -> Dict[str, Any]:
    """R4-05: verify mount is completely empty BEFORE writing JSON ownership marker; refuse unexpected material."""
    if not attempt_id or "/" in attempt_id or ".." in attempt_id:
        raise ValueError(f"R4-05 invalid attempt_id: {attempt_id!r}")
    dev_info = verify_separate_device(stage_mount, host_paths, max_cap_bytes=max_cap_bytes)

    existing = sorted(e.name for e in stage_mount.iterdir())
    if existing:
        raise ValueError(f"R4-05 refusal: stage mount {stage_mount} is not empty before calibration: {existing}")

    marker = stage_mount / owner_marker_name(attempt_id)
    filler = stage_mount / "q03-filler.bin"
    marker_obj = {"attempt_id": attempt_id, "stage": stage, "targets": ["q03-filler.bin", "q03-stage1-probe"]}
    marker.write_text(json.dumps(marker_obj, sort_keys=True) + "\n")

    st = os.statvfs(stage_mount)
    avail = st.f_bavail * st.f_frsize
    if stage == "stage1_scratch_mkdir":
        target_leave = 0
    elif stage == "stage2_partial_main_copy":
        if measured_main_size < 262144:
            raise ValueError(f"R4-04 measured_main_size {measured_main_size} < 256 KiB")
        target_leave = measured_main_size // 2
    elif stage == "stage3_partial_wal_copy":
        if measured_wal_size < 262144:
            raise ValueError(f"R4-04 measured_wal_size {measured_wal_size} < 256 KiB")
        target_leave = measured_main_size + (measured_wal_size // 2)
    else:
        raise ValueError(f"unsupported calibration stage {stage}")

    write_bytes = max(0, avail - target_leave)
    written = 0
    chunk = b"\x00" * 4096
    try:
        with filler.open("wb") as f:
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
            probe_dir.mkdir()
            probe_dir.rmdir()
            raise ValueError(f"R4-04 Stage 1 calibration failed: control mkdir succeeded on {stage_mount}")
        except OSError as exc:
            if exc.errno == errno.ENOSPC:
                stage1_mkdir_errno = "ENOSPC"
            elif exc.errno == errno.EDQUOT:
                stage1_mkdir_errno = "EDQUOT"
            else:
                raise ValueError(f"R4-04 Stage 1 control mkdir returned non-exhaustion errno={exc.errno}: {exc}") from exc

    st_after = os.statvfs(stage_mount)
    return {
        "stage": stage,
        "attempt_id": attempt_id,
        "owner_marker": marker.name,
        "cap_dev": dev_info["cap_dev"],
        "filler_bytes": filler.stat().st_size if filler.exists() else 0,
        "avail_before": avail,
        "avail_after": st_after.f_bavail * st_after.f_frsize,
        "measured_main_size": measured_main_size,
        "measured_wal_size": measured_wal_size,
        "stage1_mkdir_errno": stage1_mkdir_errno,
    }


def cleanup_and_verify_scratch(stage_mounts: List[Path], attempt_id: str) -> Dict[str, Any]:
    """R4-05: remove ONLY targets explicitly attributed in current-attempt JSON marker + drydock-schema-*."""
    errors: List[str] = []
    remaining: List[str] = []
    marker_name = owner_marker_name(attempt_id)
    for mount in stage_mounts:
        if not mount.exists():
            continue
        marker = mount / marker_name
        attributed_targets = set()
        owned = False
        if marker.exists():
            try:
                mobj = json.loads(marker.read_text())
                if isinstance(mobj, dict) and mobj.get("attempt_id") == attempt_id and isinstance(mobj.get("targets"), list):
                    owned = True
                    attributed_targets = {str(t) for t in mobj["targets"]}
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f"invalid owner marker {marker}: {exc}")

        for entry in list(mount.iterdir()):
            if entry.name == marker_name:
                continue
            if owned and (entry.name in attributed_targets or entry.name.startswith("drydock-schema-")):
                try:
                    if entry.is_dir():
                        shutil.rmtree(entry)
                    else:
                        entry.unlink()
                except OSError as exc:
                    errors.append(f"{entry}: {exc}")
            else:
                errors.append(f"R4-05 refusal: unattributed scratch entry {entry} preserved untouched")

        if owned and marker.exists():
            try:
                marker.unlink()
            except OSError as exc:
                errors.append(f"{marker}: {exc}")

        for entry in mount.iterdir():
            remaining.append(str(entry))

    return {"scratch_absent": (not errors and not remaining), "remaining": remaining, "errors": errors}
