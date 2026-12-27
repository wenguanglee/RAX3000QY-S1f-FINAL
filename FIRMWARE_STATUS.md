# FIRMWARE_STATUS｜固件版本状态台账

> 本台账由 Agent 依据 ChatGPT 任务书 R8_162A_Status.md（sha256 3d2b30a40bc5eff8679b99a85dc7a20b958f208b9ae774339c6d227a3dfdc2ae）建立。
> R160-B 刷入后设备失联，**禁止再次刷入**。R162-B 仅通过构建与静态检查，未验证启动，不得自动部署。

| 版本 | 状态 | 事实及限制 |
|---|---|---|
| R141-Plus | BASELINE_REFERENCE | 运行机脚本与该家族相符，未证实归档镜像与原机逐字节一致。WireGuard 驱动缺失，保留原始材料 |
| R150-B、R152-B | UPGRADE_REJECTED | 旧接收端拒绝升级，不能归为写入后启动失败 |
| R156-A/B | UNVERIFIED_HOLD | 构建成功，未实机验证 |
| R160-A | UNVERIFIED_HOLD | 未实机验证 |
| R160-B / R161 事故 | CRITICAL_FAILURE_DO_NOT_FLASH | 升级开始后持续失联，写入完成、启动阶段和配置恢复未知。禁止再次刷入，不得作为恢复包 |
| R162-B | OFFLINE_VERIFIED_HOLD | Run 52082947203，提交 19caff1b845b5d70b6f5b58bc6d76f55f1898f12。模块打包通过，实机启动、握手、保留配置与设备信任未验证 |

## 按完整 SHA256 标记，禁止仅按通用文件名判定

- R160-B Sysupgrade **禁用** `7c8aa14f4798765e48c55b0d781e31be531f12a0ed016b6548afde6cfe7ef780`
- R160-B Factory 隔离，未实测 `c83d78cefdd5400c938a1fefe3d2e8c4810c2e6a3481218b9686cedb10d06c0b`
- R162-B Sysupgrade 暂停 `4a2d2d7a7d9af8de0097d84b29f54106113c849abfe2377d83de8817c796d611`
- R162-B Factory 暂停 `1876cb1f8f833c3b9e0310db776c0a5f7952e4487c3a289cddec56827dbfc9f5`

## 参考索引

- R162-B 构建：Run 52082947203（workflow build-plus.yml，分支 r162-r141plus-wg，基线 2ac015d8cfedc5335d39381f2cbc4d4d514a8544）
- R160-B 构建：Run 52057653784（分支 r160-ubi-keep-ab，基线 63bdfd3fc3b06b80fefdd0b52de0dfff1bbf1a44）
- 台账更新须与 ChatGPT 裁决一致；本分支仅承载文档，不承载固件代码变更。
