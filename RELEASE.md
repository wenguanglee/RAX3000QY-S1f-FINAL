# RAX3000QY 源码定版与维护说明（R8-133 定版 / R8-134 更新）

工程目录：`/DATA/Downloads/RAX3000QY/RAX3000QY-FINAL`（0700，普通用户 `wdga`）
版本标记：`r20123-e1ea5628d4-s1f-r99`（`source/version`）

## 1. 固件角色与状态（严格区分证据等级）

| 角色 | 文件（.85 绝对路径） | 字节数 | SHA256 | 证据等级 / 状态 |
|---|---|---|---|---|
| R89 原版 S1f（基线） | `/DATA/Downloads/RAX3000QY/S1f_Web_R8_89/S1f-sysupgrade.bin` | 18156324 | `c61d42640d01cbe9b00962fc79bf6660d4fde47c0ec59d2af552bf455ffec30a` | 已验证：S1e→S1f Web 升级成功；S1f recovery factory 已实机验证 |
| R111 自主编译候选（故障样本） | `/DATA/Downloads/RAX3000QY/RAX3000QY-S1f/docs/r111/S1f-R111-candidate-sysupgrade.bin` | 18156332 | `d89350d44ec4b7166a8c90b746695a563fa75263e5af58c5df097f2108e7dcd3` | FAIL：Web 升级后重启失联；54 个目录 0700。**不得作为恢复包使用** |
| R117 S1f 恢复 factory | `/DATA/Downloads/RAX3000QY/R8_117_S1f_REVIEW/S1f-recovery-factory.ubi` | 19136512 | `37367afd8c84fa2e53b3f71a1a2c09d2e615632ec3fe59895f168af1abae5de2` | PASS：U-Boot 恢复刷入成功，当前设备运行基线 |
| R126 权限修复 review factory | `/DATA/Downloads/RAX3000QY/R8_126_PERMISSION_REVIEW/R126-perm0755-review-factory.ubi` | 19136512 | `d8643167f9452bbc065ed3d20387091788a9845d98c1b6cf8f32489ea83fd27f` | 离线验收通过；**未刷机** |
| R132 R126 Web 测试包 | `/DATA/Downloads/RAX3000QY/R8_132_R126_WEB/R126-perm0755-sysupgrade.bin` | 18156332 | `ee70eb49dbf5a7bb6f6d46b266f284748d9143c38485bad616d1d40131ba9087` | 构建与本地签名验签 PASS；**用户确认启动成功、空闲约 60 M**；R8-134 A 分支设备抽检 PASS |

证据等级划分（不可互相替代）：
- **用户确认启动**：R132 Web 升级后启动成功、空闲约 60 M（用户报告）；不自动等同于配置保留、扫描实测或长稳。
- **设备抽检（R8-134 A）**：仅一次有线只读连接 `.24`，固定 ED25519 指纹；七项文件 `/rom` 与运行层 SHA256 一致；54 项 `/rom` 目录 `0755`；UBI 三卷健康；双频接口与 NSS 两次快照（**间隔 60.09 s**，由 `R134_post.log` uptime `690.18→750.27 s` 计算；R8-134 报告误写约 620 s，此处勘误，保留历史）。两次快照不能证明整日稳定。
- **配置与扫描实测**：R132 上未做保留配置与 LuCI 扫描 UI 功能实测；历史 R90 为**临时绑定三脚本后命令行保留升级**（`/sbin/sysupgrade "$img"`），与 LuCI 勾选保留路径参数等价但并非 R132 实测。
- **长稳观察**：24～48 小时日常运行无异常仍未完成，待观察。
- **源码可重编译**：R8-134 C 分支曾因空间门槛（15.87 GiB < 17 GiB）在复制前停止；R8-135 以独立 bwrap tmpfs 承载 GCC 8.4 工具链中间目录完成一次从零离线编译（`BUILD_RC 0`、`CLEAN_BUILD_54_PASS_NO_FLASH`、`NEW_WORK_CLEANED`），实验镜像仅留在 `LAB_ONLY.txt` 记录，**不代表与 R132 字节相同、不得刷写或交付**。R111 失联原因未最终归因，R132/A 成功亦不能单独证明失联完全由目录权限造成。

