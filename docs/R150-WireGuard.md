# R150 · S1f 的 WireGuard 驱动与固件验收

适配 CMCC RAX3000QY，IPQ50xx 32 位 ARM，QSDK 11.5.0.5，Linux 5.4.164。当前改动面向 A 与 B。不要用其他 Linux 5.4 固件的模块替换本机文件。

## 为什么能安装却不能创建网卡

本树的 `source/include/target.mk` 为 IPQ50xx 清空了通用 backport、pending、hack 和 files 目录。原有 `KernelPackage/wireguard` 仍依赖通用回移提供的内核选项和路径。当内核没有启用该选项时，`source/include/kernel.mk` 可打印警告并生成空包。此时包清单、版本、哈希和依赖关系都可能正确。仅重装 LuCI、改防火墙或修改密钥无法补回缺失的内核模块。

## 实现与边界

- 选择 `kmod-wireguard` 后，OpenWrt 的下载步骤获取官方 [wireguard-linux-compat 1.0.20220627](https://lists.zx2c4.com/pipermail/wireguard/2022-June/007660.html)。下载规则、扩展锁和解包前检查共用公布的 SHA256 值 `362d412693c8fe82de00283435818d5c5def7f15e2433a07a9fe99d0518f63c0`。保留历史 130 项下载锁，扩展输入从 15 增到 16。只有需要时才取该归档。
- QSDK 完成自己的补丁后，`scripts/r150_wireguard.py` 按[上游内核树集成布局](https://git.zx2c4.com/wireguard-linux-compat/tree/kernel-tree-scripts/create-patch.sh)将源码加入临时内核的 `net/wireguard/`，保留内部 Kbuild.include 的文件名与引用。遇到已有驱动、意外的版本或不唯一的插入位置会停止。不要启用整套通用内核补丁。
- IPQ50xx 软件包从新路径取模块。兼容驱动带有自身实现，因此调整原先的两个外部 crypto-lib 依赖，保留 UDP 隧道依赖。其他平台继续使用原模块路径和依赖。未改动内核来源、基础配置、NSS、Wi-Fi、分区、镜像尺寸限制或签名流程。
- 使用全新检出。切换配置时不要沿用旧内核准备目录。按仓库根目录的构建入口运行，保持 `scripts/` 与 `source/` 相邻。

## A 与 B 的验证

| 目标 | 软件包选择 | 预期结果 |
|---|---|---|
| A，with_pool=false | 不选 WireGuard 组 | 只做基础固件，无 WG、PBR 和 SmartDNS，未编译独立包池 |
| B，with_pool=true | 三个增强组与两项中文包均为 y | 固件包含 9 个增强包，另有该次构建的配套 IPK。内核驱动为 m |
| A，with_pool=true，兼容旧用法 | WireGuard 组为 m | 包池存在可用格式的模块，基础镜像不安装驱动 |
| B，with_pool=false，兼容旧用法 | WireGuard 组为 y | 仍检查编译得到的 IPK 与固件，未导出包池 |

在不同的干净工作树中分别执行 `make base JOBS=4 WITH_POOL=false` 和 `make plus JOBS=4 WITH_POOL=true`。云端使用原有 A/B 工作流，实验选 `sign=false`。新检查随 A/B 运行，既有 manifest、卷布局、目录权限、内核 ABI 和下载校验保持有效。

本地可先执行 `bash tests/r150/run.sh`。需要 Python 3.9+、GNU Make、tar 和 binutils。装有 squashfs-tools 时额外读写真实的测试 SquashFS。测试模块为人工构造的字节样本，不能安装。离线测试不能替代 QSDK 交叉编译。

B 的实际构建应出现 `WG_INTEGRATED`、`WG_IPK_OK`、`WG_SYSUPGRADE_OK` 和 `WG_BUILD_OK`。检查内核 `CONFIG_WIREGUARD=m`、`CONFIG_NET_UDP_TUNNEL=y/m`、`CONFIG_DST_CACHE=y`。若 UDP 依赖为模块，验证其 IPK 及镜像内容。对 ARM ELF 模块核对目录、可执行段及保留下来的 vermagic，再逐字节比较打包后的模块与 sysupgrade 根文件系统。原始编译文件可能经过 strip，不要求原始文件和打包文件的哈希相同。

出现 `generating empty package` 时先看具体包名。对 WireGuard 应当直接判失败。有些 UDP 功能可能内建于内核，要按内核配置核对。不要用强制安装或删掉检查来消除报错。

## 设备验证另行进行

本次实验产物仅用于离线核验。正式签名、升级与回滚另行安排。将来在已获准升级且具备恢复条件的测试设备上，先核对运行内核和完整 ABI，再测试加载模块和临时创建 WireGuard 接口。创建接口成功只能证明内核已支持。随后还要单独验证实际接口、对端握手和业务流量。不得上传私钥、预共享密钥或完整网络配置。
