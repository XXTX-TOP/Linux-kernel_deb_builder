# 工程验收记录 · 2026-11-29 至 2026-12-01

取数时间为北京时间 2026-12-01 16:35。表中流水线耗时从 Actions 开始到该次运行最后一次更新，包含任务间排队。展开任务明细可查看对应运行器实际执行耗时。失败的历史记录保留，修复后的验证另列。

早期 RPM 预发布任务使用 `tee` 记录日志时，Actions 可能显示通过，容器却已提前退出。新签发逐项核对带内核标识的完整安装、外部模块编译和卸载记录。公开 DNF 客户端运行使用独立工作流。

## 12 月 1 日晚间追加验收

这批测试使用同一个正式版本 `kernel-v7.3.7-r1138`。虚拟机项目均从安装盘引导。表内时间按行注明测量范围，原始报告保留运行内核或软件包的身份。

| 验收项目 | 实测结果 | 时间及证据 |
| --- | --- | --- |
| deepin 25、openKylin 2.0 已安装系统，amd64 | 两个系统都由原厂内核切换到 7.3.7，使用各自的部署机制恢复原厂内核，三次启动均读取了运行身份 | 含两套安装和回退的并行流水线 21 分 28 秒。[分阶段计时](guest-validation.md#已安装桌面系统的项目内核回退) |
| Proxmox VE 9.3.0，amd64 单节点 | 7.0.14-31-pve → 项目内核 → 7.0.14-31-pve。检查三个启动 ID、集群文件系统、服务及 HTTPS 接口 | 全程 5 分 58 秒，三次引导共 72 秒。[运行记录](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660987126) |
| Secure Boot，Debian 虚拟机 | amd64、arm64 的固件都报告 `SecureBoot=1`、`SetupMode=0`，UKI 由该次试验的证书签署 | 两种架构的镜像构建和验证分别为 98 和 104 秒。[固件和串口记录](boot-images.md) |
| Alpine 3.23，x86_64、aarch64 | 暂存源、固定源、滚动源各完成双架构安装、initramfs 生成、外部模块编译和卸载。签名固定版有 13 个附件 | 首个签名作业开始到最后一次安装完成 5 分 06 秒。独立供应链审计作业 52 秒。[发行与验证记录](alpine-feed.md) |
| RPM 与 Pacman 原生客户端 | 19 个 RPM 客户端和 1 个 Pacman 客户端通过。Red Hat 对应 UBI 10 用户空间 | 20 项并行总计 3 分 34 秒。[逐系统、逐架构的耗时](formats.md) |
| NixOS 系统代际，amd64 | 原厂 6.18.65 → 项目 7.3.7 → 原厂 6.18.65，回退后的系统闭包路径与首启相同 | 安装盘构建、切换与回退共 146 秒。[运行与串口](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46663304211/job/142698410811) |
| Fedora 44 bootc 已安装系统，amd64 | 原厂 7.3.6-200.fc44.x86_64 → 项目 7.3.7 → 原厂 7.3.6-200.fc44.x86_64，首次与末次部署镜像摘要一致 | 安装、切换与回退共 308 秒。[三次启动的串口与摘要](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46665108063/job/142704813029) |
| Python 工程质量 | 99 个维护中的 Python 文件，整体 6313/7738（81.58%），核心 200/210（95.24%），复杂度超过 10 的函数 0 个 | 默认分支完整工作流 87 秒。[逐文件覆盖率和复杂度附件](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46664598243) |

商业版统信 UOS、银河麒麟桌面和订阅版 RHEL 整机仍缺少对应产品的安装与引导记录。国产主板和实体路由器的适配结论需要注明实际机型与测试记录。仓库提供商业桌面只读采集器和社区硬件报告入口。[商业桌面验收](guest-validation.md#统信-uos-和银河麒麟的本地验收) · [硬件记录](hardware-report.md)

## 本次可验收结果

| 功能 | 开始时间（北京） | 流水线耗时 | 结果 |
| --- | --- | --- | --- |
| [稳定版 7.3.7 r1138 签名与发布](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559) | 12-01 04:49:14 | 27分52秒 | 通过 |
| [固定与滚动 APT 四客户端 r1138](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46515104168) | 12-01 05:17:10 | 3分54秒 | 通过 |
| [7.4-rc5 宿主工具 ABI 修复后的双架构编译与启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438302473) | 11-30 22:22:52 | 10分15秒 | 通过 |
| [6.12.120 LTS 双架构回归](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46446995846) | 11-30 23:09:19 | 7分48秒 | 通过 |
| [Linux 7.3.7 RISC-V 和 LoongArch 交叉编译及启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435111716) | 11-30 22:05:29 | 5分08秒 | 通过 |
| [deepin 25.3 安装更新与回退](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46445426284) | 11-30 23:01:11 | 16分37秒 | 通过 |
| [openKylin 2.0 SP2 精确部署回退](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46451909023) | 11-30 23:34:38 | 18分59秒 | 通过 |
| [ARM64 LLVM BOLT 同宿主 ABBA](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594300819) | 12-01 14:56:04 | 17分04秒 | 通过 |
| [r1138 双架构多格式构建、外部模块及卸载完整复验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601251242) | 12-01 15:47:20 | 20分09秒 | 通过 |
| [r1138 RPM/Pacman/TAR 完整证据门禁与签名发布](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46604229896) | 12-01 16:08:18 | 1分56秒 | 通过 |
| [r1138 已公开软件源的六个 DNF 与 Pacman 安装客户端](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46605410541) | 12-01 16:16:19 | 2分58秒 | 通过 |
| [r1138 六个公开客户端逐项生成实验室报告](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46606768059) | 12-01 16:25:17 | 7分17秒 | 通过 |
| [r1138 公开多格式签名清单、SBOM 与证明](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46604639733) | 12-01 16:11:07 | 1分16秒 | 通过 |

## 全部运行记录

| 功能 | 开始时间（北京） | 流水线耗时 | 结果 |
| --- | --- | --- | --- |
| [稳定内核编译、启动、签名和 APT](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804) | 11-29 00:27:52 | 95分43秒 | 通过 |
| [主线 RC 双架构 Clang 与 Minimal](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332) | 11-29 00:43:57 | 12分39秒 | 通过 |
| [已发布固定和滚动 APT 地址](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46173776400) | 11-29 02:03:37 | 1分29秒 | 通过 |
| [受控 QEMU 版本比较 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165716310) | 11-29 00:32:40 | 1分22秒 | 通过 |
| [受控 QEMU 版本比较 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165319209) | 11-29 00:28:17 | 0分50秒 | 通过 |
| [GCC / Clang 工具链与两种初始化方法](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307) | 11-29 11:33:29 | 2分27秒 | 通过 |
| [独立 KUnit UML](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220979396) | 11-29 11:34:28 | 2分21秒 | 通过 |
| [旧版头文件的发行版兼容基线](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220976090) | 11-29 11:34:25 | 2分21秒 | 失败 |
| [故障与恢复场景](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221480837) | 11-29 11:41:09 | 0分18秒 | 通过 |
| [双架构参数基准](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221445227) | 11-29 11:40:41 | 5分30秒 | 通过 |
| [Balanced 双架构及增量构建](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221483713) | 11-29 11:41:11 | 101分22秒 | 通过 |
| [GRUB 一次性启动与回退](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222185594) | 11-29 11:50:53 | 1分37秒 | 通过 |
| [独立运行器逐字节复现](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222956891) | 11-29 12:01:37 | 18分55秒 | 通过 |
| [L4 客户机与扩展分发测试](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222657885) | 11-29 11:57:38 | 17分30秒 | 通过 |
| [国产发行版 DEB 安装、DKMS 与卸载](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843) | 11-29 11:53:01 | 16分58秒 | 失败 |
| [LoongArch、RISC-V 交叉编译与启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222640355) | 11-29 11:57:22 | 12分47秒 | 失败 |
| [RPM / Pacman / TAR 构建与发行版安装](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686) | 11-29 12:05:50 | 30分31秒 | 通过 |
| [单独 RPM 仓库验收](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664) | 11-29 12:05:52 | 34分24秒 | 通过 |
| [Arch makepkg / pacman](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223286631) | 11-29 12:06:00 | 13分07秒 | 通过 |
| [OpenWrt x86/64 网络工程版](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223170042) | 11-29 12:04:32 | 9分39秒 | 失败 |
| [OpenWrt ARM64 虚拟化版](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223172882) | 11-29 12:04:34 | 10分25秒 | 失败 |
| [Redmi AX6000 stock 固件](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223175827) | 11-29 12:04:37 | 13分10秒 | 通过 |
| [OpenWrt SDK](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223179344) | 11-29 12:04:40 | 12分34秒 | 通过 |
| [OpenWrt 完整源码构建](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223183104) | 11-29 12:04:43 | 13分08秒 | 失败 |
| [国产 ISO · 厂商内核](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222381806) | 11-29 11:53:41 | 28分01秒 | 失败 |
| [国产 ISO · 项目内核](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222382229) | 11-29 11:53:42 | 72分10秒 | 失败 |
| [UKI / QCOW2 UEFI 启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229742916) | 11-29 13:34:36 | 2分31秒 | 通过 |
| [修复原生 ARM64 包名后的正式构建](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470) | 11-29 13:37:05 | 55分34秒 | 通过 |
| [国产发行版 · openKylin 2.0 双架构复验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275035338) | 11-29 22:50:27 | 16分06秒 | 通过 |
| [飞腾 ARM64 与 openKylin 原生安装](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230846638) | 11-29 13:50:15 | 22分33秒 | 通过 |
| [海光 AMD64 与 deepin 原生安装](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230847415) | 11-29 13:50:16 | 25分10秒 | 通过 |
| [龙芯独立交叉编译和 QEMU](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230228090) | 11-29 13:41:30 | 3分31秒 | 通过 |
| [签名 RPM/Pacman 仓库及 TAR 正式发布](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230719207) | 11-29 13:48:25 | 7分09秒 | 通过 |
| [公开 DNF 和 Pacman 原生客户端](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275031968) | 11-29 22:50:25 | 8分04秒 | 失败 |
| [r1093 固定与滚动公开 APT 客户端](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275042324) | 11-29 22:50:31 | 3分57秒 | 通过 |
| [OpenWrt SDK CLI 与 LuCI 双包](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230553925) | 11-29 13:46:03 | 5分58秒 | 通过 |
| [历史 OpenWrt 24.10.8 IPK](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232448788) | 11-29 14:12:33 | 12分36秒 | 通过 |
| [OpenWrt x86 13 项网络验证](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232084754) | 11-29 14:07:38 | 8分51秒 | 通过 |
| [OpenWrt ARM64 单独网络验证](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232089076) | 11-29 14:07:41 | 12分29秒 | 失败 |
| [官方固件升级为项目固件与配置保留](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275285356) | 11-29 22:53:10 | 3分15秒 | 失败 |
| [完整源码构建与固件提取](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229916301) | 11-29 13:36:59 | 52分47秒 | 失败 |
| [ImmortalWrt SDK 与固件](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232687966) | 11-29 14:15:48 | 17分50秒 | 失败 |
| [LLVM 覆盖率实测](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46231026457) | 11-29 13:52:51 | 11分29秒 | 通过 |
| [Sparse 与 Smatch 静态检查](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46231538053) | 11-29 14:00:26 | 4分00秒 | 通过 |
| [Alpine、Nix、Gentoo、Fedora bootc 八项安装](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46231223102) | 11-29 13:55:41 | 16分01秒 | 通过 |
| [NixOS kernelPackages 原生源码构建](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232093751) | 11-29 14:07:45 | 10分38秒 | 通过 |
| [XOLT 同版本 PGO 对照](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232369758) | 11-29 14:11:30 | 12分57秒 | 失败 |
| [XOLT 23.1.6 原生对照与镜像发布](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275027665) | 11-29 22:50:22 | 1分04秒 | 失败 |
| [XOLT T01 GCC 版本对照](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232439220) | 11-29 14:12:25 | 18分39秒 | 失败 |
| [XOLT T02 LLVM 版本对照](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232442241) | 11-29 14:12:27 | 25分39秒 | 失败 |
| [XOLT T07 ld.bfd 与 LLD](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232371054) | 11-29 14:11:31 | 26分15秒 | 失败 |
| [XOLT T08 GNU AS 与 LLVM IAS](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232445608) | 11-29 14:12:30 | 35分47秒 | 失败 |
| [XOLT T09–T16 与性能剖析](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46274831670) | 11-29 22:48:14 | 8分55秒 | 失败 |
| [XOLT OpenWrt 宿主镜像](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232727115) | 11-29 14:16:19 | 6分15秒 | 通过 |
| [XOLT RISC-V 和 LoongArch 宿主镜像](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275039211) | 11-29 22:50:29 | 6分52秒 | 通过 |
| [自建 GNU binutils 的回归及晋级](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275247416) | 11-29 22:52:45 | 3分06秒 | 失败 |
| [GCC 自举 PGO/LTO 候选](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275247574) | 11-29 22:52:45 | 190分45秒 | 失败 |
| [Clang PGO/ThinLTO/BOLT 候选](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275248030) | 11-29 22:52:45 | 33分07秒 | 失败 |
| [国产桌面真实 ISO · 厂商内核](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275484943) | 11-29 22:55:25 | 8分41秒 | 通过 |
| [国产桌面真实 ISO · 项目内核](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275488194) | 11-29 22:55:27 | 5分05秒 | 通过 |
| [国产桌面图形 · 第一次采样](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276582755) | 11-29 23:07:12 | 7分34秒 | 通过 |
| [国产桌面图形 · 第二次采样](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276586376) | 11-29 23:07:14 | 7分44秒 | 通过 |
| [国产桌面图形 · 第三次采样](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276589857) | 11-29 23:07:16 | 6分56秒 | 通过 |
| [国产桌面图形 · 第四次采样](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276593589) | 11-29 23:07:19 | 7分34秒 | 通过 |
| [公开签名 RPM 和 Pacman 六客户端](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275782216) | 11-29 22:58:53 | 8分28秒 | 通过 |
| [签名 APT Pages 镜像原生客户端](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276799373) | 11-29 23:09:29 | 5分31秒 | 通过 |
| [OpenWrt 虚拟客体升级 · x86](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276957202) | 11-29 23:11:04 | 6分44秒 | 通过 |
| [OpenWrt 虚拟客体升级 · ARM](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276539225) | 11-29 23:06:47 | 8分28秒 | 通过 |
| [OpenWrt 25.12 匿名 APK 安装](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278334947) | 11-29 23:25:27 | 6分36秒 | 通过 |
| [OpenWrt 24.10 匿名 opkg 安装](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278338067) | 11-29 23:25:29 | 6分39秒 | 通过 |
| [OpenWrt 完整源码和实际固件](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276913002) | 11-29 23:10:38 | 59分33秒 | 通过 |
| [ImmortalWrt 上游固件启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275435951) | 11-29 22:54:53 | 6分42秒 | 通过 |
| [XOLT 官方 LLVM 双架构 GHCR 实际发布](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275667029) | 11-29 22:57:30 | 19分26秒 | 通过 |
| [XOLT 常规构建入口双架构 Clang 23](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277306917) | 11-29 23:14:44 | 8分47秒 | 通过 |
| [XOLT 双架构三轮环境和性能采样](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275854263) | 11-29 22:59:45 | 14分12秒 | 通过 |
| [XOLT GCC Standard 候选复验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279239307) | 11-29 23:35:08 | 129分41秒 | 失败 |
| [XOLT GCC PGO 源码自举](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276642539) | 11-29 23:07:51 | 223分34秒 | 失败 |
| [受保护的 Binutils 2.47 工具链晋级](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277312361) | 11-29 23:14:47 | 99分34秒 | 通过 |
| [Clang ARM64 首轮训练到达作业时限](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279102045) | 11-29 23:33:40 | 355分03秒 | 取消 |
| [Generic amd64 压缩完整构建配对](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275698962) | 11-29 22:57:54 | 273分13秒 | 通过 |
| [XAO 原生 parallel、background 和 cache-mode](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279111158) | 11-29 23:33:46 | 3分53秒 | 通过 |
| [XAO 缓存只读盘点](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278827156) | 11-29 23:30:51 | 1分04秒 | 通过 |
| [XAO 7.3.4 双架构源码与对象预热](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278830855) | 11-29 23:30:54 | 13分43秒 | 通过 |
| [XAO 仓库事件入队](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277880579) | 11-29 23:20:41 | 0分36秒 | 通过 |
| [XAO 新稳定版本日检（手动验收）](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280525849) | 11-29 23:49:07 | 1分25秒 | 通过 |
| [XAO 等价事件第一次](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280529879) | 11-29 23:49:09 | 1分56秒 | 通过 |
| [XAO 等价事件合并](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280531201) | 11-29 23:49:10 | 2分20秒 | 通过 |
| [XAO 建立实时运行统计](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278128798) | 11-29 23:23:15 | 0分32秒 | 通过 |
| [XAO Doctor 在源提交登记 Checks](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278385897) | 11-29 23:26:02 | 2分14秒 | 通过 |
| [XAO 同宿主签名版本回归比较](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279016158) | 11-29 23:32:48 | 1分24秒 | 通过 |
| [XAO 原生服务与 OpenWrt HTTP 转发](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279490716) | 11-29 23:37:51 | 2分49秒 | 通过 |
| [XKDEV 补丁夹具门禁与离线编译](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280088663) | 11-29 23:44:23 | 1分18秒 | 通过 |
| [XAO 原始升级报告按摘要保留](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280690545) | 11-29 23:50:53 | 0分32秒 | 通过 |
| [双架构实际产物、配置与来源绑定](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278799449) | 11-29 23:30:35 | 12分32秒 | 通过 |
| [正式版 r1111 不可变发布](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871) | 11-29 23:06:51 | 39分56秒 | 通过 |
| [r1111 固定和滚动 APT 外部验证](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280316309) | 11-29 23:46:49 | 4分37秒 | 通过 |
| [正式版 r1115 签名与分发](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904) | 11-29 23:20:11 | 31分23秒 | 通过 |
| [r1115 固定和滚动 APT 外部验证](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280755370) | 11-29 23:51:37 | 4分22秒 | 通过 |
| [XKTRUST DEB 双格式 SBOM](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278906903) | 11-29 23:31:40 | 2分41秒 | 通过 |
| [XKTRUST ARM 固件双格式 SBOM](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278906954) | 11-29 23:31:40 | 2分17秒 | 通过 |
| [XKTRUST 跨格式发布双 SBOM](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278907022) | 11-29 23:31:40 | 3分56秒 | 通过 |
| [XKTRUST IPK 双格式 SBOM](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278907934) | 11-29 23:31:41 | 3分36秒 | 通过 |
| [XKTRUST APK 双格式 SBOM](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279457109) | 11-29 23:37:28 | 4分07秒 | 通过 |
| [XKTRUST x86 固件 SBOM](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279457874) | 11-29 23:37:29 | 4分38秒 | 通过 |
| [XKTRUST 原生 GCC amd64 镜像 SBOM](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279214466) | 11-29 23:34:53 | 4分25秒 | 通过 |
| [XKTRUST 原生 Clang arm64 镜像 SBOM](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280849197) | 11-29 23:52:38 | 1分41秒 | 通过 |
| [XKTRUST SARIF 安全中心与规则](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278907131) | 11-29 23:31:40 | 1分16秒 | 通过 |
| [XKTRUST 发布证明自动查漏](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46281059076) | 11-29 23:54:59 | 3分04秒 | 通过 |
| [OpenWrt 工程版加入 FRRouting 后构建](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46282105856) | 11-30 00:06:14 | 4分38秒 | 通过 |
| [OpenWrt 工程版签名分发](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46282627388) | 11-30 00:11:49 | 2分55秒 | 通过 |
| [OpenWrt 工程版 QEMU HTTP、syslog 与 BGP 路由](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46286481020) | 11-30 00:53:04 | 1分58秒 | 通过 |
| [XAO 自动稳定版 r1125 双架构编译及签名发布](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961) | 11-30 00:27:30 | 28分36秒 | 通过 |
| [r1125 固定与滚动 APT 匿名双架构安装](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46288708861) | 11-30 01:16:53 | 4分30秒 | 通过 |
| [XAO 原生缓存和 QMP HTTP 传输](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46281174194) | 11-29 23:56:15 | 2分06秒 | 通过 |
| [XAO 跨两次尝试验证两个原生架构的 ZIP 摘要](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46283780114) | 11-30 00:36:01 | 0分27秒 | 通过 |
| [XAO 自动恢复回执与运行分析导出](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46286585528) | 11-30 00:54:14 | 0分26秒 | 通过 |
| [XAO 直接从签名标签分派七组国产发行版测试](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291831884) | 11-30 01:50:27 | 0分28秒 | 通过 |
| [r1125 七组国产发行版矩阵](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291858885) | 11-30 01:50:44 | 5分18秒 | 通过 |
| [XAO 指定原始升级报告按摘要保留](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291855012) | 11-30 01:50:41 | 0分25秒 | 通过 |
| [XAO 对范围外网络工件仅记入到期清单](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291858445) | 11-30 01:50:43 | 0分10秒 | 通过 |
| [r1126 独立验证已签名双架构二进制并重发](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213) | 11-30 01:50:03 | 12分19秒 | 通过 |
| [公开包取件及队列修复质量门禁](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792067) | 11-30 01:50:03 | 1分15秒 | 通过 |
| [Kernel MCP 官方客户端匿名联调](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46292711012) | 11-30 02:00:12 | 0分23秒 | 通过 |
| [r1127 双架构重新编译与签名](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376) | 11-30 02:10:28 | 28分45秒 | 通过 |
| [r1127 匿名 APT 双架构](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46296461002) | 11-30 02:39:18 | 3分24秒 | 通过 |
| [r1128 签名公开发布](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448) | 11-30 03:04:31 | 11分30秒 | 通过 |
| [r1128 匿名 APT 双架构](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46299918141) | 11-30 03:16:03 | 4分21秒 | 通过 |
| [r1129 稳定版公开发布](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424) | 11-30 03:24:49 | 11分15秒 | 通过 |
| [r1129 匿名 APT 双架构](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46301813016) | 11-30 03:36:07 | 3分35秒 | 通过 |
| [OpenWrt Full 首次升级超时](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293196230) | 11-30 02:05:09 | 5分06秒 | 失败 |
| [OpenWrt Full 同固件升级、保留配置与公开发布](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46294292703) | 11-30 02:16:33 | 2分22秒 | 通过 |
| [7.3.6 通用 RISC-V 和 LoongArch 交叉编译及启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46292842255) | 11-30 02:01:28 | 5分21秒 | 通过 |
| [RISC-V 玄铁虚拟机](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46294378668) | 11-30 02:17:25 | 5分19秒 | 通过 |
| [RISC-V 进迭虚拟机](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46294378721) | 11-30 02:17:25 | 5分29秒 | 通过 |
| [openKylin 2 amd64 厂商原生源码包](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279457120) | 11-29 23:37:28 | 120分37秒 | 通过 |
| [openKylin 2 arm64 厂商原生源码包](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298938288) | 11-30 03:05:52 | 64分13秒 | 通过 |
| [openKylin 3 amd64 厂商原生源码包](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298938401) | 11-30 03:05:52 | 101分01秒 | 通过 |
| [openKylin 3 arm64 厂商原生源码包](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276080614) | 11-29 23:01:58 | 235分52秒 | 通过 |
| [GCC Standard 源码晋级](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293734972) | 11-30 02:10:47 | 120分06秒 | 通过 |
| [GCC PGO 源码晋级](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298674206) | 11-30 03:03:15 | 63分11秒 | 通过 |
| [GCC PGO+LTO 源码晋级](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293734967) | 11-30 02:10:47 | 73分40秒 | 通过 |
| [GCC Standard 晋级镜像复验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46305086948) | 11-30 04:11:30 | 6分37秒 | 通过 |
| [GCC PGO 晋级镜像复验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46304675508) | 11-30 04:07:11 | 8分03秒 | 通过 |
| [GCC PGO+LTO 晋级镜像复验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46304665384) | 11-30 04:07:05 | 5分49秒 | 通过 |
| [kernel.org Clang 双架构原生复验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293468019) | 11-30 02:07:58 | 8分40秒 | 通过 |
| [Binutils 原生 OCI 复验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293459006) | 11-30 02:07:52 | 6分35秒 | 通过 |
| [ARM64 LLVM 真实内核训练与首轮 BOLT 构建](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434707875) | 11-30 22:03:13 | 34分51秒 | 失败 |
| [GCC T04 同宿主 Standard / PGO](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46433776612) | 11-30 21:57:54 | 29分14秒 | 失败 |
| [GCC T05 同宿主 PGO / PGO+LTO](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46433783428) | 11-30 21:57:57 | 21分13秒 | 失败 |
| [国产安装盘首次原生安装、回退实验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298820519) | 11-30 03:04:44 | 30分48秒 | 失败 |
| [deepin KVM 首次修复复测](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46433777249) | 11-30 21:57:54 | 4分42秒 | 失败 |
| [openKylin 安装器读取 ISO 自动答案](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434488944) | 11-30 22:01:58 | 5分53秒 | 失败 |
| [deepin 实际 QEMU 权限回退复测](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435032097) | 11-30 22:05:04 | 5分06秒 | 失败 |
| [Linux 7.3.7 初次质量门禁](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46433945099) | 11-30 21:58:55 | 0分52秒 | 失败 |
| [Linux 7.3.7 r1131 双架构编译验证 · 签发跳过](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434379831) | 11-30 22:01:21 | 140分25秒 | 通过 |
| [Linux 7.3.7 RISC-V 和 LoongArch 交叉编译及启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435111716) | 11-30 22:05:29 | 5分08秒 | 通过 |
| [7.4-rc5 Clang Minimal 双架构](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435447803) | 11-30 22:07:22 | 17分41秒 | 失败 |
| [openKylin KVM 启动器复测](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435700153) | 11-30 22:08:46 | 5分14秒 | 失败 |
| [国产桌面在受限 KVM 环境装盘与多次启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46436203432) | 11-30 22:11:30 | 18分06秒 | 失败 |
| [Linux 7.3.7 r1133 双架构编译验证 · 签发跳过](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438300544) | 11-30 22:22:51 | 98分46秒 | 通过 |
| [7.4-rc5 宿主工具 ABI 修复后的双架构编译与启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438302473) | 11-30 22:22:52 | 10分15秒 | 通过 |
| [GCC Standard 与 PGO 同宿主四轮编译启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46439447816) | 11-30 22:29:03 | 22分08秒 | 通过 |
| [GCC PGO 与 PGO+LTO 同宿主四轮编译启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438902510) | 11-30 22:26:06 | 17分04秒 | 通过 |
| [ARM64 LLVM 相同训练数据的 PGO+ThinLTO 对照](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46440859837) | 11-30 22:36:34 | 87分56秒 | 失败 |
| [ARM64 LLVM BOLT 正确 Ninja 目标复测](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46443031753) | 11-30 22:48:15 | 75分49秒 | 失败 |
| [openKylin 2 原始 Casper 安装介质复测](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438377338) | 11-30 22:23:16 | 39分40秒 | 失败 |
| [deepin 已安装系统启动与独立服务验证](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46440147889) | 11-30 22:32:45 | 12分17秒 | 失败 |
| [deepin 独立串口与磐石事务复测](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46443212261) | 11-30 22:49:14 | 10分44秒 | 失败 |
| [稳定版 7.3.7 r1137 签名与发布](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984) | 11-30 23:35:21 | 100分29秒 | 通过 |
| [固定与滚动 APT 四客户端 r1137](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46471340789) | 12-01 01:15:53 | 3分43秒 | 通过 |
| [稳定版 7.3.7 r1138 签名与发布](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559) | 12-01 04:49:14 | 27分52秒 | 通过 |
| [固定与滚动 APT 四客户端 r1138](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46515104168) | 12-01 05:17:10 | 3分54秒 | 通过 |
| [6.12.120 LTS 首轮 ABI 检查](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46444964448) | 11-30 22:58:46 | 8分12秒 | 失败 |
| [6.12.120 LTS 双架构回归](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46446995846) | 11-30 23:09:19 | 7分48秒 | 通过 |
| [deepin 25.3 安装更新与回退](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46445426284) | 11-30 23:01:11 | 16分37秒 | 通过 |
| [openKylin 2.0 SP2 原生更新后启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46445981983) | 11-30 23:04:04 | 18分36秒 | 失败 |
| [openKylin 2.0 SP2 精确部署回退](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46451909023) | 11-30 23:34:38 | 18分59秒 | 通过 |
| [ARM64 LLVM BOLT 完整资格测试](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148943) | 12-01 04:49:14 | 81分22秒 | 通过 |
| [ARM64 LLVM PGO + ThinLTO 完整资格测试](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510147687) | 12-01 04:49:13 | 31分44秒 | 通过 |
| [ARM64 LLVM BOLT 同宿主 ABBA](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594300819) | 12-01 14:56:04 | 17分04秒 | 通过 |
| [7.3.7 r1137 多格式构建](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46472214253) | 12-01 01:20:31 | 9分18秒 | 通过 |
| [7.3.7 r1137 多格式签发](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46491716741) | 12-01 03:07:16 | 2分55秒 | 通过 |
| [7.3.7 r1137 六个公开 DNF 与 Pacman 客户端](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46518993457) | 12-01 05:39:15 | 2分48秒 | 通过 |
| [7.3.7 r1138 多格式首轮 · openEuler 下载超时](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594537474) | 12-01 14:57:54 | 33分00秒 | 取消 |
| [7.3.7 r1138 发布后检查上游](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594538143) | 12-01 14:57:54 | 0分14秒 | 通过 |
| [7.3.7 r1138 供应链证明](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594538599) | 12-01 14:57:55 | 1分15秒 | 通过 |
| [r1138 镜像恢复下载 · ARM64 安装脚本提前结束](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46599541057) | 12-01 15:35:02 | 12分25秒 | 下载已恢复，安装验证未完成 |
| [openEuler 镜像修复的工程质量检查](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46599540357) | 12-01 15:35:01 | 1分01秒 | 通过 |
| [公开工具链与软件源页面检查](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46596864051) | 12-01 15:15:20 | 0分45秒 | 通过 |
| [7.3.7 r1137 多格式签名与双格式 SBOM](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594538617) | 12-01 14:57:55 | 1分02秒 | 通过 |
| [r1138 双架构多格式构建、外部模块及卸载完整复验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601251242) | 12-01 15:47:20 | 20分09秒 | 通过 |
| [r1138 八个扩展格式客户端 · 首轮](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601744233) | 12-01 15:50:52 | 6分52秒 | 失败 |
| [r1138 Fedora 44 bootc 更新官方镜像后的双架构复验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46602122583) | 12-01 15:53:34 | 3分57秒 | 通过 |
| [安装脚本真实退出状态的回归检查](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601739460) | 12-01 15:50:50 | 1分09秒 | 通过 |
| [r1138 Alpine 签名安装、initramfs、外部模块及卸载复验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46602431283) | 12-01 15:55:43 | 7分03秒 | 通过 |
| [r1138 RPM/Pacman/TAR 完整证据门禁与签名发布](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46604229896) | 12-01 16:08:18 | 1分56秒 | 通过 |
| [r1138 公开多格式签名清单、SBOM 与证明](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46604639733) | 12-01 16:11:07 | 1分16秒 | 通过 |
| [r1138 多格式软件源部署](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46604517585) | 12-01 16:10:18 | 5分34秒 | 通过 |
| [r1138 已公开软件源的六个 DNF 与 Pacman 安装客户端](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46605410541) | 12-01 16:16:19 | 2分58秒 | 通过 |
| [ARM64 LLVM 复测误用修复前提交 · 首次](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46504384214) | 12-01 04:16:48 | 79分02秒 | 失败 |
| [ARM64 LLVM 复测误用修复前提交 · 第二次](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46504384868) | 12-01 04:16:49 | 33分05秒 | 失败 |
| [r1138 六个公开客户端逐项生成实验室报告](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46606768059) | 12-01 16:25:17 | 7分17秒 | 通过 |
| [下载中心自动更新公开客户端的六条结果](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46607906098) | 12-01 16:32:38 | 2分37秒 | 通过 |

## 验收范围

编译与包格式验证以对应运行的文件和摘要为准。发行版容器验证安装、生成 initramfs、外部模块和卸载；QEMU 行记录客户机启动或虚拟网络测量。硬件无线、硬件 NAT、实际发热和路由器断电恢复仍需要具体机型的真机证据。公开分发以 [GitHub Releases](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/releases) 中已发布且有项目签名的资产为准。

## 每个任务的执行时间

<details><summary>稳定内核编译、启动、签名和 APT</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141041339400) | 00:27:56 | 0分34秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141041505558) | 00:28:32 | 0分07秒 | 通过 |
| [kernel / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141041548040) | 00:28:44 | 3分44秒 | 通过 |
| [kernel / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141041548050) | 00:28:42 | 90分27秒 | 通过 |
| [kernel / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141066522724) | 01:59:14 | 1分28秒 | 通过 |
| [kernel / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141066522779) | 01:59:13 | 1分58秒 | 通过 |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141067101089) | 02:01:16 | 0分31秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141067101345) | 02:01:14 | 0分09秒 | 通过 |
| [apt (ubuntu-24.04)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141067279686) | 02:01:50 | 1分16秒 | 通过 |
| [apt (ubuntu-24.04-arm)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141067279698) | 02:01:53 | 1分08秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141067649098) | 02:03:09 | 0分25秒 | 通过 |

