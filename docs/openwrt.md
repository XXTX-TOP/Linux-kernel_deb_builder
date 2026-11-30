# OpenWrt 固件构建与验证

在 Kernel Center 的 OpenWrt 页面选定发行版本、目标、设备型号、构建方式与软件包组合，复制命令后可以使用自己的 GitHub 登录身份发起构建。也可直接打开 [Actions 工作流](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/workflows/openwrt-build.yml)。官方 target、subtarget 与设备 profile 共同标识一个固件。Filogic 应选与实物硬件版本及闪存布局一致的 profile。

```bash
gh workflow run openwrt-build.yml --ref triple -f version=25.12.6 -f target=x86/64 -f device=generic -f mode=imagebuilder -f edition=engineer -f features=wireguard
```

| 方式 | 构建输入与结果 |
| --- | --- |
| catalog | 用固定 OpenWrt 构建公钥验证上游清单，再校验设备、内核 ABI、源码和 feeds 元数据。 |
| imagebuilder | 下载与 target 对应的官方工具归档，每次校验 SHA-256，用官方包管理器解析依赖并生成设备镜像。 |
| sdk | 用同版本同目标的 SDK 编译仓库中的只读板卡信息工具 `xxtx-platform`。25.12 产出 APK，24.10 产出 IPK。 |
| full | 校验上游签名的版本标签和构建修订的对应关系，按签名清单锁定 feeds，生成配置、预下载依赖并构建固件。 |

25.12.6 为当前主线基线，24.10.8 用于历史兼容。可用设备以该版本通过签名核验的 `profiles.json` 为准。工程版选入 iperf3、ethtool、mtr 和 tcpdump。Performance 启用软件流量卸载和 packet steering。选择 SQM 时需使用其他版本配置。添加软件包可能超出目标闪存，ImageBuilder 最终产物和退出状态决定能否交付。

运行工件 `openwrt-firmware` 包含固件、实际大小、文件摘要、上游签名和设备清单；`lab-report-openwrt` 提供阶段耗时。对 x86/64 和 ARM64 虚拟目标，实验室从生成的磁盘映像启动 QEMU，使用独立 LAN/WAN 命名空间验证 DHCP、DNS、NAT 转发及 TCP/UDP 吞吐。吞吐量受托管运行器与模拟设备影响。实体路由器的无线、交换芯片和救援分区需要对应板卡记录。固件构建工作流拥有只读权限，实验工件可从对应 Actions 运行下载。

