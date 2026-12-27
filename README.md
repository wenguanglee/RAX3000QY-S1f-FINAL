# RAX3000QY-S1f-FINAL

> ⚠️ **禁刷警告（2026-12-27）**：R160-B 固件刷入后设备持续失联（R161 事故），**禁止再次刷入**。
> 完整固件版本状态台账见 [FIRMWARE_STATUS.md](FIRMWARE_STATUS.md)。R162-B 仅离线验收通过，未实机验证，禁止自动部署。


## 1. 项目简介

面向中国移动 RAX3000QY（IPQ5018 + QCN6122、256 MiB RAM）的 ImmortalWrt 固件工程，采用固定 QSDK 5.4.164、32 位 ARM 工具链。项目提供三套 GitHub Actions 入口：A 精简基础版、B 增强版（WireGuard / PBR / SmartDNS）、C 独立 IPK 软件包；A/B 同一次构建还会输出与自身固件 ABI 匹配的配套 IPK 包池。所有默认云端构建均使用临时签名密钥，仅作实验与验证，不能直接刷机。

[本地编译](#local-build) · [GitHub Actions](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/actions/workflows/build-firmware.yml) · [离线依赖归档](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/releases/tag/dl-qsdk-10) · [历史记录](docs/R140-history.md)

## 2. 支持的设备与 U-Boot

> **先核对设备和镜像。** 本项目的 QY 样机在系统中报告为 `cmcc,rax3000q`，使用 NWRT U-Boot 与对应 MIBIB，NAND 的 `rootfs` 分区为 110 MiB（0x06e00000）。不同批次、原厂引导、其他分区布局或相同芯片的其他机型没有得到通用兼容验证。不要只凭型号相似刷入。

首次测试建议用有线连接的备用机，并事先确认恢复方式、另存配置备份。不要强制绕过板型或签名校验。

## 3. NSS 加速与内存优化成果（历史实机数据）

以下为 **R132 历史实机样本**，与本次 R8-141 云端编译验证分开描述，不代表当前候选镜像的实机测量结果：

| 项目 | 历史实测 | 范围与限制 |
|---|---|---|
| 内存余量 | 旧 5.15.150 方案 Linux 管理总量约 166.62 MiB，本方案约 **180.13 MiB**（多约 13.5 MiB）；R132 启动约 12 分钟时空闲约 **54.7 MiB**、可用约 **48.8 MiB** | 短时读数不能当作长期最低值，不能把系统差异全部算成某一项补丁的收益；当前版本内存收益需重新实机测量 |
| NSS / ECM 加速 | 集成 qca-nss-drv、qca-nss-dp、ECM、QCA SSDK；R132 自然业务窗口内 NSS IPv4 special 收发各增加 **1,117 包**，hash hits 增加 **1,141** | 观察到 IPv4 加速路径工作；未测峰值吞吐、全部流量卸载比例或 IPv6 加速效果 |

## 4. Wi-Fi 扫描、信道分析与 Web 升级修复（历史实机数据）

| 功能 | 实现与实测 | 仍需注意 |
|---|---|---|
| **Wi-Fi 扫描** | 修复 AP 模式下先报 Scan failed、重试卡在“正在启动无线扫描”的问题：iwinfo 触发扫描时使用 AP 标志，LuCI 管理扫描代次及过期回调 | 旧 S1f 的 2.4/5 GHz 分别返回 36/74 条网络，约 4 秒；R132 包含修复，仍待本版双频 UI 复测 |
| **信道分析** | 旧 S1f 两个频段的 LuCI 信道分析均能显示并结束，分别观察到 55/83 行 | 数量依赖周边环境，未承诺扫描对在线业务完全无扰动 |
| **Web 升级与保留配置** | 适配板级检查、NAND/UBI 和配置备份流程。S1e 经适配脚本升至 S1f 后，network、wireless、system、dhcp、firewall 五项比对一致；R132 经 Web 升级启动成功 | 老接收端可能拒绝镜像或禁止保留配置；每次升级前另存备份，不能把某次启动成功等同于配置完整保留 |
| **目录权限与镜像检查** | 固化 54 项目录权限为 0755，打包后再核对；R132 在实机 ROM 中通过 54/54，Actions 检查 factory UBI、sysupgrade 归档与关键文件 | 历史 R111 通过上传检查后重启失联，已停用。没有足够证据把原因完全归于权限 |

## 5. A / B / C 三个工作流选择表

| 入口 | 本地命令 | 内容与产物 |
|---|---|---|
| [A 基础版](.github/workflows/build-firmware.yml) | `make base JOBS=4` | 保留 NSS、双频扫描和升级逻辑，七组选装根包不预装；输出 factory/sysupgrade、manifest、identity.json、companion.json 与配套 IPK 包池 |
| [B 增强版](.github/workflows/build-plus.yml) | `make plus JOBS=4` | A 加 WireGuard（含 `luci-proto-wireguard`）、PBR、SmartDNS 及 LuCI 和两项中文翻译，九项均为 `y`；同样输出自身配套包池 |
| [C 独立软件包](.github/workflows/build-packages.yml) | `make packages PICK_MQTT=true` | 七组复选框选 `m`；填 `source_run`（配合 `image_sha256`）从对应 A/B 构建提取 ABI 匹配的 IPK；不填 Run ID 时独立编译，不能假定适配任何现有固件 |

A/B 的 `with_pool` 默认开启，选装根包以 `m` 参与同一构建、不进入固件 manifest。关闭可用 `WITH_POOL=false make base`，但**不能把关闭时的镜像与开启时的 IPK 混用**。Python/MQTT/FRP 等参与编译会增加构建耗时与包池体积，不构成运行内存收益。

## 6. GitHub Actions 编译方法

1. 在 Actions 页面选 `A - Base firmware`、`B - WireGuard PBR SmartDNS` 或 `C - Select IPK packages`，点 **Run workflow**，选择分支后启动。三者均为 `workflow_dispatch`、`ubuntu-22.04`、超时 180 分钟。
2. A/B 默认 `sign=false`，使用临时构建密钥（`SIGNATURE_MODE=ephemeral-build-key`、`LAB_ONLY=1`），**不能直接通过设备 `validate_firmware_image` 校验**，须由维护方本地正式重签后才能作为正式升级包。现有工作流保留 `KEY_BUILD`、`KEY_BUILD_PUB`、`KEY_BUILD_UCERT` 可选接口与结束清除步骤；仅在受保护且获授权的环境启用。
3. 在 Summary → Artifacts 下载并解压，先执行 `sha256sum -c SHA256SUMS`，再核对 `BUILD_INFO.txt`、`identity.json` 与 manifest。Artifact 默认保留 **14 天**，长期归档需维护方另行发布。
4. 工作流允许通过可选 Secrets `DL_BUNDLE_URL`、`DL_BUNDLE_TOKEN` 指定替代下载来源，替代来源仍须通过逐成员 SHA256 校验；不要把凭据放进仓库、命令行示例或日志。

### R8-141 五次云端成功记录（同一提交 `2ac015d8`）

| 组 | Run ID | 结果 | 关键核验 |
|---|---|---|---|
| A 基础版 | `51608002708` | Success | ABI `5.4-qsdk-11.5.0.5-1-397cf4f9e6be67f201e3322d41d5706b`；factory 14,811,136 B，sysupgrade 13,988,652 B |
| B 增强版 | `51617952564` | Success | **与 A 同一 ABI**；factory 15,335,424 B，sysupgrade 14,408,492 B；manifest 相对 A +25 / −0 包 |
| C 配套 WireGuard | `51629411715` | Success | 从 A Run `51608002708` 包池提取 3 项根包，逐 IPK SHA256 一致 |
| C 配套全选 | `51629559222` | Success | 从 A Run 包池提取 11 项根包，逐 IPK SHA256 一致 |
| C 独立 MQTT | `51629716680` | Success | 仅 `mosquitto-client-ssl`，无 Python；独立编译的 ABI 与 A/B 不同 |

## 7. Local build（本地编译）

推荐使用 Ubuntu 22.04 x86_64、普通用户、区分大小写且路径不含空格的目录，预留 25 GiB 以上空间。完整 apt 依赖清单见 [R140 历史记录](docs/R140-history.md)。

```bash
git clone --branch main https://github.com/wenguanglee/RAX3000QY-S1f-FINAL.git
cd RAX3000QY-S1f-FINAL
make check
make base JOBS=4          # 或 make plus JOBS=4
# 仅编译独立软件包（示例）
make packages PICK_MQTT=true
# 经典完整入口
make setup
make download -j8
make -j4
make verify
```

`make setup` 重建 54 个目录与 1,826 条 feeds 链接，不覆盖个人 `.config`。`make download` 预取历史 130 项并下载当前配置依赖。`scripts/r139-host.sh` 仅供 GitHub 托管 runner 使用，拒绝在普通主机或 self-hosted 上执行系统卸载。不要运行 `feeds update -a`、不要重复打补丁，也不要提交私钥、真实配置、备份或固件镜像。

## 8. 如何增加自定义软件包

- A、B 共用的普通应用写入 `configs/base.extra`，仅 B 使用的写入 `configs/plus.extra`，每行一条 `CONFIG_PACKAGE_名称=y`（例如 `CONFIG_PACKAGE_nano=y`），且目标包须已在本树内。
- 七组内置选装清单仍在 `configs/r139.json`；内置组及翻译由该清单控制，不通过 `.extra` 重复声明。
- 新增需要外部源码的包时，必须核对目标包 Makefile 的官方 `PKG_HASH`，并同步补齐 `configs/r139-extra.json`、`configs/r139-extra-map.json` 与 `configs/r141-download.json`。下载锁包含历史 130 项与当前 15 项扩展输入，缺失、未锁定或哈希不符都会阻断构建；不要关闭校验。
- 不手改已锁定的 `source/.config` 后运行配置版工作流；自定义请走 `.extra` 或本地 checkout。

## 9. 如何提取对应固件的 IPK

1. 保存对应 A/B 构建的固件、`identity.json`、`companion.json` 和 `S1f-pool` 压缩包，并用 `sha256sum -c SHA256SUMS` 核验。Artifact 仅保留 14 天。
2. 在同一提交的 C 工作流填写 `source_run`（A/B Actions URL 最后数字），建议同时填 `image_sha256`（实际 sysupgrade.bin 的 SHA256），勾选所需组。指定 Run 时仅提取，过期、不同提交、缺包或 ABI 不符都会停止，不会静默退回独立编译。
3. 本地可在新检出根目录运行：
   ```bash
   PICK_WIREGUARD=true IMAGE_SHA256=实际哈希 python3 scripts/r141.py select /绝对路径/已解压的包池
   ```
   输出在 `r139-out`。检查 `packages.json` 中的已安装项、版本约束和冲突，并核对设备 `opkg status kernel` 的 Version 完整值。不得强制安装、批量覆盖基础系统库或向其他系统混装 kmod。

## 10. 已知问题及注意事项

- **实机安装待验证**：R8-141 的 A/B 镜像 ABI 相同且配套 IPK 哈希全部一致，但尚未在实机执行 Web 升级或 `opkg install` 验证；历史 R132、R138 没有对应包池，不承诺任意环境可直接安装。
- **Artifact 保存期限 14 天**：依赖旧 Run 的包池会过期，正式长期归档需维护方发布到 Release 或建立兼容 opkg 源。
- **提交 SHA 严格匹配**：当前 C 提取模式要求与源 A/B 构建同一提交；仅文档更新也可能阻断直接提取，本轮保留严格检查以避免影响已验证流程。
- **临时签名限制**：默认云端镜像为 `ephemeral-build-key`，不可直接刷机；正式升级请使用维护方正式签名的版本。
- **不同固件优先使用对应包池**：A、B 本次 ABI 相同，普通包依赖版本和冲突仍需按各自 `catalog.json`/`packages.json` 核对；独立编译的 C（如 Cmqtt）与 A/B 的 ABI 不同，不得混装 kmod。
- **旧固件补件**：已有 `kmod-wireguard` 与 `wireguard-tools` 但缺 `luci-proto-wireguard` 时，先核验驱动与内核 ABI、版本和依赖兼容，再只补 LuCI 组件，勿强装 kmod。
- **长期稳定性与 5 GHz / IPv6**：长期高负载、5 GHz 双向业务与 IPv6 加速仍缺样本；旧版 QSDK 固定 feeds 与工具链，未验证任意第三方插件兼容性。
- **反馈与隐私**：问题反馈只提供脱敏首错、Run ID、提交号、文件大小、哈希、签名模式与校验结果；不要提交私钥、口令、Cookie、真实配置、备份、原始日志或固件镜像本体。