</details>

<details><summary>主线 RC 双架构 Clang 与 Minimal</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332/job/141045758866) | 00:44:02 | 0分21秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332/job/141045868734) | 00:44:25 | 0分05秒 | 通过 |
| [kernel / Compile 7.4-rc4 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332/job/141045901906) | 00:44:33 | 10分12秒 | 通过 |
| [kernel / Compile 7.4-rc4 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332/job/141045901934) | 00:44:35 | 8分30秒 | 通过 |
| [kernel / Validate 7.4-rc4 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332/job/141048670628) | 00:54:49 | 1分38秒 | 通过 |
| [kernel / Validate 7.4-rc4 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332/job/141048670655) | 00:54:51 | 1分36秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332/job/141049125639) | 00:56:30 | 0分05秒 | 通过 |

</details>

<details><summary>已发布固定和滚动 APT 地址</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [select](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46173776400/job/141067792070) | 02:03:39 | 0分06秒 | 通过 |
| [Public APT · arm64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46173776400/job/141067831367) | 02:03:50 | 1分13秒 | 通过 |
| [Public APT · amd64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46173776400/job/141067831392) | 02:03:48 | 1分16秒 | 通过 |
| [Public APT · arm64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46173776400/job/141067831435) | 02:03:50 | 1分13秒 | 通过 |
| [Public APT · amd64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46173776400/job/141067831445) | 02:03:49 | 1分17秒 | 通过 |

