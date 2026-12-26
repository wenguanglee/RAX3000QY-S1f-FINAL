"""Host-side fixtures only. No kernel compilation, privileged actions or downloads."""
import hashlib
import io
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import r150_wireguard as wg

REL = "5.4.164"
TARGET = "CONFIG_TARGET_ipq50xx_arm_DEVICE_cmcc_rax3000q=y\n"
MOD = f"lib/modules/{REL}/wireguard.ko"


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode())
    return path


def archive(entries, mode="gz"):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:" + mode) as tar:
        for name, blob in entries.items():
            t = tarfile.TarInfo(name)
            t.size = len(blob)
            tar.addfile(t, io.BytesIO(blob))
    return data.getvalue()


def sample(release=REL):
    # Partial ARM ELF fixture with an executable section. Never load this file.
    b = bytearray(256)
    b[:7] = b"\x7fELF\x01\x01\x01"
    struct.pack_into("<HHI", b, 16, 1, 40, 1)
    struct.pack_into("<I", b, 32, 52)
    struct.pack_into("<HH", b, 46, 40, 2)
    struct.pack_into("<10I", b, 92, 0, 1, 6, 0, 132, 4, 0, 0, 4, 0)
    return bytes(b) + b"wireguard\0vermagic=" + release.encode() + b" SMP\0"


