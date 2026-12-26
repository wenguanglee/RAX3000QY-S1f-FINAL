#!/usr/bin/env python3
"""在打过 R150 补丁的仓库根目录执行 python3 path/to/test_make.py [仓库根目录]。
只读取仓库文件。在临时目录用 GNU Make 展开配方，替身记录下载和驱动接入。
不联网、不编译内核，不需要实际驱动归档。需要 Python 3、GNU Make 和 tar。
"""
import argparse
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

ARCHIVE = "wireguard-linux-compat-1.0.20220627.tar.xz"
SHA256 = "362d412693c8fe82de00283435818d5c5def7f15e2433a07a9fe99d0518f63c0"
LINUX = "linux-5.4-qsdk-11.5.0.5"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def check_locks(root):
    def config(name):
        return json.loads((root / "configs" / name).read_text(encoding="utf-8"))

    require(config("r139-extra.json").get(ARCHIVE) == SHA256, "r139-extra.json 归档散列不符")
    require(config("r141-download.json").get(ARCHIVE) == "package/kernel/linux",
            "r141-download.json 下载目标应为 package/kernel/linux")
    mapping = config("r139-extra-map.json")
    require(mapping.get("wireguard", []).count(ARCHIVE) == 1, "wireguard 必须恰好引用一次兼容驱动")
    groups = config("r139.json")
    require("wireguard" in groups.get("plus", []) and
            "kmod-wireguard" in groups.get("groups", {}).get("wireguard", []),
            "增强版必须通过 wireguard 包组包含 kmod-wireguard")
    for name, items in mapping.items():
        if name not in ("wireguard", "plus"):
            require(ARCHIVE not in items, f"其他包组 {name} 意外引用了兼容驱动")


def make(cwd, target, mode, fail=False):
    # 忽略外部 MAKEFLAGS、MAKEFILES 和已导出的 OpenWrt 变量。
    env = {"PATH": os.environ["PATH"], "LC_ALL": "C", "HOME": str(cwd),
           "PYTHONDONTWRITEBYTECODE": "1"}
    command = ["make", "-srR", "--no-print-directory", "-f", "test.mk", "smoke"]
    if target:
        command.append("CONFIG_TARGET_ipq50xx=y")
    if mode:
        command.append("CONFIG_PACKAGE_kmod-wireguard=" + mode)
    process = subprocess.run(command, cwd=cwd, env=env, text=True, capture_output=True,
                             timeout=20, check=False)
    error = f"{command!r} exit {process.returncode}\n{process.stdout}\n{process.stderr}"
    if fail:
        require(process.returncode != 0 and "forced-integrate-failure" in process.stderr, error)
    else:
        require(process.returncode == 0, error)
    return process.stdout.splitlines()


# 只提供当前片段使用的宏。Download 展开真实 FILE/HASH，但不执行下载。
PREAMBLE = r"""
LINUX_DIR := /kernel
KERNEL_PATCHVER := 5.4
LINUX_VERSION := 5.4-qsdk-11.5.0.5
define Download
$(eval FILE :=)
$(eval HASH :=)
$(eval $(call Download/$(1)))
$(info download|$(1)|$(strip $(FILE))|$(strip $(HASH)))
endef
define KernelPackage
$(eval $(call KernelPackage/$(1)))
$(info files|$(strip $(FILES)))
$(info depends|$(strip $(DEPENDS)))
$(info config|$(strip $(KCONFIG)))
endef
.PHONY: smoke
smoke:
	@:
"""


def check_recipe(tmp, source):
    recipe = (source / "package/kernel/linux/modules/netsupport.mk").read_text(encoding="utf-8")
    blocks = re.findall(
        r"^define[ \t]+KernelPackage/wireguard[ \t]*$.*?"
        r"^\$\(eval\s+\$\(call\s+KernelPackage,\s*wireguard\)\)[ \t]*$",
        recipe, re.MULTILINE | re.DOTALL)
    require(len(blocks) == 1, "应找到唯一的 KernelPackage/wireguard 定义和对应 eval")
    (tmp / "test.mk").write_text(PREAMBLE + blocks[0] + "\n", encoding="utf-8")
    expected = {"+!TARGET_ipq50xx:kmod-crypto-lib-chacha20poly1305",
                "+!TARGET_ipq50xx:kmod-crypto-lib-curve25519",
                "+kmod-udptunnel4", "+IPV6:kmod-udptunnel6"}
    for ipq in (True, False):
        for mode in ("y", "m", ""):
            label = f"ipq50xx={ipq}, wireguard={mode or 'off'}"
            lines = make(tmp, ipq, mode)
            subdir = "net" if ipq else "drivers/net"
            require([s for s in lines if s.startswith("files|")] ==
                    [f"files|/kernel/{subdir}/wireguard/wireguard.ko"], f"{label} 模块路径错误 {lines}")
            downloads = [s for s in lines if s.startswith("download|")]
            wanted = [f"download|r150-wgcompat|{ARCHIVE}|{SHA256}"] if ipq and mode else []
            require(downloads == wanted, f"{label} 下载声明错误 {downloads}，预期 {wanted}")
            deps = [s[8:].split() for s in lines if s.startswith("depends|")]
            require(len(deps) == 1 and set(deps[0]) == expected and len(deps[0]) == len(expected),
                    f"{label} 依赖声明异常 {deps}")
            kcfg = [s[7:].split() for s in lines if s.startswith("config|")]
            require(len(kcfg) == 1 and "CONFIG_WIREGUARD" in kcfg[0], f"{label} 缺少内核选项")
    print("PASS  模块路径、条件依赖及下载声明，2 种目标 × 3 种软件包状态")