</details>

<details><summary>受控 QEMU 版本比较 · amd64</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [compare](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165716310/job/141042675489) | 00:32:44 | 1分17秒 | 通过 |

</details>

<details><summary>受控 QEMU 版本比较 · arm64</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [compare](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165319209/job/141041451806) | 00:28:23 | 0分44秒 | 通过 |

</details>

<details><summary>GCC / Clang 工具链与两种初始化方法</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build (amd64, clang)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215142693) | 11:33:32 | 1分14秒 | 通过 |
| [build (arm64, clang)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215142909) | 11:33:34 | 1分05秒 | 通过 |
| [build (amd64, gcc)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215142914) | 11:33:32 | 0分59秒 | 通过 |
| [build (arm64, gcc)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215142922) | 11:33:34 | 0分50秒 | 通过 |
| [index](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215451933) | 11:34:48 | 0分07秒 | 通过 |
| [measure (arm64, clang)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215489096) | 11:35:01 | 0分54秒 | 通过 |
| [measure (amd64, clang)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215489104) | 11:34:57 | 0分29秒 | 通过 |
| [measure (amd64, gcc)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215489139) | 11:34:58 | 0分25秒 | 通过 |
| [measure (arm64, gcc)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215489141) | 11:35:00 | 0分34秒 | 通过 |

</details>

<details><summary>独立 KUnit UML</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [kunit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220979396/job/141215382761) | 11:34:31 | 2分18秒 | 通过 |

</details>

<details><summary>旧版头文件的发行版兼容基线</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220976090/job/141215371913) | 11:34:31 | 1分13秒 | 通过 |
| [validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220976090/job/141215372202) | 11:34:29 | 1分22秒 | 通过 |
| [validate (arm64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220976090/job/141215372243) | 11:34:32 | 2分13秒 | 失败 |
| [validate (amd64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220976090/job/141215372264) | 11:34:30 | 2分11秒 | 失败 |

</details>

<details><summary>故障与恢复场景</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [failures](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221480837/job/141216934090) | 11:41:13 | 0分14秒 | 通过 |

</details>

<details><summary>双架构参数基准</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221445227/job/141216826123) | 11:40:46 | 0分11秒 | 通过 |
| [Lab · arm64 · minimal · gcc · controlled](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221445227/job/141216882614) | 11:41:04 | 2分22秒 | 通过 |
| [Lab · amd64 · minimal · gcc · controlled](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221445227/job/141216882649) | 11:41:00 | 5分10秒 | 通过 |

</details>

<details><summary>Balanced 双架构及增量构建</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221483713/job/141216943439) | 11:41:15 | 0分30秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221483713/job/141217065796) | 11:41:47 | 0分08秒 | 通过 |
| [kernel / arm64 / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221483713/job/141217103015) | 11:42:03 | 36分34秒 | 通过 |
| [kernel / amd64 / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221483713/job/141217103050) | 11:41:57 | 98分28秒 | 通过 |
| [kernel / arm64 / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221483713/job/141225545649) | 12:18:44 | 1分46秒 | 通过 |
| [kernel / amd64 / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221483713/job/141239478282) | 13:20:28 | 2分04秒 | 通过 |

</details>

<details><summary>GRUB 一次性启动与回退</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [trial](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222185594/job/141219163136) | 11:50:56 | 1分33秒 | 通过 |

</details>

<details><summary>独立运行器逐字节复现</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [lock](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222956891/job/141221548087) | 12:07:29 | 0分53秒 | 通过 |
| [build (a)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222956891/job/141223120030) | 12:15:28 | 4分10秒 | 通过 |
| [build (b)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222956891/job/141223120062) | 12:16:02 | 4分21秒 | 通过 |
| [compare](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222956891/job/141225954184) | 12:20:26 | 0分05秒 | 通过 |

</details>

<details><summary>L4 客户机与扩展分发测试</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222657885/job/141220644093) | 12:03:49 | 3分31秒 | 通过 |
| [validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222657885/job/141220644441) | 11:58:17 | 3分29秒 | 通过 |
| [kunit / kunit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222657885/job/141222877023) | 12:12:43 | 2分24秒 | 通过 |

</details>

