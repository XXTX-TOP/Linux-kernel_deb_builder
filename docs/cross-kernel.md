# RISC-V 与 LoongArch 交叉构建

在 GitHub Actions 的 **Cross-build Linux for RISC-V and LoongArch** 中选择 `all`，会在两个隔离的 Debian 13 amd64 环境分别构建 `riscv64` 与 `loong64`。`version` 留空时使用 kernel.org 最新稳定版，专用硬件配置要求选择相符的单一架构。[交叉构建工作流](../.github/workflows/cross-kernel.yml)

| Debian 架构 | Kbuild ARCH | 编译器前缀 | 启动环境 |
| --- | --- | --- | --- |
| `riscv64` | `riscv` | `riscv64-linux-gnu-` | QEMU virt、OpenSBI、串口 ttyS0 |
| `loong64` | `loongarch` | `loongarch64-linux-gnu-` | QEMU virt、LA464、Debian EDK II、串口 ttyS0 |

每个作业核实上游签名及版本，合并配置片段后复核最终 `.config`，使用 Kbuild `bindeb-pkg` 生成 DEB。校验读取软件包内的 `Architecture` 和 `Version`，检查头文件包中 `modpost` 等 ELF 工具以及镜像包中的模块确实属于目标架构。QEMU 从实际 DEB 抽取内核，启动交叉编译的静态 PID 1。串口必须返回预期的 `uname -r` 与 `uname -m`，然后关机。[RISC-V 启动文档](https://www.qemu.org/docs/master/system/riscv/virt.html) · [LoongArch 启动文档](https://www.qemu.org/docs/master/system/loongarch/virt.html)

成功产物 `cross-linux-<version>-<arch>-<hardware>` 包含镜像与头文件 DEB、有效配置、串口日志、上游签名者指纹、构建说明与 SHA-256 校验清单。实验记录 `lab-report-cross-<arch>-<hardware>` 保存各阶段证据和原始日志，保留期为 14 天。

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