HARNESS = r"""
TOPDIR := $(abspath ../../..)
INCLUDE_DIR := $(TOPDIR)/include
DL_DIR := $(TOPDIR)/dl
KERNEL_BUILD_DIR := $(TOPDIR)/build_dir/linux-ipq50xx_arm
LINUX_DIR := $(KERNEL_BUILD_DIR)/linux-5.4-qsdk-11.5.0.5
LINUX_SOURCE := fixture.tar
LINUX_CAT := cat
TAR := tar
TAR_OPTIONS := -xf -
QUILT := 1
define Kernel/Patch
	printf 'patch\n' >> "$(LINUX_DIR)/order"
endef
define BuildTarget
.PHONY: smoke
smoke:
	$(Kernel/Prepare/Default)
endef
include Makefile
"""

STUB = r"""
import sys
from pathlib import Path
base = Path(__file__).resolve().parents[1] / "source"
kernel = base / "build_dir/linux-ipq50xx_arm/linux-5.4-qsdk-11.5.0.5"
if sys.argv[1:] != ["integrate", str(kernel), str(base / "dl")]:
    raise SystemExit("unexpected arguments: " + repr(sys.argv[1:]))
if (kernel / "order").read_text() != "unpack\npatch\n":
    raise SystemExit("wrong order or repeated integration")
with (kernel / "order").open("a") as output:
    output.write("integrate\n")
if (base / "fail").exists():
    raise SystemExit("forced-integrate-failure")
"""


def check_prepare(tmp, source):
    relative = Path("target/linux/ipq50xx")
    platform = (source / relative / "Makefile").read_bytes()
    for mode, fail in (("y", False), ("m", False), ("", False), ("y", True)):
        case = tmp / (("fail-" if fail else "case-") + (mode or "off"))
        top = case / "source"
        cwd = top / relative
        cwd.mkdir(parents=True)
        (top / "rules.mk").touch()
        (top / "include").mkdir()
        (top / "include/target.mk").touch()
        (top / "dl").mkdir()
        build = top / "build_dir/linux-ipq50xx_arm"
        build.mkdir(parents=True)
        (case / "scripts").mkdir()
        (case / "scripts/r150_wireguard.py").write_text(STUB, encoding="utf-8")
        (cwd / "Makefile").write_bytes(platform)
        (cwd / "test.mk").write_text(HARNESS, encoding="utf-8")
        if fail:
            (top / "fail").touch()
        with tarfile.open(top / "dl/fixture.tar", "w") as archive:
            entry = tarfile.TarInfo(LINUX + "/order")
            data = b"unpack\n"
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))
        make(cwd, True, mode, fail)
        actual = (build / LINUX / "order").read_text().splitlines()
        expected = ["unpack", "patch"] + (["integrate"] if mode else [])
        require(actual == expected, f"CONFIG_PACKAGE_kmod-wireguard={mode!r} 顺序异常 {actual}")
        if not fail:
            require((build / LINUX / ".quilt_used").is_file(), "QUILT 原有步骤未执行")
    print("PASS  内核准备的解包、应用补丁、接入顺序及参数，y / m / 关闭，失败时停止")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=".", type=Path)
    root = parser.parse_args().root.resolve()
    check_locks(root)
    with tempfile.TemporaryDirectory(prefix="r150-make-") as work:
        tmp = Path(work).resolve()
        check_recipe(tmp, root / "source")
        check_prepare(tmp, root / "source")
    print("PASS  离线 GNU Make 冒烟测试，不含驱动编译或设备测试。")


if __name__ == "__main__":
    main()
