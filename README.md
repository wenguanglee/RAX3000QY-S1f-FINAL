# RAX3000QY-S1f-FINAL

面向中国移动 CMCC RAX3000QY 的 ImmortalWrt S1f 固件维护工程。目标是在 256 MiB 内存设备上保留 NSS 加速、双频 Wi-Fi、无线扫描、信道分析和可保留配置的 Web 升级路径，并提供一套可复核的构建流程。

[运行 GitHub Actions](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/actions/workflows/build-firmware.yml) · [依赖归档](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/releases/tag/dl-qsdk-10) · [工作流源码](.github/workflows/build-firmware.yml) · [构建记录](GITHUB_ACTIONS.md)

> **下载前请注意**　默认 Actions 使用临时构建密钥。即使编译和结构校验全部通过，下载的镜像仍只用于验证，不可直接刷机。R132 是已经在目标机启动的本地签名版本。后续构建不会自动继承它的实机验证结果。

## 一、结论摘要

### 支持范围

| 项目 | 当前基线 |
|---|---|
| 源码与分支 | S1f FINAL，默认分支 `main` |
| 内核与目标 | Linux 5.4.164，`ipq50xx/arm`，32 位 ARM |
| 硬件 | IPQ5018 + QCN6122，256 MiB RAM，NAND / UBI |
| 板级标识 | 系统报告 `cmcc,rax3000q`，构建标识 `cmcc_rax3000q` |
| 镜像 | `*-nand-factory.ubi` 与 `*-nand-sysupgrade.bin` |

本项目中的 QY 样机报告为 RAX3000Q。其他批次应先核对板型、引导、分区表与 UBI 布局。相同 SoC 或相似商品名不能证明可直接刷写。

### 当前进度

验收记录截至 R8-137（2026-12-23）。下表分别记录实机、离线重编和云端流水线的结果。

