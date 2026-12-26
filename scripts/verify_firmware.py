#!/usr/bin/env python3
"""Verify Actions-built factory UBI and sysupgrade tar against R117/R132 layout."""
import hashlib
import json
import re
import struct
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "source" / "bin" / "targets" / "ipq50xx" / "arm"
PEB = 131072
LEB = 126976
# Partition ceilings from the approved R132/R138 layout; lean profiles may be
# smaller, but never larger than these volumes.
MAX_KERNEL_LEB = 28
MAX_ROOTFS_LEB = 116
ROOTFS_DATA_LEB = 9
# Factory UBI PEBs = kernel + rootfs + 2 layout PEBs (146 for R138).
MAX_FACTORY_SIZE = (MAX_KERNEL_LEB + MAX_ROOTFS_LEB + 2) * PEB
VOLUME_SPECS = [
    (b"kernel", 1, 0, MAX_KERNEL_LEB),
    (b"rootfs", 1, 0, MAX_ROOTFS_LEB),
    (b"rootfs_data", 1, 1, ROOTFS_DATA_LEB),
]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def need(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def find(suffix):
    hits = sorted(OUT.glob("*" + suffix))
    need(len(hits) == 1, f"expected one *{suffix}, got {[p.name for p in hits]}")
    return hits[0]


def check_factory(path):
    b = path.read_bytes()
    need(b[0:4] == b"UBI#", "factory missing UBI header")
    need(len(b) % PEB == 0, f"factory size {len(b)} is not a multiple of {PEB}")
    need(2 * PEB < len(b) <= MAX_FACTORY_SIZE,
         f"factory size {len(b)} outside (2,{MAX_FACTORY_SIZE}] PEB")
    tab = None
    for off in range(0, len(b), PEB):
        if struct.unpack_from(">I", b, off + 2056)[0] == 0x7FFFEFFF:
            tab = b[off + 4096:off + 4096 + 172 * len(VOLUME_SPECS)]
            break
    need(tab is not None, "UBI volume table not found")
    lebs = []
    for i, (name, typ, autoresize, max_leb) in enumerate(VOLUME_SPECS):
        t = tab[172 * i:172 * (i + 1)]
        got_name = t[16:144].split(b"\0")[0]
        need(got_name == name, f"vol {i} name {got_name!r} != {name!r}")
        need(t[12] == typ and t[144] == autoresize, f"vol {i} type/flags mismatch")
        got_leb = struct.unpack_from(">I", t)[0]  # reserved_pebs (LEB count)
        if i == 2:
            need(got_leb == max_leb, f"vol {i} size {got_leb} LEB != {max_leb}")
        else:
            need(1 <= got_leb <= max_leb, f"vol {i} size {got_leb} LEB outside [1,{max_leb}]")
        lebs.append(got_leb)
    expected = (lebs[0] + lebs[1] + 2) * PEB
    need(len(b) == expected, f"factory size {len(b)} != {expected} for kernel/rootfs {lebs[0]}/{lebs[1]} LEB")
    print("FACTORY_UBI_OK", path.name, len(b), sha(b), "kernel_leb", lebs[0], "rootfs_leb", lebs[1])
    return len(b), sha(b)


def check_sysupgrade(path):
    b = path.read_bytes()
    with tarfile.open(fileobj=__import__("io").BytesIO(b), mode="r:") as tf:
        members = tf.getmembers()
        names = {m.name for m in members}
        need("sysupgrade-cmcc_rax3000q/CONTROL" in names, "CONTROL missing")
        for part in ("kernel", "root"):
            need("sysupgrade-cmcc_rax3000q/" + part in names, part + " missing")
        kernel = tf.extractfile("sysupgrade-cmcc_rax3000q/kernel").read()
        root = tf.extractfile("sysupgrade-cmcc_rax3000q/root").read()
    need(kernel[:4] == b"\xd0\x0d\xfe\xed", "kernel is not FIT")
    need(root[:4] == b"hsqs", "root is not squashfs")
    need(struct.unpack_from("<Q", root, 40)[0] <= 116 * LEB, "root exceeds 116 LEB")
    print("SYSUPGRADE_TAR_OK", path.name, len(b), sha(b), "kernel", len(kernel), "root", len(root))

    dirs = [l.strip() for l in (ROOT / "dirs.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    need(len(dirs) == 54, "dirs.txt != 54")
    with tempfile.TemporaryDirectory() as td:
        sq = Path(td) / "root.sq"
        sq.write_bytes(root)
        listing = subprocess.check_output(["unsquashfs", "-lln", str(sq)],
                                          env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"}, text=True)
        from r150_wireguard import verify_build
        verify_build(ROOT, sq)
        if "CONFIG_PACKAGE_kmod-wireguard=y" not in (ROOT / "source/.config").read_text().splitlines():
            need(not re.search(r"squashfs-root/(lib/modules/[^/]+/wireguard\.ko|usr/bin/wg|lib/netifd/proto/wireguard\.sh)(?:\s|$)", listing),
                 "unexpected WireGuard files in base image")
    rows = {}
    for line in listing.splitlines():
        m = re.match(r"^([dlcbps-]\S{9})\s+(\S+)\s+(\d+(?:,\s*\d+)?)\s+\d{4}-\d\d-\d\d\s+\d\d:\d\d(?::\d\d)?\s+squashfs-root(?:/(.*))?$", line)
        if m:
            rows[m.group(4) or "."] = m.group(1)
    need("dev/console" in rows, "dev/console missing")
    bad = [(d, rows.get(d)) for d in dirs if rows.get(d) != "drwxr-xr-x"]
    print("DIR_MODE_CHECK", "total", len(dirs), "ok", len(dirs) - len(bad), "bad", len(bad))
    for d, mode in bad[:15]:
        print("DIR_MODE_BAD", d, mode)
    need(not bad, "54 directory modes mismatch")
    return len(b), sha(b)


def main():
    factory = find("-nand-factory.ubi")
    sysup = find("-nand-sysupgrade.bin")
    f = check_factory(factory)
    s = check_sysupgrade(sysup)
    from r152_verify import verify_pair
    config = (ROOT / "source/.config").read_text().splitlines()
    profile = "plus" if "CONFIG_PACKAGE_kmod-wireguard=y" in config else "base"
    report = verify_pair(factory, sysup, profile)
    print("R152_PAIR_OK", json.dumps(report, sort_keys=True))
    lines = [f"{f[1]}  {factory.name}\n", f"{s[1]}  {sysup.name}\n"]
    (ROOT / "FIRMWARE_SHA256SUMS").write_text("".join(lines), encoding="utf-8")
    print("FIRMWARE_VERIFY_OK")


if __name__ == "__main__":
    main()
