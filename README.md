# RAX3000QY-S1f-FINAL

**给中国移动 RAX3000QY（IPQ5018 + QCN6122、256 MiB RAM）用户的 ImmortalWrt 固件工程。** 采用 QSDK 5.4.164、32 位 ARM，侧重小内存设备的日常可用性、NSS IPv4 加速、双频 AP 扫描和 Web 升级。提供源码、依赖清单、双镜像构建与验收流程。

[本地编译](#local-build) · [GitHub Actions](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/actions/workflows/build-firmware.yml) · [依赖归档](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/releases/tag/dl-qsdk-10) · [工作流](.github/workflows/build-firmware.yml) · [历史记录](GITHUB_ACTIONS.md)

## 三种构建方式

在 Actions 中选工作流，再点 Run workflow。默认配置为 Base。三个入口采用相同的板型、内核、NSS、双频扫描修复及升级逻辑。使用前先核对设备、分区、签名和恢复条件。构建成功不等同于实机通过。

| 入口 | 选择方法 | 得到什么 |
|---|---|---|
| [A 基础版](.github/workflows/build-firmware.yml) | 无需选软件 | 精简固件，默认不集成目标端 Python、MQTT、FRP、WireGuard、PBR 或 SmartDNS |
| [B 增强版](.github/workflows/build-plus.yml) | 固定组合 | 基础版加 WireGuard、PBR 和 SmartDNS 及配套 LuCI，需自行配置，默认不启用隧道和分流 |
| [C 独立软件包](.github/workflows/build-packages.yml) | 勾选一项或多项 | 仅下载选中组件的 IPK、依赖、版本清单与摘要，不生成升级镜像 |

C 可分别选择 WireGuard、PBR、SmartDNS、Python3 Light、MQTT 命令行客户端、Python Paho MQTT、FRP 客户端。只需 MQTT 命令行时不要选 Paho。Paho 会引入 Python 运行依赖。Python 是编译主机所需的工具，Base 精简的是路由器上的运行环境。

在对应运行的 Summary → Artifacts 下载。固件包核对 BUILD_INFO.txt、manifest 和 SHA256SUMS；软件包核对 selected、dependencies、packages.json 和 SHA256SUMS。下载解压后在清单所在目录执行 `sha256sum -c SHA256SUMS`。只选择与目标系统匹配的依赖，不要批量覆盖系统库。尤其是 kmod 必须匹配 kernel 依赖中的完整 ABI；同为 5.4.164 不保证可用。不要强制安装。

已验证的历史 S1f 内存和 NSS 数据只适用于相应实机。新版本需重新比较 rootfs 长度、空闲与可用内存，不能把压缩包体积变化换算为内存收益。未对新版本作实机升级保证。默认 CI 实验产物不得视为正式发布。历史上曾有 GitHub 生成的 sysupgrade 成功升级反馈，具体运行和签名对应关系未核实。
### 三种 Actions 入口与本地构建（R8-140）

- A 基础版：[build-firmware.yml](.github/workflows/build-firmware.yml)；B 增强版：[build-plus.yml](.github/workflows/build-plus.yml)；C 独立软件包：[build-packages.yml](.github/workflows/build-packages.yml)。均在 Actions 页面点 Run workflow 触发，无长期第四个入口。三个入口共用 `scripts/r139-precheck.sh` 与 `scripts/r139-build.sh`，仅调用参数分别为 `base`、`plus`、`packages`。
- 默认 `source/.config` 是唯一 Base 配置（SHA256 `98fb124a8eb61871acf773575960342b8d69f14bae7b1402d3ed907533a2dcff`），不内置目标端 Python/MQTT/FRP/WireGuard/PBR/SmartDNS。R138 参考配置保存在 `configs/r138-reference.config`（SHA256 `5ed879dd…`），仅在预取历史 130 项时临时使用并恢复 Base。
- 依赖锁：历史 `dl.json` 130 项完整保留，`configs/r139-extra.json` 现有 **15 项**扩展锁（总量 130+15），由 `configs/r139-extra-map.json` 按变体映射；其中 `argp-standalone-1.3.tar.gz`、`binutils-2.35.1.tar.xz` 来自 B 增强版编译的传递依赖，`go1.4-bootstrap-20171003.tar.gz` 与 `go1.19.13.src.tar.gz` 来自 C 选择 FRP 时的 Go 宿主构建，均已按本树对应 Makefile 的 `PKG_HASH`／`BOOTSTRAP_HASH` 核对后锁定。锁内总量与当次必需量不同：A 当次必需 0 项，B 8 项，C 单选 MQTT 3 项、仅 Paho 1 项、PBR 4 项、SmartDNS 1 项、FRP 3 项、全选 12 项。任何在场但未锁定的文件、缺失项或哈希不符都会中止；`source/dl/go-mod-cache` 是 Go 构建缓存目录，按目录精确排除，不跳过任何普通文件有效载荷。PBR 与 LuCI 页面来自 `source/package/r139/` 固定引入的 1.1.1-7（GPL-3.0-or-later，`configs/r139-vendor.sha256`）。
- 增加软件示例：B 的固定组合来自 `configs/r139.json` 的 `plus` 与 `plus_extra`（WireGuard、PBR、SmartDNS 及配套 LuCI 共九项，均为 `y`）。要在 B 增加已在本树内的软件组，只改 `plus` 数组；需要新增源码包时同步把其 tarball 的官方 `PKG_HASH` 加入 `configs/r139-extra.json`、更新 `configs/r139-vendor.sha256` 与分组映射，再重新验证。不复制第二份 `.config`，也不在 YAML 中追加重复 `CONFIG_` 行。C 的七个复选框选中根包为 `m`，依赖按 Kconfig 解析；不选任何项时在下载前明确报错。
- 本地命令沿用 `make setup`、`make download -j8`、`make -j4`、`make verify` 或 `./build.sh`；根 `make download` 同时预取历史 130 项并下载当前配置的依赖。不要运行个人 `make menuconfig` 覆盖锁定配置。`scripts/r139-host.sh` 含 GitHub 托管 runner 环境保护，拒绝在普通主机或 self-hosted runner 上执行系统卸载。
- 产物与校验：A/B 均输出 `r139-out/`（`factory.ubi`、`sysupgrade.bin`、`.manifest`、`BUILD_INFO.txt`、`SHA256SUMS`；A 另保留兼容文件 `FIRMWARE_SHA256SUMS`），A 的 Artifact 名仍为 `RAX3000QY-S1f-firmware-<run>`；C 仅上传 `selected/`、`dependencies/`、`packages.json`、`NOTICE.txt`、`BUILD_INFO.txt` 和 `SHA256SUMS`，并会随依赖编译必要的基础组件与工具链，不生成升级镜像。下载解压后在清单目录执行 `sha256sum -c SHA256SUMS`；A/B 还可核对 `sha256sum -c FIRMWARE_SHA256SUMS`。只选择与目标系统匹配的依赖，不要批量覆盖系统库；kmod 必须匹配 `kernel` 依赖中的完整 ABI，同为 5.4.164 不保证可用，也不要强制安装。
- 签名说明：默认 A/B/C 均使用临时构建密钥（`SIGNATURE_MODE=ephemeral-build-key`），不可直接刷机；A 保留原有可选正式签名 Secrets 接口，仅三项齐全时注入、私钥 `0600`、任务结束清除，B/C 不接触签名 Secrets。`BUILD_INFO.txt` 如实记录实际签名模式。
- 旧固件兼容提示：若旧固件已有 `kmod-wireguard` 与 `wireguard-tools` 但缺 `luci-proto-wireguard`，先核实驱动与内核 ABI、版本和依赖兼容，再只补 LuCI 组件；勿强装 kmod 或替换基础系统库。
- 测试状态：R8-140（均为临时构建密钥 `ephemeral-build-key`，未刷机）：A 基础版 Run `51533555952`（HEAD `bf8edae5`）通过；B 增强版 Run `51555224703`（HEAD `dfde992a`）通过；C 单选 MQTT Run `51536756426`（HEAD `09258834`）通过；C 全选 Run `51564239696`（HEAD `c4638936`）通过；C 空选 Run `51533577267` 按预期在下载前失败。离线测试 `test_lock.py` 23/23、`test_profiles.py` 130/130，根 `make download -j8` 130/130。各 Run 证据与首错见 `R8_140_return.md`。旧 S1f 实机升级记录不得替代本轮验收。

## 一、结论摘要

### 是否适合你

适合希望保留高通 NSS、使用 LuCI 管理双频 Wi-Fi，且能核实分区和恢复方法的 RAX3000QY 用户。若你需要主线新内核、任意插件随时更新、已验证的 IPv6 硬件加速或长期高负载保证，请先阅读下方限制。首次测试建议用有线连接的备用机。

> **先核对设备和镜像。** 本项目的 QY 样机在系统中报告为 `cmcc,rax3000q`。样机使用 NWRT U-Boot 和对应 MIBIB，NAND 的 `rootfs` 分区为 110 MiB（0x06e00000）。不同批次、原厂引导、其他分区布局或相同芯片的其他机型没有得到通用兼容验证。不要只凭型号相似刷入。

### 做了什么，测试到了哪一步

| 功能 | 实现与实测 | 仍需注意 |
|---|---|---|
| **内存余量** | 旧 5.15.150 方案 Linux 管理总量约 166.62 MiB，本方案约 **180.13 MiB**，多约 **13.5 MiB**。R132 启动约 12 分钟时，空闲约 **54.7 MiB**，可用约 **48.8 MiB** | 用户界面曾显示空闲约 60 M。短时读数不能当作长期最低值，不能把系统差异全部算成某一项补丁的收益 |
| **NSS / ECM 加速** | 集成 qca-nss-drv、qca-nss-dp、ECM、QCA SSDK。R132 自然业务窗口内 NSS IPv4 special 收发各增加 **1,117 包**，hash hits 增加 **1,141** | 观察到 IPv4 加速路径工作。未测峰值吞吐、全部流量卸载比例或 IPv6 加速效果 |
| **Wi-Fi 扫描** | 修复 AP 模式下先报 Scan failed、重试卡在“正在启动无线扫描”的问题。iwinfo 触发扫描时使用 AP 标志，LuCI 管理扫描代次及过期回调 | 旧 S1f 的 2.4/5 GHz 分别返回 36/74 条网络，约 4 秒。R132 包含修复，仍待本版双频 UI 复测 |
| **信道分析** | 旧 S1f 两个频段的 LuCI 信道分析均能显示并结束，分别观察到 55/83 行 | 数量依赖周边环境。未承诺扫描对在线业务完全无扰动 |
| **Web 升级与保留配置** | 适配板级检查、NAND/UBI 和配置备份流程。S1e 经适配脚本升至 S1f 后，network、wireless、system、dhcp、firewall 五项比对一致。R132 经 Web 升级启动成功 | 老接收端可能拒绝镜像或禁止保留配置。每次升级前另存备份，不能把某次启动成功等同于配置完整保留 |
| **目录权限和镜像检查** | 固化 54 项目录权限为 0755，打包后再核对。R132 在实机 ROM 中通过 54/54。Actions 检查 factory UBI、sysupgrade 归档与关键文件 | 历史 R111 通过上传检查后重启失联，已停用。没有足够证据把原因完全归于权限 |
| **可重建工程** | 本地 R135 用完整缓存离线重编成功。GitHub Actions Run #6 完成编译、双镜像结构校验、上传及下载复核 | 临时签名、正式发布和实机兼容分别验收。不同构建的哈希可能不同 |

### 目前存在的问题和测试建议

1. **新实机反馈**　项目维护者已确认使用 GitHub Actions 生成的 sysupgrade 完成一次升级。该次 Run ID、镜像哈希、是否本地重签及是否保留配置尚未逐项核对，不能直接归为 Run #6 原包实刷。默认临时密钥产物只供验证，不建议直接刷机。
2. **长期稳定性**　R132 的内存与 NSS 数据来自相隔 60.09 秒的两次快照，当时未见 OOM 或直接回收。24～48 小时长稳、更多客户端及双频繁忙场景仍需样本。旧 5.15 系统的结果不替代本版测试。
3. **5 GHz 与 IPv6**　抽检时 5 GHz 已起 AP，但该分钟 RX 为 0、TX 仅 79 B。欢迎反馈实际双向业务表现。IPv6 缺少可确认的加速流量样本，不能据此判失效。
4. **浏览器与旧配置**　历史上出现过 LuCI 视图加载停滞，干净会话和禁缓存刷新后未复现。升级后如遇异常，先用新浏览器会话核实，再检查旧配置是否覆盖新版页面或库。
5. **旧版 QSDK 依赖**　固定 feeds 与工具链。未验证最新 feeds、任意第三方插件或其他内核模块的兼容性。自选插件可能增加内存、镜像尺寸和依赖数量。缺少可靠恢复通道时，建议只参与编译与离线校验。

### 选择测试方式

| 你的目标 | 入口 | 通过标准 |
|---|---|---|
| 只想确认能否编译 | Actions 或下方本地构建 | 两类镜像生成，校验脚本通过，摘要与当前构建相符 |
| 测试已有系统的 Web 升级 | 仅使用已确认兼容且受当前设备信任的 `*-nand-sysupgrade.bin` | 启动后确认管理地址、配置、双频连接、扫描和信道分析；不要强制绕过检查 |
| 初装或恢复 | 仅使用与引导及卷布局匹配的 `*-nand-factory.ubi` | 事先核实恢复方式。项目 R117 恢复包曾在本机成功，不能推广到每个 Actions factory |

反馈时请写明板型、引导和分区、原版本、目标 Run ID、镜像 SHA256、是否重签/保留配置、启动结果及运行时长。内存请分别给出 MemFree、MemAvailable 和 uptime。无线请分频段记录能否连接、首次及再次扫描、信道分析是否结束。NSS 请给出自然业务期间计数增量。无需提供密钥、个人配置、备份、客户端名单或原始日志。

### 构建验证记录


下表的构建验收记录截至 R8-137（2026-12-23）。R8-138 增加本地入口和后续用户反馈。

| 环节 | 已验证结果 | 适用范围 |
|---|---|---|
| R132 实机与 R134 抽检 | 用户通过 Web 升级后启动成功。7 个关键文件在 ROM 与运行层均匹配，54 个目标目录均为 0755 | 仅对应下列 R132 哈希 |
| R135 本地离线重编 | 使用临时测试密钥，从干净源码副本构建成功，出现 `CLEAN_BUILD_54_PASS_NO_FLASH` | 源码可重编，实验镜像未刷机 |
| Actions Run #5 | 编译步骤成功，已生成 factory 和 sysupgrade，后续校验器误报字符设备缺失 | 该次运行未通过全部验收 |
| [Actions Run #6](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/actions/runs/51315252712) | **通过**。云端编译、双镜像结构校验、Artifact 上传与下载复核均成功 | 临时密钥构建，未正式签名、未实机刷写 |

**GitHub Actions 流水线验收通过。** Run #6 在同一次运行中完成了全部 12 个步骤，前五轮已知故障均未再阻断构建。下载复核确认两份镜像与本次构建记录一致。Run #6 的 Web 包与 R132 的完整 SHA256 不同，不能沿用 R132 的实机验收结论。

## 二、分析依据

### 仓库结构与固定输入

| 文件或目录 | 用途与维护要求 |
|---|---|
| [source/](source/) | 已整合修复的源码与 feeds，复现时不要更新 feeds 或重复打补丁 |
| [source/.config](source/.config) | 固定编译配置。修改后须重新审查依赖、模块及镜像尺寸 |
| [source/files/](source/files/) 与 [dirs.txt](dirs.txt) | 根文件系统覆盖层与 54 个目标目录。构建前重建目录并设为 0755，打包后再核对属主及权限 |
| [901-s1f-scan.patch](source/package/network/utils/iwinfo/patches/901-s1f-scan.patch) | iwinfo 的 AP 扫描修复 |
| [wireless.js](source/feeds/luci/modules/luci-mod-network/htdocs/luci-static/resources/view/network/wireless.js) | LuCI 扫描结果与过期回调处理，保留 `getScanListFull` 和 `scanGeneration` |
| [sysupgrade](source/files/sbin/sysupgrade)、[platform.sh](source/files/lib/upgrade/platform.sh)、[nand.sh](source/files/lib/upgrade/nand.sh) | 配置备份、板型检查、NAND / UBI 升级逻辑，保持三者配套 |
| [feeds_links.txt](feeds_links.txt) | 1,826 条 feeds 符号链接的重建依据，避免跨平台导出丢失链接 |
| [dl.json](dl.json) 与 [verify_dl.py](scripts/verify_dl.py) | 130 项下载依赖的文件名和 SHA256 校验 |
| [verify_firmware.py](scripts/verify_firmware.py) | 检查 UBI、sysupgrade 归档及根文件系统关键条目 |
| [build-firmware.yml](.github/workflows/build-firmware.yml) | 手动触发、准备输入、编译、校验与上传 |

R135 的本地参考配置 `source/.config` SHA256 为 `5ed879ddfed90c7991ad6bf433b78ac007dd720e32e68c95a477b97afa9963a6`。这是历史对照值。若有意更新配置，请在同一变更中解释差异并更新基线。

### 依赖从哪里来

Git 仓库不包含约 612.8 MiB 的 `source/dl/`。工作流从 [Release dl-qsdk-10](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/releases/tag/dl-qsdk-10) 获取两份归档，共补齐 33 个文件。其余 97 项由公开源提供。因此，首次 Actions 构建需要网络。R135 的离线结果基于本地已备齐的 130 项缓存。

| Release 附件 | 内容 | 字节数 |
|---|---|---:|
| [qsdk-dl-bundle.tar.gz](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/releases/download/dl-qsdk-10/qsdk-dl-bundle.tar.gz) | 10 个 QSDK 依赖，使用及再分发须确认许可 | 333,469,675 |
| [dl-extra-23.tar.gz](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/releases/download/dl-qsdk-10/dl-extra-23.tar.gz) | 23 个补充依赖 | 57,850,964 |

手工核对时，在两份归档所在目录执行以下命令。两项均应输出 OK，若失败请停止解包并核对来源。

```bash
sha256sum -c - <<'SUM'
3e7419c16fc59094b26a3723ba04a3ae15ad0fef488833ffcbc307927e65c658  qsdk-dl-bundle.tar.gz
3ba3e26535bc09ca54f3d2ac9db5cb7a92eba7e291d65e97daea07d27a965fa5  dl-extra-23.tar.gz
SUM
```

工作流允许通过可选 Secrets `DL_BUNDLE_URL`、`DL_BUNDLE_TOKEN` 指定替代来源或访问凭据。替代来源仍须通过相同的内容校验。不要把凭据放进仓库、命令行示例或日志。

重建覆盖目录和 feeds 链接、将两份归档中的依赖放入 `source/dl/` 后，工作流执行 `make -C source download -j8`。该命令只获取构建系统当前选择的依赖，不保证覆盖完整历史清单。最终以下列输出为准。

```text
DL_TOTAL 130 OK 130 MISSING 0 BAD 0
```

### 五类故障与修复证据

| 运行 | 原因 | 已实施修复 | 验证结论 |
|---|---|---|---|
| [#1](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/actions/runs/51289449832) | Git 不保留空目录，直接 chmod 时找不到 `source/files/etc/board.d` | [5f03a4ea](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/commit/5f03a4ea) 按 dirs.txt 先创建目录，再设置 0755 | 后续出现 `PINNED_INPUTS_OK`。仍要检查最终镜像 |
| [#2](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/actions/runs/51290637073) | `head -n 1` 提前关闭 tar 输出，在 pipefail 下报写入失败 | [285ff7c6](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/commit/285ff7c6) 改用 `sed -n '1p'`，读取到流结束 | 后续归档处理通过，保留 pipefail |
| [#3](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/actions/runs/51291837530) | 已有 107 项匹配，缺 23 项，无错误哈希 | [77b6d012](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/commit/77b6d012) 增加独立补充归档 | #4 起 130 项均匹配 |
| [#4](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/actions/runs/51297247680) | Windows 导出丢失 feeds 链接，luci-base 的宿主构建未注册，default-settings 找不到 po2lmo | [3b16a543](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/commit/3b16a543) 和 [c4ccabde](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/commit/c4ccabde) 处理 CRLF、重建链接并检查 luci-base | 恢复 1,826 条，#5 两种镜像均编译完成 |
| [#5](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/actions/runs/51305455618) | 校验器只接受数字大小，跳过字符设备的主次设备号，误报 `dev/console missing` | [97228a9f](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/commit/97228a9f) 允许大小列匹配 `(\d+(?:,\s*\d+)?)` | 本地参考包回归通过，Run #6 云端双镜像及 54 项目录校验全部通过 |

### Run #6 构建与下载复核

| 项目 | 验收记录 |
|---|---|
| 运行 | [#6 · 51315252712](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/actions/runs/51315252712)，`workflow_dispatch`，`completed / success` |
| 源码 HEAD_SHA | [`97228a9f97675077bfd8498851366a9d4c72cbd5`](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/commit/97228a9f97675077bfd8498851366a9d4c72cbd5)。后续 README 提交 `94679eb0` 不属于此次构建 |
| 时间（UTC） | 2026-12-23 10:58:29 至 11:52:36，共 54 分 07 秒 |
| 输入 | `PINNED_INPUTS_OK`，恢复 1,826 条 feeds 链接，130 项依赖全部匹配，无缺失或哈希错误 |
| 镜像 | `FACTORY_UBI_OK`、`SYSUPGRADE_TAR_OK`、`FIRMWARE_VERIFY_OK`。Web 包中 kernel 为 3,477,340 B，root 为 14,668,800 B |
| 目录权限 | `DIR_MODE_CHECK total 54 ok 54 bad 0` |
| 签名 | `SIGNATURE_MODE=ephemeral-build-key`，已完成清理步骤，**不可直接刷机** |
| Artifact | [RAX3000QY-S1f-firmware-6](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/actions/runs/51315252712/artifacts/17659207272)，ID `17659207272`，36,260,241 B。复核时可下载，保留期 14 天 |

已下载 ZIP 的 SHA256 为 `ebf92f52aa26c4ba48440f9bf49fd0e485b791d4ce70b7fe22044f3afe28d94b`。解压后共 4 个文件。两份镜像的摘要与 `FIRMWARE_SHA256SUMS` 和 Run #6 日志一致。`BUILD_INFO.txt` 记录的源码提交、运行编号和临时签名模式也与该次运行相符。

| 条目 | 字节数 | SHA256 |
|---|---:|---|
| `source/bin/targets/ipq50xx/arm/immortalwrt-ipq50xx-arm-cmcc_rax3000q-squashfs-nand-factory.ubi` | 19,136,512 | `b90c71e46e97290c73322477e50ed4f3b040df1af17c1ab8912ae8af417d3386` |
| `source/bin/targets/ipq50xx/arm/immortalwrt-ipq50xx-arm-cmcc_rax3000q-squashfs-nand-sysupgrade.bin` | 18,156,332 | `035ea2436a97a5670a3c5abf5192407d900b44fa88270160e609c3e02317ecf9` |
| `BUILD_INFO.txt` | 285 | `952f61e25bfc9778f41095d65ca46b1eacb22879830e5ee6a92ab590a3a8417b` |
| `FIRMWARE_SHA256SUMS` | 263 | `49bb9231563f646e8043980fb203465ea87e2084fff2dbc77f1e4c11da8a785e` |

以上摘要只适用于 Run #6。归档过期后仍可用这些记录核对已保存的副本。新构建应使用各自的提交号和校验清单。

### 为什么不能只看文件名、大小或版本号

以下四个 Web 包均为 **18,156,332 B**，但完整哈希各不相同。R111 与 R132 还共用版本字符串。


```text
R132     ee70eb49dbf5a7bb6f6d46b266f284748d9143c38485bad616d1d40131ba9087
Run #6   035ea2436a97a5670a3c5abf5192407d900b44fa88270160e609c3e02317ecf9
Run #5   dc68a5e9653cb6640f2bc0eff312f912d9b683fb19d7191efea263aee6643da8
R111     d89350d44ec4b7166a8c90b746695a563fa75263e5af58c5df097f2108e7dcd3
```

Run #5 的 factory 为 19,136,512 B，SHA256 为 `c25253780be36c81a59642b1a083e5ea70c2a472570aa6cfa25497c6b25ef4fe`。同次 Web 包的 kernel 为 3,476,124 B，root 为 14,668,800 B。两轮 factory 等长但哈希不同，Web 包中的 kernel 长度也相差 1,216 B。应分层核对内核、根文件系统内容与权限、构建元数据、证书和签名，不能假定全部差异来自密钥。

**R111 仅保留为历史故障样本，禁止刷写。** 它曾在上传通过后重启失联。R132 所用载荷修正了 54 个目录的权限，实机启动成功。现有证据仍不足以确认目录权限是 R111 失联的唯一原因。

## 三、建议/方案

<a id="local-build"></a>

### 1. 在 Linux 上从源码编译

推荐使用 Ubuntu 22.04 x86_64、普通用户和区分大小写的本地文件系统，目录名不含空格。建议预留 25 GiB 以上可用磁盘。首次构建需要联网。以下只摘取[工作流](.github/workflows/build-firmware.yml)中 Prepare Ubuntu 22.04 build environment 步骤的软件包安装部分，不包含 CI 的磁盘清理、时区改动或密钥处理操作：

```bash
sudo -E apt-get -qq update
sudo -E apt-get install -y ack antlr3 asciidoc autoconf automake autopoint binutils bison build-essential \
  bzip2 ccache clang cmake cpio curl device-tree-compiler ecj fastjar flex gawk gettext gcc-multilib \
  g++-multilib git gnutls-dev gperf haveged help2man intltool lib32gcc-s1 libc6-dev-i386 libelf-dev \
  libglib2.0-dev libgmp3-dev libltdl-dev libmpc-dev libmpfr-dev libncurses5-dev libncursesw5 \
  libncursesw5-dev libpython3-dev libreadline-dev libssl-dev libtool lld llvm lrzsz mkisofs msmtp \
  nano ninja-build p7zip p7zip-full patch pkgconf python2.7 python3 python3-pip python3-ply \
  python3-pyelftools qemu-utils re2c rsync scons squashfs-tools subversion swig \
  texinfo uglifyjs upx-ucl unzip vim wget xmlto xxd zlib1g-dev
```

**默认配置**　从仓库根目录执行。先运行环境检查，再用一条命令完成准备、下载、编译和校验。

```bash
git clone --branch main https://github.com/wenguanglee/RAX3000QY-S1f-FINAL.git
cd RAX3000QY-S1f-FINAL
make check
JOBS=4 ./build.sh
```

**分步构建或选择插件**　以下是另一种入口。复现默认版本时跳过 menuconfig。保留原目标、内核与无线驱动组合。

```bash
make setup
# 可选。修改前把原始配置备份到仓库外
# cp source/.config ../rax3000qy-default.config
# make menuconfig
make download -j8
make -j4
# 已有产物时，可单独复验
make verify
```

- `make check` 检查基础命令与输入文件，不替代工具链的完整依赖检查。`make setup` 重建链接和目录，不覆盖个人 .config。发现链接冲突应先调查，不要直接重置源码。
- `make download` 获取两份固定归档及公开依赖。若已在本地准备两份归档，可先执行 `export R138_BUNDLE_DIR=/absolute/path/to/bundles`。仅有两份归档仍可能需要联网。
- `make -j4` 自动先准备并核对下载，再编译并验收，已匹配的缓存会复用。排错可用 `make -j1 V=s`。不要并行启动多个独立构建。
- 根目录 Makefile 调用 `source/` 下的 OpenWrt 构建系统。不要在固定源码上运行 `feeds update -a`、重新安装所有 feeds 或重复打补丁。自定义配置仍须通过基线检查，新增依赖或改变镜像布局后需单独适配，不应跳过校验。
- 输出在 `source/bin/targets/ipq50xx/arm/`。验收成功后请记录镜像哈希和提交号。默认本地构建不导入项目正式密钥。不得向仓库提交生成的密钥、缓存、日志、固件或个人配置。


### 2. 运行 Actions 并下载结果

1. 使用有仓库写权限的账号进入 [Actions → build-firmware.yml](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/actions/workflows/build-firmware.yml)。当前配置为 `workflow_dispatch`、`ubuntu-22.04`、超时 180 分钟。
2. 选择 **Run workflow**，指定 `main`，确认分支后启动。记录 Run ID 和完整提交 SHA。没有按钮时先核对仓库权限、Actions 开关和默认分支上的工作流定义。
3. 依次检查输入、依赖、编译、校验和上传步骤。以下是复核时应寻找的关键标记，分布在不同步骤中。
4. 打开该次运行的 **Summary → Artifacts**，下载并解压产物。当前保留期为 **14 天**。Release 中的两个依赖包不含本次编译结果。
5. 在解压后的根目录检查 `BUILD_INFO.txt`，确认源码提交、运行编号和签名模式，再按清单核验两个镜像。对照同次运行日志，缺少独立摘要时记为待核验。

```text
PINNED_INPUTS_OK
FEEDS_LINKS_RESTORED 1826
DL_TOTAL 130 OK 130 MISSING 0 BAD 0
FACTORY_UBI_OK
SYSUPGRADE_TAR_OK
DIR_MODE_CHECK total 54 ok 54 bad 0
FIRMWARE_VERIFY_OK
```

```bash
# Linux，在解压后的根目录执行，两个镜像均应显示 OK
cat BUILD_INFO.txt
sha256sum -c FIRMWARE_SHA256SUMS
# 另行打印完整哈希，与对应运行日志比较
find . -type f \( -name '*-nand-factory.ubi' -o -name '*-nand-sysupgrade.bin' \) -exec sha256sum {} +
```

如果只看到编译成功却没有 `FIRMWARE_VERIFY_OK`，请先看校验步骤的首个错误。若已验证但没有可下载文件，再检查上传步骤、保留期限和访问权限。GitHub 操作参考 [手动触发工作流](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) 和 [下载工作流产物](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts)。

### 3. 签名与刷机边界

| 模式 | 处理方式 |
|---|---|
| `SIGNATURE_MODE=ephemeral-build-key` | 默认验证模式。产物不得直接刷机。拟发布版本移交维护方的本地签名主机，按项目流程核验载荷、正式签名并验证信任链 |
| `SIGNATURE_MODE=official-secret` | 现有工作流保留 `KEY_BUILD`、`KEY_BUILD_PUB`、`KEY_BUILD_UCERT` 接口及 `Remove injected signing keys` 清理步骤。常规云端复现无需配置。项目正式签名安排在维护方本地 |

- 正式发布前须核对最终包的 SHA256、板级标识、兼容版本、目标设备信任链和实际接收端升级脚本。临时密钥重编还可能改变 rootfs 内的信任材料，不能仅替换外层签名就判定可用。
- `sysupgrade.bin` 用于适配的系统升级流程。`factory.ubi` 用于匹配引导与分区布局的初装或恢复，两者不可互换。Web 包验签也不能证明 factory 适合某台设备。
- 在已确认兼容的环境中维护设备，先独立备份配置并确认恢复通道。遇到镜像检查失败或不允许保留配置时停止，不强制跳过，不拆包直写 MTD。
- 不把私钥、口令、Cookie、访问令牌、真实配置、用户备份、原始日志或固件镜像提交到 Git 仓库或 ChatGPT。反馈问题只提供脱敏首错、Run ID、提交号、文件大小、哈希、签名模式与校验结果。

### 4. 工作流最小改进建议

Run #6 已提供构建信息、双镜像校验清单和临时签名提示。以下是后续维护建议，部分检查仍需补强。优先放在现有步骤内，无需改变内核、无线参数或固件功能。

| 放置位置 | 最小改动 | 失败判据 |
|---|---|---|
| 检出后、编译前 | 用 .gitattributes 固定 shell、补丁及文本清单为 LF，保留 Makefile 的制表符。检查关键可执行文件的 Git 模式与工作区执行位，尤其是 source/files/sbin/sysupgrade 与直接调用的构建脚本 | CRLF 破坏解释器行、大小写冲突、执行位丢失时停止。不要递归 chmod |
| feeds 重建后 | 对清单逐项比较链接路径、readlink 值和最终目标。检查去重数为 1,826，目标在预期源码树内且可解析。核对 luci-base 的 Makefile | 遇到断链、重复项、普通文件占位或链接越界时停止。仅统计打印行数不足以证明恢复成功 |
| 覆盖层准备及打包后 | dirs.txt 要有 54 个唯一相对路径，拒绝越界及符号链接替代目录。源目录检查 0755，SquashFS 再检查 0755 与 0/0 | 任一路径缺失、权限或镜像属主错误时停止 |
| 依赖下载 | 分别锁定两个归档的 SHA256，先校验后解包，再按 dl.json 检查 130 个唯一文件。确认受限依赖的分发许可 | 任一归档或成员不符时停止，不以文件数凑齐代替内容核验 |
| 校验脚本回归 | 固定普通文件、符号链接、字符设备 `5,  1` 和不同空格的样例。加入缺失 console、设备号错误、目录 0700、损坏镜像等反例 | 正例必须通过，反例必须拒绝。明确检查 dev/console 类型和设备号 5:1 |
| 上传前及任务结束 | 将提交 SHA、Run ID、签名模式、双镜像长度与 SHA256、校验结果写入摘要。临时密钥产物显著标注禁止刷机。仅上传允许的文件，签名材料清理覆盖失败和取消路径 | 签名输入不完整、模式不明或校验失败时，不上传为验收通过的产物 |

### 5. 维护者待办

- [ ] 对照本次用户升级的原始包哈希与对应 Actions 记录，确认版本、签名和配置保留范围。
- [x] Run #6 已回填运行链接、源码提交、双镜像摘要与 Artifact 下载复核结果。
- [ ] 对 Run #6 与 R132 进行分层差异比对。完整 Web 包已确认字节不同，仍需定位载荷、权限、构建元数据、证书和签名各自的差异。
- [ ] 在 R132 上观察 24～48 小时日常负载，记录重启、内存、OOM、无线错误和采样缺口。
- [ ] 复测两频段扫描及信道分析。下次有实际升级需求时，比较升级前后 network、wireless、system、dhcp、firewall 五项配置，只记录匹配结果。
- [ ] R111 失联根因保留为未确认，依据新增证据再判断，不以重复刷写故障包验证。

更详细的排查过程见 [GITHUB_ACTIONS.md](GITHUB_ACTIONS.md)。维护本文时，请分别更新云端构建、镜像校验、正式签名和实机验证四项状态。
