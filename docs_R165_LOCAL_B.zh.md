# R8-165 本地构建 B 版说明（r165-local-b）

基线：dfde992a39e015ac33515a1c1038c0e4f8d28a59（R140-B）。本分支在其上叠加 WireGuard 集成必需部分（与 549e6024 的 WG 差异一致子集）。

## 入口到产物的调用顺序

1. `make setup`（根目录）→ `scripts/r138-prepare.py`：从内置钉扎 feeds（git 内 source/feeds @ openwrt-21.02）恢复 1,826 条 package/feeds 符号链接与 54 个 overlay 目录。全程无网络拉取。
2. `python3 scripts/r139.py apply plus` + `make -C source defconfig`：生成 Plus 配置（9 项功能包全 =y）。
3. `make -C source download` → `make -C source -jN`：完整固件编译。
4. 内核 prepare 时自动执行 `scripts/r150_wireguard.py integrate`（kmod-wireguard=y/m 触发）：将 wireguard-linux-compat-1.0.20220627（钉扎 SHA 362d4126…63c0）整合入内核树。
5. 产物：`source/bin/targets/ipq50xx/arm/` 下 factory.ubi / sysupgrade.bin / manifest。验收脚本：`make verify`（= `python3 scripts/verify_firmware.py`）。

## 基础包增减位置

- 功能选择源：`configs/r139.json`（plus 列表与 plus_extra）。
- 内核模块打包：`source/package/kernel/linux/modules/netsupport.mk`（kmod-wireguard/kmod-udptunnel4/kmod-udptunnel6 定义）。
- 下载锁：`configs/r139-extra.json` / `configs/r139-extra-map.json`（含 WG tarball 钉扎）。

## 三个功能的配置与验证

- WireGuard：LuCI 网络→接口→添加接口→协议选 WireGuard；命令行 `wg show`。模块 wireguard.ko + 依赖 udp_tunnel.ko/ip6_udp_tunnel.ko 随内核同次构建。
- PBR：LuCI→网络→策略路由（luci-app-pbr + pbr-iptables，iptables 体系未迁移 nftables）。
- SmartDNS：LuCI→服务→SmartDNS（smartdns + luci-app-smartdns + 中文翻译包）。

## 已知限制

- 内核 ABI 哈希 = 344212e2…（本分支生成 config 的确定性结果），与旧 R140-B 设备内核（397cf4f9…）不匹配——按设计无需匹配，内核与模块同次构建。
- 新镜像 rootfs 卷布局（factory kernel_leb 28 / rootfs_leb 81）不在旧接收端门禁（28/116/712）白名单内，刷入旧运行系统会被拒绝；不得宣称可直接升级。
- 运行测试与升级兼容性未实测（无适配硬件在线）；实机验证前不批准上线。
- 本分支未包含 r141.py/verify_firmware.py 的 WG 验证钩子（该基础设施属 R141 后提交）；验收以 verify_firmware.py 结构检查 + 模块 SHA 交叉核对为准。