<details><summary>国产发行版 DEB 安装、DKMS 与卸载</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219638867) | 11:53:04 | 0分10秒 | 通过 |
| [verify (openkylin-2, arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219681146) | 11:53:20 | 1分33秒 | 失败 |
| [verify (openkylin-2, amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219681156) | 11:53:16 | 1分41秒 | 失败 |
| [verify (deepin-23, amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219681158) | 12:08:13 | 1分45秒 | 通过 |
| [verify (deepin-25, amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219681160) | 12:00:42 | 1分28秒 | 通过 |
| [verify (deepin-25, arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219681197) | 12:02:13 | 1分22秒 | 通过 |
| [verify (openkylin-3, amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219681200) | 11:53:16 | 11分45秒 | 通过 |
| [verify (openkylin-3, arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219681209) | 11:58:27 | 3分32秒 | 通过 |

</details>

<details><summary>LoongArch、RISC-V 交叉编译与启动</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222640355/job/141220587031) | 11:58:31 | 0分07秒 | 通过 |
| [Cross compile, inspect and boot · riscv64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222640355/job/141220849662) | 12:05:04 | 5分04秒 | 通过 |
| [Cross compile, inspect and boot · loong64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222640355/job/141220849687) | 12:04:18 | 3分17秒 | 失败 |

</details>

<details><summary>RPM / Pacman / TAR 构建与发行版安装</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141222532107) | 12:13:36 | 0分04秒 | 通过 |
| [build (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141224372160) | 12:17:03 | 4分08秒 | 通过 |
| [build (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141224372213) | 12:13:51 | 1分36秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, amd64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141226133432) | 12:21:13 | 10分46秒 | 通过 |
| [rpm-install (Anolis-23, amd64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141226133435) | 12:21:14 | 1分17秒 | 通过 |
| [rpm-install (Anolis-23, arm64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141226133445) | 12:21:16 | 0分46秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, arm64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141226133458) | 12:21:15 | 15分05秒 | 通过 |
| [rpm-install (OpenCloudOS-9, amd64, opencloudos/opencloudos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141226133507) | 12:21:14 | 1分43秒 | 通过 |

</details>

<details><summary>单独 RPM 仓库验收</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141222542196) | 12:13:42 | 0分04秒 | 通过 |
| [build (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141224398902) | 12:17:06 | 2分51秒 | 通过 |
| [build (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141224398933) | 12:17:12 | 1分38秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, amd64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141225849236) | 12:20:00 | 12分57秒 | 通过 |
| [rpm-install (OpenCloudOS-9, amd64, opencloudos/opencloudos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141225849238) | 12:20:00 | 1分21秒 | 通过 |
| [rpm-install (Anolis-23, amd64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141225849293) | 12:20:00 | 1分26秒 | 通过 |
| [rpm-install (Anolis-23, arm64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141225849339) | 12:20:02 | 1分03秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, arm64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141225849370) | 12:20:02 | 20分13秒 | 通过 |

</details>

<details><summary>Arch makepkg / pacman</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223286631/job/141222570064) | 12:15:49 | 0分06秒 | 通过 |
| [build (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223286631/job/141224908339) | 12:17:42 | 1分24秒 | 通过 |

</details>

<details><summary>OpenWrt x86/64 网络工程版</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223170042/job/141222223044) | 12:11:05 | 3分06秒 | 失败 |

</details>

<details><summary>OpenWrt ARM64 虚拟化版</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223172882/job/141222230867) | 12:11:50 | 3分09秒 | 失败 |

</details>

<details><summary>Redmi AX6000 stock 固件</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223175827/job/141222240417) | 12:15:01 | 2分46秒 | 通过 |

</details>

<details><summary>OpenWrt SDK</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223179344/job/141222250766) | 12:15:30 | 1分43秒 | 通过 |

</details>

<details><summary>OpenWrt 完整源码构建</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223183104/job/141222262216) | 12:15:46 | 2分05秒 | 失败 |

</details>

<details><summary>国产 ISO · 厂商内核</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [boot (deepin-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222381806/job/141219785297) | 11:53:58 | 18分40秒 | 失败 |
| [boot (openkylin-2)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222381806/job/141219785463) | 11:53:45 | 22分02秒 | 失败 |
| [boot (openkylin-3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222381806/job/141219785464) | 11:54:29 | 27分13秒 | 失败 |
| [boot (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222381806/job/141219785469) | 11:53:45 | 18分02秒 | 失败 |

</details>

<details><summary>国产 ISO · 项目内核</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [boot (openkylin-3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222382229/job/141219786884) | 11:55:39 | 28分56秒 | 失败 |
| [boot (openkylin-2)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222382229/job/141219786996) | 11:55:33 | 70分18秒 | 取消 |
| [boot (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222382229/job/141219787014) | 11:56:18 | 19分25秒 | 失败 |
| [boot (deepin-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222382229/job/141219787042) | 11:55:00 | 18分07秒 | 失败 |

</details>

<details><summary>UKI / QCOW2 UEFI 启动</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [images (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229742916/job/141242671216) | 13:34:39 | 2分17秒 | 通过 |
| [images (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229742916/job/141242671411) | 13:34:42 | 2分25秒 | 通过 |

</details>

<details><summary>修复原生 ARM64 包名后的正式构建</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141243220137) | 13:37:09 | 0分35秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141243360661) | 13:37:47 | 0分07秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141243396059) | 13:37:57 | 0分13秒 | 通过 |
| [kernel / arm64 / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141243450034) | 13:38:14 | 3分57秒 | 通过 |
| [kernel / amd64 / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141243450089) | 13:38:13 | 21分20秒 | 通过 |
| [kernel / arm64 / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141244321700) | 13:42:18 | 1分32秒 | 通过 |
| [kernel / amd64 / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141248019481) | 14:02:32 | 1分49秒 | 通过 |
| [release-tests / validate (amd64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141249149859) | 14:12:50 | 2分36秒 | 通过 |
| [release-tests / validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141249149861) | 14:08:03 | 1分02秒 | 通过 |
| [release-tests / validate (arm64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141249149869) | 14:08:25 | 2分50秒 | 通过 |
| [release-tests / validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141249149881) | 14:10:14 | 1分21秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141249150259) | 14:25:50 | 0分10秒 | 通过 |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141251695827) | 14:26:47 | 0分21秒 | 通过 |
| [apt (ubuntu-24.04)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141254420734) | 14:29:13 | 2分22秒 | 通过 |
| [apt (ubuntu-24.04-arm)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141254420738) | 14:28:38 | 2分24秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141255438786) | 14:32:04 | 0分34秒 | 通过 |

</details>

<details><summary>国产发行版 · openKylin 2.0 双架构复验</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275035338/job/141384256691) | 22:50:31 | 0分10秒 | 通过 |
| [verify (openkylin-2, amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275035338/job/141384323264) | 22:50:47 | 2分23秒 | 通过 |
| [verify (openkylin-2, arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275035338/job/141384323315) | 22:50:46 | 15分46秒 | 通过 |

</details>

<details><summary>飞腾 ARM64 与 openKylin 原生安装</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230846638/job/141246067811) | 13:57:24 | 0分54秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230846638/job/141247767884) | 14:01:42 | 0分14秒 | 通过 |
| [kernel / arm64 / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230846638/job/141248582802) | 14:04:25 | 1分53秒 | 通过 |
| [kernel / arm64 / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230846638/job/141249604426) | 14:07:11 | 5分36秒 | 通过 |

</details>

<details><summary>海光 AMD64 与 deepin 原生安装</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230847415/job/141246069759) | 13:59:58 | 0分35秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230847415/job/141248248374) | 14:02:03 | 0分14秒 | 通过 |
| [kernel / amd64 / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230847415/job/141248661900) | 14:08:29 | 2分52秒 | 通过 |
| [kernel / amd64 / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230847415/job/141250753390) | 14:13:39 | 1分46秒 | 通过 |

</details>

<details><summary>龙芯独立交叉编译和 QEMU</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230228090/job/141244172431) | 13:41:34 | 0分06秒 | 通过 |
| [Cross compile, inspect and boot · loong64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230228090/job/141244203768) | 13:41:43 | 3分17秒 | 通过 |

</details>

<details><summary>签名 RPM/Pacman 仓库及 TAR 正式发布</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230719207/job/141245672690) | 13:49:51 | 0分57秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230719207/job/141246185526) | 13:55:04 | 0分29秒 | 通过 |

</details>

<details><summary>公开 DNF 和 Pacman 原生客户端</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [clients (amd64, pacman)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275031968/job/141384248075) | 22:50:29 | 0分36秒 | 通过 |
| [clients (amd64, OpenCloudOS-9)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275031968/job/141384248252) | 22:50:29 | 1分14秒 | 失败 |
| [clients (amd64, openEuler-24.03-LTS-SP3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275031968/job/141384248297) | 22:50:29 | 3分16秒 | 失败 |
| [clients (amd64, Anolis-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275031968/job/141384248328) | 22:50:29 | 1分09秒 | 失败 |
| [clients (arm64, Anolis-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275031968/job/141384248396) | 22:50:31 | 1分05秒 | 失败 |
| [clients (arm64, openEuler-24.03-LTS-SP3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275031968/job/141384248426) | 22:50:32 | 7分57秒 | 失败 |

</details>

<details><summary>r1093 固定与滚动公开 APT 客户端</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [select](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275042324/job/141384279306) | 22:50:35 | 0分05秒 | 通过 |
| [Public APT · amd64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275042324/job/141384317395) | 22:50:43 | 2分47秒 | 通过 |
| [Public APT · arm64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275042324/job/141384317404) | 22:50:45 | 2分47秒 | 通过 |
| [Public APT · arm64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275042324/job/141384317418) | 22:50:46 | 2分35秒 | 通过 |
| [Public APT · amd64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275042324/job/141384317426) | 22:50:43 | 3分44秒 | 通过 |

</details>

<details><summary>OpenWrt SDK CLI 与 LuCI 双包</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230553925/job/141245163776) | 13:50:52 | 1分08秒 | 通过 |

</details>

<details><summary>历史 OpenWrt 24.10.8 IPK</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232448788/job/141251041697) | 14:22:55 | 2分14秒 | 通过 |

</details>

<details><summary>OpenWrt x86 13 项网络验证</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232084754/job/141249908474) | 14:12:50 | 3分38秒 | 通过 |

</details>

<details><summary>OpenWrt ARM64 单独网络验证</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232089076/job/141249921534) | 14:16:44 | 3分26秒 | 失败 |

</details>

<details><summary>官方固件升级为项目固件与配置保留</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275285356/job/141385039280) | 22:53:22 | 3分02秒 | 失败 |

</details>

<details><summary>完整源码构建与固件提取</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229916301/job/141243199328) | 13:37:04 | 52分42秒 | 失败 |

</details>

<details><summary>ImmortalWrt SDK 与固件</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build (imagebuilder)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232687966/job/141251787240) | 14:26:51 | 6分46秒 | 失败 |

</details>

<details><summary>LLVM 覆盖率实测</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [examine (gcov)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46231026457/job/141246622100) | 13:56:02 | 8分18秒 | 通过 |

</details>

<details><summary>Sparse 与 Smatch 静态检查</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [examine (static)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46231538053/job/141248219950) | 14:03:20 | 1分05秒 | 通过 |

</details>

<details><summary>Alpine、Nix、Gentoo、Fedora bootc 八项安装</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [validate (amd64, gentoo)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46231223102/job/141247232344) | 13:57:12 | 4分33秒 | 通过 |
| [validate (amd64, bootc)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46231223102/job/141247232506) | 13:59:16 | 4分01秒 | 通过 |
| [validate (amd64, nix)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46231223102/job/141247232527) | 14:04:06 | 2分56秒 | 通过 |
| [validate (arm64, bootc)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46231223102/job/141247232529) | 14:01:04 | 2分59秒 | 通过 |
| [validate (amd64, alpine)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46231223102/job/141247232549) | 14:04:50 | 6分52秒 | 通过 |
| [validate (arm64, alpine)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46231223102/job/141247232563) | 14:05:35 | 2分51秒 | 通过 |
| [validate (arm64, nix)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46231223102/job/141247232568) | 14:01:07 | 1分43秒 | 通过 |
| [validate (arm64, gentoo)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46231223102/job/141247232603) | 14:05:49 | 2分50秒 | 通过 |

</details>

<details><summary>NixOS kernelPackages 原生源码构建</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [validate (arm64, nixos)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232093751/job/141249935853) | 14:09:15 | 7分00秒 | 通过 |
| [validate (amd64, nixos)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232093751/job/141249936034) | 14:10:49 | 7分34秒 | 通过 |

</details>

