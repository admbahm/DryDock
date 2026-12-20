#!/usr/bin/env python3
"""Dormant Q03 platform, artifact, mount, and scratch-cap eligibility checks."""
import hashlib
import os
import struct
from pathlib import Path
from typing import Dict, Any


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
        if p_type in (2, 3):  # PT_DYNAMIC, PT_INTERP
            raise ValueError(f"forbidden dynamic segment p_type={p_type}")
    return {
        "format": "ELF64-x86_64-ET_EXEC",
        "entry": e_entry,
        "segments": segments,
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def verify_macho_arm64(path: Path) -> Dict[str, Any]:
    data = path.read_bytes()
    if len(data) < 32:
        raise ValueError("file too small for Mach-O")
    magic, cputype = struct.unpack_from("<II", data, 0)
    if magic != 0xFEEDFACF or cputype != 0x0100000C:
        raise ValueError(f"expected Mach-O 64-bit arm64, got magic={hex(magic)} cpu={hex(cputype)}")
    return {
        "format": "Mach-O-64-arm64",
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def check_capacity(path: Path, min_free_bytes: int, min_free_inodes: int = 0) -> Dict[str, Any]:
    st = os.statvfs(path)
    free_bytes = st.f_bavail * st.f_frsize
    free_inodes = st.f_favail
    if free_bytes < min_free_bytes:
        raise ValueError(f"insufficient free bytes at {path}: {free_bytes} < {min_free_bytes}")
    if min_free_inodes and free_inodes < min_free_inodes:
        raise ValueError(f"insufficient free inodes at {path}: {free_inodes} < {min_free_inodes}")
    return {
        "path": str(path),
        "free_bytes": free_bytes,
        "free_inodes": free_inodes,
        "dev": os.stat(path).st_dev,
    }


def verify_separate_device(cap_path: Path, host_paths: list) -> None:
    cap_dev = os.stat(cap_path).st_dev
    for hp in host_paths:
        if os.stat(hp).st_dev == cap_dev:
            raise ValueError(f"QP-02 violation: capped scratch {cap_path} shares device {cap_dev} with {hp}")
