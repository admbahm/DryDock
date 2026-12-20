#!/usr/bin/env python3
"""Gate C1-A2 Standalone macOS APFS Capability Verification Procedure (C1A-01, C1A-06).

- Uses native documented macOS 27.2.1 `diskutil image create blank --format RAW --size 16MiB -fs APFS`
  and `diskutil image attach --nobrowse --mountPoint ...`.
- Records exact pre/post `/sbin/mount` and `/usr/bin/hdiutil info` attachment inventories.
- Creates, attaches, and verifies at most 3 disposable images serially inside `/tmp/drydock-c1a2-apfs-scratch/`.
- Small benign write/unlink check only (no exhaustion, no calibration filler, no Row E).
- Strict first-stop: stops on first failure/inconclusive, zero retries, zero alternate sizes/tools.
- Detaches & removes ONLY explicitly owned disposable resources; preserves all unrelated mounts/attachments.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Any

REPO = Path("/Users/adam/dev/cross/DryDock")
C1A2_DIR = REPO / "docs/q03-gate-c1a2"
SCRATCH_ROOT = Path("/tmp/drydock-c1a2-apfs-scratch")
PROC_PATH = Path(__file__).resolve()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(65536), b""):
            h.update(c)
    return h.hexdigest()


def main() -> int:
    if SCRATCH_ROOT.exists():
        sys.stderr.write(f"STOP: scratch root already exists: {SCRATCH_ROOT}\n")
        return 2

    log_lines: List[str] = []

    def run_logged(step: str, argv: List[str]) -> subprocess.CompletedProcess:
        t0 = now_utc()
        proc = subprocess.run(argv, capture_output=True, text=True)
        t1 = now_utc()
        log_lines.append(
            f"[{t0} -> {t1}] {step}\nCMD: {' '.join(argv)}\nEXIT: {proc.returncode}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}\n"
        )
        return proc

    mounts_before = run_logged("MOUNT_BEFORE", ["/sbin/mount"])
    hdi_before = run_logged("HDIUTIL_INFO_BEFORE", ["/usr/bin/hdiutil", "info"])

    host_st = os.stat(REPO)
    host_vfs = os.statvfs(REPO)
    host_avail = host_vfs.f_bavail * host_vfs.f_frsize

    SCRATCH_ROOT.mkdir(parents=True)
    owned_mounts: List[Path] = []
    owned_images: List[Path] = []
    stage_obs: List[Dict[str, Any]] = []
    verdict = "PASS"
    stop_reason = None

    try:
        if host_avail < 2147483648:
            raise RuntimeError(f"host available space {host_avail} < 2 GiB reserve")

        for idx in (1, 2, 3):
            img = SCRATCH_ROOT / f"c1a2-stage{idx}.dmg"
            mnt = SCRATCH_ROOT / f"mnt-stage{idx}"
            mnt.mkdir()

            c_argv = [
                "/usr/sbin/diskutil", "image", "create", "blank",
                "--format", "RAW",
                "--size", "16MiB",
                "--volumeName", f"DDC1A2_S{idx}",
                "-fs", "APFS",
                str(img),
            ]
            c_proc = run_logged(f"CREATE_STAGE_{idx}", c_argv)
            if img.exists():
                owned_images.append(img)
            if c_proc.returncode != 0:
                raise RuntimeError(
                    f"diskutil image create blank stage {idx} failed (rc={c_proc.returncode}): "
                    f"{(c_proc.stderr or c_proc.stdout).strip()}"
                )

            a_argv = [
                "/usr/sbin/diskutil", "image", "attach",
                "--nobrowse",
                "--mountPoint", str(mnt),
                str(img),
            ]
            a_proc = run_logged(f"ATTACH_STAGE_{idx}", a_argv)
            if a_proc.returncode != 0:
                raise RuntimeError(
                    f"diskutil image attach stage {idx} failed (rc={a_proc.returncode}): "
                    f"{(a_proc.stderr or a_proc.stdout).strip()}"
                )
            owned_mounts.append(mnt)

            st = os.stat(mnt)
            vfs = os.statvfs(mnt)
            total_b = vfs.f_blocks * vfs.f_frsize
            avail_b = vfs.f_bavail * vfs.f_frsize

            # Verify mount table shows apfs at mnt
            m_now = subprocess.run(["/sbin/mount"], capture_output=True, text=True).stdout
            fs_is_apfs = any((f" on {mnt} (" in l and "apfs" in l.lower()) for l in m_now.splitlines())

            # Small benign write & unlink check (no exhaustion, no filler)
            probe = mnt / "c1a2-benign-probe.txt"
            probe.write_text("benign-check\n")
            readback = probe.read_text()
            probe.unlink()
            benign_ok = (readback == "benign-check\n" and not probe.exists())

            obs = {
                "stage": idx,
                "requested_size": "16MiB",
                "image_path": str(img),
                "image_size_bytes": img.stat().st_size,
                "mount_point": str(mnt),
                "attach_output": a_proc.stdout.strip(),
                "fs_is_apfs": fs_is_apfs,
                "st_dev": st.st_dev,
                "distinct_from_host": st.st_dev != host_st.st_dev,
                "total_bytes": total_b,
                "within_16mib_cap": (0 < total_b <= 16777216),
                "avail_bytes": avail_b,
                "frsize": vfs.f_frsize,
                "bsize": vfs.f_bsize,
                "benign_write_unlink": benign_ok,
            }
            stage_obs.append(obs)
            if not (obs["fs_is_apfs"] and obs["distinct_from_host"] and obs["within_16mib_cap"] and obs["benign_write_unlink"]):
                raise RuntimeError(f"stage {idx} failed approved eligibility constraint: {obs}")

        devs = [o["st_dev"] for o in stage_obs]
        if len(set(devs)) != 3:
            raise RuntimeError(f"stage mounts do not have 3 distinct st_dev values: {devs}")

    except Exception as exc:
        verdict = "INCONCLUSIVE"
        stop_reason = str(exc)

    finally:
        cleanup_errors: List[str] = []
        for mnt in reversed(owned_mounts):
            e_proc = run_logged(f"EJECT_{mnt.name}", ["/usr/sbin/diskutil", "eject", str(mnt)])
            if e_proc.returncode != 0:
                cleanup_errors.append(f"eject {mnt} rc={e_proc.returncode}: {(e_proc.stderr or e_proc.stdout).strip()}")
        for img in reversed(owned_images):
            try:
                if img.exists():
                    img.unlink()
            except OSError as exc:
                cleanup_errors.append(f"unlink {img}: {exc}")
        try:
            if SCRATCH_ROOT.exists():
                shutil.rmtree(SCRATCH_ROOT)
        except OSError as exc:
            cleanup_errors.append(f"rmtree {SCRATCH_ROOT}: {exc}")

        mounts_after = run_logged("MOUNT_AFTER", ["/sbin/mount"])
        hdi_after = run_logged("HDIUTIL_INFO_AFTER", ["/usr/bin/hdiutil", "info"])
        mounts_identical = (mounts_before.stdout == mounts_after.stdout)
        attachments_identical = (hdi_before.stdout == hdi_after.stdout)
        if not mounts_identical:
            cleanup_errors.append("mount inventory differed before vs after")
        if not attachments_identical:
            cleanup_errors.append("hdiutil attachment inventory differed before vs after")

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
            "stages": stage_obs,
            "cleanup": {
                "owned_mounts_attempted": [str(m) for m in owned_mounts],
                "owned_images_attempted": [str(i) for i in owned_images],
                "scratch_root_absent": not SCRATCH_ROOT.exists(),
                "mounts_restored_identical": mounts_identical,
                "attachments_restored_identical": attachments_identical,
                "errors": cleanup_errors,
            },
        }
        (C1A2_DIR / "apfs-capability.json").write_text(json.dumps(summary, indent=2) + "\n")
        (C1A2_DIR / "apfs-capability.log").write_text("\n".join(log_lines) + "\n")

        print(f"C1A2_APFS_VERDICT={verdict}")
        print(f"C1A2_APFS_STOP_REASON={stop_reason}")
        print(f"C1A2_STAGES_VERIFIED={len(stage_obs)}")
        for o in stage_obs:
            print(f"  STAGE {o['stage']}: st_dev={o['st_dev']} total={o['total_bytes']}B avail={o['avail_bytes']}B frsize={o['frsize']} apfs={o['fs_is_apfs']} <=16MiB={o['within_16mib_cap']}")
        print(f"C1A2_CLEANUP_ERRORS={cleanup_errors}")

    return 0 if (verdict == "PASS" and not cleanup_errors) else 1


if __name__ == "__main__":
    raise SystemExit(main())
