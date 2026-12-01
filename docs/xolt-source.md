# XOLT 原生源码工具链

在 **Build and qualify XOLT from source** 中选择一个组件、一个原生架构、优化方式和用于验证的 Linux 版本。默认使用最新稳定内核；指定版本可用于跨工具链复测。工作流在标准 Ubuntu 24.04 amd64 或 arm64 运行器上工作，每个阶段最多 350 分钟。训练、构建和内核验证使用独立作业，训练阶段只传递已校验的采样数据。多阶段 PGO、LTO 和 BOLT 显著增加构建时间与临时磁盘用量。[工作流](../.github/workflows/xolt-source.yml)

| 组件 | 输入 | 默认设置与验证 |
| --- | --- | --- |
| GCC 16.2.0 | standard、pgo、lto、pgo-lto | 默认运行 GCC 自带的 profiledbootstrap 与 bootstrap-lto-lean，在同一前缀安装 Binutils 2.47。使用通过 GCC 发布签名校验的 GMP 6.3.0、MPFR 4.2.2、MPC 1.3.1 和 ISL 0.24 锁定清单。运行上游 gcc.c-torture 算术样例及 C/C++ 编译、归档、链接和执行检查。 |
| LLVM 23.1.6 | standard、pgo、lto、pgo-lto、pgo-lto-bolt | 默认使用内核训练的 IR PGO、ThinLTO 和 BOLT。先通过锁定的 tc-build 构建插桩编译器，用已验签 Linux 的 init/main.o、kernel/sched/core.o 和 mm/memory.o 分别采集进程独立的剖面并合并；发行版 Clang 执行宿主工具构建与配置探测；再由同版 tc-build 构建最终 Clang、LLD 和内核工具。BOLT 对带重定位记录的 Clang 插桩，逐个编译上述三个实际内核对象。每个对象的计数文件合并后即释放磁盘空间。最终二进制需含 BOLT 优化标记。 |
| GNU Binutils 2.47 | standard | 使用 Ubuntu 原生 GCC，通过前缀和 GCC 的 -B 参数选择从源码构建的 GNU 汇编与链接工具；用实际 ELF 检查归档和链接结果。 |

