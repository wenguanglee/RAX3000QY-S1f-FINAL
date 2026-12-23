# GitHub Actions 固件构建说明（RAX3000QY S1f）

工作流：`.github/workflows/build-firmware.yml`（手动触发 `workflow_dispatch`），在 `ubuntu-22.04` 上用仓库内已锁定的 `source/` 源码直接编译，产出两个固件：

- `immortalwrt-ipq50xx-arm-cmcc_rax3000q-squashfs-nand-factory.ubi`（U-Boot 恢复用 UBI factory）
- `immortalwrt-ipq50xx-arm-cmcc_rax3000q-squashfs-nand-sysupgrade.bin`（LuCI Web 升级用 sysupgrade）

两者由 `source/target/linux/ipq50xx/image/Makefile` 的 `Device/UbiFit` 定义直接生成，`scripts/verify_firmware.py` 会校验 UBI 卷表（`kernel 28 / rootfs 116 / rootfs_data 9`，146 PEB）、sysupgrade tar 结构与 54 个目录 `0755` 权限，并生成 `FIRMWARE_SHA256SUMS` 与 `BUILD_INFO.txt`。

## 依赖前提（必须先看）

仓库按隐私与体积边界排除了 `source/dl/`（614 MiB / 130 个依赖）。`dl.json` 保存逐项 SHA256，但未保存下载 URL。其中公开源与两条已知 Dropbox 链接可覆盖大部分依赖，**以下 10 个 QSDK 私有/受限包没有可靠的公网下载地址**，未托管时 `scripts/verify_dl.py` 会明确列出缺失并终止构建：

- `ath-kernel-2021-02-22-b157d227.tar.xz`
- `ath11k-firmware-2.7.0.1.tar.xz`
- `linux-5.4-qsdk-11.5.0.5.tar.xz`（旧 Dropbox 链接版本与 `dl.json` 哈希可能不一致，需校验）
- `backports-20210222-5.4-qsdk-11.5.0.5.tar.xz`
- `qca-nss-clients-NHSS.QSDK.11.5.0.5.tar.xz`
- `qca-nss-dp-NHSS.QSDK.11.5.0.5.tar.xz`
- `qca-nss-drv-NHSS.QSDK.11.5.0.5.tar.xz`
- `qca-nss-ecm-NHSS.QSDK.11.5.0.5.1.tar.xz`
- `qca-nss-fw-12.0.r1.tar.xz`
- `qca-ssdk-NHSS.QSDK.11.5.0.5.tar.xz`

### 推荐做法：提供 DL_BUNDLE

在 `.85`（Ubuntu / Debian 系）上从已校验的离线依赖目录生成自包含依赖包（`dl.json` 为 JSON 格式的 SHA256 清单，可用 `scripts/verify_dl.py` 同款逻辑逐项复核）：

```bash
cd /DATA/Downloads/RAX3000QY/RAX3000QY-FINAL/source
tar -czf dl-bundle.tar.gz dl
sha256sum dl-bundle.tar.gz
```

将 `dl-bundle.tar.gz` 托管到你控制的下载地址（私有对象存储、私有仓库 Release 等），然后在GitHub 仓库 Settings → Secrets and variables → Actions 中设置：

- `DL_BUNDLE_URL`：该压缩包的直链
- `DL_BUNDLE_TOKEN`（可选）：Bearer 令牌；公开直链可留空

工作流会下载、解压并按 `dl.json` 逐项校验 130 个 SHA256，缺项或哈希不符即失败退出。

⚠️ **风险提醒**：QSDK 依赖包含厂商源码/固件，公开分发可能涉及许可约束；请优先使用私有存储，不要上传固件镜像、真实设备配置、签名私钥或原始设备日志。

## 签名策略

- **默认（未配置签名 Secrets）**：使用 OpenWrt 构建系统自动生成的临时实验密钥签名，`BUILD_INFO.txt` 中标记 `SIGNATURE_MODE=ephemeral-build-key`。此类固件**无法通过设备 `validate_firmware_image` 校验，不可直接刷机**；如需使用，应把产物下载到 `.85` 用正式项目签名流程重新签署并验签。
- **可选（配置三项 Secrets）**：`KEY_BUILD`、`KEY_BUILD_PUB`、`KEY_BUILD_UCERT`（均为 PEM 文本原文，非 base64）。三项齐备时工作流在编译期间临时注入并 `chmod 600 source/key-build`，结束时 `if: always()` 清理。

⚠️ **高风险提醒**：本仓库为**公开仓库**。将正式签名私钥存入 GitHub Actions Secrets 虽在静态加密存储，但在工作流运行期间会进入 Runner 内存与临时文件，且任何具有仓库写权限的人都可能修改工作流读取该密钥。更稳妥的方案是保持默认临时密钥，仅在 `.85` 本地用正式私钥签名；若确需注入，建议先将仓库转为私有并限制协作者权限。

## 触发与验证

1. GitHub 仓库 → Actions → `Build RAX3000QY S1f factory + sysupgrade` → `Run workflow`。
2. 关注 `Fetch offline dependencies` 步骤：应输出 `DL_TOTAL 130 OK 130 MISSING 0 BAD 0`。
3. 关注 `Verify factory UBI and sysupgrade artifacts` 步骤：应输出 `FACTORY_UBI_OK`、`SYSUPGRADE_TAR_OK`、`DIR_MODE_CHECK total 54 ok 54 bad 0`、`FIRMWARE_VERIFY_OK`。
4. 从本次 Run 的 Artifacts 下载 `RAX3000QY-S1f-firmware-<run_number>`，先核对 `FIRMWARE_SHA256SUMS`：
   ```bash
   sha256sum -c FIRMWARE_SHA256SUMS
   ```

构建成功**不等于**与 R132 字节一致、**不等于**已实机验证，也不替代 24～48 h 长稳观察与保留配置/扫描 UI 功能实测。

## 回滚

禁用或删除该自动化，只需移除新增文件并提交：

```bash
git rm .github/workflows/build-firmware.yml GITHUB_ACTIONS.md scripts/verify_dl.py scripts/verify_firmware.py
git commit -m "Remove GitHub Actions firmware build"
git push origin main
```

如曾配置 Secrets，在 Settings → Secrets and variables → Actions 中逐项删除 `DL_BUNDLE_URL`、`DL_BUNDLE_TOKEN`、`KEY_BUILD`、`KEY_BUILD_PUB`、`KEY_BUILD_UCERT`。历史工件可在 Actions Run 页面删除或等待 14 天自动过期；原有源码与 `RELEASE.md` 不受影响。
