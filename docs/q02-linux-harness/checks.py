"""Static artifact inspection and local path checks. No command execution."""
import hashlib
import os
from pathlib import Path
import re
import struct
from reconcile import need


def artifact(path):
    """Accept the narrow Go linux/amd64 non-PIE static build profile."""
    need(path.is_file() and not path.is_symlink(), "artifact type")
    data = path.read_bytes()
    ident, kind, arch, version, entry, off, _, _, size, width, count, *_ = \
        struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    need(ident[:7] == b"\x7fELF\x02\x01\x01" and ident[7] in (0, 3)
         and (kind, arch, version, size, width) == (2, 62, 1, 64, 56), "ELF profile")
    need(0 < count < 65535 and size <= off and off + count * width <= len(data),
         "program header bounds")
    segments = []
    executable = False
    for i in range(count):
        typ, flags, pos, addr, _, length, mem, _ = struct.unpack_from(
            "<IIQQQQQQ", data, off + i * width)
        need(pos + length <= len(data), "segment bounds")
        need(typ not in (2, 3), "PT_DYNAMIC or PT_INTERP")
        if typ == 1:
            need(length <= mem, "load bounds")
            if flags & 1 and addr <= entry < addr + length:
                executable = True
        segments.append(typ)
    need(executable, "entry outside executable load")
    return dict(sha256=hashlib.sha256(data).hexdigest(), size=len(data),
                machine=arch, entry=entry, segments=segments)


def mount(path, executable):
    """Match the kernel's mount ID for an opened directory, including bind mounts."""
    need(path.is_absolute() and path.resolve(strict=True) == path and path.is_dir(),
         "canonical directory required")
    fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        info = Path(f"/proc/self/fdinfo/{fd}").read_text()
        mid, = re.findall(r"^mnt_id:\s*(\d+)$", info, re.M)
        rows = Path("/proc/self/mountinfo").read_text().splitlines()
        raw, = [r for r in rows if r.split()[0] == mid]
        left, right = raw.split(" - ", 1)
        fields = left.split()
        fs, device, superopts = right.split()
        dev = os.fstat(fd).st_dev
        need(fields[2] == f"{os.major(dev)}:{os.minor(dev)}" and fs == "ext4",
             "mount identity or filesystem")
        opts = set(fields[5].split(",")) | set(superopts.split(","))
        need("rw" in fields[5].split(",") and "ro" not in opts, "read-only mount")
        need(not executable or "noexec" not in opts, "noexec binary root")
        need(os.access(path, os.W_OK | os.X_OK), "write and directory search")
        space = os.fstatvfs(fd)
        free = space.f_bavail * space.f_frsize
        need(free >= 512 * 1024**2 and space.f_favail >= 1024, "scratch capacity")
        return dict(path=str(path), mount_id=mid, raw=raw, device=device,
                    executable=executable, free=free, inodes=space.f_favail)
    finally:
        os.close(fd)
