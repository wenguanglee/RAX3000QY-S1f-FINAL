# R8-165-12｜UBI 布局校验修正（实验分支）

## 变更范围
仅修改 `source/files/lib/upgrade/platform.sh` 中 `cmcc_rax3000q_layout_check()` 的布局白名单（原第 232 行），保留既有设备健康、几何、容量与镜像校验；不改动 WG、PBR、SmartDNS、DTS、内核配置或配置恢复逻辑。

原校验只接受参考布局 `28:116:712`。本变更为 CMCC RAX3000Q 增加两个精确卷组合：`28:87:741`（04 独立归档镜像推算，rootfs 87 LEB）与 `28:116:712`（参考实测），同时保持 `kernel_lebs=28`、`81 <= root_lebs <= 116`、可回收总量 856 块（28+87+741 = 28+116+712 = 856）与 `rootfs_data` 取剩余容量的模型。模型仅适用于本轮 81–116 目标镜像试验边界，不推广至其他板型，亦未证明推算卷表在实际设备出现。

## 可复现测试
`scripts/build12.py` 为原样保存的离线测试脚本，参数依次：原始 `platform.sh`、现场读数附件、归档 sysupgrade 镜像、该镜像 SHA256。脚本内置原始脚本与现场附件的 SHA256 校验，仅在全部 124 项用例通过且 shell 语法检查通过后输出 `candidate.sh` 与 `layout.diff`。

- 第一轮（基线归档 sysupgrade）：`TOTAL 124 FAIL 0`，`MODEL 28:87:741|28:116:712 TARGET 3477440 10976256 87 DATA 741`
- 第二轮（12 归档 sysupgrade）：`TOTAL 124 FAIL 0`，`MODEL 28:87:741|28:116:712 TARGET 3477440 10977280 87 DATA 741`
- 两轮 `candidate.sh` 逐字节一致，SHA256 `a17258bbc37b5a256923045ac2ee1586f6721057e65cb4b7dac059e5665abfea`；两次目标卷数均为 kernel 28 / rootfs 87 / rootfs_data 741，rootfs 仅增加 1024 字节，未跨块边界。

## 本地验证
- 增量 `make -j8` 退出码 0，未执行清理、未重建工具链、未重跑配置初始化。
- `scripts/verify_firmware.py` 返回 `FIRMWARE_VERIFY_OK`（kernel_leb 28 / rootfs_leb 87，54 项目录模式全通过）。
- factory 与 sysupgrade 解包出的 `lib/upgrade/platform.sh` 均与候选逐字节一致，未出现 STALE_OVERLAY。
- FIT 内核、解压内核、DTB、加载/入口地址、最终 `.config` 与 manifest 与基线完全一致。

## 未测与边界
未做实机启动、首次升级、网络可达性、保留配置、WG 握手与配置恢复；当前设备旧脚本仍会拒绝 28/87/741，未替换运行脚本、未刷机、未部署。静态检查不等于实机启动；本分支仅用于实验构建，不得直接作为可刷结论。