编译器与 Binutils 的官方归档须同时匹配签入摘要、OpenPGP 签名和精确签名指纹。tc-build 固定到 GitHub 已验证的提交和归档 SHA-256。基座镜像使用 OCI 摘要，Ubuntu 依赖在签名 APT 来源安装，实际软件包版本随候选镜像记录于 `/opt/xolt/share/xolt/debian-packages.tsv`。源码编译阶段禁用容器网络。[版本与可信来源](../scripts/xolt/source-lock.json) · [GCC 的 PGO 与 LTO 自举](https://gcc.gnu.org/install/build.html) · [tc-build 的固定版本](https://github.com/ClangBuiltLinux/tc-build/tree/6d56f5e32d7a718bc3a63156e66fb036dfc550bf)

候选标签形如 `candidate-RUN-ATTEMPT-ARCH`。在新的原生运行器上，验证作业按 digest 拉取并重验镜像身份，使用该工具链完整编译 Generic 内核、模块及 DEB 包；检查包内文件和 ABI，在 QEMU 中启动包中的镜像，并验证 Debian/Ubuntu 安装、外部模块和卸载。工件 `lab-report-xolt-source-COMPONENT-ARCH` 保存报告、实际内核配置、构建和验证日志、包清单、耗时与客户机 uname。

所有验证通过后，工作流为该 OCI 摘要签发 GitHub 构建来源证明，并创建运行专属 `verified-VERSION-OPT-ARCH-rRUN-aATTEMPT` 标签。摘要引用和结果可从作业摘要核对。使用者可通过 `gh attestation verify oci://ghcr.io/OWNER/REPO-xolt-COMPONENT@sha256:DIGEST --repo OWNER/REPO --signer-workflow OWNER/REPO/.github/workflows/xolt-source.yml` 核实发布者。衡量加速幅度须使用相同内核、配置、运行器和缓存条件成对测量；一次候选验证单独证明该工具链完成了这一轮构建与启动。

候选已编译并自测通过、后续内核验证受到基础设施故障影响时，可在同一工作流填入原始 `candidate_run`，其余输入保持与来源一致。恢复入口要求同库默认分支、已结束的首轮手动作业、成功的源码构建及自测步骤，并校验 GitHub 工件大小、SHA-256、报告来源和配置。它从工件读取已自测镜像的完整 digest，在新运行器重新执行编译器自测、通用内核构建和启动/安装验证。报告中的 `source_commit` 保留镜像源码提交，`commit` 记录本轮验证提交。

### T06 复用同一份 Clang 训练数据

在 ARM64 的 PGO + ThinLTO + BOLT 源码构建中，`train` 完成后会保存由同版本 Linux 工作负载产生的 `kernel.profdata`。运行对照组时选 `clang`、`arm64`、`pgo-lto`、相同 Linux 版本，将首次训练的运行编号填入 `training_run`。工作流核对同仓默认分支、训练步骤结论、上游源码锁和训练配方，再校验 GitHub 工件 ID、归档 SHA-256、配置及内部字节校验和。对照组的工具链构建证据包含 `llvm-profdata.sha256` 和 `reuse.json`，两组随后各自在原生 runner 完整编译、启动 Generic，再按已签镜像 digest 进入同宿主测量。训练工件默认保留三天。

### 比较两个已晋级镜像

[Compare two qualified XOLT source builds](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/workflows/xolt-pair.yml) 接收两个已晋级的运行编号、相同 Linux 版本、架构和构建配置。它按实际签发工作流、签发尝试、提交与 OCI digest 验证两个镜像，在同一台 runner 依次执行完整编译和 QEMU 启动。Minimal 默认测两轮，顺序为 A、B、B、A。Balanced 和 Generic 默认各测一次，手动可选择 1–3 轮，单作业时间上限为 350 分钟。每轮保留原始 build-info、config、SHA256SUMS、串口日志、编译与打包时间。配置文件摘要或顺序不一致时对照失败。报告列出两组原始耗时、中位数和相对变化，单次测量的结果对应当次宿主。

#### GCC 16.2.0 在 Linux 7.3.6 上的实测

两组均在 amd64 原生运行器上以 4 个并发任务冷编译 Minimal，按 A、B、B、A 顺序完成。8 次构建使用相同的最终内核配置，8 个 DEB 内的内核均通过 QEMU 启动。下表列出每组的两次编译秒数，括号内为中位数。打包耗时单独记录于报告中。

| 实验 | A 组编译秒数 | B 组编译秒数 | B 组中位数降幅 | 含启动检查的工作流总耗时 |
| --- | --- | --- | ---: | ---: |
| Standard → PGO | 286、286（286） | 241、240（240.5） | 15.91% | [22 分 08 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46439447816) |
| PGO → PGO + LTO | 205、204（204.5） | 201、200（200.5） | 1.96% | [17 分 04 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438902510) |

两行分别来自不同宿主。每行的 A、B 可直接比较。工具链自身的自举时间、桌面 Generic 配置的构建时间及内核运行性能均需另外测量。

#### Clang 23.1.6 在 ARM64 上的实测

两种源码工具链使用同一份内核训练数据。带 BOLT 的候选用 50 分 29 秒完成源码构建和工具自测，再用 30 分 14 秒完成 Generic 编译、启动和发行版安装验证。对照组在验证同一镜像摘要后，以 30 分 46 秒完成相同的 Generic 验证。外部模块由各自生成头文件的编译器在 Debian 和 Ubuntu 客户端中实际编译。[PGO + ThinLTO](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510147687) · [PGO + ThinLTO + BOLT](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46510148943)

在同一台 ARM64 运行器以 A、B、B、A 顺序冷编译 Linux 7.3.6 Minimal，四个包内内核均启动成功。PGO + ThinLTO 两次为 181、182 秒，中位数 181.5 秒。加 BOLT 后为 174、180 秒，中位数 177 秒，降幅 2.48%。两组的打包时间均为 7、6 秒，整个对照用时 17 分 04 秒。[四次构建、配置与启动证据](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46594300819)

### 工具链更新事件

`toolchain-updated` 通过生产运行编号解析本次实际产生的原生镜像。载荷示例为 `{"run_id":12345,"architecture":"arm64","component":"gcc"}`，架构与组件可省略。常规工具链通过该次运行的原生 digest 工件、build/index/measure 结果及镜像 revision 核验来源。kernel.org Clang 仅接受完成双架构发布的对照运行，验证原生 manifest、双启动报告记录的镜像配置 digest，以及镜像内的上游签名来源与归档 SHA-256。XOLT 源码镜像还须通过完整内核晋级、具体尝试的 OCI 来源签发核验及镜像自测。每个选中的 digest 在对应架构 runner 完整编译当前稳定版 Minimal，随后验证包、QEMU 启动和 Debian/Ubuntu 安装。报告关联生产运行、尝试、提交、工件 ID、工件摘要和实际 OCI 引用。[按生产运行复测](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/workflows/toolchain-retest.yml)

### 发行版编译外部模块

用更新版本的 GCC 构建内核后，发行版默认 GCC 可能早于头文件记录的编译选项。Ubuntu 24.04 对启用最小函数对齐的 GCC 内核可从官方软件源安装 `gcc-14`，再以 `make -C /lib/modules/$(uname -r)/build M="$PWD" CC=gcc-14 modules` 编译模块。兼容性矩阵先用本机默认 GCC 实际编译一个空翻译单元，检查已安装配置要求的栈初始化和最小函数对齐选项，需要时选用发行版 GCC 12 或 GCC 14，并在外部模块和 DKMS 测试中记录选择。对精确 kernel.org LLVM 构建，使用原始工具链版本及其已验证摘要。[GCC 最小函数对齐选项](https://gcc.gnu.org/onlinedocs/gcc-14.2.0/gcc/Optimize-Options.html)
