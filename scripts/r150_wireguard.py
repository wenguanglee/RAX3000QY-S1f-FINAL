#!/usr/bin/env python3
"""S1f QSDK WireGuard integration and checks. Run on the build host only."""
import hashlib
import io
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import sys
import tarfile
import tempfile

# https://lists.zx2c4.com/pipermail/wireguard/2022-June/007660.html
NAME = "wireguard-linux-compat-1.0.20220627"
TAR = NAME + ".tar.xz"
SHA = "362d412693c8fe82de00283435818d5c5def7f15e2433a07a9fe99d0518f63c0"
RELEASE = r"5\.4\.164(?:[-+.][A-Za-z0-9_+.-]+)?"


def need(ok, message):
    if not ok:
        raise ValueError("R150 WireGuard: " + message)


def one(items, label):
    items = list(items)
    need(len(items) == 1, f"expected one {label}, found {len(items)}")
    return items[0]


def insert_before(text, pattern, line):
    result, n = re.subn(pattern, lambda m: line + "\n" + m[0], text, flags=re.M)
    need(n == 1, "unexpected kernel source layout: " + pattern)
    return result


def integrate(kernel, dl):
    """Like upstream kernel-tree-scripts/create-patch.sh, after the QSDK patches."""
    path = dl / TAR
    need(path.is_file() and not path.is_symlink(), "missing locked input " + str(path))
    blob = path.read_bytes()
    need(hashlib.sha256(blob).hexdigest() == SHA, "bad SHA256 for " + TAR)
    main = (kernel / "Makefile").read_text()
    for key, value in (("VERSION", 5), ("PATCHLEVEL", 4), ("SUBLEVEL", 164)):
        need(re.search(rf"^{key}[ \t]*=[ \t]*{value}[ \t]*$", main, re.M),
             "expected the pinned QSDK 5.4.164 kernel")
    net = kernel / "net"
    dest = net / "wireguard"
    kcfg = (net / "Kconfig").read_text()
    kbuild = (net / "Makefile").read_text()
    need(not dest.exists() and not (kernel / "drivers/net/wireguard").exists()
         and "wireguard/Kconfig" not in kcfg and "$(CONFIG_WIREGUARD)" not in kbuild,
         "existing WireGuard source, use a clean build tree")
    kcfg = insert_before(kcfg, r'^[ \t]*source[ \t]+"net/ipv4/Kconfig"[ \t]*$',
                         'source "net/wireguard/Kconfig"')
    kbuild = insert_before(kbuild, r'^[ \t]*obj-\$\(CONFIG_INET\)[ \t]*\+=[ \t]*ipv4/[ \t]*$',
                           "obj-$(CONFIG_WIREGUARD) += wireguard/")
    with tempfile.TemporaryDirectory(dir=net) as tmp:
        stage = Path(tmp)
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:xz") as archive:
            for member in archive:
                p = PurePosixPath(member.name)
                need(not p.is_absolute() and ".." not in p.parts, "unsafe archive path")
                if not member.isfile() or p.parts[:2] != (NAME, "src") or p.parts[2:3] == ("tests",):
                    continue
                rel = PurePosixPath(*p.parts[2:])
                if str(rel) not in ("Kbuild", "Kconfig") and rel.suffix not in (".h", ".c", ".S", ".pl", ".include"):
                    continue
                out = stage / ("Makefile" if str(rel) == "Kbuild" else rel)
                out.parent.mkdir(parents=True, exist_ok=True)
                with out.open("xb") as f:
                    f.write(archive.extractfile(member).read())
                if member.mode & 0o111:
                    out.chmod(0o755)
        for name in ("Makefile", "Kconfig", "main.c", "crypto/Kbuild.include", "compat/Kbuild.include"):
            need((stage / name).is_file(), "missing " + name)
        stage.chmod(0o755)
        stage.rename(dest)
    (net / "Kconfig").write_text(kcfg)
    (net / "Makefile").write_text(kbuild)
    print("WG_INTEGRATED", NAME, SHA, dest)


def inspect_module(blob, release, filename):
    # OpenWrt may strip .modinfo. Check ELF structure independently of vermagic.
    need(len(blob) >= 52 and blob[:7] == b"\x7fELF\x01\x01\x01"
         and struct.unpack_from("<HH", blob, 16) == (1, 40),
         filename + " is not an ARM32 little-endian relocatable ELF")
    offset = struct.unpack_from("<I", blob, 32)[0]
    size, count = struct.unpack_from("<HH", blob, 46)
    need(offset >= 52 and size == 40 and count > 1 and offset + size * count <= len(blob),
         filename + " invalid section table")
    # SHT_PROGBITS with SHF_EXECINSTR and actual code, not just an ELF header.
    sections = (struct.unpack_from("<10I", blob, offset + i * size) for i in range(count))
    need(any(s[1] == 1 and s[2] & 4 and s[5] and s[4] + s[5] <= len(blob) for s in sections),
         filename + " has no executable section")
    if filename == "wireguard.ko":
        need(b"wireguard\0" in blob, "wireguard.ko missing driver name")
    version = re.search(rb"(?:^|\0)vermagic=([^\s\0]+)", blob)
    if version:
        need(version[1] == release.encode(), filename + " vermagic mismatch")