发行依据见 [官方版本目录](https://downloads.openwrt.org/releases/)、[OpenWrt 发布标签](https://github.com/openwrt/openwrt/releases)、[上游签名公钥仓库](https://github.com/openwrt/keyring/tree/fbae29d730f81c892f52e0ff00fe867444aeeae6)。

## 固件签名与升级

通过完整 QEMU 网络检查的虚拟设备固件可在 **Publish verified OpenWrt firmware** 中按构建运行 ID 签发。发布任务核对来源工作流、默认分支、提交、GitHub 工件摘要、设备元数据、各镜像摘要与实测报告。固件签名步骤使用受保护的项目发布子钥。标签使用 `openwrt-v<版本>-r<原始构建ID>`，发布时显式设置 `--latest=false`。使用 [已签名固件索引](https://xxtx-top.github.io/Linux-kernel_deb_builder/api/v1/openwrt-releases.json) 查询已经对外提供的记录。尚无通过检查的发行时，索引为空。

SDK 产出的 `xxtx-platform` 提供板卡身份和升级工具，`luci-app-xxtx-upgrade` 在 LuCI 系统菜单提供入口。使用 `xxtx-upgrade platform` 查询本机，`xxtx-upgrade packages` 列出已安装软件，`xxtx-upgrade list` 查询发行。通用 x86/ARM 虚拟机可以运行 `xxtx-upgrade prepare TAG` 校验版本、发布签名、target、根文件系统、EFI 布局和磁盘镜像摘要，再运行系统自带的兼容检查并生成配置备份。将备份复制到另一台设备后，可执行工具显示的升级命令。硬件救援步骤取决于设备的分区方案，应保留厂商恢复手册与可用救援镜像。

重复请求默认查找已签发固件。版本、目标、设备、配置、完整功能集合、构建引擎、仓库配方和上游签名清单必须一致。查找过程重新验证签名升级清单和公开镜像的大小、摘要与下载地址，命中时返回原始发布及测试链接。如需重新解析软件包仓库或采集本轮性能数据，选择 `reuse=false`。

## 原生软件源

**Publish verified OpenWrt package feed** 接受默认分支上成功的 x86/64 SDK 运行编号。工作流重新验证 SDK 工件和上游签名，在对应发行版的官方根文件系统内用原生包管理器安装 CLI 及 LuCI，成功后签发版本独立的 Release。25.12 使用 APK 的签名索引 `packages.adb`，24.10 使用 opkg 的 `Packages.gz` 和 `Packages.sig`。Release 的 `feed.json` 保留 SDK 运行链接、目标、内核 ABI 和两个输入包的摘要。公开发布后，独立客户端从实际下载地址再安装一次。[软件源工作流](../.github/workflows/openwrt-feed.yml)

[软件源目录索引](https://xxtx-top.github.io/Linux-kernel_deb_builder/api/v1/openwrt-feeds.json) 的 `url` 相对于 Kernel Center 根目录。x86/64 的两个公开地址均已在对应版本的官方根文件系统中用匿名客户端完成安装。

| 发行版 | 软件源目录 | 原生客户端实测 |
| --- | --- | --- |
| OpenWrt 25.12.6 | [APK 目录及签名索引](https://xxtx-top.github.io/Linux-kernel_deb_builder/openwrt/feeds/openwrt-feed-v25.12.6-r46230553925/packages.adb) | [APK 更新及安装](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278334947) |
| OpenWrt 24.10.8 | [opkg 目录及索引](https://xxtx-top.github.io/Linux-kernel_deb_builder/openwrt/feeds/openwrt-feed-v24.10.8-r46232448788/Packages.gz) | [opkg 更新及安装](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278338067) |

每个固定版本的软件源有自己的原生公钥。先通过项目发布公钥验证 Release 的 `SHA256SUMS.sig`，再用该清单核对原生公钥。APK 客户端把核验后的 `xxtx-feed.pem` 放入 `/etc/apk/keys/`，在 `/etc/apk/repositories.d/99-xxtx.list` 写入对应 Pages 软件源目录下 `packages.adb` 的完整 URL。opkg 客户端用 `usign -F -p xxtx-feed.pub` 获取核验后公钥的标识，以该标识为文件名放入 `/etc/opkg/keys/`，在 `/etc/opkg/customfeeds.conf` 增加 `src/gz xxtx <Pages 软件源目录 URL>`。更新索引后安装 `luci-app-xxtx-upgrade`，包管理器会同时安装 `xxtx-platform` 及其依赖。

### Full 源码固件的内核模块 ABI

Full 渠道用同一签名发行版源码和目标架构生成固件。重新配置内核后，OpenWrt 内核包版本中的 vermagic 可能与官方二进制固件不同。正式验收从已核对摘要的候选 rootfs 直接取出 APK/opkg 安装数据库，检查内核包的版本、架构和每个声明了内核依赖的 kmod。QEMU 先引导官方镜像，再实际 sysupgrade，分别从前后两个系统读取已装 kernel 的完整版本。签名后的 upgrade.json 记录这两套 ABI、候选包身份以及 rootfs 摘要。索引的 mode 为 full，upstream_kmod_abi_matches 表明能否使用该官方内核 ABI 的模块。在两者不同时，只使用与此 Full 构建完全匹配的模块，禁止强制忽略包依赖。

### 工程版网络服务实测

已签名的 OpenWrt 25.12.6 x86/64 工程版在 QEMU 中实际启动。客体及经过它转发的 LAN 客户端分别访问了 HTTP 服务（1 秒）并向 syslog 接收端递交了各自的标记（3 秒）。FRRouting 对端在 9 秒内接收了来自客体 AS 64513 的测试前缀 `203.0.113.0/24`。这些时间是单次功能验证用时。该固件的 WireGuard 和 SQM 检查标为跳过。原始路由表、服务端回执、抓包和串口日志位于同一次运行的工件中。[工程版固件](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/releases/tag/openwrt-v25.12.6-r46282105856) · [网络实测](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46286481020)

### 25.12.6 Full 固件升级实测

从源码编译的 x86/64 固件已签名公开。QEMU 从官方同版镜像执行 sysupgrade，84.29 秒后从候选固件启动，启动 ID 已改变，升级前写入的随机配置仍可读。官方内核包 ABI 为 `6.12.112~b4125196ecec75391093e1e2edeba490-r1`，本次 Full 的 ABI 为 `6.12.112~d06fc8e744142971fdfa96b50c6d006f-r1`，扩展内核模块须使用 Full 对应的构建。首轮热重启超时，同一固件在独立运行中完成了上述检查。[原始构建](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276913002) · [首轮超时](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293196230) · [成功升级及签名](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46294292703) · [下载 Full](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/releases/tag/openwrt-v25.12.6-r46276913002)