<details><summary>XOLT 同版本 PGO 对照</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [compare (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232369758/job/141250795898) | 14:11:46 | 10分36秒 | 失败 |
| [compare (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232369758/job/141250796080) | 14:13:58 | 10分28秒 | 通过 |

</details>

<details><summary>XOLT 23.1.6 原生对照与镜像发布</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [compare (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275027665/job/141384233209) | 22:50:28 | 0分52秒 | 失败 |
| [compare (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275027665/job/141384233463) | 22:50:26 | 0分59秒 | 失败 |

</details>

<details><summary>XOLT T01 GCC 版本对照</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [compare (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232439220/job/141251009878) | 14:16:09 | 9分09秒 | 失败 |
| [compare (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232439220/job/141251010054) | 14:22:29 | 8分34秒 | 通过 |

</details>

<details><summary>XOLT T02 LLVM 版本对照</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [compare (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232442241/job/141251020152) | 14:22:50 | 13分01秒 | 失败 |
| [compare (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232442241/job/141251020291) | 14:25:20 | 12分45秒 | 通过 |

</details>

<details><summary>XOLT T07 ld.bfd 与 LLD</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [compare (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232371054/job/141250799868) | 14:21:33 | 16分12秒 | 通过 |
| [compare (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232371054/job/141250799980) | 14:15:42 | 13分41秒 | 失败 |

</details>

<details><summary>XOLT T08 GNU AS 与 LLVM IAS</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [compare (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232445608/job/141251030719) | 14:24:13 | 12分37秒 | 失败 |
| [compare (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232445608/job/141251030927) | 14:25:46 | 22分30秒 | 通过 |

</details>

<details><summary>XOLT T09–T16 与性能剖析</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [compare (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46274831670/job/141383623657) | 22:48:20 | 8分48秒 | 失败 |
| [compare (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46274831670/job/141383623877) | 22:48:18 | 8分18秒 | 失败 |

</details>

<details><summary>XOLT OpenWrt 宿主镜像</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [validate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232727115/job/141251905914) | 14:20:26 | 2分07秒 | 通过 |

</details>

<details><summary>XOLT RISC-V 和 LoongArch 宿主镜像</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [validate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275039211/job/141384269458) | 22:50:34 | 6分47秒 | 通过 |

</details>

<details><summary>自建 GNU binutils 的回归及晋级</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275247416/job/141384917476) | 22:52:50 | 0分09秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275247416/job/141384980923) | 22:53:04 | 2分17秒 | 通过 |
| [kernel](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275247416/job/141385643594) | 22:55:23 | 0分27秒 | 失败 |

</details>

<details><summary>GCC 自举 PGO/LTO 候选</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275247574/job/141384917754) | 22:52:49 | 0分03秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275247574/job/141384946052) | 22:52:54 | 190分01秒 | 通过 |
| [kernel](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275247574/job/141440528745) | 02:02:57 | 0分32秒 | 失败 |

</details>

<details><summary>Clang PGO/ThinLTO/BOLT 候选</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275248030/job/141384919317) | 22:52:49 | 0分09秒 | 通过 |
| [train](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275248030/job/141384975274) | 22:53:03 | 32分48秒 | 失败 |

</details>

<details><summary>国产桌面真实 ISO · 厂商内核</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [boot (deepin-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275484943/job/141385668880) | 22:55:29 | 4分14秒 | 通过 |
| [boot (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275484943/job/141385669054) | 22:55:29 | 3分59秒 | 通过 |
| [boot (openkylin-3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275484943/job/141385669060) | 22:55:29 | 4分28秒 | 通过 |
| [boot (openkylin-2)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275484943/job/141385669081) | 22:55:28 | 8分37秒 | 通过 |

</details>

<details><summary>国产桌面真实 ISO · 项目内核</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [boot (openkylin-2)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275488194/job/141385679330) | 22:55:32 | 3分33秒 | 通过 |
| [boot (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275488194/job/141385679588) | 22:55:31 | 5分01秒 | 通过 |
| [boot (deepin-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275488194/job/141385679595) | 22:55:32 | 3分40秒 | 通过 |
| [boot (openkylin-3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275488194/job/141385679639) | 22:55:32 | 3分32秒 | 通过 |

</details>

<details><summary>国产桌面图形 · 第一次采样</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [boot (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276582755/job/141389082455) | 23:07:43 | 7分02秒 | 通过 |

</details>

<details><summary>国产桌面图形 · 第二次采样</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [boot (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276586376/job/141389093555) | 23:08:07 | 6分51秒 | 通过 |

</details>

<details><summary>国产桌面图形 · 第三次采样</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [boot (deepin-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276589857/job/141389104885) | 23:08:25 | 5分46秒 | 通过 |

</details>

<details><summary>国产桌面图形 · 第四次采样</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [boot (deepin-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276593589/job/141389118943) | 23:08:28 | 6分24秒 | 通过 |

</details>

<details><summary>公开签名 RPM 和 Pacman 六客户端</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [clients (arm64, openEuler-24.03-LTS-SP3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275782216/job/141386620522) | 22:58:59 | 8分22秒 | 通过 |
| [clients (amd64, Anolis-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275782216/job/141386620714) | 22:59:31 | 0分58秒 | 通过 |
| [clients (arm64, Anolis-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275782216/job/141386620727) | 22:59:10 | 0分44秒 | 通过 |
| [clients (amd64, openEuler-24.03-LTS-SP3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275782216/job/141386620753) | 22:59:47 | 3分32秒 | 通过 |
| [clients (amd64, OpenCloudOS-9)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275782216/job/141386620760) | 22:59:16 | 0分51秒 | 通过 |
| [clients (amd64, pacman)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275782216/job/141386620816) | 22:59:57 | 0分36秒 | 通过 |

</details>

<details><summary>签名 APT Pages 镜像原生客户端</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [client (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276799373/job/141389765763) | 23:11:44 | 2分55秒 | 通过 |
| [client (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276799373/job/141389765999) | 23:11:43 | 3分16秒 | 通过 |

</details>

<details><summary>OpenWrt 虚拟客体升级 · x86</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276957202/job/141390249605) | 23:15:04 | 2分17秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276957202/job/141392134437) | 23:17:27 | 0分20秒 | 通过 |

</details>

<details><summary>OpenWrt 虚拟客体升级 · ARM</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276539225/job/141388950784) | 23:06:53 | 3分59秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276539225/job/141390179573) | 23:14:47 | 0分27秒 | 通过 |

</details>

<details><summary>OpenWrt 25.12 匿名 APK 安装</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [install](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278334947/job/141394578943) | 23:27:14 | 4分49秒 | 通过 |

</details>

<details><summary>OpenWrt 24.10 匿名 opkg 安装</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [install](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278338067/job/141394589852) | 23:27:17 | 4分50秒 | 通过 |

</details>

<details><summary>OpenWrt 完整源码和实际固件</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [lookup](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276913002/job/141390112615) | 23:13:45 | 0分02秒 | 通过 |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276913002/job/141391063044) | 23:14:59 | 55分11秒 | 通过 |

</details>

<details><summary>ImmortalWrt 上游固件启动</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build (imagebuilder)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275435951/job/141385520252) | 22:54:57 | 6分37秒 | 通过 |

</details>

<details><summary>XOLT 官方 LLVM 双架构 GHCR 实际发布</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [compare (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275667029/job/141386248190) | 22:57:36 | 10分56秒 | 通过 |
| [compare (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275667029/job/141386248413) | 22:57:35 | 18分56秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275667029/job/141391887559) | 23:16:48 | 0分07秒 | 通过 |

</details>

<details><summary>XOLT 常规构建入口双架构 Clang 23</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277306917/job/141391346993) | 23:15:32 | 1分13秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277306917/job/141391960674) | 23:16:57 | 0分09秒 | 通过 |
| [kernel / arm64 / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277306917/job/141392057641) | 23:17:52 | 2分30秒 | 通过 |
| [kernel / amd64 / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277306917/job/141392057654) | 23:17:32 | 4分00秒 | 通过 |
| [kernel / arm64 / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277306917/job/141393061715) | 23:20:30 | 1分43秒 | 通过 |
| [kernel / amd64 / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277306917/job/141393419642) | 23:21:54 | 1分36秒 | 通过 |

</details>

<details><summary>XOLT 双架构三轮环境和性能采样</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [compare (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275854263/job/141386855707) | 23:00:12 | 13分44秒 | 通过 |
| [compare (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275854263/job/141386855926) | 22:59:59 | 12分05秒 | 通过 |

</details>

<details><summary>XOLT GCC Standard 候选复验</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279239307/job/141397412473) | 23:38:11 | 0分05秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279239307/job/141398306076) | 23:41:31 | 0分06秒 | 通过 |
| [kernel](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279239307/job/141399272386) | 23:42:09 | 122分39秒 | 失败 |

</details>

<details><summary>XOLT GCC PGO 源码自举</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276642539/job/141389275567) | 23:08:45 | 0分07秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276642539/job/141389577043) | 23:10:04 | 220分44秒 | 通过 |
| [kernel](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276642539/job/141454755632) | 02:50:51 | 0分33秒 | 失败 |

</details>

<details><summary>受保护的 Binutils 2.47 工具链晋级</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277312361/job/141391363300) | 23:15:25 | 0分04秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277312361/job/141391571247) | 23:16:28 | 0分14秒 | 通过 |
| [kernel](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277312361/job/141391944070) | 23:17:08 | 96分54秒 | 通过 |
| [promote](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277312361/job/141420437363) | 00:54:06 | 0分14秒 | 通过 |

</details>

<details><summary>Clang ARM64 首轮训练到达作业时限</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279102045/job/141396984287) | 23:34:29 | 0分06秒 | 通过 |
| [train](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279102045/job/141397247425) | 23:38:01 | 350分41秒 | 取消 |

</details>

<details><summary>Generic amd64 压缩完整构建配对</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275698962/job/141386355430) | 22:58:04 | 0分08秒 | 通过 |
| [Lab · amd64 · generic · gcc · pair-1](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275698962/job/141386432355) | 22:58:15 | 272分51秒 | 通过 |
| [Lab · amd64 · generic · gcc · pair-2](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275698962/job/141386432369) | 22:58:23 | 180分50秒 | 通过 |

</details>

<details><summary>XAO 原生 parallel、background 和 cache-mode</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [seed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279111158/job/141397030641) | 23:34:23 | 0分04秒 | 通过 |
| [check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279111158/job/141397030801) | 23:36:18 | 0分07秒 | 通过 |
| [reader](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279111158/job/141397209908) | 23:37:20 | 0分05秒 | 通过 |
| [isolated](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279111158/job/141397209919) | 23:37:29 | 0分09秒 | 通过 |

</details>

<details><summary>XAO 缓存只读盘点</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [inventory](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278827156/job/141396132850) | 23:31:43 | 0分11秒 | 通过 |

</details>

<details><summary>XAO 7.3.4 双架构源码与对象预热</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [source](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278830855/job/141396143028) | 23:31:24 | 0分34秒 | 通过 |
| [objects (arm64) / Compile 7.3.4 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278830855/job/141396454993) | 23:32:23 | 6分23秒 | 通过 |
| [objects (amd64) / Compile 7.3.4 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278830855/job/141396455009) | 23:32:49 | 10分12秒 | 通过 |
| [objects (arm64) / Validate 7.3.4 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278830855/job/141398442783) | 23:40:02 | 1分31秒 | 通过 |
| [objects (amd64) / Validate 7.3.4 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278830855/job/141399670210) | 23:43:04 | 1分33秒 | 通过 |

</details>

<details><summary>XAO 仓库事件入队</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [route / schedule](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277880579/job/141393160287) | 23:20:57 | 0分19秒 | 通过 |

</details>

<details><summary>XAO 新稳定版本日检（手动验收）</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [stable / schedule](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280525849/job/141401430962) | 23:50:20 | 0分11秒 | 通过 |

</details>

<details><summary>XAO 等价事件第一次</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [route / schedule](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280529879/job/141401439233) | 23:50:51 | 0分14秒 | 通过 |

</details>

<details><summary>XAO 等价事件合并</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [route / schedule](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280531201/job/141401443030) | 23:51:15 | 0分15秒 | 通过 |

</details>

<details><summary>XAO 建立实时运行统计</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [measure](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278128798/job/141393930834) | 23:23:33 | 0分13秒 | 通过 |

</details>

<details><summary>XAO Doctor 在源提交登记 Checks</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [diagnose](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278385897/job/141394748647) | 23:27:37 | 0分07秒 | 通过 |
| [check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278385897/job/141395237033) | 23:28:01 | 0分14秒 | 通过 |

</details>

<details><summary>XAO 同宿主签名版本回归比较</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [compare](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279016158/job/141396716258) | 23:33:15 | 0分56秒 | 通过 |

</details>

<details><summary>XAO 原生服务与 OpenWrt HTTP 转发</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [verify](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279490716/job/141398197930) | 23:38:49 | 1分50秒 | 通过 |

</details>

<details><summary>XKDEV 补丁夹具门禁与离线编译</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [validate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280088663/job/141400066947) | 23:44:40 | 1分00秒 | 通过 |

</details>

<details><summary>XAO 原始升级报告按摘要保留</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [preserve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280690545/job/141401940909) | 23:51:11 | 0分14秒 | 通过 |

</details>

<details><summary>双架构实际产物、配置与来源绑定</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278799449/job/141396060156) | 23:31:39 | 0分38秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278799449/job/141396545945) | 23:32:46 | 0分08秒 | 通过 |
| [kernel / arm64 / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278799449/job/141396737833) | 23:34:01 | 1分55秒 | 通过 |
| [kernel / amd64 / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278799449/job/141396738116) | 23:34:15 | 4分02秒 | 通过 |
| [kernel / arm64 / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278799449/job/141397639512) | 23:37:43 | 1分44秒 | 通过 |
| [kernel / amd64 / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278799449/job/141398309947) | 23:41:17 | 1分49秒 | 通过 |

</details>

<details><summary>正式版 r1111 不可变发布</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141388970077) | 23:07:19 | 1分04秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141389427978) | 23:08:34 | 0分08秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141389526546) | 23:10:01 | 0分09秒 | 通过 |
| [kernel / arm64 / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141389963258) | 23:10:56 | 3分48秒 | 通过 |
| [kernel / amd64 / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141389963287) | 23:12:08 | 19分40秒 | 通过 |
| [kernel / arm64 / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141391340785) | 23:15:25 | 1分26秒 | 通过 |
| [XAO diagnosis / xolt-source.yml](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/runs/141395389766) | 23:28:17 | 0分00秒 | neutral |
| [kernel / amd64 / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141396406119) | 23:32:28 | 1分46秒 | 通过 |
| [release-tests / validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141397146028) | 23:35:19 | 1分17秒 | 通过 |
| [release-tests / validate (arm64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141397146029) | 23:38:20 | 2分37秒 | 通过 |
| [release-tests / validate (amd64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141397146059) | 23:35:52 | 2分52秒 | 通过 |
| [release-tests / validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141397146071) | 23:36:30 | 1分06秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141397146240) | 23:35:38 | 0分12秒 | 通过 |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141399073680) | 23:42:03 | 0分36秒 | 通过 |
| [apt (ubuntu-24.04)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141399565879) | 23:42:43 | 3分23秒 | 通过 |
| [apt (ubuntu-24.04-arm)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141399565913) | 23:42:44 | 2分22秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276546871/job/141400558992) | 23:46:09 | 0分37秒 | 通过 |

</details>

<details><summary>r1111 固定和滚动 APT 外部验证</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [select](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280316309/job/141400766476) | 23:47:03 | 0分05秒 | 通过 |
| [Public APT · amd64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280316309/job/141400858932) | 23:47:11 | 3分35秒 | 通过 |
| [Public APT · arm64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280316309/job/141400858977) | 23:47:29 | 2分45秒 | 通过 |
| [Public APT · arm64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280316309/job/141400859000) | 23:47:35 | 3分14秒 | 通过 |
| [Public APT · amd64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280316309/job/141400859023) | 23:47:34 | 3分52秒 | 通过 |

</details>

<details><summary>正式版 r1115 签名与分发</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141393003107) | 23:21:07 | 1分07秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141393622371) | 23:22:54 | 0分16秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141393899649) | 23:23:17 | 0分10秒 | 通过 |
| [kernel / arm64 / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141393983946) | 23:23:33 | 3分26秒 | 通过 |
| [kernel / amd64 / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141393984003) | 23:24:07 | 17分22秒 | 通过 |
| [kernel / arm64 / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141395023733) | 23:27:16 | 1分38秒 | 通过 |
| [kernel / amd64 / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141399231488) | 23:41:35 | 1分41秒 | 通过 |
| [release-tests / validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141399738255) | 23:43:28 | 1分08秒 | 通过 |
| [release-tests / validate (amd64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141399738266) | 23:43:18 | 3分42秒 | 通过 |
| [release-tests / validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141399738304) | 23:43:20 | 1分05秒 | 通过 |
| [release-tests / validate (arm64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141399738310) | 23:43:20 | 2分47秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141399738469) | 23:44:12 | 0分10秒 | 通过 |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141400821753) | 23:47:07 | 0分23秒 | 通过 |
| [apt (ubuntu-24.04-arm)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141400964113) | 23:47:45 | 2分21秒 | 通过 |
| [apt (ubuntu-24.04)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141400964149) | 23:47:37 | 2分39秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46277828904/job/141401755306) | 23:50:55 | 0分38秒 | 通过 |

</details>

<details><summary>r1115 固定和滚动 APT 外部验证</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [select](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280755370/job/141402145545) | 23:51:48 | 0分07秒 | 通过 |
| [Public APT · arm64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280755370/job/141402228975) | 23:52:00 | 3分05秒 | 通过 |
| [Public APT · amd64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280755370/job/141402228995) | 23:52:07 | 3分51秒 | 通过 |
| [Public APT · arm64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280755370/job/141402229001) | 23:52:00 | 3分28秒 | 通过 |
| [Public APT · amd64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280755370/job/141402229016) | 23:52:03 | 3分03秒 | 通过 |

</details>

<details><summary>XKTRUST DEB 双格式 SBOM</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [audit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278906903/job/141396373613) | 23:32:01 | 0分33秒 | 通过 |
| [attest](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278906903/job/141396633386) | 23:33:55 | 0分26秒 | 通过 |

</details>

<details><summary>XKTRUST ARM 固件双格式 SBOM</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [audit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278906954/job/141396373552) | 23:32:00 | 0分18秒 | 通过 |
| [attest](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278906954/job/141396550873) | 23:33:37 | 0分19秒 | 通过 |

</details>

<details><summary>XKTRUST 跨格式发布双 SBOM</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [audit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278907022/job/141396374955) | 23:32:20 | 0分41秒 | 通过 |
| [attest](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278907022/job/141396774092) | 23:35:20 | 0分16秒 | 通过 |

</details>

<details><summary>XKTRUST IPK 双格式 SBOM</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [audit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278907934/job/141396377963) | 23:32:21 | 0分37秒 | 通过 |
| [attest](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278907934/job/141396758948) | 23:35:01 | 0分15秒 | 通过 |

</details>

<details><summary>XKTRUST APK 双格式 SBOM</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [audit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279457109/job/141398090446) | 23:37:51 | 0分18秒 | 通过 |
| [attest](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279457109/job/141398274817) | 23:41:14 | 0分20秒 | 通过 |

</details>

<details><summary>XKTRUST x86 固件 SBOM</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [audit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279457874/job/141398092674) | 23:40:16 | 0分32秒 | 通过 |
| [attest](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279457874/job/141399029020) | 23:41:37 | 0分30秒 | 通过 |

</details>

<details><summary>XKTRUST 原生 GCC amd64 镜像 SBOM</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [scan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279214466/job/141397338716) | 23:36:41 | 0分44秒 | 通过 |
| [attest](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279214466/job/141398071223) | 23:38:43 | 0分34秒 | 通过 |

</details>

<details><summary>XKTRUST 原生 Clang arm64 镜像 SBOM</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [scan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280849197/job/141402440100) | 23:52:43 | 0分49秒 | 通过 |
| [attest](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280849197/job/141402688649) | 23:53:51 | 0分27秒 | 通过 |

</details>

<details><summary>XKTRUST SARIF 安全中心与规则</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [dependency-review](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278907131/job/141396373960) | 23:32:05 | 0分06秒 | 通过 |
| [sarif](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278907131/job/141396374280) | 23:32:09 | 0分10秒 | 通过 |
| [security-center](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278907131/job/141396556020) | 23:32:32 | 0分23秒 | 通过 |

</details>

<details><summary>XKTRUST 发布证明自动查漏</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [discover](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46281059076/job/141403103556) | 23:56:46 | 0分56秒 | 通过 |
| [queue (kernel-v7.3.6-r1113)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46281059076/job/141403867405) | 23:57:59 | 0分03秒 | 通过 |

</details>

<details><summary>OpenWrt 工程版加入 FRRouting 后构建</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [lookup](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46282105856/job/141406387367) | 00:06:44 | 0分03秒 | 通过 |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46282105856/job/141406539139) | 00:07:09 | 3分42秒 | 通过 |

</details>

<details><summary>OpenWrt 工程版签名分发</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46282627388/job/141408032998) | 00:11:56 | 2分30秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46282627388/job/141408801435) | 00:14:29 | 0分15秒 | 通过 |

</details>

<details><summary>OpenWrt 工程版 QEMU HTTP、syslog 与 BGP 路由</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [verify](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46286481020/job/141420164122) | 00:53:09 | 1分52秒 | 通过 |

</details>

