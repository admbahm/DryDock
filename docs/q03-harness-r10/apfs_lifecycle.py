#!/usr/bin/env python3
"""Q03 Harness Revision 010 APFS Resource Lifecycle & Cleanup State Machine (C1A3-05).

Explicitly models 7 resource lifecycle states:
  1. CONFIRMED_UNATTACHED
  2. ATTACHMENT_REQUESTED
  3. CONFIRMED_ATTACHED
  4. UNKNOWN_ATTACHMENT_STATE
  5. DETACHMENT_REQUESTED
  6. CONFIRMED_DETACHED
  7. OUTSTANDING_CLEANUP_OBLIGATION

Key C1A3-05 invariants:
- A nonzero attachment command transitions the resource to UNKNOWN_ATTACHMENT_STATE, NEVER directly
  to CONFIRMED_UNATTACHED.
- Independent verification via BOTH non-failing `/sbin/mount` AND non-failing `/usr/bin/hdiutil info`
  is required before disposing of an image following an ambiguous attachment result.
- Whenever safe disposal cannot be established (failed eject, unresolved mount, failed inventory
  command, or unknown attachment state), the image is preserved untouched, recursive deletion of
  unresolved mounts is refused, an OUTSTANDING_CLEANUP_OBLIGATION is recorded, and overall PASS
  is forbidden.
"""
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

STATE_CONFIRMED_UNATTACHED = "CONFIRMED_UNATTACHED"
STATE_ATTACHMENT_REQUESTED = "ATTACHMENT_REQUESTED"
STATE_CONFIRMED_ATTACHED = "CONFIRMED_ATTACHED"
STATE_UNKNOWN_ATTACHMENT_STATE = "UNKNOWN_ATTACHMENT_STATE"
STATE_DETACHMENT_REQUESTED = "DETACHMENT_REQUESTED"
STATE_CONFIRMED_DETACHED = "CONFIRMED_DETACHED"
STATE_OUTSTANDING_CLEANUP_OBLIGATION = "OUTSTANDING_CLEANUP_OBLIGATION"

ALL_LIFECYCLE_STATES = frozenset({
    STATE_CONFIRMED_UNATTACHED,
    STATE_ATTACHMENT_REQUESTED,
    STATE_CONFIRMED_ATTACHED,
    STATE_UNKNOWN_ATTACHMENT_STATE,
    STATE_DETACHMENT_REQUESTED,
    STATE_CONFIRMED_DETACHED,
    STATE_OUTSTANDING_CLEANUP_OBLIGATION,
})

MAX_STAGE_CAP_BYTES = 16777216
MIN_HOST_RESERVE_BYTES = 2147483648
MOUNT_LINE_RE = re.compile(r"^(.+?)\s+on\s+(.+?)\s+\(([^,)]+)(?:,.*)?\)$")


def parse_mount_table(mount_stdout: str) -> Dict[str, Dict[str, Any]]:
    table: Dict[str, Dict[str, Any]] = {}
    for line in mount_stdout.splitlines():
        m = MOUNT_LINE_RE.match(line.strip())
        if not m:
            continue
        dev, mp, fstype = m.group(1).strip(), m.group(2).strip(), m.group(3).strip().lower()
        table[mp] = {"device": dev, "mount_point": mp, "fstype": fstype, "raw_line": line.strip()}
    return table


def image_present_in_hdiutil(hdiutil_stdout: str, image_path: Path, canonical_mount_path: Path) -> bool:
    """Return True if either the image path, canonical image path, or mount path appears in `hdiutil info`."""
    candidates = {str(image_path), str(image_path.resolve()), str(canonical_mount_path)}
    return any(c in hdiutil_stdout for c in candidates)


def new_owned_resource(stage: int, image_path: Path, mount_path: Path, canonical_mount_path: Optional[Path] = None) -> Dict[str, Any]:
    canon = canonical_mount_path if canonical_mount_path is not None else mount_path.resolve()
    return {
        "stage": stage,
        "owned": True,
        "image_path": str(image_path),
        "mount_path": str(mount_path),
        "canonical_mount_path": str(canon),
        "state": STATE_CONFIRMED_UNATTACHED,
        "state_history": [STATE_CONFIRMED_UNATTACHED],
    }


def transition_state(res: Dict[str, Any], new_state: str) -> None:
    if new_state not in ALL_LIFECYCLE_STATES:
        raise ValueError(f"invalid APFS lifecycle state: {new_state!r}")
    res["state"] = new_state
    res.setdefault("state_history", []).append(new_state)


def record_attach_outcome(res: Dict[str, Any], attach_rc: int) -> str:
    """Record attachment request and outcome; nonzero rc enters UNKNOWN_ATTACHMENT_STATE (never CONFIRMED_UNATTACHED)."""
    transition_state(res, STATE_ATTACHMENT_REQUESTED)
    if attach_rc == 0:
        transition_state(res, STATE_CONFIRMED_ATTACHED)
    else:
        transition_state(res, STATE_UNKNOWN_ATTACHMENT_STATE)
    return res["state"]