def payload(ipk):
    need(ipk.is_file() and not ipk.is_symlink(), "invalid IPK " + str(ipk))
    with ipk.open("rb") as f:
        is_ar = f.read(8) == b"!<arch>\n"
    if is_ar:
        # The existing S1f control reader uses GNU ar for this container, too.
        return subprocess.check_output(["ar", "p", str(ipk.resolve()), "data.tar.gz"])
    with tarfile.open(ipk) as archive:
        data = one((m for m in archive if m.isfile() and str(PurePosixPath(m.name)) == "data.tar.gz"),
                   "data.tar.gz in " + ipk.name)
        return archive.extractfile(data).read()


def verify_ipk(ipk, release=None, filename="wireguard.ko"):
    try:
        with tarfile.open(fileobj=io.BytesIO(payload(ipk)), mode="r:gz") as archive:
            entry = one((m for m in archive if m.isfile() and PurePosixPath(m.name).name == filename),
                        filename + " in " + ipk.name)
            rel = PurePosixPath(entry.name)
            need(len(rel.parts) == 4 and rel.parts[:2] == ("lib", "modules")
                 and re.fullmatch(RELEASE, rel.parts[2]), "unexpected module location " + str(rel))
            need(release is None or rel.parts[2] == release, filename + " kernel.release mismatch")
            blob = archive.extractfile(entry).read()
    except (tarfile.TarError, EOFError, OSError, subprocess.CalledProcessError, ValueError) as exc:
        raise ValueError(f"cannot verify {filename} in {ipk}: {exc}") from exc
    inspect_module(blob, rel.parts[2], filename)
    print("WG_IPK_OK", ipk.name, rel, len(blob), hashlib.sha256(blob).hexdigest())
    return blob


def verify_image(sq, expected):
    # The Ubuntu 22.04 runner supports extraction by path. Avoid extracting
    # device nodes or relying on -cat in older squashfs-tools packages.
    paths = [*expected, "usr/bin/wg", "lib/netifd/proto/wireguard.sh"]
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "check"
        subprocess.run(["unsquashfs", "-no-progress", "-no-xattrs", "-d", str(dest),
                        str(sq), *paths], check=True, stdout=subprocess.DEVNULL)
        for name in paths:
            p = dest / name
            need(p.resolve().is_relative_to(dest) and p.is_file() and not p.is_symlink()
                 and p.stat().st_size, "missing, linked or empty sysupgrade file " + name)
            if name in expected:
                need(p.read_bytes() == expected[name], name + " differs between IPK and sysupgrade")


def verify_build(root, sq):
    """A/B pass the actual sysupgrade SquashFS."""
    src = root / "source"
    config = (src / ".config").read_text().splitlines()
    selected = [v for v in ("y", "m") if "CONFIG_PACKAGE_kmod-wireguard=" + v in config]
    if not selected:
        print("WG_NOT_SELECTED")
        return
    state = one(selected, "WireGuard package state")
    need("CONFIG_TARGET_ipq50xx_arm_DEVICE_cmcc_rax3000q=y" in config, "unexpected target")
    for name in ("wireguard-tools", "luci-proto-wireguard"):
        need(f"CONFIG_PACKAGE_{name}={state}" in config, "inconsistent profile " + name)
    tree = one((p.parent for p in (src / "build_dir").glob("target-*/linux-ipq50xx*/linux-*/.config")
                if (p.parent / "net/wireguard/Kconfig").is_file()), "integrated QSDK tree")
    opts = set((tree / ".config").read_text().splitlines())
    for key, states in (("WIREGUARD", "m"), ("NET_UDP_TUNNEL", "ym"), ("DST_CACHE", "y")):
        need(any("CONFIG_" + key + "=" + value in opts for value in states), "missing CONFIG_" + key)
    print("WG_KERNEL_CONFIG", *sorted(x for x in opts if x.startswith(
        ("CONFIG_WIREGUARD=", "CONFIG_NET_UDP_TUNNEL=", "CONFIG_DST_CACHE=", "CONFIG_IPV6="))))
    release = (tree / "include/config/kernel.release").read_text().strip()
    need(re.fullmatch(RELEASE, release), "unexpected kernel.release " + release)
    packages = src / "bin/targets/ipq50xx/arm/packages"
    modules = [("kmod-wireguard", "net/wireguard/wireguard.ko")]
    if "CONFIG_NET_UDP_TUNNEL=m" in opts:
        modules.append(("kmod-udptunnel4", "net/ipv4/udp_tunnel.ko"))
        if opts & {"CONFIG_IPV6=y", "CONFIG_IPV6=m"}:
            modules.append(("kmod-udptunnel6", "net/ipv6/ip6_udp_tunnel.ko"))
    expected = {}
    for package, path in modules:
        filename = Path(path).name
        inspect_module((tree / path).read_bytes(), release, filename)
        ipk = one(packages.glob(package + "_*.ipk"), package + " IPK")
        packed = verify_ipk(ipk, release, filename)
        expected["lib/modules/" + release + "/" + filename] = packed
    if state == "y":
        verify_image(sq, expected)
        print("WG_SYSUPGRADE_OK", release)
    print("WG_BUILD_OK", release, "package=" + state, "kernel=m")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "integrate":
        integrate(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        raise SystemExit("usage: r150_wireguard.py integrate KERNEL_DIR DL_DIR")
