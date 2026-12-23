# RAX3000QY-S1f-FINAL · GitHub 上传说明

本仓库为 `/DATA/Downloads/RAX3000QY/RAX3000QY-FINAL` 定版工程的**可编译源码子集**，
由 R8-133 源码定版快照、R8-134 冷归档与设备只读抽检、R8-135 内存盘独立干净编译验证产生。

## 上传范围

- `source/`：S1f 5.4.164 OpenWrt 全树（含 `.config`、`patches/`、`files/` 覆盖层、`package/`、`target/`、`feeds/` 源码）
- `finalize.py`、`audit.py`、`cold.py`、`dirs.txt`、`dl.json`、`host.txt`、`SHA256SUMS`、`SOURCE.sha256`、`snapshot.log`
- `actual.manifest.json`、`compile.log.gz`、`metrics.csv`、`verification/`：R8-135 干净编译验证元数据
- `README.md`、`RELEASE.md`：原始任务书与最终交付说明

## 明确排除（隐私与体积边界）

- `source/dl/`（614 MiB 第三方下载包）与 `source/feeds/*.tmp` / `*.index` 临时索引
- `source-offline.tar`（860 MiB 完整离线归档）
- 签名私钥 `key-build`、任何示例/测试密钥与证书（上游 feeds 中的 `*.key` / `*.pem` / `*.p8` / `*.keys` 及 axTLS 测试目录、easy-rsa 示例目录）
- 设备真实配置、配置备份、Cookie、固件镜像（`.ubi` / `sysupgrade.bin`）、原始设备日志

`FILE_LIST.txt` 为本次上传的 21743 个文件清单（不含本说明文件）。

## 复现方法

1. 按 `dl.json` 中 130 个依赖的 URL 与 SHA256 准备 `source/dl/`（离线构建所需第三方下载包）。
2. 在 `source/` 下按 `README.md` 与 `RELEASE.md` 的隔离构建步骤编译（`finalize.py build` 依赖 `SOURCE.sha256` 对应的完整离线归档）。
3. `dirs.txt` 中 54 个目录在覆盖层显式设为 `0755`，属本工程关键权限修复。
4. R8-135 已在 `.85` 以独立临时 tmpfs 工具链、断网、临时实验密钥完成 `BUILD_RC 0` 与 `CLEAN_BUILD_54_PASS_NO_FLASH` 验证；重新编译所得镜像不保证与 R132 字节相同。

## 状态声明

- 本仓库仅包含代码与验证元数据，**不含任何可刷入设备的固件镜像或签名私钥**。
- R132 实机表现与未验证项见 `RELEASE.md`；设备长稳观察与保留配置/扫描 UI 功能实测不由本仓库替代。