| 环节 | 已验证结果 | 适用范围 |
|---|---|---|
| R132 实机与 R134 抽检 | 用户通过 Web 升级后启动成功。7 个关键文件在 ROM 与运行层均匹配，54 个目标目录均为 0755 | 仅对应下列 R132 哈希 |
| R135 本地离线重编 | 使用临时测试密钥，从干净源码副本构建成功，出现 `CLEAN_BUILD_54_PASS_NO_FLASH` | 源码可重编，实验镜像未刷机 |
| Actions Run #5 | 编译步骤成功，已生成 factory 和 sysupgrade，后续校验器误报字符设备缺失 | 该次运行未通过全部验收 |
| [Actions Run #6](https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/actions/runs/51315252712) | **通过**。云端编译、双镜像结构校验、Artifact 上传与下载复核均成功 | 临时密钥构建，未正式签名、未实机刷写 |

**GitHub Actions 流水线验收通过。** Run #6 在同一次运行中完成了全部 12 个步骤，前五轮已知故障均未再阻断构建。下载复核确认两份镜像与本次构建记录一致。Run #6 的 Web 包与 R132 的完整 SHA256 不同，不能沿用 R132 的实机验收结论。

### 实机数据如何理解

- 用户观察到启动后界面空闲约 60 M。R134 两次只读快照中，`MemFree` 约 54.7 MiB，`MemAvailable` 约 48.8 MiB。两个字段含义不同。R135 根据 uptime 复核，采样间隔为 60.09 秒。
- 同一窗口内 NSS IPv4 special 收发计数各增加 1,117 包，说明 IPv4 加速路径有业务活动。该记录不代表所有流量均被加速。IPv6 加速与 5 GHz 双向业务还需要相应流量样本。
- 旧 S1f 已完成双频扫描、信道分析和保留配置升级路径验证。R132 尚需单独复测这些功能及 24～48 小时稳定性。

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

### 1. 运行 Actions 并下载结果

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

### 2. 签名与刷机边界

| 模式 | 处理方式 |
|---|---|
| `SIGNATURE_MODE=ephemeral-build-key` | 默认验证模式。产物不得直接刷机。拟发布版本移交维护方的 .85 本地主机，按项目流程核验载荷、正式签名并验证信任链 |
| `SIGNATURE_MODE=official-secret` | 现有工作流保留 `KEY_BUILD`、`KEY_BUILD_PUB`、`KEY_BUILD_UCERT` 接口及 `Remove injected signing keys` 清理步骤。常规云端复现无需配置。项目正式签名安排在 .85 本地 |

- 正式发布前须核对最终包的 SHA256、板级标识、兼容版本、目标设备信任链和实际接收端升级脚本。临时密钥重编还可能改变 rootfs 内的信任材料，不能仅替换外层签名就判定可用。
- `sysupgrade.bin` 用于适配的系统升级流程。`factory.ubi` 用于匹配引导与分区布局的初装或恢复，两者不可互换。Web 包验签也不能证明 factory 适合某台设备。
- 在已确认兼容的环境中维护设备，先独立备份配置并确认恢复通道。遇到镜像检查失败或不允许保留配置时停止，不强制跳过，不拆包直写 MTD。
- 不把私钥、口令、Cookie、访问令牌、真实配置、用户备份、原始日志或固件镜像提交到 Git 仓库或 ChatGPT。反馈问题只提供脱敏首错、Run ID、提交号、文件大小、哈希、签名模式与校验结果。

### 3. 工作流最小改进建议

Run #6 已提供构建信息、双镜像校验清单和临时签名提示。以下是后续维护建议，部分检查仍需补强。优先放在现有步骤内，无需改变内核、无线参数或固件功能。

| 放置位置 | 最小改动 | 失败判据 |
|---|---|---|
| 检出后、编译前 | 用 .gitattributes 固定 shell、补丁及文本清单为 LF，保留 Makefile 的制表符。检查关键可执行文件的 Git 模式与工作区执行位，尤其是 source/files/sbin/sysupgrade 与直接调用的构建脚本 | CRLF 破坏解释器行、大小写冲突、执行位丢失时停止。不要递归 chmod |
| feeds 重建后 | 对清单逐项比较链接路径、readlink 值和最终目标。检查去重数为 1,826，目标在预期源码树内且可解析。核对 luci-base 的 Makefile | 遇到断链、重复项、普通文件占位或链接越界时停止。仅统计打印行数不足以证明恢复成功 |
| 覆盖层准备及打包后 | dirs.txt 要有 54 个唯一相对路径，拒绝越界及符号链接替代目录。源目录检查 0755，SquashFS 再检查 0755 与 0/0 | 任一路径缺失、权限或镜像属主错误时停止 |
| 依赖下载 | 分别锁定两个归档的 SHA256，先校验后解包，再按 dl.json 检查 130 个唯一文件。确认受限依赖的分发许可 | 任一归档或成员不符时停止，不以文件数凑齐代替内容核验 |
| 校验脚本回归 | 固定普通文件、符号链接、字符设备 `5,  1` 和不同空格的样例。加入缺失 console、设备号错误、目录 0700、损坏镜像等反例 | 正例必须通过，反例必须拒绝。明确检查 dev/console 类型和设备号 5:1 |
| 上传前及任务结束 | 将提交 SHA、Run ID、签名模式、双镜像长度与 SHA256、校验结果写入摘要。临时密钥产物显著标注禁止刷机。仅上传允许的文件，签名材料清理覆盖失败和取消路径 | 签名输入不完整、模式不明或校验失败时，不上传为验收通过的产物 |

### 4. 维护者待办

- [x] Run #6 已回填运行链接、源码提交、双镜像摘要与 Artifact 下载复核结果。
- [ ] 对 Run #6 与 R132 进行分层差异比对。完整 Web 包已确认字节不同，仍需定位载荷、权限、构建元数据、证书和签名各自的差异。
- [ ] 在 R132 上观察 24～48 小时日常负载，记录重启、内存、OOM、无线错误和采样缺口。
- [ ] 复测两频段扫描及信道分析。下次有实际升级需求时，比较升级前后 network、wireless、system、dhcp、firewall 五项配置，只记录匹配结果。
- [ ] R111 失联根因保留为未确认，依据新增证据再判断，不以重复刷写故障包验证。

更详细的排查过程见 [GITHUB_ACTIONS.md](GITHUB_ACTIONS.md)。维护本文时，请分别更新云端构建、镜像校验、正式签名和实机验证四项状态。
