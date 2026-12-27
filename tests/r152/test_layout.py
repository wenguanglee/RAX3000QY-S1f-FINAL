#!/usr/bin/env python3
"""Exercise only the pinned layout predicates on private, synthetic filesystems."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

PLATFORM = Path(__file__).resolve().parents[2] / "source/files/lib/upgrade/platform.sh"
OLD_SCRIPT = "db7c9cdb6b6ffb4932fbcc56fd1b6c9f57e281d57f610148b292428daee15584"
NEW_SCRIPT = "d3e5840ffe630dbdd2377d5640eae32bfcd378c3ea66253fbe58f1c6cd718194"
OLD_FUNC = "16a7c732aa499db03aab81e5432b0a8e37a233c0e94707bf212373b00a2d8c83"
NEW_FUNC = "04b76851c3f9db96aee2362ef21a58bf55723b53357103430ebe5a95498f8d05"
# Restore the old policy in memory. The resulting *entire* file must match R150.
OLD_POLICY = (
    b'\t# Lab policy: stay within the observed S1b layout, not a UBIFS minimum.\n'
    b'\t[ "$total" = 880 ] && [ "$badpeb" = 0 ] && [ "$reserved" = 20 ] || return 1\n'
    b'\t[ "$avail" = 0 ] && [ "$k_res" = 28 ] && [ "$r_res" = 116 ] && [ "$d_res" = 712 ] || return 1\n'
)
LEB = 126976
VOLUMES = {"legacy": (28, 116, 712), "A": (28, 83, 745), "B": (28, 87, 741)}
# Legacy is an exact synthetic boundary. A and B are measured tar member sizes
# from R151; optional arguments replace them with new build measurements.
TARGETS = {"legacy": (28 * LEB, 116 * LEB), "A": (3474680, 10499072),
           "B": (3475832, 10976256)}
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "CMCC_PROC_ROOT": "./proc",
       "CMCC_SYS_ROOT": "./sys"}
MTD = 'mtd15: 06e00000 00020000 "rootfs"'
UBI = "sys/class/ubi/ubi0/"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def predicates(blob):
    if sha(blob) != NEW_SCRIPT:
        raise ValueError("unreviewed platform.sh")
    guard = b'\t\t\t# R160: reject a keep request before starting a destructive upgrade.\n\t\t\tif [ "${SAVE_CONFIG:-0}" = 1 ]; then\n\t\t\t\tlocal cfg\n\t\t\t\tfor cfg in network wireless; do\n\t\t\t\t\t[ -s "$CMCC_ETC_ROOT/config/$cfg" ] || {\n\t\t\t\t\t\tv "R160: missing or empty config/$cfg; refusing keep upgrade."\n\t\t\t\t\t\treturn 1\n\t\t\t\t\t}\n\t\t\t\tdone\n\t\t\tfi\n'
    if blob.count(guard) != 1: raise ValueError("keep guard")
    lines = blob.replace(guard,b"",1).splitlines(keepends=True)
    old = b"".join(lines[:230]) + OLD_POLICY + b"".join(lines[243:])
    if sha(old) != OLD_SCRIPT:
        raise ValueError("unexpected changes outside the layout policy")
    result = []
    for data, end, pin in ((old, 242, OLD_FUNC), (blob, 252, NEW_FUNC)):
        rows = data.splitlines(keepends=True)
        code = b"".join(rows[58:67] + rows[68:75] + rows[116:end])
        if sha(code) != pin:
            raise ValueError("unexpected layout function")
        result.append(code)
    return tuple(result)


def fixture(reserved):
    fields = {
        "proc/mtd": MTD, "proc/cmdline": "console=ttyS0 root=/dev/ubiblock0_1 ro",
        "sys/class/mtd/mtd15/erasesize": 131072, "sys/class/mtd/mtd15/bad_blocks": 0,
    }
    device = dict(mtd_num=15, eraseblock_size=LEB, avail_eraseblocks=0, total_eraseblocks=880,
                  reserved_for_bad=20, bad_peb_count=0, volumes_count=3, ro_mode=0, min_io_size=2048)
    fields.update({UBI + k: v for k, v in device.items()})
    for i, name in enumerate(("kernel", "rootfs", "rootfs_data")):
        vol = dict(name=name, type="dynamic", alignment=1, usable_eb_size=LEB, corrupted=0,
                   upd_marker=0, reserved_ebs=reserved[i])
        fields.update({UBI + "ubi0_%d/" % i + k: v for k, v in vol.items()})
    return fields


def execute(code, fields, pair):
    if os.getuid() == 0 or os.geteuid() == 0 or sha(code) not in (OLD_FUNC, NEW_FUNC):
        raise ValueError("ordinary user and pinned layout functions required")
    with tempfile.TemporaryDirectory(prefix="s1f-layout-", dir="/tmp") as name:
        work = Path(name)
        for rel, val in fields.items():
            if val is None:
                continue
            if not rel.startswith(("proc/", "sys/class/")) or ".." in Path(rel).parts:
                raise ValueError("invalid fixture path")
            p = work / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(str(val) + "\n", encoding="ascii")
        # No prologue, shell sourcing, device paths or upgrade functions.
        proc = subprocess.run(["/bin/sh", "-s", "--", *map(str, pair)], env=ENV, cwd=work,
                              input=code + b'cmcc_rax3000q_layout_check "$1" "$2"\n',
                              capture_output=True, timeout=8)
        if proc.returncode not in (0, 1) or proc.stdout or proc.stderr:
            raise RuntimeError("unexpected shell status or diagnostics")
        return proc.returncode


class Layout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if any(not shutil.which(tool, path=ENV["PATH"]) for tool in ("grep", "wc")):
            raise RuntimeError("grep and wc required")
        if PLATFORM.is_symlink() or not PLATFORM.is_file():
            raise ValueError("regular platform.sh required")
        cls.old, cls.new = predicates(PLATFORM.read_bytes())

    def test_pinned_functions_only(self):
        with self.assertRaises(ValueError):
            predicates(PLATFORM.read_bytes() + b"\n")
        with self.assertRaises(ValueError):
            execute(self.new + b"\n", {}, (1, 1))

    def test_projection_and_matrix(self):
        for target, pair in TARGETS.items():
            sizes = tuple((n + LEB - 1) // LEB for n in pair)
            self.assertEqual((*sizes, 856 - sum(sizes)), VOLUMES[target], target)
            for source, layout in VOLUMES.items():
                with self.subTest(source=source, target=target):
                    fields = fixture(layout)
                    old = execute(self.old, fields, pair)
                    new = execute(self.new, fields, pair)
                    self.assertEqual(old, 0 if source == "legacy" else 1)
                    self.assertEqual(new, 0)
                    print(f"R152_MATRIX {source}->{target} R150={old} R152={new}", flush=True)

    def test_member_rounding(self):
        for r in (83, 87, 116):
            for pair in ((27 * LEB + 1, (r - 1) * LEB + 1), (28 * LEB, r * LEB)):
                with self.subTest(pair=pair):
                    self.assertEqual(execute(self.new, fixture(VOLUMES["B"]), pair), 0)

    def test_invalid_target(self):
        # One byte beyond each boundary must fail even if aggregate space fits.
        for pair in ((0, 83 * LEB), (28 * LEB, 0), (27 * LEB, 83 * LEB),
                     (28 * LEB + 1, 83 * LEB), (28 * LEB, 116 * LEB + 1),
                     (27 * LEB, 116 * LEB + 1), (28 * LEB, 83 * LEB + 1),
                     (28 * LEB, 87 * LEB + 1), (28 * LEB, 82 * LEB),
                     (28 * LEB, 86 * LEB), (28 * LEB, 115 * LEB)):
            with self.subTest(pair=pair):
                self.assertEqual(execute(self.new, fixture(VOLUMES["A"]), pair), 1)

    def test_invalid_source(self):
        for layout in ((27, 83, 746), (29, 83, 744), (28, 84, 744), (28, 86, 742),
                       (28, 82, 746), (28, 88, 740), (28, 115, 713), (28, 117, 711),
                       (28, 83, 741), (28, 87, 745), (28, 116, 711), (28, 83, 0)):
            with self.subTest(layout=layout):
                self.assertEqual(execute(self.new, fixture(layout), TARGETS["B"]), 1)

    def test_geometry(self):
        cases = [{"proc/mtd": value} for value in
                 ("", MTD.replace("15:", "16:"), MTD.replace("06e", "06d"), MTD + "\n" + MTD)]
        cases.extend([{"proc/cmdline": "root=/dev/ubiblock0_10"},
                      {"proc/cmdline": "xroot=/dev/ubiblock0_1"},
                      {"sys/class/mtd/mtd15/erasesize": 65536},
                      {"sys/class/mtd/mtd15/bad_blocks": 1},
                      {UBI + "bad_peb_count": 1, UBI + "total_eraseblocks": 879},
                      {UBI + "ubi0_3/name": "extra"}])
        for field, value in dict(mtd_num=14, eraseblock_size=131072, avail_eraseblocks=1,
                                 total_eraseblocks=881, reserved_for_bad=19, bad_peb_count=1,
                                 volumes_count=4, ro_mode=1, min_io_size=4096).items():
            cases.append({UBI + field: value})
        for changes in cases:
            with self.subTest(changes=changes):
                fields = fixture(VOLUMES["A"])
                fields.update(changes)
                self.assertEqual(execute(self.new, fields, TARGETS["B"]), 1)

    def test_r160_live(self):
        fields = fixture((28,87,741))
        for pair in ((3475856,10499072),(3474796,10976256)):
            self.assertEqual(execute(self.new,fields,pair),0)
        self.assertEqual(execute(self.new,fixture((28,86,742)),(3474796,10976256)),1)

    def test_volume_safety(self):
        for idx in range(3):
            prefix = UBI + "ubi0_%d/" % idx
            for field, bad in (("type", "static"), ("name", "wrong"), ("alignment", 2),
                               ("usable_eb_size", LEB - 1), ("corrupted", 1), ("upd_marker", 1),
                               ("reserved_ebs", "NA"), ("corrupted", None)):
                with self.subTest(volume=idx, field=field, bad=bad):
                    fields = fixture(VOLUMES["B"])
                    fields[prefix + field] = bad
                    self.assertEqual(execute(self.new, fields, TARGETS["A"]), 1)
        fields = fixture(VOLUMES["legacy"])
        fields = {k: v for k, v in fields.items() if not k.startswith(UBI + "ubi0_2/")}
        self.assertEqual(execute(self.new, fields, TARGETS["B"]), 1)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    for key in ("a", "b"):
        args.add_argument("--" + key, nargs=2, type=int, metavar=("KERNEL_BYTES", "ROOT_BYTES"))
    opts = args.parse_args()
    for key, override in vars(opts).items():
        if override is not None:
            TARGETS[key.upper()] = tuple(override)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Layout))
    if not result.wasSuccessful():
        raise SystemExit(1)
    print("R152_LAYOUT_OK")