## 2. 源码组成与依赖

- 独立源码树：`source/`（由原 `RAX3000QY-S1f/source` 拷贝并排除 `bin`、`build_dir`、`staging_dir`、`tmp`、`logs`、`log`、`dl`、`.ccache`、`tmpfs`、`build.log`、`version`、`.config.old`、`.git`、`.ssh`、`.gnupg`、`__pycache__`、`authorized_keys`、`sysupgrade.tgz` 及所有 `key-build*`/`secret-key*`/`id_rsa*`/`id_ed25519*`/`dropbear_*_host_key*`）。签名密钥不混入源码包。
- 离线依赖：`source/dl/` 130 个包（清单 `dl.json`，逐项 SHA256 已核）；`source/.config` SHA256 `5ed879ddfed90c7991ad6bf433b78ac007dd720e32e68c95a477b97afa9963a6`。
- 关键补丁与覆盖层（源工程已应用，不重复打补丁）：
  - `source/package/network/utils/iwinfo/patches/901-s1f-scan.patch`（SHA256 `5ed186ff7740655597ccbbbedc1e8e111ca4565c1565a416a274c8cb94aa91b7`）
  - `source/feeds/luci/modules/luci-mod-network/htdocs/luci-static/resources/view/network/wireless.js`（含 `getScanListFull` 与 `scanGeneration`；R132 扫描 UI 未实测）
  - `source/files/sbin/sysupgrade` SHA256 `4577878813345393ce6f4a3e221e97559973bf0c55da3f954032cfcec4f84c71`
  - `source/files/lib/upgrade/platform.sh` SHA256 `db7c9cdb6b6ffb4932fbcc56fd1b6c9f57e281d57f610148b292428daee15584`
  - `source/files/lib/upgrade/nand.sh` SHA256 `9292c0ea7cb76186ad74fd9457bea5d57ab03b221df80e73d1afb9aab2262bbe`
- 权限修复：`dirs.txt` 54 个目录在**源目录** `source/files/` 覆盖层显式创建并校正为 `0755`；**打包后** squashfs 内清单为 `drwxr-xr-x`、属主 `0/0`（R132 清单 2614 项，仅这 54 项目录模式变化）。两者分列，不混为一谈。
- 宿主包版本：`host.txt`（`dpkg-query -W` 输出，3588 行）；任务包 `README.md`、`audit.py`、`finalize.py`、`cold.py`、`dirs.txt`、`SHA256SUMS` 保留在 FINAL 根。
- 源码压缩包：`/DATA/Downloads/RAX3000QY/RAX3000QY-FINAL/source-offline.tar`，901539840 B，SHA256 `eb3691b9ac243545e8d8568d092db51564fe3d30cadf99ce3c1efbee22a7c6bf`（`SOURCE.sha256` 一致；R8-134 B/C 后复核未变）。

## 3. 固件格式与恢复

- Web sysupgrade 包：`sysupgrade-cmcc_rax3000q/` 内 `CONTROL` + `kernel`(FIT, 3476048 B, 28 LEB) + `root`(squashfs, 14667776 B, 116 LEB)，带 fwtool 元数据与 ucert/usign 签名层；仅原 S1f 项目签名用于已授权的一次性 R132 本地签名。
- 恢复固件：UBI factory `.ubi`（19136512 B，146 PEB，卷 `kernel 28 / rootfs 116 / rootfs_data 712` dynamic）经 U-Boot 恢复界面刷写；**不可**把 `.ubi` 或任务 ZIP 当作 LuCI 升级包。UBI 初始 `rootfs_data` 为 **9 LEB**，`712` 是 R117 现场扩展后的值，不是出厂默认值。
- 恢复办法：保留独立配置备份与 `R8_117_S1f_REVIEW/S1f-recovery-factory.ubi`；若 Web 升级失败，使用 U-Boot Web 恢复界面重刷 R117 恢复包，确认启动后再恢复配置。**失败的 R111 不作恢复包。**

