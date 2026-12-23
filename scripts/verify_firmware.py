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
FACTORY_SIZE = 146 * PEB
EXPECTED_VOLS = [(b"kernel", 28, 1, 0), (b"rootfs", 116, 1, 0), (b"rootfs_data", 9, 1, 1)]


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
    need(len(b) == FACTORY_SIZE, f"factory size {len(b)} != {FACTORY_SIZE}")
    need(b[0:4] == b"UBI#", "factory missing UBI header")
    tab = None
    for off in range(0, len(b), PEB):
        if struct.unpack_from(">I", b, off + 2056)[0] == 0x7FFFEFFF:
            tab = b[off + 4096:off + 4096 + 172 * 128]
            break
    need(tab is not None, "UBI volume table not found")
    for i, (name, size, typ, autoresize) in enumerate(EXPECTED_VOLS):
        t = tab[172 * i:172 * (i + 1)]
        got_name = t[16:144].split(b"\0")[0]
        need(got_name == name, f"vol {i} name {got_name!r} != {name!r}")
        need(t[12] == typ and t[144] == autoresize, f"vol {i} type/flags mismatch")
        got_size = struct.unpack_from(">I", t)[0]
        need(got_size == size, f"vol {i} size {got_size} != {size}")
    print("FACTORY_UBI_OK", path.name, len(b), sha(b))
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
    lines = [f"{f[1]}  {factory.name}\n", f"{s[1]}  {sysup.name}\n"]
    (ROOT / "FIRMWARE_SHA256SUMS").write_text("".join(lines), encoding="utf-8")
    print("FIRMWARE_VERIFY_OK")


if __name__ == "__main__":
    main()