<details><summary>XAO 自动稳定版 r1125 双架构编译及签名发布</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141412725998) | 00:27:36 | 0分33秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141412907210) | 00:28:12 | 0分09秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141412965684) | 00:28:35 | 0分18秒 | 通过 |
| [kernel / amd64 / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141413118829) | 00:28:56 | 16分41秒 | 通过 |
| [kernel / arm64 / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141413118887) | 00:28:58 | 4分27秒 | 通过 |
| [kernel / arm64 / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141414485757) | 00:33:30 | 1分39秒 | 通过 |
| [kernel / amd64 / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141418045254) | 00:45:40 | 1分37秒 | 通过 |
| [release-tests / validate (arm64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141418511890) | 00:47:22 | 2分37秒 | 通过 |
| [release-tests / validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141418511905) | 00:47:22 | 1分08秒 | 通过 |
| [release-tests / validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141418511979) | 00:47:20 | 1分33秒 | 通过 |
| [release-tests / validate (amd64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141418511981) | 00:47:20 | 4分15秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141418512101) | 00:47:20 | 0分06秒 | 通过 |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141419735957) | 00:51:40 | 0分32秒 | 通过 |
| [apt (ubuntu-24.04-arm)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141419905667) | 00:52:17 | 2分23秒 | 通过 |
| [apt (ubuntu-24.04)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141419905689) | 00:52:17 | 2分23秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961/job/141420618027) | 00:55:47 | 0分18秒 | 通过 |

</details>

<details><summary>r1125 固定与滚动 APT 匿名双架构安装</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [select](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46288708861/job/141427152254) | 01:16:57 | 0分06秒 | 通过 |
| [Public APT · amd64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46288708861/job/141427194074) | 01:17:06 | 3分10秒 | 通过 |
| [Public APT · arm64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46288708861/job/141427194114) | 01:17:08 | 3分24秒 | 通过 |
| [Public APT · arm64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46288708861/job/141427194164) | 01:17:08 | 2分43秒 | 通过 |
| [Public APT · amd64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46288708861/job/141427194179) | 01:17:07 | 4分15秒 | 通过 |

</details>

<details><summary>XAO 原生缓存和 QMP HTTP 传输</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46281174194/job/141403458885) | 23:57:21 | 0分08秒 | 通过 |
| [services](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46281174194/job/141403459085) | 23:57:44 | 0分21秒 | 通过 |
| [seed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46281174194/job/141403459168) | 23:57:45 | 0分08秒 | 通过 |
| [isolated](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46281174194/job/141403915007) | 23:58:10 | 0分04秒 | 通过 |
| [reader](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46281174194/job/141403915114) | 23:58:17 | 0分04秒 | 通过 |

</details>

<details><summary>XAO 跨两次尝试验证两个原生架构的 ZIP 摘要</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [Validate 0.0 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46283780114/job/141415280195) | 00:36:08 | 0分05秒 | 通过 |
| [Validate 0.0 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46283780114/job/141415282156) | 00:23:58 | 0分04秒 | 通过 |
| [check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46283780114/job/141415331428) | 00:36:17 | 0分10秒 | 通过 |

</details>

<details><summary>XAO 自动恢复回执与运行分析导出</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [measure](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46286585528/job/141420496521) | 00:54:22 | 0分18秒 | 通过 |

</details>

<details><summary>XAO 直接从签名标签分派七组国产发行版测试</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [schedule](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291831884/job/141436935044) | 01:50:31 | 0分24秒 | 通过 |

</details>

<details><summary>r1125 七组国产发行版矩阵</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291858885/job/141437019036) | 01:50:48 | 0分05秒 | 通过 |
| [verify (openkylin-3, arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291858885/job/141437056951) | 01:53:07 | 2分16秒 | 通过 |
| [verify (deepin-25, amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291858885/job/141437056954) | 01:53:16 | 1分22秒 | 通过 |
| [verify (deepin-25, arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291858885/job/141437056972) | 01:53:31 | 1分14秒 | 通过 |
| [verify (openkylin-3, amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291858885/job/141437056982) | 01:50:56 | 2分15秒 | 通过 |
| [verify (openkylin-2, amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291858885/job/141437056985) | 01:50:56 | 2分07秒 | 通过 |
| [verify (openkylin-2, arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291858885/job/141437056998) | 01:50:58 | 2分28秒 | 通过 |
| [verify (deepin-23, amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291858885/job/141437057024) | 01:54:42 | 1分19秒 | 通过 |

</details>

<details><summary>XAO 指定原始升级报告按摘要保留</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [audit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291855012/job/141437005937) | 01:50:55 | 0分10秒 | 通过 |

</details>

<details><summary>XAO 对范围外网络工件仅记入到期清单</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [audit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291858445/job/141437017686) | 01:50:47 | 0分06秒 | 通过 |

</details>

<details><summary>r1126 独立验证已签名双架构二进制并重发</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141436812389) | 01:50:07 | 0分56秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141437106268) | 01:51:50 | 0分10秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141437380667) | 01:52:09 | 0分09秒 | 通过 |
| [kernel / amd64 / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141437464895) | 01:52:21 | 0分22秒 | 通过 |
| [kernel / arm64 / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141437464899) | 01:52:23 | 0分10秒 | 通过 |
| [kernel / arm64 / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141437534620) | 01:52:38 | 1分42秒 | 通过 |
| [kernel / amd64 / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141437583223) | 01:52:47 | 1分42秒 | 通过 |
| [release-tests / validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141438091457) | 01:54:33 | 1分36秒 | 通过 |
| [release-tests / validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141438091469) | 01:54:34 | 1分17秒 | 通过 |
| [release-tests / validate (amd64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141438091519) | 01:54:32 | 3分28秒 | 通过 |
| [release-tests / validate (arm64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141438091567) | 01:54:34 | 2分59秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141438091602) | 01:54:33 | 0分11秒 | 通过 |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141439084033) | 01:58:06 | 0分46秒 | 通过 |
| [apt (ubuntu-24.04-arm)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141439325880) | 01:58:57 | 2分35秒 | 通过 |
| [apt (ubuntu-24.04)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141439325991) | 01:58:55 | 3分03秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792213/job/141440249168) | 02:02:01 | 0分20秒 | 通过 |

</details>

<details><summary>公开包取件及队列修复质量门禁</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46291792067/job/141436811306) | 01:50:07 | 1分11秒 | 通过 |

</details>

<details><summary>Kernel MCP 官方客户端匿名联调</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [client](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46292711012/job/141439711634) | 02:00:16 | 0分18秒 | 通过 |

</details>

<details><summary>r1127 双架构重新编译与签名</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141442806242) | 02:10:32 | 1分07秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141443160962) | 02:11:42 | 0分09秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141443216679) | 02:11:54 | 0分12秒 | 通过 |
| [kernel / arm64 / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141443294777) | 02:12:11 | 3分25秒 | 通过 |
| [kernel / amd64 / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141443294837) | 02:12:22 | 17分09秒 | 通过 |
| [kernel / arm64 / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141444356686) | 02:15:41 | 1分27秒 | 通过 |
| [kernel / amd64 / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141448502547) | 02:29:33 | 1分47秒 | 通过 |
| [release-tests / validate (arm64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141449061704) | 02:31:25 | 3分50秒 | 通过 |
| [release-tests / validate (amd64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141449061740) | 02:31:24 | 3分19秒 | 通过 |
| [release-tests / validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141449061788) | 02:31:24 | 1分17秒 | 通过 |
| [release-tests / validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141449061812) | 02:31:25 | 1分03秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141449061836) | 02:31:23 | 0分10秒 | 通过 |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141450264346) | 02:35:21 | 0分31秒 | 通过 |
| [apt (ubuntu-24.04)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141450449631) | 02:35:56 | 2分21秒 | 通过 |
| [apt (ubuntu-24.04-arm)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141450449636) | 02:35:57 | 2分44秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293704376/job/141451273217) | 02:38:44 | 0分28秒 | 通过 |

</details>

<details><summary>r1127 匿名 APT 双架构</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [select](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46296461002/job/141451447809) | 02:39:21 | 0分08秒 | 通过 |
| [Public APT · arm64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46296461002/job/141451498897) | 02:39:34 | 2分50秒 | 通过 |
| [Public APT · amd64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46296461002/job/141451498906) | 02:39:34 | 2分46秒 | 通过 |
| [Public APT · arm64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46296461002/job/141451498913) | 02:39:34 | 3分08秒 | 通过 |
| [Public APT · amd64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46296461002/job/141451498928) | 02:39:32 | 2分45秒 | 通过 |

</details>

<details><summary>r1128 签名公开发布</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141458734389) | 03:04:35 | 0分44秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141458981792) | 03:05:22 | 0分11秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141459053963) | 03:05:36 | 0分20秒 | 通过 |
| [kernel / amd64 / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141459171077) | 03:05:59 | 0分22秒 | 通过 |
| [kernel / arm64 / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141459171106) | 03:06:00 | 0分11秒 | 通过 |
| [kernel / arm64 / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141459249017) | 03:06:16 | 1分28秒 | 通过 |
| [kernel / amd64 / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141459302267) | 03:06:24 | 1分44秒 | 通过 |
| [release-tests / validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141459843695) | 03:08:12 | 1分26秒 | 通过 |
| [release-tests / validate (arm64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141459843708) | 03:08:13 | 3分04秒 | 通过 |
| [release-tests / validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141459843740) | 03:08:13 | 1分05秒 | 通过 |
| [release-tests / validate (amd64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141459843742) | 03:08:11 | 4分00秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141459843864) | 03:08:11 | 0分06秒 | 通过 |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141461078563) | 03:12:16 | 0分36秒 | 通过 |
| [apt (ubuntu-24.04-arm)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141461287668) | 03:12:57 | 2分33秒 | 通过 |
| [apt (ubuntu-24.04)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141461287713) | 03:12:54 | 2分44秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298797448/job/141462104715) | 03:15:41 | 0分19秒 | 通过 |

</details>

<details><summary>r1128 匿名 APT 双架构</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [select](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46299918141/job/141462228807) | 03:16:06 | 0分09秒 | 通过 |
| [Public APT · arm64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46299918141/job/141462285004) | 03:16:20 | 2分44秒 | 通过 |
| [Public APT · amd64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46299918141/job/141462285029) | 03:16:18 | 3分48秒 | 通过 |
| [Public APT · amd64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46299918141/job/141462285036) | 03:16:18 | 4分06秒 | 通过 |
| [Public APT · arm64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46299918141/job/141462285046) | 03:16:20 | 3分05秒 | 通过 |

</details>

<details><summary>r1129 稳定版公开发布</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141464860323) | 03:24:52 | 0分35秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141465050366) | 03:25:30 | 0分17秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141465148664) | 03:25:50 | 0分14秒 | 通过 |
| [kernel / amd64 / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141465233703) | 03:26:06 | 0分15秒 | 通过 |
| [kernel / arm64 / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141465233792) | 03:26:08 | 0分11秒 | 通过 |
| [kernel / arm64 / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141465313241) | 03:26:24 | 1分37秒 | 通过 |
| [kernel / amd64 / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141465322151) | 03:26:26 | 1分47秒 | 通过 |
| [release-tests / validate (amd64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141465865873) | 03:28:16 | 3分56秒 | 通过 |
| [release-tests / validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141465865906) | 03:28:17 | 1分19秒 | 通过 |
| [release-tests / validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141465865983) | 03:28:18 | 0分59秒 | 通过 |
| [release-tests / validate (arm64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141465865994) | 03:28:17 | 2分31秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141465866049) | 03:28:17 | 0分04秒 | 通过 |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141467024241) | 03:32:17 | 0分26秒 | 通过 |
| [apt (ubuntu-24.04-arm)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141467179481) | 03:32:48 | 2分31秒 | 通过 |
| [apt (ubuntu-24.04)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141467179514) | 03:32:46 | 2分48秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46300757424/job/141468021145) | 03:35:37 | 0分27秒 | 通过 |

</details>

<details><summary>r1129 匿名 APT 双架构</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [select](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46301813016/job/141468182953) | 03:36:10 | 0分12秒 | 通过 |
| [Public APT · amd64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46301813016/job/141468253469) | 03:36:25 | 3分11秒 | 通过 |
| [Public APT · arm64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46301813016/job/141468253542) | 03:36:27 | 3分01秒 | 通过 |
| [Public APT · arm64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46301813016/job/141468253544) | 03:36:27 | 3分14秒 | 通过 |
| [Public APT · amd64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46301813016/job/141468253570) | 03:36:25 | 2分46秒 | 通过 |

</details>

<details><summary>OpenWrt Full 首次升级超时</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293196230/job/141441213264) | 02:05:14 | 5分01秒 | 失败 |

</details>

<details><summary>OpenWrt Full 同固件升级、保留配置与公开发布</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46294292703/job/141444644880) | 02:16:39 | 1分58秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46294292703/job/141445258748) | 02:18:40 | 0分14秒 | 通过 |

</details>

<details><summary>7.3.6 通用 RISC-V 和 LoongArch 交叉编译及启动</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46292842255/job/141440110170) | 02:01:32 | 0分05秒 | 通过 |
| [Cross compile, inspect and boot · riscv64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46292842255/job/141440146580) | 02:01:40 | 5分08秒 | 通过 |
| [Cross compile, inspect and boot · loong64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46292842255/job/141440146654) | 02:01:41 | 4分41秒 | 通过 |

</details>

<details><summary>RISC-V 玄铁虚拟机</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46294378668/job/141444906627) | 02:17:30 | 0分06秒 | 通过 |
| [Cross compile, inspect and boot · riscv64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46294378668/job/141444952680) | 02:17:38 | 5分05秒 | 通过 |

</details>

<details><summary>RISC-V 进迭虚拟机</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46294378721/job/141444906761) | 02:17:30 | 0分09秒 | 通过 |
| [Cross compile, inspect and boot · riscv64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46294378721/job/141444968836) | 02:17:42 | 5分11秒 | 通过 |

</details>

<details><summary>openKylin 2 amd64 厂商原生源码包</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279457120/job/141398089518) | 23:39:51 | 0分04秒 | 通过 |
| [build · openkylin-2 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279457120/job/141398772391) | 23:40:23 | 117分42秒 | 通过 |

</details>

<details><summary>openKylin 2 arm64 厂商原生源码包</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298938288/job/141459157745) | 03:06:02 | 0分07秒 | 通过 |
| [build · openkylin-2 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298938288/job/141459237760) | 03:06:14 | 63分50秒 | 通过 |

</details>

<details><summary>openKylin 3 amd64 厂商原生源码包</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298938401/job/141459158318) | 03:05:57 | 0分04秒 | 通过 |
| [build · openkylin-3 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298938401/job/141459198816) | 03:06:03 | 100分49秒 | 通过 |

</details>

<details><summary>openKylin 3 arm64 厂商原生源码包</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276080614/job/141387524933) | 23:02:02 | 0分09秒 | 通过 |
| [build · openkylin-3 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276080614/job/141387582939) | 23:02:23 | 235分26秒 | 通过 |

</details>

