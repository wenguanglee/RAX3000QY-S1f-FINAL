#!/usr/bin/env python3
"""Offline regression tests for A/B. Run python3 tests/r150/test_pool.py at repo root."""
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from test_driver import MOD, sample

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
CONFIGS = SCRIPTS.parent / "configs"
GROUPS = json.loads((CONFIGS / "r139.json").read_text())["groups"]
ABI = "5.4-qsdk-11.5.0.5-1-" + "a" * 32
ARCH = "arm_cortex-a7_neon-vfpv4"
WG = "kmod-wireguard"


def archive(entries):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as t:
        for name, content in entries.items():
            member = tarfile.TarInfo("./" + name)
            member.size = len(content)
            t.addfile(member, io.BytesIO(content))
    return data.getvalue()


def packages(folder, driver=None):
    """Make a valid control/ABI and checksums even for the empty driver IPK."""
    folder.mkdir(parents=True)
    index = {}
    for name in sorted({"kernel"}.union(*GROUPS.values())):
        version = ABI if name == "kernel" else "1-1"
        control = f"Package: {name}\nVersion: {version}\nArchitecture: {ARCH}\n"
        if name == WG:
            control += f"Depends: kernel (= {ABI})\n"
        payload = {} if name == WG else {"usr/share/" + name: b"fixture"}
        if name == WG and driver is not None:
            payload[MOD] = driver
        blob = archive({"debian-binary": b"2.0\n",
                        "control.tar.gz": archive({"control": control.encode()}),
                        "data.tar.gz": archive(payload)})
        filename = f"{name}_{version}_{ARCH}.ipk"
        (folder / filename).write_bytes(blob)
        index[name] = {"file": filename, "sha256": hashlib.sha256(blob).hexdigest()}
    return index


class ProfilesAndPackages(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "r139-out"
        self.pool = self.root / "r141-pool"
        self.bin = self.root / "source/bin/targets/ipq50xx/arm/packages"
        self.config = self.root / "source/.config"
        self.config.parent.mkdir()
        (self.root / "configs").mkdir()
        for name in ("r139.json", "r141-core.config"):
            shutil.copyfile(CONFIGS / name, self.root / "configs" / name)
        for name in ("base.extra", "plus.extra"):
            (self.root / "configs" / name).touch()
        self.base = ("CONFIG_TARGET_ipq50xx=y\nCONFIG_TARGET_ipq50xx_arm=y\n"
                     "CONFIG_TARGET_ipq50xx_arm_DEVICE_cmcc_rax3000q=y\n"
                     + (CONFIGS / "r141-core.config").read_text() + "\n")
        self.config.write_text(self.base)

    def command(self, script, *args, reject=False, **settings):
        # Parent CI selections and run identifiers must not affect these tests.
        env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT") if k in os.environ}
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), *args],
                                cwd=self.root, env={**env, **settings}, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if reject:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("wireguard.ko", result.stdout)
        else:
            self.assertEqual(result.returncode, 0, result.stdout)

    def test_profiles(self):
        for mode, pool, expected in [
            ("base", "true", "m"), ("base", "false", None),
            ("plus", "true", "y"), ("plus", "false", "y"),
        ]:
            with self.subTest(mode=mode, pool=pool):
                self.config.write_text(self.base)
                env = {"WITH_POOL": pool}
                script = "r141.py"
                for step in ("apply", "check"):
                    self.command(script, step, mode, **env)
                lines = self.config.read_text().splitlines()
                for name in GROUPS["wireguard"]:
                    key = "CONFIG_PACKAGE_" + name + "="
                    values = [line[len(key):] for line in lines if line.startswith(key)]
                    self.assertEqual(values, [expected] if expected else [], name)

    def test_catalog_rejects_empty_driver(self):
        packages(self.bin)
        self.out.mkdir()
        (self.out / "test-sysupgrade.bin").write_bytes(b"firmware")
        (self.out / "test.manifest").write_text(f"kernel - {ABI}\n")
        self.command("r141.py", "catalog", "base", reject=True, WITH_POOL="true")
        self.assertFalse((self.pool / "catalog.json").exists())
        self.assertFalse((self.out / "companion.json").exists())

    def test_nonempty_catalog(self):
        index = packages(self.bin, sample())
        self.out.mkdir()
        (self.out / "test-sysupgrade.bin").write_bytes(b"firmware")
        (self.out / "test.manifest").write_text(f"kernel - {ABI}\n")
        self.command("r141.py", "catalog", "base", WITH_POOL="true")
        selected = self.pool / index[WG]["file"]
        self.assertEqual(hashlib.sha256(selected.read_bytes()).hexdigest(), index[WG]["sha256"])

    def test_manifest_inclusion(self):
        for mode, pool in (("base", "false"), ("plus", "true")):
            with self.subTest(mode=mode):
                self.config.write_text(self.base)
                self.command("r141.py", "apply", mode, WITH_POOL=pool)
                folder = self.bin.parent
                folder.mkdir(parents=True, exist_ok=True)
                names = [] if mode == "base" else [p for group in ("wireguard", "pbr", "smartdns")
                                                   for p in GROUPS[group]]
                if mode == "plus":
                    names.extend(json.loads((CONFIGS / "r139.json").read_text())["plus_extra"])
                    self.assertEqual(len(names), 9)
                (folder / "cmcc_rax3000q.manifest").write_text("kernel - 1\n" + "".join(
                    name + " - 1\n" for name in names))
                self.command("r141.py", "manifest", mode, WITH_POOL=pool)


if __name__ == "__main__":
    unittest.main(verbosity=2)