class Integration(unittest.TestCase):
    def setUp(self):
        job = tempfile.TemporaryDirectory()
        self.addCleanup(job.cleanup)
        self.root = Path(job.name)
        self.src = self.root / "source"
        self.tree = self.src / "build_dir/target-arm/linux-ipq50xx_arm/linux-5.4-qsdk-11.5.0.5"
        self.net = self.tree / "net"
        self.dl = self.src / "dl"
        self.packages = self.src / "bin/targets/ipq50xx/arm/packages"
        self.wg_ipk = self.packages / "kmod-wireguard_1_arm.ipk"
        self.sq = self.root / "root.sq"
        self.img = {MOD: sample(), "usr/bin/wg": b"wg", "lib/netifd/proto/wireguard.sh": b"proto"}
        write(self.tree / "Makefile", "VERSION = 5\nPATCHLEVEL = 4\nSUBLEVEL = 164\n")
        write(self.net / "Kconfig", 'if INET\nsource "net/ipv4/Kconfig"\nendif\n')
        write(self.net / "Makefile", "obj-$(CONFIG_INET)\t\t+= ipv4/\n")
        self.files = {wg.NAME + "/src/" + k: b"sample" for k in
                      ("Kconfig", "Kbuild", "main.c", "compat/Kbuild.include", "crypto/Kbuild.include",
                       "crypto/example.S", "crypto/example.pl", "tests/example.c")}
        write(self.dl / wg.TAR, archive(self.files, "xz"))

    def integrate_fixture(self):
        # Only local fixtures get a temporary test digest; no source file is modified.
        digest = hashlib.sha256((self.dl / wg.TAR).read_bytes()).hexdigest()
        with mock.patch.object(wg, "SHA", digest):
            wg.integrate(self.tree, self.dl)

    def test_pinned_digest(self):
        with self.assertRaisesRegex(ValueError, "SHA256"):
            wg.integrate(self.tree, self.dl)
        self.assertFalse((self.net / "wireguard").exists())

    def test_source_layout(self):
        self.integrate_fixture()
        self.assertIn('source "net/wireguard/Kconfig"', (self.net / "Kconfig").read_text())
        self.assertIn("obj-$(CONFIG_WIREGUARD)", (self.net / "Makefile").read_text())
        for f in ("Makefile", "crypto/example.S", "crypto/example.pl"):
            self.assertTrue((self.net / "wireguard" / f).is_file())
        self.assertFalse((self.net / "wireguard/tests").exists())
        with self.assertRaisesRegex(ValueError, "existing"):
            self.integrate_fixture()

    def test_unexpected_layout(self):
        write(self.net / "Kconfig", "")
        with self.assertRaisesRegex(ValueError, "layout"):
            self.integrate_fixture()
        self.assertFalse((self.net / "wireguard").exists())

    def test_unsafe_archive(self):
        self.files[wg.NAME + "/src/../escape.c"] = b"x"
        write(self.dl / wg.TAR, archive(self.files, "xz"))
        with self.assertRaisesRegex(ValueError, "unsafe"):
            self.integrate_fixture()
        self.assertFalse((self.net / "escape.c").exists())

    def test_module_checks(self):
        b = sample()
        wrong = bytearray(b)
        wrong[18] = 62
        for bad in (b"", bytes(wrong), b[:101], sample("5.4.180"), b.replace(b"wireguard", b"othername")):
            with self.subTest(length=len(bad)), self.assertRaises(ValueError):
                wg.inspect_module(bad, REL, "wireguard.ko")

    def test_ipk_payload(self):
        for path in ("usr/lib/wireguard.ko", "lib/modules/5.4.190/wireguard.ko", "../" + MOD):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.ipk(self.wg_ipk, path, sample())
                wg.verify_ipk(self.wg_ipk, REL)
        self.ipk(self.wg_ipk, MOD, sample())
        self.assertEqual(sample(), wg.verify_ipk(self.wg_ipk, REL))

    @unittest.skipUnless(shutil.which("ar"), "requires binutils")
    def test_ar_payload(self):
        payload = write(self.root / "data.tar.gz", archive({MOD: sample()}))
        ipk = self.root / "sample.ipk"
        subprocess.run(["ar", "rc", str(ipk), str(payload)], check=True)
        self.assertEqual(sample(), wg.verify_ipk(ipk, REL))

    def ipk(self, ipk, path, data):
        write(ipk, archive({"./data.tar.gz": archive({"./" + path: data})}))

    def build(self, state="y", udp="y"):
        write(self.src / ".config", TARGET + "".join(f"CONFIG_PACKAGE_{p}={state}\n" for p in
                                                     ("kmod-wireguard", "wireguard-tools", "luci-proto-wireguard")))
        write(self.tree / ".config", "CONFIG_WIREGUARD=m\nCONFIG_DST_CACHE=y\nCONFIG_IPV6=y\n"
              + f"CONFIG_NET_UDP_TUNNEL={udp}\n")
        write(self.tree / "include/config/kernel.release", REL + "\n")
        write(self.net / "wireguard/Kconfig", "config WIREGUARD\n")
        write(self.net / "wireguard/wireguard.ko", sample())
        self.ipk(self.wg_ipk, MOD, sample())

    def test_off_and_module_only(self):
        with mock.patch.object(wg, "verify_image") as verify_image:
            write(self.src / ".config", TARGET)
            wg.verify_build(self.root, self.sq)
            self.build("m")
            wg.verify_build(self.root, self.sq)
            verify_image.assert_not_called()

    def test_missing_kernel_config(self):
        self.build()
        write(self.tree / ".config", "CONFIG_NET_UDP_TUNNEL=y\n")
        with self.assertRaisesRegex(ValueError, "CONFIG_WIREGUARD"):
            wg.verify_build(self.root, self.sq)

    def unsquash(self, cmd, **kwargs):
        self.assertEqual(cmd[:4], ["unsquashfs", "-no-progress", "-no-xattrs", "-d"])
        self.assertEqual(cmd[5], str(self.sq))
        for path in cmd[6:]:
            if path in self.img:
                write(Path(cmd[4]) / path, self.img[path])

    def test_image_vs_ipk(self):
        self.build()
        with mock.patch.object(wg.subprocess, "run", side_effect=self.unsquash):
            wg.verify_build(self.root, self.sq)
            self.img[MOD] += b"changed"
            with self.assertRaisesRegex(ValueError, "differs"):
                wg.verify_build(self.root, self.sq)
            self.img[MOD] = sample()
            del self.img["lib/netifd/proto/wireguard.sh"]
            with self.assertRaisesRegex(ValueError, "wireguard.sh"):
                wg.verify_build(self.root, self.sq)

    def test_udp_modules(self):
        self.build(udp="m")
        for v, mod in [(4, "udp_tunnel.ko"), (6, "ip6_udp_tunnel.ko")]:
            rel = f"lib/modules/{REL}/{mod}"
            write(self.net / f"ipv{v}" / mod, sample())
            with self.assertRaisesRegex(ValueError, f"kmod-udptunnel{v}"):
                wg.verify_build(self.root, self.sq)
            self.ipk(self.packages / f"kmod-udptunnel{v}_1.ipk", rel, sample())
            self.img[rel] = sample()
        with mock.patch.object(wg.subprocess, "run", side_effect=self.unsquash):
            wg.verify_build(self.root, self.sq)

    @unittest.skipUnless(shutil.which("mksquashfs") and shutil.which("unsquashfs"), "needs squashfs-tools")
    def test_real_squashfs(self):
        self.build()
        for name, blob in self.img.items():
            write(self.root / "image" / name, blob)
        subprocess.run(["mksquashfs", str(self.root / "image"), str(self.sq), "-processors", "1",
                        "-noappend", "-no-progress"], check=True, stdout=subprocess.DEVNULL)
        wg.verify_build(self.root, self.sq)


if __name__ == "__main__":
    unittest.main(verbosity=2, buffer=True)