<details><summary>GCC Standard 源码晋级</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293734972/job/141442906520) | 02:10:51 | 0分06秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293734972/job/141442947189) | 02:11:04 | 0分15秒 | 通过 |
| [kernel](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293734972/job/141443058469) | 02:11:21 | 119分06秒 | 通过 |
| [promote](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293734972/job/141478159314) | 04:10:30 | 0分22秒 | 通过 |

</details>

<details><summary>GCC PGO 源码晋级</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298674206/job/141458351419) | 03:03:24 | 0分04秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298674206/job/141458412606) | 03:03:39 | 0分10秒 | 通过 |
| [kernel](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298674206/job/141458520184) | 03:03:52 | 62分16秒 | 通过 |
| [promote](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298674206/job/141476868621) | 04:06:13 | 0分12秒 | 通过 |

</details>

<details><summary>GCC PGO+LTO 源码晋级</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293734967/job/141442905896) | 02:10:51 | 0分05秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293734967/job/141442945893) | 02:11:06 | 0分09秒 | 通过 |
| [kernel](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293734967/job/141443039964) | 02:11:18 | 72分55秒 | 通过 |
| [promote](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293734967/job/141464675995) | 03:24:15 | 0分11秒 | 通过 |

</details>

<details><summary>GCC Standard 晋级镜像复验</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46305086948/job/141478489509) | 04:11:34 | 0分07秒 | 通过 |
| [Retest · gcc · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46305086948/job/141478537270) | 04:11:43 | 6分23秒 | 通过 |

</details>

<details><summary>GCC PGO 晋级镜像复验</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46304675508/job/141477195322) | 04:07:15 | 0分07秒 | 通过 |
| [Retest · gcc · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46304675508/job/141477244820) | 04:07:25 | 7分48秒 | 通过 |

</details>

<details><summary>GCC PGO+LTO 晋级镜像复验</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46304665384/job/141477164254) | 04:07:10 | 0分06秒 | 通过 |
| [Retest · gcc · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46304665384/job/141477211869) | 04:07:20 | 5分34秒 | 通过 |

</details>

<details><summary>kernel.org Clang 双架构原生复验</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293468019/job/141442070071) | 02:08:03 | 0分06秒 | 通过 |
| [Retest · clang · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293468019/job/141442116915) | 02:08:20 | 8分17秒 | 通过 |
| [Retest · clang · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293468019/job/141442116974) | 02:08:14 | 5分12秒 | 通过 |

</details>

<details><summary>Binutils 原生 OCI 复验</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293459006/job/141442042871) | 02:07:58 | 0分14秒 | 通过 |
| [Retest · binutils · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46293459006/job/141442133803) | 02:08:15 | 6分12秒 | 通过 |

</details>

<details><summary>ARM64 LLVM 真实内核训练与首轮 BOLT 构建</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434707875/job/141903476532) | 22:03:17 | 0分05秒 | 通过 |
| [train](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434707875/job/141903561541) | 22:03:27 | 32分16秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434707875/job/141924608592) | 22:35:49 | 2分14秒 | 失败 |

</details>

<details><summary>GCC T04 同宿主 Standard / PGO</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [measure](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46433776612/job/141900185388) | 21:57:58 | 29分10秒 | 失败 |

</details>

<details><summary>GCC T05 同宿主 PGO / PGO+LTO</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [measure](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46433783428/job/141900212730) | 21:58:01 | 21分08秒 | 失败 |

</details>

<details><summary>国产安装盘首次原生安装、回退实验</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [installed (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298820519/job/141458806189) | 03:04:48 | 9分20秒 | 失败 |
| [installed (openkylin-2)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298820519/job/141458806416) | 03:04:54 | 30分37秒 | 失败 |

</details>

<details><summary>deepin KVM 首次修复复测</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [installed (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46433777249/job/141900231110) | 21:58:04 | 4分31秒 | 失败 |

</details>

<details><summary>openKylin 安装器读取 ISO 自动答案</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [installed (openkylin-2)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434488944/job/141902691028) | 22:02:02 | 5分48秒 | 失败 |

</details>

<details><summary>deepin 实际 QEMU 权限回退复测</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [installed (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435032097/job/141904637269) | 22:05:08 | 5分01秒 | 失败 |

</details>

<details><summary>Linux 7.3.7 初次质量门禁</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46433945099/job/141900800058) | 21:59:00 | 0分39秒 | 失败 |
| [requested-publication](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46433945099/job/141901224852) | 21:59:42 | 0分04秒 | 失败 |

</details>

<details><summary>Linux 7.3.7 r1131 双架构编译验证 · 签发跳过</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434379831/job/141902296914) | 22:01:24 | 1分00秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434379831/job/141902952659) | 22:02:27 | 0分05秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434379831/job/141903040779) | 22:02:36 | 0分18秒 | 通过 |
| [kernel / amd64 / Compile 7.3.7 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434379831/job/141903265458) | 22:02:57 | 133分27秒 | 通过 |
| [kernel / arm64 / Compile 7.3.7 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434379831/job/141903265590) | 22:02:59 | 35分27秒 | 通过 |
| [kernel / arm64 / Validate 7.3.7 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434379831/job/141926424259) | 22:38:31 | 1分23秒 | 通过 |
| [kernel / amd64 / Validate 7.3.7 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434379831/job/141993134860) | 00:16:28 | 1分48秒 | 通过 |
| [release-tests / validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434379831/job/141994464088) | 00:18:20 | 1分24秒 | 通过 |
| [release-tests / validate (amd64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434379831/job/141994464116) | 00:18:20 | 3分25秒 | 通过 |
| [release-tests / validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434379831/job/141994464139) | 00:18:22 | 1分29秒 | 通过 |
| [release-tests / validate (arm64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434379831/job/141994464148) | 00:18:22 | 3分19秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46434379831/job/141994464305) | 00:18:19 | 0分05秒 | 通过 |

</details>

<details><summary>Linux 7.3.7 RISC-V 和 LoongArch 交叉编译及启动</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435111716/job/141904905748) | 22:05:33 | 0分08秒 | 通过 |
| [Cross compile, inspect and boot · riscv64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435111716/job/141905016104) | 22:05:44 | 4分52秒 | 通过 |
| [Cross compile, inspect and boot · loong64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435111716/job/141905016107) | 22:05:45 | 3分25秒 | 通过 |

</details>

<details><summary>7.4-rc5 Clang Minimal 双架构</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435447803/job/141906103308) | 22:07:27 | 0分44秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435447803/job/141906602928) | 22:08:14 | 0分10秒 | 通过 |
| [kernel / arm64 / Compile 7.4-rc5 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435447803/job/141906734131) | 22:08:29 | 10分12秒 | 失败 |
| [kernel / amd64 / Compile 7.4-rc5 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435447803/job/141906734170) | 22:08:27 | 16分34秒 | 失败 |

</details>

<details><summary>openKylin KVM 启动器复测</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [installed (openkylin-2)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435700153/job/141906989559) | 22:08:50 | 5分10秒 | 失败 |

</details>

<details><summary>国产桌面在受限 KVM 环境装盘与多次启动</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [installed (openkylin-2)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46436203432/job/141908750973) | 22:11:34 | 6分21秒 | 失败 |
| [installed (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46436203432/job/141908751669) | 22:11:34 | 18分02秒 | 失败 |

</details>

<details><summary>Linux 7.3.7 r1133 双架构编译验证 · 签发跳过</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438300544/job/141916149673) | 22:22:54 | 0分52秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438300544/job/141916737875) | 22:23:49 | 0分14秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438300544/job/141916933539) | 22:24:07 | 0分11秒 | 通过 |
| [kernel / amd64 / Compile 7.3.7 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438300544/job/141917089201) | 22:24:21 | 91分47秒 | 通过 |
| [kernel / arm64 / Compile 7.3.7 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438300544/job/141917089252) | 22:24:23 | 36分26秒 | 通过 |
| [kernel / arm64 / Validate 7.3.7 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438300544/job/141941175967) | 23:00:54 | 1分35秒 | 通过 |
| [kernel / amd64 / Validate 7.3.7 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438300544/job/141979064534) | 23:56:11 | 2分29秒 | 通过 |
| [release-tests / validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438300544/job/141980798653) | 23:58:43 | 1分25秒 | 通过 |
| [release-tests / validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438300544/job/141980798658) | 23:58:45 | 1分05秒 | 通过 |
| [release-tests / validate (arm64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438300544/job/141980798769) | 23:58:45 | 2分45秒 | 通过 |
| [release-tests / validate (amd64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438300544/job/141980798790) | 23:58:43 | 2分53秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438300544/job/141980799060) | 23:58:43 | 0分14秒 | 通过 |

</details>

<details><summary>7.4-rc5 宿主工具 ABI 修复后的双架构编译与启动</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438302473/job/141916166539) | 22:22:57 | 1分08秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438302473/job/141916954844) | 22:24:09 | 0分11秒 | 通过 |
| [kernel / amd64 / Compile 7.4-rc5 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438302473/job/141917117010) | 22:24:24 | 4分38秒 | 通过 |
| [kernel / arm64 / Compile 7.4-rc5 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438302473/job/141917117219) | 22:24:26 | 3分02秒 | 通过 |
| [kernel / arm64 / Validate 7.4-rc5 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438302473/job/141919162413) | 22:27:33 | 1分50秒 | 通过 |
| [kernel / amd64 / Validate 7.4-rc5 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438302473/job/141920197510) | 22:29:06 | 4分00秒 | 通过 |

</details>

<details><summary>GCC Standard 与 PGO 同宿主四轮编译启动</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [measure](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46439447816/job/141920226759) | 22:29:08 | 22分03秒 | 通过 |

</details>

<details><summary>GCC PGO 与 PGO+LTO 同宿主四轮编译启动</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [measure](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438902510/job/141918281740) | 22:26:11 | 16分58秒 | 通过 |

</details>

<details><summary>ARM64 LLVM 相同训练数据的 PGO+ThinLTO 对照</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46440859837/job/141925181156) | 22:36:39 | 0分10秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46440859837/job/141925335477) | 22:36:55 | 55分41秒 | 通过 |
| [kernel](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46440859837/job/141963020716) | 23:32:42 | 31分47秒 | 失败 |

</details>

<details><summary>ARM64 LLVM BOLT 正确 Ninja 目标复测</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46443031753/job/141932903611) | 22:48:20 | 0分05秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46443031753/job/141932990809) | 22:48:30 | 75分33秒 | 失败 |

</details>

<details><summary>openKylin 2 原始 Casper 安装介质复测</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [installed (openkylin-2)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438377338/job/141916432024) | 22:23:20 | 39分35秒 | 失败 |

</details>

<details><summary>deepin 已安装系统启动与独立服务验证</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [installed (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46440147889/job/141922671503) | 22:32:50 | 12分08秒 | 失败 |

</details>

<details><summary>deepin 独立串口与磐石事务复测</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [installed (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46443212261/job/141933545714) | 22:49:19 | 10分38秒 | 失败 |

</details>

<details><summary>稳定版 7.3.7 r1137 签名与发布</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/141964904078) | 23:35:25 | 1分08秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/141965705536) | 23:36:36 | 0分16秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/141965927088) | 23:36:56 | 0分10秒 | 通过 |
| [kernel / amd64 / Compile 7.3.7 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/141966084229) | 23:37:09 | 89分09秒 | 通过 |
| [kernel / arm64 / Compile 7.3.7 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/141966084779) | 23:37:12 | 3分37秒 | 通过 |
| [kernel / arm64 / Validate 7.3.7 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/141968616392) | 23:40:54 | 2分49秒 | 通过 |
| [kernel / amd64 / Validate 7.3.7 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/142027180440) | 01:06:21 | 1分58秒 | 通过 |
| [release-tests / validate (amd64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/142028555564) | 01:08:22 | 3分37秒 | 通过 |
| [release-tests / validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/142028555704) | 01:08:22 | 1分16秒 | 通过 |
| [release-tests / validate (arm64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/142028555855) | 01:08:24 | 2分54秒 | 通过 |
| [release-tests / validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/142028555859) | 01:08:25 | 1分13秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/142028555953) | 01:08:23 | 0分12秒 | 通过 |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/142031046173) | 01:12:06 | 0分49秒 | 通过 |
| [apt (ubuntu-24.04)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/142031664350) | 01:12:58 | 2分16秒 | 通过 |
| [apt (ubuntu-24.04-arm)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/142031664532) | 01:13:00 | 2分21秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46452049984/job/142033331269) | 01:15:26 | 0分23秒 | 通过 |

</details>

<details><summary>固定与滚动 APT 四客户端 r1137</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [select](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46471340789/job/142033689653) | 01:15:57 | 0分15秒 | 通过 |
| [Public APT · arm64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46471340789/job/142033902937) | 01:16:18 | 3分04秒 | 通过 |
| [Public APT · amd64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46471340789/job/142033902973) | 01:16:15 | 2分35秒 | 通过 |
| [Public APT · arm64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46471340789/job/142033903028) | 01:16:17 | 2分44秒 | 通过 |
| [Public APT · amd64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46471340789/job/142033903077) | 01:16:15 | 3分20秒 | 通过 |

</details>

<details><summary>稳定版 7.3.7 r1138 签名与发布</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142170969588) | 04:49:17 | 0分54秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142171540605) | 04:50:14 | 0分11秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142171683042) | 04:50:28 | 0分12秒 | 通过 |
| [kernel / arm64 / Compile 7.3.7 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142171842174) | 04:50:45 | 3分46秒 | 通过 |
| [kernel / amd64 / Compile 7.3.7 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142171842327) | 04:50:43 | 17分05秒 | 通过 |
| [kernel / arm64 / Validate 7.3.7 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142174192763) | 04:54:36 | 1分40秒 | 通过 |
| [kernel / amd64 / Validate 7.3.7 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142182473593) | 05:07:51 | 2分00秒 | 通过 |
| [release-tests / validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142183768674) | 05:09:54 | 1分11秒 | 通过 |
| [release-tests / validate (amd64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142183768723) | 05:09:54 | 2分58秒 | 通过 |
| [release-tests / validate (arm64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142183768799) | 05:09:56 | 2分49秒 | 通过 |
| [release-tests / validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142183768902) | 05:09:56 | 1分05秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142183769055) | 05:09:56 | 0分13秒 | 通过 |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142185701690) | 05:12:58 | 0分29秒 | 通过 |
| [apt (ubuntu-24.04)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142186069755) | 05:13:30 | 3分12秒 | 通过 |
| [apt (ubuntu-24.04-arm)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142186070310) | 05:13:33 | 2分42秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148559/job/142188157851) | 05:16:45 | 0分21秒 | 通过 |

</details>

