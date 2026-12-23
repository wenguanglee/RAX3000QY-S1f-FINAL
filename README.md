# R8-133 · RAX3000QY 源码定版与构建清理

目标是形成一套独立可重编译工程。只在 .85 原普通账号执行。R132 为用户手动实机测试包，验签通过。是否已刷及实测结果必须以用户反馈为准。R132 成功前可以并行整理、验证源码，但不得归档删除原 build_dir。R132 失败也不得自动恢复或重刷。禁止访问路由器、联网、发布、使用正式项目签名密钥、批量清理旧任务。Agent 负责执行并完整报告，方案与版本裁决留给主对话。

## 1 先固化输入

在 /DATA/Downloads/RAX3000QY 下确认无编译、清理、编辑和上传任务，创建全新的 0700 私有目录 RAX3000QY-FINAL，解压到该目录，不得覆盖同名工程。以下命令均在此目录以 Bash 运行。

    set -eo pipefail
    umask 077
    sha256sum -c SHA256SUMS
    df -B1 .
    python3 -B finalize.py snapshot 2>&1 | tee snapshot.log
    sha256sum -c SOURCE.sha256

本轮锁定 S1f 5.4.164、ipq50xx/arm、现有 feeds、130 个 dl 依赖、.config、版本、901 扫描补丁、LuCI 控制和升级三脚本。源工程已经应用补丁，不要再打一次。复制时保留目录和链接，不从其他设备回收配置。仅在新树 files/ 覆盖层显式创建或校正 dirs.txt 的 54 个目录为 0755。R125 只确认其中 4 个直接来自覆盖层，其他路径通过最终镜像反查。源码包包含新树和构建脚本，宿主包版本留在 host.txt。旧树签名资料、构建目录及固件分离，不分发源码包或归档。不要执行 feeds update、make clean、git clean 或重置旧树。

## 2 空间与清理

空间够 20 GiB 时跳过此节直接构建。若不足且用户已明确 R132 实机成功，确认原 source/build_dir 只含可再生中间件、无手工唯一修改、无进程使用、无外部依赖、无其他用户写入，才可执行一次：

    python3 -B cold.py 2>&1 | tee cold.log
    df -B1 .

该脚本仅将旧 RAX3000QY-S1f/source/build_dir 压缩到旧工程 docs/r133-cold，gzip、SHA256、tar 逐项对账通过后释放原 build_dir。旧树此后只作档案，不应原地增量构建。恢复时在旧 source 下确认 build_dir 不存在，先在 ../docs/r133-cold 做 sha256sum -c SHA256SUMS，再从旧 source 执行 tar -xzf ../docs/r133-cold/build_dir.tar.gz。若实机未反馈、空间仍不足、目录有疑问或校验不通过，保留已完成快照并报告缺口，禁止扩大范围。

永久保留旧源码、staging_dir、dl、配置、补丁、签名资料、R100 快照、R111 故障样本、R117 恢复包、R126 factory、R132 Web 包、S1e/S1f、原始报告、5.15.150、ImmortalWrt ARM64 关键构建和引导恢复资料。不要按通配符清理。

## 3 独立构建验收

    python3 -B -u finalize.py build 2>&1 | tee rebuild.log
    df -B1 .

只在全新 work 副本用 bubblewrap 独立网络空间编译，普通用户 make -j6，保留本地回环供 fakeroot 使用。使用构建系统新生成的临时实验密钥，不接入正式密钥。禁止将本次编译包刷入设备。检查退出码、所有目录权限、升级脚本、无线扫描标识、NSS 和 ath11k 模块。验收成功标志 CLEAN_BUILD_54_PASS_NO_FLASH 和 NEW_WORK_CLEANED。只在成功后清除本轮临时工作副本，保留完整干净源码、归档、manifest、编译日志、指标及校验结果。失败保留工作副本，不自动重编。若干净编译通过后用户已确认 R132 成功且第 2 节尚未做，可按第 2 节边界执行一次旧 build_dir 冷归档。以后重编在新 0700 目录解开已验证 source-offline.tar，复制外部 SOURCE.sha256 和原归档至同目录，直接执行第 3 节，勿再次执行 snapshot 或 cold。新编译成功不证明与 R132 字节相同。

## 4 交付

在 FINAL 根写 RELEASE.md 和 R8_133_return.md，记录 R89/S1f、R111、R117、R126、R132 的角色、实际哈希、当前用户反馈与未验证项，另列补丁文件位置、配置、依赖、源码权限修复、宿主版本、重编步骤、固件格式和恢复办法。记录源码压缩包路径及 SHA256，编译 RC、关键检查、前后 df、释放量、保留项与停止点。不要带口令、密钥或真实配置。R132 实机和新树构建分别标 PASS、FAIL 或 PENDING，不能互相替代。仅回传 R8_133_return.md。不为追求字节一致额外修改或签署任何固件。
