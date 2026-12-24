# RAX3000QY-S1f-FINAL

**给中国移动 RAX3000QY（IPQ5018 + QCN6122、256 MiB RAM）用户的 ImmortalWrt 固件工程。** 采用 QSDK 5.4.164、32 位 ARM，侧重小内存设备的日常可用性、NSS IPv4 加速、双频 AP 扫描和 Web 升级。提供源码、依赖清单、双镜像构建与验收流程。

[本地编译](#local-build) · [GitHub Actions](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/actions/workflows/build-firmware.yml) · [依赖归档](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/releases/tag/dl-qsdk-10) · [工作流](.github/workflows/build-firmware.yml) · [历史记录](GITHUB_ACTIONS.md)

## 选择构建方式

此分支为 R8-141 候选，完整构建与实机安装按实际运行结果验收。只在独立工作树编译，每次从干净检出开始。默认实验签名，勿直接刷写。

| Actions 入口 | 本地命令 | 内容 |
|---|---|---|
| A Base | `make base JOBS=4` | 保留 NSS、双频扫描和升级逻辑，七组选装根包不预装 |
| B Plus | `make plus JOBS=4` | A 加 WireGuard（含 luci-proto-wireguard）、PBR、SmartDNS 及 LuCI 和两项中文翻译 |
| C Select IPK | `make packages PICK_MQTT=true` | 空 Run ID 时独立编译，不能假定适配任何现有固件 |

A/B 的 with_pool 默认打开。选装组件会在同一构建中生成 IPK，选为 m 的根包不得出现在固件 manifest。开启会延长编译时间，可能改变内核 ABI。只要镜像时可关闭，或本地使用 `WITH_POOL=false make base`。不能把关闭时的镜像与开启时的 IPK 混用。

### 从对应固件取包

1. 保存 A/B 的固件、identity.json、companion.json 和单独的 S1f-pool 压缩包。Artifacts 保留 14 天。用 `sha256sum -c SHA256SUMS` 校验解压后的固件目录。
2. 在同一提交运行 C，source_run 填 A/B Actions URL 最后的数字。建议同时填 image_sha256，即实际 sysupgrade.bin 的 SHA256。选择七组中的一项或多项。指定 Run 时仅提取，过期、不同提交、缺包、ABI 不符都会停止，不自动改用独立编译。重跑只取最近一次成功且对应当前 attempt 的产物。
3. 本地也可在新检出根目录运行 `PICK_WIREGUARD=true IMAGE_SHA256=实际哈希 python3 scripts/r141.py select /绝对路径/已解压的包池`。先核对 catalog.json 摘要与 companion.json 中记录相同。输出在 r139-out。检查 packages.json 中已安装项、版本约束和冲突，另核对设备 `opkg status kernel` 的 Version 完整值。不得强装、批量覆盖或向其他系统混装 kmod。此工具未替代 opkg 的完整版本与冲突判定。
4. 同一编译出的固件仍可能与旧版本 ABI 不同。历史 R132、R138 没有对应包池。已有 WireGuard 驱动和命令行时，先检查是否只缺 LuCI 协议组件。

### 定制与校验

- 在 configs/base.extra 添加 A、B 共用普通应用，在 configs/plus.extra 添加仅 B 使用的应用。例如每行 `CONFIG_PACKAGE_nano=y`，需要本树提供对应包。m 仅编译，七组以外的 m 产物在本地 source/bin 下，不自动进入 C。内置组及翻译由 configs/r139.json 控制。请勿手改锁定的 source/.config 后运行配置版工作流。
- 下载锁沿用 130 项历史输入和 15 项扩展。新下载项须核对目标包 Makefile 的可信哈希，再补 configs/r139-extra.json、r139-extra-map.json 与 r141-download.json。普通 make download 仍走原有本地入口。不要关闭校验。
- A/B 默认 sign=false。本轮不使用正式密钥。启用前维护者必须另行配置受保护的 s1f-signing 环境、审批和 main 限制，避免把密钥放到不受保护的仓库级。选中签名但非 main 或密钥不全会失败。校验产物不等于设备已信任。
- 经典本地编译与依赖环境说明见 [R140 历史记录](docs/R140-history.md)。旧版运行记录和旧入口以历史参考为限。

## 硬件和既有实测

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