<details><summary>固定与滚动 APT 四客户端 r1138</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [select](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46515104168/job/142188455935) | 05:17:13 | 0分08秒 | 通过 |
| [Public APT · amd64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46515104168/job/142188571047) | 05:17:24 | 2分31秒 | 通过 |
| [Public APT · arm64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46515104168/job/142188571102) | 05:17:26 | 2分44秒 | 通过 |
| [Public APT · amd64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46515104168/job/142188571214) | 05:17:24 | 3分39秒 | 通过 |
| [Public APT · arm64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46515104168/job/142188571283) | 05:17:26 | 2分47秒 | 通过 |

</details>

<details><summary>6.12.120 LTS 首轮 ABI 检查</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46444964448/job/141939828319) | 22:58:51 | 1分00秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46444964448/job/141940521627) | 22:59:55 | 0分10秒 | 通过 |
| [kernel / arm64 / Compile 6.12.120 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46444964448/job/141940676088) | 23:00:10 | 5分01秒 | 通过 |
| [kernel / amd64 / Compile 6.12.120 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46444964448/job/141940676117) | 23:00:08 | 6分48秒 | 失败 |
| [kernel / arm64 / Validate 6.12.120 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46444964448/job/141944142395) | 23:05:16 | 1分16秒 | 通过 |

</details>

<details><summary>6.12.120 LTS 双架构回归</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46446995846/job/141946984947) | 23:09:24 | 0分40秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46446995846/job/141947480079) | 23:10:07 | 0分14秒 | 通过 |
| [kernel / arm64 / Compile 6.12.120 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46446995846/job/141947670761) | 23:10:26 | 1分25秒 | 通过 |
| [kernel / amd64 / Compile 6.12.120 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46446995846/job/141947670904) | 23:10:24 | 3分53秒 | 通过 |
| [kernel / arm64 / Validate 6.12.120 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46446995846/job/141948696509) | 23:11:56 | 1分08秒 | 通过 |
| [kernel / amd64 / Validate 6.12.120 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46446995846/job/141950390707) | 23:14:23 | 2分42秒 | 通过 |

</details>

<details><summary>deepin 25.3 安装更新与回退</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [installed (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46445426284/job/141941458313) | 23:01:17 | 16分30秒 | 通过 |

</details>

<details><summary>openKylin 2.0 SP2 原生更新后启动</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [installed (openkylin-2)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46445981983/job/141943407690) | 23:04:09 | 18分31秒 | 失败 |

</details>

<details><summary>openKylin 2.0 SP2 精确部署回退</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [installed (openkylin-2)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46451909023/job/141964412795) | 23:34:42 | 18分54秒 | 通过 |

</details>

<details><summary>ARM64 LLVM BOLT 完整资格测试</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148943/job/142170979225) | 04:49:19 | 0分06秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148943/job/142171083540) | 04:49:31 | 50分29秒 | 通过 |
| [kernel](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148943/job/142202735503) | 05:40:05 | 30分14秒 | 通过 |
| [promote](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148943/job/142221202980) | 06:10:25 | 0分11秒 | 通过 |

</details>

<details><summary>ARM64 LLVM PGO + ThinLTO 完整资格测试</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510147687/job/142170975366) | 04:49:18 | 0分09秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510147687/job/142171103088) | 04:49:33 | 0分08秒 | 通过 |
| [kernel](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510147687/job/142171247977) | 04:49:47 | 30分46秒 | 通过 |
| [promote](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510147687/job/142190594303) | 05:20:39 | 0分17秒 | 通过 |

</details>

<details><summary>ARM64 LLVM BOLT 同宿主 ABBA</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [measure](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594300819/job/142459494421) | 14:56:11 | 16分56秒 | 通过 |

</details>

<details><summary>7.3.7 r1137 多格式构建</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46472214253/job/142036823155) | 01:20:36 | 0分12秒 | 通过 |
| [build (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46472214253/job/142036999375) | 01:20:53 | 1分48秒 | 通过 |
| [build (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46472214253/job/142036999491) | 01:20:51 | 4分18秒 | 通过 |
| [rpm-install (Anolis-23, arm64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46472214253/job/142039920853) | 01:25:14 | 1分03秒 | 通过 |
| [rpm-install (Anolis-23, amd64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46472214253/job/142039920913) | 01:25:12 | 1分18秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, amd64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46472214253/job/142039920953) | 01:25:12 | 3分19秒 | 通过 |
| [rpm-install (OpenCloudOS-9, amd64, opencloudos/opencloudos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46472214253/job/142039921020) | 01:25:13 | 2分04秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, arm64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46472214253/job/142039921060) | 01:25:14 | 4分35秒 | 通过 |

</details>

<details><summary>7.3.7 r1137 多格式签发</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46491716741/job/142105767079) | 03:07:23 | 1分49秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46491716741/job/142107013843) | 03:09:15 | 0分55秒 | 通过 |

</details>

<details><summary>7.3.7 r1137 六个公开 DNF 与 Pacman 客户端</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [clients (amd64, Anolis-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46518993457/job/142202296701) | 05:39:19 | 1分11秒 | 通过 |
| [clients (amd64, OpenCloudOS-9)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46518993457/job/142202297156) | 05:39:19 | 1分09秒 | 通过 |
| [clients (arm64, Anolis-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46518993457/job/142202297241) | 05:39:21 | 0分52秒 | 通过 |
| [clients (amd64, pacman)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46518993457/job/142202297274) | 05:39:20 | 0分37秒 | 通过 |
| [clients (arm64, openEuler-24.03-LTS-SP3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46518993457/job/142202297276) | 05:39:22 | 2分40秒 | 通过 |
| [clients (amd64, openEuler-24.03-LTS-SP3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46518993457/job/142202297303) | 05:39:20 | 2分07秒 | 通过 |

</details>

<details><summary>7.3.7 r1138 多格式首轮 · openEuler 下载超时</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594537474/job/142460277880) | 14:57:58 | 0分09秒 | 通过 |
| [build (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594537474/job/142460363462) | 14:58:13 | 1分44秒 | 通过 |
| [build (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594537474/job/142460363505) | 14:58:11 | 4分22秒 | 通过 |
| [rpm-install (OpenCloudOS-9, amd64, opencloudos/opencloudos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594537474/job/142462323883) | 15:02:36 | 1分57秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, amd64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594537474/job/142462323914) | 15:02:36 | 28分18秒 | 取消 |
| [rpm-install (Anolis-23, amd64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594537474/job/142462323956) | 15:02:36 | 1分20秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, arm64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594537474/job/142462323981) | 15:02:38 | 28分15秒 | 取消 |
| [rpm-install (Anolis-23, arm64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594537474/job/142462324284) | 15:02:38 | 1分08秒 | 通过 |

</details>

<details><summary>7.3.7 r1138 发布后检查上游</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [stable / schedule](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594538143/job/142460280651) | 14:57:59 | 0分08秒 | 通过 |

</details>

<details><summary>7.3.7 r1138 供应链证明</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [audit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594538599/job/142460281708) | 14:58:00 | 0分44秒 | 通过 |
| [attest](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594538599/job/142460633874) | 14:58:47 | 0分22秒 | 通过 |

</details>

<details><summary>r1138 镜像恢复下载 · ARM64 安装脚本提前结束</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46599541057/job/142477005243) | 15:35:06 | 0分08秒 | 通过 |
| [build (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46599541057/job/142477095171) | 15:35:20 | 1分45秒 | 通过 |
| [build (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46599541057/job/142477095260) | 15:35:17 | 4分13秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, arm64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46599541057/job/142479069868) | 15:39:35 | 5分29秒 | 通过 |
| [rpm-install (Anolis-23, arm64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46599541057/job/142479069905) | 15:39:36 | 0分48秒 | 通过 |
| [rpm-install (OpenCloudOS-9, amd64, opencloudos/opencloudos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46599541057/job/142479069919) | 15:39:33 | 1分13秒 | 通过 |
| [rpm-install (Anolis-23, amd64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46599541057/job/142479069980) | 15:39:34 | 1分49秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, amd64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46599541057/job/142479070076) | 15:39:34 | 7分52秒 | 通过 |

</details>

<details><summary>openEuler 镜像修复的工程质量检查</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46599540357/job/142476993081) | 15:35:05 | 0分56秒 | 通过 |

</details>

<details><summary>公开工具链与软件源页面检查</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46596864051/job/142468024531) | 15:15:23 | 0分42秒 | 通过 |

</details>

<details><summary>7.3.7 r1137 多格式签名与双格式 SBOM</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [audit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594538617/job/142460282349) | 14:57:59 | 0分30秒 | 通过 |
| [attest](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594538617/job/142460525648) | 14:58:32 | 0分24秒 | 通过 |

</details>

<details><summary>r1138 双架构多格式构建、外部模块及卸载完整复验</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601251242/job/142482729215) | 15:47:25 | 0分05秒 | 通过 |
| [build (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601251242/job/142482795772) | 15:47:36 | 2分01秒 | 通过 |
| [build (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601251242/job/142482795842) | 15:47:33 | 3分43秒 | 通过 |
| [rpm-install (Anolis-23, arm64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601251242/job/142484621520) | 15:51:22 | 0分57秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, amd64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601251242/job/142484621611) | 15:51:19 | 16分09秒 | 通过 |
| [rpm-install (OpenCloudOS-9, amd64, opencloudos/opencloudos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601251242/job/142484621639) | 15:51:19 | 1分28秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, arm64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601251242/job/142484621645) | 15:51:21 | 2分04秒 | 通过 |
| [rpm-install (Anolis-23, amd64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601251242/job/142484621649) | 15:51:20 | 1分03秒 | 通过 |

</details>

<details><summary>r1138 八个扩展格式客户端 · 首轮</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [validate (arm64, alpine)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601744233/job/142484435824) | 15:50:58 | 2分38秒 | 失败 |
| [validate (amd64, gentoo)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601744233/job/142484436190) | 15:50:57 | 3分54秒 | 通过 |
| [validate (arm64, bootc)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601744233/job/142484436198) | 15:50:58 | 0分35秒 | 失败 |
| [validate (arm64, gentoo)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601744233/job/142484436210) | 15:50:58 | 2分22秒 | 通过 |
| [validate (amd64, nix)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601744233/job/142484436360) | 15:50:57 | 4分12秒 | 通过 |
| [validate (amd64, bootc)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601744233/job/142484436398) | 15:50:57 | 2分15秒 | 失败 |
| [validate (amd64, alpine)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601744233/job/142484436779) | 15:50:56 | 6分48秒 | 失败 |
| [validate (arm64, nix)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601744233/job/142484437064) | 15:50:59 | 1分20秒 | 通过 |

</details>

<details><summary>r1138 Fedora 44 bootc 更新官方镜像后的双架构复验</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [validate (amd64, bootc)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46602122583/job/142485736913) | 15:53:38 | 3分52秒 | 通过 |
| [validate (arm64, bootc)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46602122583/job/142485737323) | 15:53:41 | 2分47秒 | 通过 |

</details>

<details><summary>安装脚本真实退出状态的回归检查</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601739460/job/142484407075) | 15:50:53 | 1分06秒 | 通过 |

</details>

<details><summary>r1138 Alpine 签名安装、initramfs、外部模块及卸载复验</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [validate (arm64, alpine)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46602431283/job/142486760071) | 15:55:51 | 3分36秒 | 通过 |
| [validate (amd64, alpine)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46602431283/job/142486760504) | 15:55:48 | 6分57秒 | 通过 |

</details>

<details><summary>r1138 RPM/Pacman/TAR 完整证据门禁与签名发布</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46604229896/job/142492814039) | 16:08:25 | 1分04秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46604229896/job/142493370166) | 16:09:32 | 0分41秒 | 通过 |

</details>

<details><summary>r1138 公开多格式签名清单、SBOM 与证明</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [audit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46604639733/job/142494209754) | 16:11:11 | 0分37秒 | 通过 |
| [attest](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46604639733/job/142494542465) | 16:11:53 | 0分29秒 | 通过 |

</details>

<details><summary>r1138 多格式软件源部署</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [render](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46604517585/job/142495312842) | 16:13:25 | 2分05秒 | 通过 |
| [deploy](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46604517585/job/142496393779) | 16:15:36 | 0分16秒 | 通过 |

</details>

<details><summary>r1138 已公开软件源的六个 DNF 与 Pacman 安装客户端</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [clients (amd64, openEuler-24.03-LTS-SP3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46605410541/job/142496826316) | 16:16:23 | 1分25秒 | 通过 |
| [clients (arm64, openEuler-24.03-LTS-SP3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46605410541/job/142496826767) | 16:16:25 | 2分51秒 | 通过 |
| [clients (amd64, pacman)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46605410541/job/142496826771) | 16:16:23 | 0分33秒 | 通过 |
| [clients (amd64, Anolis-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46605410541/job/142496826847) | 16:16:23 | 1分10秒 | 通过 |
| [clients (amd64, OpenCloudOS-9)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46605410541/job/142496827030) | 16:16:23 | 0分55秒 | 通过 |
| [clients (arm64, Anolis-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46605410541/job/142496827031) | 16:16:26 | 1分00秒 | 通过 |

</details>

<details><summary>ARM64 LLVM 复测误用修复前提交 · 首次</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46504384214/job/142150616805) | 04:16:54 | 0分11秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46504384214/job/142150773278) | 04:17:11 | 78分38秒 | 失败 |

</details>

<details><summary>ARM64 LLVM 复测误用修复前提交 · 第二次</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46504384868/job/142150618608) | 04:16:54 | 0分06秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46504384868/job/142150718343) | 04:17:06 | 0分12秒 | 通过 |
| [kernel](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46504384868/job/142150901854) | 04:17:23 | 32分30秒 | 失败 |

</details>

<details><summary>r1138 六个公开客户端逐项生成实验室报告</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [clients (amd64, Anolis-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46606768059/job/142501432392) | 16:25:21 | 1分05秒 | 通过 |
| [clients (amd64, OpenCloudOS-9)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46606768059/job/142501432772) | 16:25:23 | 1分15秒 | 通过 |
| [clients (amd64, openEuler-24.03-LTS-SP3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46606768059/job/142501432785) | 16:25:22 | 7分12秒 | 通过 |
| [clients (amd64, pacman)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46606768059/job/142501432870) | 16:25:23 | 0分39秒 | 通过 |
| [clients (arm64, openEuler-24.03-LTS-SP3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46606768059/job/142501432874) | 16:25:24 | 3分28秒 | 通过 |
| [clients (arm64, Anolis-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46606768059/job/142501433099) | 16:25:24 | 0分42秒 | 通过 |

</details>

<details><summary>下载中心自动更新公开客户端的六条结果</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [render](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46607906098/job/142505287287) | 16:32:41 | 2分17秒 | 通过 |
| [deploy](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46607906098/job/142506502022) | 16:35:04 | 0分10秒 | 通过 |

</details>
