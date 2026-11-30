# RISC-V 与 LoongArch 交叉构建

在 GitHub Actions 的 **Cross-build Linux for RISC-V and LoongArch** 中选择 `all`，会在两个隔离的 Debian 13 amd64 环境分别构建 `riscv64` 与 `loong64`。`version` 留空时使用 kernel.org 最新稳定版，专用硬件配置要求选择相符的单一架构。[交叉构建工作流](../.github/workflows/cross-kernel.yml)

| Debian 架构 | Kbuild ARCH | 编译器前缀 | 启动环境 |
| --- | --- | --- | --- |
| `riscv64` | `riscv` | `riscv64-linux-gnu-` | QEMU virt、OpenSBI、串口 ttyS0 |
| `loong64` | `loongarch` | `loongarch64-linux-gnu-` | QEMU virt、LA464、Debian EDK II、串口 ttyS0 |

每个作业核实上游签名及版本，合并配置片段后复核最终 `.config`，使用 Kbuild `bindeb-pkg` 生成 DEB。校验读取软件包内的 `Architecture` 和 `Version`，检查头文件包中 `modpost` 等 ELF 工具以及镜像包中的模块确实属于目标架构。QEMU 从实际 DEB 抽取内核，启动交叉编译的静态 PID 1。串口必须返回预期的 `uname -r` 与 `uname -m`，然后关机。[RISC-V 启动文档](https://www.qemu.org/docs/master/system/riscv/virt.html) · [LoongArch 启动文档](https://www.qemu.org/docs/master/system/loongarch/virt.html)

成功产物 `cross-linux-<version>-<arch>-<hardware>` 包含镜像与头文件 DEB、有效配置、串口日志、上游签名者指纹、构建说明与 SHA-256 校验清单。实验记录 `lab-report-cross-<arch>-<hardware>` 保存各阶段证据和原始日志，保留期为 14 天。

LoongArch 内核启用 128 位 LSX，满足 Debian loong64 用户态的 LA64 v1.0 指令集基线。缺少该配置时，静态链接的 Debian 初始化程序也可能在启动时收到 SIGILL。[Debian 架构基线](https://wiki.debian.org/ArchitectureSpecificsMemo#loong64)

## 厂商配置片段

| 架构 | 参数 | 启用的上游能力 |
| --- | --- | --- |
| amd64 | `hygon`、`zhaoxin` | 对应 x86 CPU 的识别与平台修正 |
| arm64 | `phytium` | 包含飞腾控制器适配的 xHCI PCI 驱动 |
| arm64 | `kunpeng` | HiSilicon 平台、ACPI 及 uncore PMU |
| arm64 | `cix` | 此芯 SoC 和邮箱控制器 |
| loong64 | `loongson` | 龙芯 64 位平台与 Loongson-3 CPU 调频 |
| riscv64 | `xuantie` | 玄铁 T-Head SoC 和勘误处理 |
| riscv64 | `spacemit` | 进迭时空 SoC 和 K1 引脚控制器 |

配置片段只对所列上游能力做逐项复核，属于编译配置证据。跨架构运行结果对应具体 QEMU virt、固件和目标内核。实体机主板、固件、设备树、显卡、网络控制器及发行版安装需要记录对应的机型与实测日志。[硬件片段](../configs/hardware/)

## 原生发行版及硬件变种

在 **Build kernel deb packages** 中选择 `distribution` 和 `hardware`。`upstream` 与 `generic` 是原有通用构建。可选用户空间包括 `deepin-23`、`deepin-25`、`openkylin-2` 和 `openkylin-3`。`architecture=all` 会选取发行版镜像与处理器配置同时支持的架构，例如 `deepin-23` 只构建 amd64，而 `openkylin-3` 配合 `phytium` 只构建 arm64。指定不兼容的单一架构会在开始编译前报错。[原生构建入口](../.github/workflows/build.yml) · [固定镜像清单](../configs/distributions/targets.json)

变种使用验签后的 kernel.org 源码。在选定的通用、精简或均衡配置上合并架构、用户空间和可选硬件片段，逐项核验最终 Kconfig。`linux-image`、`linux-headers`、`/lib/modules`、缓存和 Actions 工件各自保留发行版与硬件身份。下载经验证的 DEB 请到该次运行的 `linux-…-<distribution>-<hardware>` 工件。通用签名 APT 仓库继续使用标准构建。需要厂商维护的源码和打包规则时可使用独立的 Vendor kernel 工作流。

发行版选项会额外拉取该架构的固定镜像，核实 `/etc/os-release` 后实际安装内核、生成 initramfs、编译外部模块并卸载。安装证据随构建保存为 `distro-install.log`、`distro-os-release.txt` 和构建记录中的镜像摘要。用户空间镜像的 major 版本和具体发行版 SP/桌面 ISO 分别记录。

实体机操作者可以提交带准确运行内核、板卡和驱动的只读 JSON，供其他用户按机型核对。[社区硬件测试记录](hardware-report.md)

## Linux 7.3.6 实测

| 目标 | 核验范围与客户机版本 |
| --- | --- |
| RISC-V Generic | 镜像与 headers 内目标 ELF、OpenSBI 与 QEMU virt 启动，客户机报告 `7.3.6-xxtx-riscv64-generic riscv64`。[原始作业](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222640355/job/141220849662) |
| 龙芯 LoongArch | 启用 LSX 和 Loongson-3 CPU 调频的配置、两个 DEB 的目标 ELF、QEMU LA464 / EDKII 启动，客户机报告 `7.3.6-xxtx-loong64-loongson loongarch64`。[原始作业](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230228090/job/141244203768) |
| amd64 海光 / deepin 25 用户态 | 原生编译、配置与包名一致、QEMU 启动、deepin 25 原生容器安装验证；客户机报告 `7.3.6-amd64-xxtxtop-minimal-deepin-25-hygon x86_64`。[原始作业](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230847415) |
| arm64 飞腾 / openKylin 3 用户态 | 原生编译、配置与包名一致、QEMU 启动、openKylin 3 原生容器安装验证；客户机报告 `7.3.6-arm64-xxtxtop-minimal-openkylin-3-phytium aarch64`。[原始作业](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230846638) |

同版 Generic 在一轮工作流里分别为 RISC-V 和 LoongArch 交叉编译、核对包内 ELF 并启动 QEMU。RISC-V 的玄铁和进迭配置也分别完成编译与 virt 客户机启动。上述记录覆盖虚拟处理器及项目配置，实体板卡的外设、功耗和固件仍需按具体机型测量。[双架构](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46292842255) · [玄铁](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46294378668/job/141444952680) · [进迭](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46294378721/job/141444968836)

## Linux 7.3.7 通用配置

两组均通过目标 ELF 检查和 QEMU 启动，整个工作流耗时 5 分 08 秒。RISC-V 作业耗时 4 分 52 秒，串口回报 `7.3.7-xxtx-riscv64-generic riscv64`；LoongArch 作业耗时 3 分 25 秒，串口回报 `7.3.7-xxtx-loong64-generic loongarch64`。[RISC-V 构建与启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435111716/job/141905016104) · [LoongArch 构建与启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46435111716/job/141905016107)