## 4. 重编步骤（干净环境）

1. 新建 0700 目录，解开 `source-offline.tar`，将外部 `SOURCE.sha256` 与原归档复制到同目录。
2. 确认可用空间 ≥ 20 GiB（有界构建 `bounded.py` 门槛为复制前 ≥ 17 GiB、复制后 ≥ 16 GiB）、无并发编译/清理进程，执行 `sha256sum -c SOURCE.sha256 && tar -df source-offline.tar`。
3. 执行 `python3 -B -u finalize.py build`：在全新 `work` 副本用 bubblewrap `--unshare-net`（保留本地回环供 fakeroot）以普通用户 `make -j6` 编译，使用构建系统临时实验密钥、不接正式密钥；验收成功标志 `CLEAN_BUILD_54_PASS_NO_FLASH` 与 `NEW_WORK_CLEANED`。
4. 不再执行 `snapshot` 或 `cold`；新编译成功不证明与 R132 字节相同，也不得刷机。

## 5. 本轮状态与停止点（R8-134 → R8-135 续）

- R133 源码快照完成：`SOURCE_SNAPSHOT_OK`，`source-offline.tar` 与 `SOURCE.sha256` 逐项复核通过。
- R134 A 设备抽检：PASS（`READ_RC 0 COMPLETE True`，54 项目录 `0755`，UBI corrupted/upd_marker 全 0，无 OOM/直接回收，NSS4 special 包计数增长）。**采样间隔勘误**：`R134_post.log` 中 uptime 为 `690.18`、`750.27`，实际间隔 `60.09 s`（与 `sleep 60` 相符），R8-134 报告的“约 620 s”系误读，保留历史并以此为准。
- R134 B 冷归档：PASS。旧 `RAX3000QY-S1f/source/build_dir`（13 GiB）压缩为私有归档 `/DATA/Downloads/RAX3000QY/RAX3000QY-S1f/docs/r133-cold/build_dir.tar.gz`（3958834383 B，SHA256 `20fd08689ed802dc930c64af77f74057237205dcee0f728cdd9c3aaed054202a`），经 `gzip -t`、`sha256sum -c`、`tar -dzf` 全部通过后释放原目录；可用空间由 8063299584 B 增至 17033449472 B（约 15.87 GiB）。
- R134 C 独立编译（历史）：**未进入编译**。首错 `continue.py:29 RuntimeError: SPACE_HOLD: report df, no further removal`，复制前可用 17033445376 B（15.87 GiB），距 17 GiB 门槛差 1220066304 B（约 1.14 GiB）。`BUILD_RC` / `CLEAN_BUILD_54_PASS_NO_FLASH` / `NEW_WORK_CLEANED` 均为 NA；未删除任何额外文件。
- R135 独立干净编译：PASS。模式为 `RAM_TOOLCHAIN True`（仅把新 `work/build_dir/toolchain-arm_cortex-a7+neon-vfpv4_gcc-8.4.0_musl_eabi` 挂为 bwrap 临时 tmpfs，`-j4`，禁网，临时测试密钥）；`build.log` 时间 2026-12-23 15:34:10→16:11:00 JST（2210 s，`BUILD_RC 0`），`CLEAN_BUILD_54_PASS_NO_FLASH`、`NEW_WORK_CLEANED` 全部到达；`FINAL/verification/`、`actual.manifest.json`、`metrics.csv`、`compile.log.gz` 存在且 `work` 已清除；回到 FINAL 执行 `sha256sum -c SOURCE.sha256` 与 `tar -df source-offline.tar` 均 OK。实验镜像 FIT 3476056 B / root 14668800 B / LAB_IMAGE SHA256 `2ae8c682ee5b5290da0dd2fc0ede362640e5ad4870fce1d364795b5fa2551401`，仅作离线编译证明，不刷机、不交付。
- 后续：仅待日常运行 24～48 h 无异常及 R132 保留配置/扫描 UI 功能实测，由主对话作最终结案裁决；保持内核、NSS、无线驱动与内存参数冻结。
