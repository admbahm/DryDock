#!/usr/bin/env python3
"""Gate C1-A3 Standalone macOS APFS Capability Verification Procedure (C1A2-04).

- Uses native documented macOS 27.2.1 `diskutil image create blank --format RAW --size 16MiB -fs APFS`
  and `diskutil image attach --nobrowse --mountPoint ...`.
- Canonicalizes mount paths (`Path(mnt).resolve()`, explicitly accounting for `/tmp` -> `/private/tmp`).
- Captures and requires non-failing `/sbin/mount` and `/usr/bin/hdiutil info` inventories (never compares
  failed or empty outputs as evidence of restoration).
- Validates ALL eligibility constraints (including directory emptiness, preserving and reporting any
  APFS filesystem-managed entries without silently deleting them) BEFORE any benign write check.
- Records exact owned `(stage, mount, canonical_mount, image, attached)` inventory.
- Detaches ONLY owned attached mounts; confirms detachment via BOTH `diskutil eject` rc==0 AND
  non-failing `/sbin/mount` absence check BEFORE deleting the corresponding `.dmg` file.
- Never recursively removes unresolved mount locations; preserves unconfirmed resources and records
  explicit outstanding cleanup obligations.
- Preserves earlier substantive failure reasons; ensures ANY cleanup error prevents overall PASS.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

REPO = Path("/Users/adam/dev/cross/DryDock")
C1A3_DIR = REPO / "docs/q03-gate-c1a3"
CAP_OUT_DIR = C1A3_DIR / "capability"
SCRATCH_ROOT = Path("/tmp/drydock-c1a3-apfs-scratch")
PROC_PATH = Path(__file__).resolve()

MAX_STAGE_CAP_BYTES = 16777216  # 16 MiB
MIN_HOST_RESERVE_BYTES = 2147483648  # 2 GiB
MIN_ROW_E_FIXTURE_BYTES = 262144  # 256 KiB
R9_MAX_BLOCK_SIZE_BYTES = 65536  # R9 checks.validate_fixture_sizes max_tol

MOUNT_LINE_RE = re.compile(r"^(.+?)\s+on\s+(.+?)\s+\(([^,)]+)(?:,.*)?\)$")


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(65536), b""):
            h.update(c)
    return h.hexdigest()


def parse_mount_table(mount_stdout: str) -> Dict[str, Dict[str, Any]]:
    """Parse `/sbin/mount` stdout into a mapping of mount_point -> {device, fstype, raw_line}."""
    table: Dict[str, Dict[str, Any]] = {}
    for line in mount_stdout.splitlines():
        m = MOUNT_LINE_RE.match(line.strip())
        if not m:
            continue
        dev, mp, fstype = m.group(1).strip(), m.group(2).strip(), m.group(3).strip().lower()
        table[mp] = {"device": dev, "mount_point": mp, "fstype": fstype, "raw_line": line.strip()}
    return table


def canonicalize_mount_path(p: Path) -> Path:
    """Resolve symlinks (explicitly accounting for macOS /tmp -> /private/tmp)."""
    return p.resolve()


def evaluate_stage_eligibility(
    *,
    stage: int,
    mount_path: Path,
    canonical_mount_path: Path,
    mount_cmd_rc: int,
    mount_stdout: str,
    st_dev: int,
    host_st_dev: int,
    prior_stage_devs: Sequence[int],
    total_bytes: int,
    avail_bytes: int,
    f_frsize: int,
    f_bsize: int,
    host_avail_bytes: int,
    directory_entries: Sequence[str],
    max_cap_bytes: int = MAX_STAGE_CAP_BYTES,
    min_host_reserve_bytes: int = MIN_HOST_RESERVE_BYTES,
) -> Dict[str, Any]:
    """C1A2-04: evaluate ALL stage eligibility requirements BEFORE any benign write."""
    errors: List[str] = []
    if host_avail_bytes < min_host_reserve_bytes:
        errors.append(f"host available space {host_avail_bytes} < {min_host_reserve_bytes} reserve")

    mount_record: Optional[Dict[str, Any]] = None
    fs_is_apfs = False
    if mount_cmd_rc != 0:
        errors.append(f"mount inventory command failed (rc={mount_cmd_rc})")
    else:
        table = parse_mount_table(mount_stdout)
        mount_record = table.get(str(canonical_mount_path))
        if mount_record is None:
            errors.append(
                f"canonical mount path {canonical_mount_path} (from {mount_path}) not present in /sbin/mount inventory"
            )
        else:
            fs_is_apfs = mount_record["fstype"] == "apfs"
            if not fs_is_apfs:
                errors.append(
                    f"mount {canonical_mount_path} has fstype={mount_record['fstype']!r}, expected 'apfs'"
                )

    distinct_from_host = st_dev != host_st_dev
    if not distinct_from_host:
        errors.append(f"stage {stage} st_dev={st_dev} matches host st_dev={host_st_dev}")

    distinct_from_prior = st_dev not in set(prior_stage_devs)
    if not distinct_from_prior:
        errors.append(f"stage {stage} st_dev={st_dev} repeats prior stage device {list(prior_stage_devs)}")

    within_cap = 0 < total_bytes <= max_cap_bytes
    if not within_cap:
        errors.append(f"stage {stage} total_bytes={total_bytes} outside (0, {max_cap_bytes}]")

    if avail_bytes <= 0:
        errors.append(f"stage {stage} avail_bytes={avail_bytes} must be positive")

    if f_frsize <= 0 or f_bsize <= 0:
        errors.append(f"stage {stage} invalid block size observation: f_frsize={f_frsize} f_bsize={f_bsize}")

    entries_list = sorted(str(e) for e in directory_entries)
    dir_empty = len(entries_list) == 0
    if not dir_empty:
        errors.append(
            f"stage {stage} mount directory {canonical_mount_path} is not empty before benign write "
            f"(preserved untouched; incompatible with R9 empty-directory check): {entries_list}"
        )

    return {
        "ok": not errors,
        "stage": stage,
        "mount_path": str(mount_path),
        "canonical_mount_path": str(canonical_mount_path),
        "mount_record": mount_record,
        "fs_is_apfs": fs_is_apfs,
        "st_dev": st_dev,
        "distinct_from_host": distinct_from_host,
        "distinct_from_prior": distinct_from_prior,
        "total_bytes": total_bytes,
        "within_16mib_cap": within_cap,
        "avail_bytes": avail_bytes,
        "f_frsize": f_frsize,
        "f_bsize": f_bsize,
        "host_avail_bytes": host_avail_bytes,
        "directory_entries_before_write": entries_list,
        "directory_empty": dir_empty,
        "errors": errors,
    }


def evaluate_r9_calibration_math(
    *,
    f_frsize: Any,
    f_bsize: Any,
    measured_main_size: Any,
    measured_wal_size: Any,
    total_bytes: Any,
    avail_bytes: Any,
) -> Dict[str, Any]:
    """C1A2-01 & Phase D: exact mathematical evaluation of unchanged frozen R9 checks.py calibration formulas."""
    def _is_pos_int(v: Any) -> bool:
        return isinstance(v, int) and not isinstance(v, bool) and v > 0

    errors: List[str] = []
    for name, val in (
        ("f_frsize", f_frsize),
        ("f_bsize", f_bsize),
        ("measured_main_size", measured_main_size),
        ("measured_wal_size", measured_wal_size),
        ("total_bytes", total_bytes),
        ("avail_bytes", avail_bytes),
    ):
        if not _is_pos_int(val):
            errors.append(f"invalid or unavailable {name}={val!r}")
    if errors:
        return {"ok": False, "verdict": "INCONCLUSIVE", "errors": errors}

    if measured_main_size < MIN_ROW_E_FIXTURE_BYTES:
        errors.append(f"measured_main_size={measured_main_size} < {MIN_ROW_E_FIXTURE_BYTES}")
    if measured_wal_size < MIN_ROW_E_FIXTURE_BYTES:
        errors.append(f"measured_wal_size={measured_wal_size} < {MIN_ROW_E_FIXTURE_BYTES}")
    if errors:
        return {"ok": False, "verdict": "INCONCLUSIVE", "errors": errors}

    # Exact frozen R9 checks.py:388 formula:
    #   block_size = max(int(st.f_frsize), int(st.f_bsize), 4096)
    r9_block_size = max(f_frsize, f_bsize, 4096)

    # Exact frozen R9 checks.py:322-339 bounds:
    s1_min, s1_max = 0, r9_block_size
    s2_min, s2_max = r9_block_size, measured_main_size - r9_block_size
    s3_min, s3_max = measured_main_size + r9_block_size, measured_main_size + measured_wal_size - r9_block_size

    s1_nonempty = s1_min <= s1_max
    s2_nonempty = s2_min <= s2_max
    s3_nonempty = s3_min <= s3_max

    s1_supported = s1_nonempty and avail_bytes >= s1_min
    s2_supported = s2_nonempty and avail_bytes >= s2_min
    s3_supported = s3_nonempty and avail_bytes >= s3_min

    # Required minimum fixture sizes for nonempty Stage 2 / Stage 3 intervals under r9_block_size:
    min_main_required = 2 * r9_block_size
    min_wal_required = 2 * r9_block_size

    if not s2_nonempty:
        errors.append(
            f"Stage 2 interval EMPTY under R9 block_size={r9_block_size}: "
            f"[{s2_min}, {s2_max}] requires measured_main_size >= {min_main_required} (observed {measured_main_size})"
        )
    if not s3_nonempty:
        errors.append(
            f"Stage 3 interval EMPTY under R9 block_size={r9_block_size}: "
            f"[{s3_min}, {s3_max}] requires measured_wal_size >= {min_wal_required} (observed {measured_wal_size})"
        )
    if s2_nonempty and not s2_supported:
        errors.append(f"Stage 2 avail_bytes={avail_bytes} < bound_min={s2_min}")
    if s3_nonempty and not s3_supported:
        errors.append(f"Stage 3 avail_bytes={avail_bytes} < bound_min={s3_min}")

    return {
        "ok": not errors,
        "verdict": "PASS" if not errors else "INCONCLUSIVE",
        "f_frsize": f_frsize,
        "f_bsize": f_bsize,
        "r9_block_size": r9_block_size,
        "r9_block_size_exceeds_validate_fixture_sizes_max": r9_block_size > R9_MAX_BLOCK_SIZE_BYTES,
        "measured_main_size": measured_main_size,
        "measured_wal_size": measured_wal_size,
        "total_bytes": total_bytes,
        "avail_bytes": avail_bytes,
        "min_main_required_for_nonempty_stage2": min_main_required,
        "min_wal_required_for_nonempty_stage3": min_wal_required,
        "stages": {
            "stage1_scratch_mkdir": {
                "bound_min": s1_min,
                "bound_max": s1_max,
                "nonempty": s1_nonempty,
                "supported_by_capacity": s1_supported,
            },
            "stage2_partial_main_copy": {
                "bound_min": s2_min,
                "bound_max": s2_max,
                "nonempty": s2_nonempty,
                "supported_by_capacity": s2_supported,
            },
            "stage3_partial_wal_copy": {
                "bound_min": s3_min,
                "bound_max": s3_max,
                "nonempty": s3_nonempty,
                "supported_by_capacity": s3_supported,
            },
        },
        "errors": errors,
    }


def cleanup_owned_resources(
    *,
    owned_resources: Sequence[Dict[str, Any]],
    scratch_root: Path,
    mounts_before_rc: int,
    mounts_before_stdout: str,
    hdi_before_rc: int,
    hdi_before_stdout: str,
    run_cmd_fn: Callable[[str, List[str]], Tuple[int, str, str]],
    unlink_fn: Callable[[Path], None] = lambda p: p.unlink(),
    rmdir_fn: Callable[[Path], None] = lambda p: p.rmdir(),
    exists_fn: Callable[[Path], bool] = lambda p: p.exists(),
) -> Dict[str, Any]:
    """C1A2-04: bounded cleanup of ONLY explicitly owned resources; confirm detachment before unlinking .dmg; never rmtree unresolved mounts."""
    cleanup_errors: List[str] = []
    outstanding_obligations: List[Dict[str, Any]] = []
    detached_mounts: List[str] = []
    unlinked_images: List[str] = []
    preserved_images: List[str] = []
    removed_mount_dirs: List[str] = []
    unresolved_mounts: Set[str] = set()

    for res in reversed(list(owned_resources)):
        stage = res["stage"]
        mnt = Path(res["mount_path"])
        canon = Path(res["canonical_mount_path"])
        img = Path(res["image_path"])
        attached = bool(res.get("attached", False))
        detached_confirmed = not attached

        if attached:
            e_rc, e_out, e_err = run_cmd_fn(f"EJECT_STAGE_{stage}", ["/usr/sbin/diskutil", "eject", str(canon)])
            if e_rc != 0:
                msg = f"eject stage {stage} ({canon}) failed rc={e_rc}: {(e_err or e_out).strip()}"
                cleanup_errors.append(msg)
                unresolved_mounts.add(str(canon))
                outstanding_obligations.append(
                    {"stage": stage, "resource": str(canon), "image": str(img), "reason": msg}
                )
            else:
                m_rc, m_out, m_err = run_cmd_fn(f"VERIFY_DETACH_STAGE_{stage}", ["/sbin/mount"])
                if m_rc != 0:
                    msg = f"verify detach stage {stage}: /sbin/mount failed rc={m_rc}: {(m_err or m_out).strip()}"
                    cleanup_errors.append(msg)
                    unresolved_mounts.add(str(canon))
                    outstanding_obligations.append(
                        {"stage": stage, "resource": str(canon), "image": str(img), "reason": msg}
                    )
                else:
                    tbl = parse_mount_table(m_out)
                    if str(canon) in tbl or str(mnt) in tbl:
                        msg = f"verify detach stage {stage}: mount {canon} still present in /sbin/mount after eject"
                        cleanup_errors.append(msg)
                        unresolved_mounts.add(str(canon))
                        outstanding_obligations.append(
                            {"stage": stage, "resource": str(canon), "image": str(img), "reason": msg}
                        )
                    else:
                        detached_confirmed = True
                        detached_mounts.append(str(canon))

        # Only unlink image AFTER confirmed detachment (or if never attached)
        if detached_confirmed:
            if exists_fn(img):
                try:
                    unlink_fn(img)
                    unlinked_images.append(str(img))
                except OSError as exc:
                    msg = f"unlink stage {stage} image {img}: {exc}"
                    cleanup_errors.append(msg)
                    outstanding_obligations.append({"stage": stage, "resource": str(img), "reason": msg})
            # Only remove empty mount directory if confirmed detached
            if exists_fn(mnt):
                try:
                    rmdir_fn(mnt)
                    removed_mount_dirs.append(str(mnt))
                except OSError as exc:
                    msg = f"rmdir stage {stage} mount dir {mnt}: {exc}"
                    cleanup_errors.append(msg)
                    outstanding_obligations.append({"stage": stage, "resource": str(mnt), "reason": msg})
        else:
            if exists_fn(img):
                preserved_images.append(str(img))

    # Only remove scratch_root with rmdir (never rmtree on unresolved mounts!) when no unresolved mounts remain
    scratch_removed = False
    if not unresolved_mounts and not cleanup_errors and exists_fn(scratch_root):
        try:
            rmdir_fn(scratch_root)
            scratch_removed = True
        except OSError as exc:
            msg = f"rmdir scratch root {scratch_root}: {exc}"
            cleanup_errors.append(msg)
            outstanding_obligations.append({"resource": str(scratch_root), "reason": msg})
    elif not exists_fn(scratch_root):
        scratch_removed = True

    ma_rc, ma_out, ma_err = run_cmd_fn("MOUNT_AFTER", ["/sbin/mount"])
    ha_rc, ha_out, ha_err = run_cmd_fn("HDIUTIL_INFO_AFTER", ["/usr/bin/hdiutil", "info"])

    mounts_cmd_ok = mounts_before_rc == 0 and ma_rc == 0
    hdi_cmd_ok = hdi_before_rc == 0 and ha_rc == 0
    if not mounts_cmd_ok:
        cleanup_errors.append(f"mount inventory command failed (before_rc={mounts_before_rc}, after_rc={ma_rc})")
    if not hdi_cmd_ok:
        cleanup_errors.append(f"hdiutil info command failed (before_rc={hdi_before_rc}, after_rc={ha_rc})")

    mounts_identical = mounts_cmd_ok and (mounts_before_stdout == ma_out)
    attachments_identical = hdi_cmd_ok and (hdi_before_stdout == ha_out)
    if mounts_cmd_ok and not mounts_identical:
        cleanup_errors.append("mount inventory differed before vs after")
    if hdi_cmd_ok and not attachments_identical:
        cleanup_errors.append("hdiutil attachment inventory differed before vs after")

    return {
        "ok": not cleanup_errors,
        "detached_mounts": detached_mounts,
        "unlinked_images": unlinked_images,
        "preserved_images": preserved_images,
        "removed_mount_dirs": removed_mount_dirs,
        "unresolved_mounts": sorted(unresolved_mounts),
        "scratch_root_absent": scratch_removed and not exists_fn(scratch_root),
        "mounts_commands_ok": mounts_cmd_ok,
        "mounts_restored_identical": mounts_identical,
        "attachments_commands_ok": hdi_cmd_ok,
        "attachments_restored_identical": attachments_identical,
        "outstanding_obligations": outstanding_obligations,
        "errors": cleanup_errors,
    }


def main() -> int:
    if SCRATCH_ROOT.exists():
        sys.stderr.write(f"STOP: scratch root already exists: {SCRATCH_ROOT}\n")
        return 2
    if CAP_OUT_DIR.exists() and any(CAP_OUT_DIR.iterdir()):
        sys.stderr.write(f"STOP: capability output directory already populated: {CAP_OUT_DIR}\n")
        return 2
    CAP_OUT_DIR.mkdir(parents=True, exist_ok=True)

    log_lines: List[str] = []
    cmd_inventory: List[Dict[str, Any]] = []

    def run_logged(step: str, argv: List[str]) -> Tuple[int, str, str]:
        t0 = now_utc()
        proc = subprocess.run(argv, capture_output=True, text=True)
        t1 = now_utc()
        log_lines.append(
            f"[{t0} -> {t1}] {step}\nCMD: {' '.join(argv)}\nEXIT: {proc.returncode}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}\n"
        )
        cmd_inventory.append({"step": step, "argv": argv, "exit": proc.returncode, "started_utc": t0, "finished_utc": t1})
        return proc.returncode, proc.stdout, proc.stderr

    mb_rc, mb_out, mb_err = run_logged("MOUNT_BEFORE", ["/sbin/mount"])
    hb_rc, hb_out, hb_err = run_logged("HDIUTIL_INFO_BEFORE", ["/usr/bin/hdiutil", "info"])

    host_st = os.stat(REPO)
    host_vfs = os.statvfs(REPO)
    host_avail = host_vfs.f_bavail * host_vfs.f_frsize

    SCRATCH_ROOT.mkdir(parents=True)
    owned_resources: List[Dict[str, Any]] = []
    stage_obs: List[Dict[str, Any]] = []
    verdict = "PASS"
    stop_reason: Optional[str] = None

    try:
        if mb_rc != 0:
            raise RuntimeError(f"pre-attempt /sbin/mount failed rc={mb_rc}: {(mb_err or mb_out).strip()}")
        if hb_rc != 0:
            raise RuntimeError(f"pre-attempt /usr/bin/hdiutil info failed rc={hb_rc}: {(hb_err or hb_out).strip()}")
        if host_avail < MIN_HOST_RESERVE_BYTES:
            raise RuntimeError(f"host available space {host_avail} < {MIN_HOST_RESERVE_BYTES} reserve")

        prior_devs: List[int] = []
        for idx in (1, 2, 3):
            img = SCRATCH_ROOT / f"c1a3-stage{idx}.dmg"
            mnt = SCRATCH_ROOT / f"mnt-stage{idx}"
            mnt.mkdir()
            canon_mnt = canonicalize_mount_path(mnt)

            res_entry: Dict[str, Any] = {
                "stage": idx,
                "image_path": str(img),
                "mount_path": str(mnt),
                "canonical_mount_path": str(canon_mnt),
                "attached": False,
            }
            owned_resources.append(res_entry)

            c_argv = [
                "/usr/sbin/diskutil", "image", "create", "blank",
                "--format", "RAW",
                "--size", "16MiB",
                "--volumeName", f"DDC1A3_S{idx}",
                "-fs", "APFS",
                str(img),
            ]
            c_rc, c_out, c_err = run_logged(f"CREATE_STAGE_{idx}", c_argv)
            if c_rc != 0:
                raise RuntimeError(
                    f"diskutil image create blank stage {idx} failed (rc={c_rc}): {(c_err or c_out).strip()}"
                )

            a_argv = [
                "/usr/sbin/diskutil", "image", "attach",
                "--nobrowse",
                "--mountPoint", str(mnt),
                str(img),
            ]
            a_rc, a_out, a_err = run_logged(f"ATTACH_STAGE_{idx}", a_argv)
            if a_rc != 0:
                raise RuntimeError(
                    f"diskutil image attach stage {idx} failed (rc={a_rc}): {(a_err or a_out).strip()}"
                )
            res_entry["attached"] = True

            # Capture full mount table for THIS stage's eligibility decision
            m_rc, m_out, m_err = run_logged(f"MOUNT_STAGE_{idx}", ["/sbin/mount"])
            st = os.stat(canon_mnt)
            vfs = os.statvfs(canon_mnt)
            total_b = vfs.f_blocks * vfs.f_frsize
            avail_b = vfs.f_bavail * vfs.f_frsize
            dir_entries = sorted(e.name for e in canon_mnt.iterdir())

            elig = evaluate_stage_eligibility(
                stage=idx,
                mount_path=mnt,
                canonical_mount_path=canon_mnt,
                mount_cmd_rc=m_rc,
                mount_stdout=m_out,
                st_dev=st.st_dev,
                host_st_dev=host_st.st_dev,
                prior_stage_devs=prior_devs,
                total_bytes=total_b,
                avail_bytes=avail_b,
                f_frsize=vfs.f_frsize,
                f_bsize=vfs.f_bsize,
                host_avail_bytes=host_avail,
                directory_entries=dir_entries,
            )
            elig["requested_size"] = "16MiB"
            elig["image_path"] = str(img)
            elig["image_size_bytes"] = img.stat().st_size
            elig["attach_output"] = a_out.strip()
            elig["benign_write_unlink"] = None
            stage_obs.append(elig)

            if not elig["ok"]:
                raise RuntimeError(f"stage {idx} failed pre-write eligibility: {elig['errors']}")

            # Benign write & unlink check ONLY AFTER all pre-write eligibility checks pass
            probe = canon_mnt / "c1a3-benign-probe.txt"
            probe.write_text("benign-check\n")
            readback = probe.read_text()
            probe.unlink()
            post_entries = sorted(e.name for e in canon_mnt.iterdir())
            benign_ok = readback == "benign-check\n" and not probe.exists() and post_entries == []
            elig["benign_write_unlink"] = benign_ok
            elig["directory_entries_after_write"] = post_entries
            if not benign_ok:
                raise RuntimeError(f"stage {idx} benign write/unlink failed (post_entries={post_entries})")

            prior_devs.append(st.st_dev)

        # Simultaneous 3-mount verification
        sim_rc, sim_out, _ = run_logged("MOUNT_SIMULTANEOUS_ALL_3", ["/sbin/mount"])
        if sim_rc != 0:
            raise RuntimeError(f"simultaneous /sbin/mount failed rc={sim_rc}")
        sim_tbl = parse_mount_table(sim_out)
        for o in stage_obs:
            if o["canonical_mount_path"] not in sim_tbl:
                raise RuntimeError(f"stage {o['stage']} mount missing during simultaneous verification")
        if len({o["st_dev"] for o in stage_obs}) != 3:
            raise RuntimeError("stage mounts do not have 3 distinct st_dev values")

    except Exception as exc:
        verdict = "INCONCLUSIVE"
        stop_reason = str(exc)

    finally:
        cleanup = cleanup_owned_resources(
            owned_resources=owned_resources,
            scratch_root=SCRATCH_ROOT,
            mounts_before_rc=mb_rc,
            mounts_before_stdout=mb_out,
            hdi_before_rc=hb_rc,
            hdi_before_stdout=hb_out,
            run_cmd_fn=run_logged,
        )
        # Ensure cleanup errors prevent overall PASS while preserving earlier substantive stop_reason
        if not cleanup["ok"] and verdict == "PASS":
            verdict = "INCONCLUSIVE"
            stop_reason = f"cleanup verification failed: {cleanup['errors']}"

        summary = {
            "verdict": verdict,
            "stop_reason": stop_reason,
            "completed_utc": now_utc(),
            "procedure_path": str(PROC_PATH),
            "procedure_sha256": sha256_file(PROC_PATH),
            "host": {
                "macos_version": subprocess.check_output(["/usr/bin/sw_vers", "-productVersion"], text=True).strip(),
                "build_version": subprocess.check_output(["/usr/bin/sw_vers", "-buildVersion"], text=True).strip(),
                "arch": subprocess.check_output(["/usr/bin/uname", "-m"], text=True).strip(),
                "host_st_dev": host_st.st_dev,
                "host_avail_bytes": host_avail,
                "diskutil_sha256": sha256_file(Path("/usr/sbin/diskutil")),
                "hdiutil_sha256": sha256_file(Path("/usr/bin/hdiutil")),
            },
            "command_inventory": cmd_inventory,
            "stages": stage_obs,
            "cleanup": cleanup,
        }
        (CAP_OUT_DIR / "apfs-capability.json").write_text(json.dumps(summary, indent=2) + "\n")
        (CAP_OUT_DIR / "apfs-capability.log").write_text("\n".join(log_lines) + "\n")

        print(f"C1A3_APFS_VERDICT={verdict}")
        print(f"C1A3_APFS_STOP_REASON={stop_reason}")
        print(f"C1A3_STAGES_RECORDED={len(stage_obs)}")
        for o in stage_obs:
            print(
                f"  STAGE {o['stage']}: st_dev={o['st_dev']} total={o['total_bytes']}B "
                f"avail={o['avail_bytes']}B frsize={o['f_frsize']} bsize={o['f_bsize']} "
                f"apfs={o['fs_is_apfs']} empty={o['directory_empty']} benign={o['benign_write_unlink']}"
            )
        print(f"C1A3_CLEANUP_OK={cleanup['ok']} ERRORS={cleanup['errors']}")

    return 0 if (verdict == "PASS" and cleanup["ok"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