def resolve_unknown_attachment_state(
    res: Dict[str, Any],
    run_cmd_fn: Callable[[str, List[str]], Tuple[int, str, str]],
) -> Dict[str, Any]:
    """Independently verify whether an UNKNOWN_ATTACHMENT_STATE resource is absent from BOTH /sbin/mount and hdiutil info."""
    stage = res["stage"]
    mnt = Path(res["mount_path"])
    canon = Path(res["canonical_mount_path"])
    img = Path(res["image_path"])

    m_rc, m_out, m_err = run_cmd_fn(f"PROBE_UNKNOWN_MOUNT_STAGE_{stage}", ["/sbin/mount"])
    h_rc, h_out, h_err = run_cmd_fn(f"PROBE_UNKNOWN_HDIUTIL_STAGE_{stage}", ["/usr/bin/hdiutil", "info"])

    if m_rc != 0 or h_rc != 0:
        transition_state(res, STATE_OUTSTANDING_CLEANUP_OBLIGATION)
        return {
            "confirmed_unattached": False,
            "reason": f"inventory command failed while probing unknown attachment state (mount_rc={m_rc}, hdiutil_rc={h_rc})",
        }

    tbl = parse_mount_table(m_out)
    in_mount = (str(canon) in tbl) or (str(mnt) in tbl)
    in_hdi = image_present_in_hdiutil(h_out, img, canon)
    if in_mount or in_hdi:
        transition_state(res, STATE_OUTSTANDING_CLEANUP_OBLIGATION)
        return {
            "confirmed_unattached": False,
            "reason": f"resource still appears attached after failed attach (in_mount={in_mount}, in_hdiutil={in_hdi})",
        }

    transition_state(res, STATE_CONFIRMED_UNATTACHED)
    return {"confirmed_unattached": True, "reason": None}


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
            errors.append(f"canonical mount path {canonical_mount_path} not present in /sbin/mount")
        else:
            fs_is_apfs = mount_record["fstype"] == "apfs"
            if not fs_is_apfs:
                errors.append(f"mount {canonical_mount_path} has fstype={mount_record['fstype']!r}, expected 'apfs'")

    if st_dev == host_st_dev:
        errors.append(f"stage {stage} st_dev={st_dev} matches host st_dev={host_st_dev}")
    if st_dev in set(prior_stage_devs):
        errors.append(f"stage {stage} st_dev={st_dev} repeats prior stage device")
    if not (0 < total_bytes <= max_cap_bytes):
        errors.append(f"stage {stage} total_bytes={total_bytes} outside (0, {max_cap_bytes}]")
    if avail_bytes <= 0:
        errors.append(f"stage {stage} avail_bytes={avail_bytes} must be positive")
    if f_frsize <= 0 or f_bsize <= 0 or f_bsize < f_frsize:
        errors.append(f"stage {stage} invalid block size observation f_frsize={f_frsize} f_bsize={f_bsize}")

    entries_list = sorted(str(e) for e in directory_entries)
    if entries_list:
        errors.append(f"stage {stage} mount directory not empty before mutation: {entries_list}")

    return {
        "ok": not errors,
        "stage": stage,
        "mount_path": str(mount_path),
        "canonical_mount_path": str(canonical_mount_path),
        "mount_record": mount_record,
        "fs_is_apfs": fs_is_apfs,
        "st_dev": st_dev,
        "total_bytes": total_bytes,
        "avail_bytes": avail_bytes,
        "f_frsize": f_frsize,
        "f_bsize": f_bsize,
        "directory_entries_before_write": entries_list,
        "directory_empty": len(entries_list) == 0,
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
    substantive_failure: Optional[str] = None,
) -> Dict[str, Any]:
    """C1A3-05: reverse-order cleanup of ONLY owned resources; preserves images on uncertain state; never PASS with obligations."""
    cleanup_errors: List[str] = []
    outstanding_obligations: List[Dict[str, Any]] = []
    detached_mounts: List[str] = []
    unlinked_images: List[str] = []
    preserved_images: List[str] = []
    removed_mount_dirs: List[str] = []
    unresolved_mounts: List[str] = []
    cleanup_order: List[int] = []

    for res in reversed(list(owned_resources)):
        if not res.get("owned", False):
            cleanup_errors.append(f"C1A3-05 refusal: unowned resource skipped: {res.get('image_path')}")
            continue
        stage = res["stage"]
        cleanup_order.append(stage)
        mnt = Path(res["mount_path"])
        canon = Path(res["canonical_mount_path"])
        img = Path(res["image_path"])
        state = res.get("state", STATE_UNKNOWN_ATTACHMENT_STATE)

        safe_to_dispose_image = False

        if state == STATE_CONFIRMED_UNATTACHED:
            safe_to_dispose_image = True
        elif state == STATE_UNKNOWN_ATTACHMENT_STATE:
            probe = resolve_unknown_attachment_state(res, run_cmd_fn)
            if probe["confirmed_unattached"]:
                safe_to_dispose_image = True
            else:
                cleanup_errors.append(f"stage {stage} unknown attachment state unresolved: {probe['reason']}")
                unresolved_mounts.append(str(canon))
                outstanding_obligations.append(
                    {"stage": stage, "state": res["state"], "mount": str(canon), "image": str(img), "reason": probe["reason"]}
                )
        elif state in (STATE_CONFIRMED_ATTACHED, STATE_ATTACHMENT_REQUESTED):
            transition_state(res, STATE_DETACHMENT_REQUESTED)
            e_rc, e_out, e_err = run_cmd_fn(f"EJECT_STAGE_{stage}", ["/usr/sbin/diskutil", "eject", str(canon)])
            if e_rc != 0:
                transition_state(res, STATE_OUTSTANDING_CLEANUP_OBLIGATION)
                msg = f"eject stage {stage} ({canon}) failed rc={e_rc}: {(e_err or e_out).strip()}"
                cleanup_errors.append(msg)
                unresolved_mounts.append(str(canon))
                outstanding_obligations.append(
                    {"stage": stage, "state": res["state"], "mount": str(canon), "image": str(img), "reason": msg}
                )
            else:
                m_rc, m_out, m_err = run_cmd_fn(f"VERIFY_DETACH_MOUNT_STAGE_{stage}", ["/sbin/mount"])
                h_rc, h_out, h_err = run_cmd_fn(f"VERIFY_DETACH_HDIUTIL_STAGE_{stage}", ["/usr/bin/hdiutil", "info"])
                if m_rc != 0 or h_rc != 0:
                    transition_state(res, STATE_OUTSTANDING_CLEANUP_OBLIGATION)
                    msg = f"verify detach stage {stage}: inventory failed (mount_rc={m_rc}, hdiutil_rc={h_rc})"
                    cleanup_errors.append(msg)
                    unresolved_mounts.append(str(canon))
                    outstanding_obligations.append(
                        {"stage": stage, "state": res["state"], "mount": str(canon), "image": str(img), "reason": msg}
                    )
                else:
                    tbl = parse_mount_table(m_out)
                    in_mount = (str(canon) in tbl) or (str(mnt) in tbl)
                    in_hdi = image_present_in_hdiutil(h_out, img, canon)
                    if in_mount or in_hdi:
                        transition_state(res, STATE_OUTSTANDING_CLEANUP_OBLIGATION)
                        msg = f"verify detach stage {stage}: resource still attached (in_mount={in_mount}, in_hdiutil={in_hdi})"
                        cleanup_errors.append(msg)
                        unresolved_mounts.append(str(canon))
                        outstanding_obligations.append(
                            {"stage": stage, "state": res["state"], "mount": str(canon), "image": str(img), "reason": msg}
                        )
                    else:
                        transition_state(res, STATE_CONFIRMED_DETACHED)
                        detached_mounts.append(str(canon))
                        safe_to_dispose_image = True
        else:
            transition_state(res, STATE_OUTSTANDING_CLEANUP_OBLIGATION)
            msg = f"stage {stage} in non-disposable state {state}"
            cleanup_errors.append(msg)
            unresolved_mounts.append(str(canon))
            outstanding_obligations.append(
                {"stage": stage, "state": res["state"], "mount": str(canon), "image": str(img), "reason": msg}
            )

        if safe_to_dispose_image:
            if exists_fn(img):
                try:
                    unlink_fn(img)
                    unlinked_images.append(str(img))
                except OSError as exc:
                    transition_state(res, STATE_OUTSTANDING_CLEANUP_OBLIGATION)
                    msg = f"unlink stage {stage} image {img}: {exc}"
                    cleanup_errors.append(msg)
                    outstanding_obligations.append({"stage": stage, "state": res["state"], "image": str(img), "reason": msg})
            if exists_fn(mnt):
                try:
                    rmdir_fn(mnt)
                    removed_mount_dirs.append(str(mnt))
                except OSError as exc:
                    msg = f"rmdir stage {stage} mount dir {mnt}: {exc}"
                    cleanup_errors.append(msg)
                    outstanding_obligations.append({"stage": stage, "mount": str(mnt), "reason": msg})
        else:
            if exists_fn(img):
                preserved_images.append(str(img))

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

    ma_rc, ma_out, _ = run_cmd_fn("MOUNT_AFTER", ["/sbin/mount"])
    ha_rc, ha_out, _ = run_cmd_fn("HDIUTIL_INFO_AFTER", ["/usr/bin/hdiutil", "info"])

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

    cleanup_ok = (not cleanup_errors) and (not outstanding_obligations)
    overall_verdict = "PASS" if (cleanup_ok and substantive_failure is None) else "INCONCLUSIVE"

    return {
        "ok": cleanup_ok,
        "overall_verdict": overall_verdict,
        "substantive_failure": substantive_failure,
        "cleanup_order": cleanup_order,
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
