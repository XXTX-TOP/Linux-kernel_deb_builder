# 构建性能实验

**Lab build performance** 在 GitHub 原生 amd64 或 arm64 运行器上比较内核构建设置。每组试验固定内核源码及签名、架构、配置、编译器、目标和运行器。各轮交替倒序测量候选，记录原始结果。手动运行不修改已有构建、发布资产和生产缓存。[工作流](../.github/workflows/build-benchmark.yml)

| 阶段 | 测量内容 |
| --- | --- |
| `demo`、`jobs` | 默认双架构、Minimal、GCC。示范比较 2/4 并行，完整参数扫描包括 2/4/5/6/8。超过运行器内存或 CPU 上限的设置记录为 SKIP。 |
| `cache`、`cross-version` | 在重新创建的对象目录比较关闭、空缓存及同版本预热。跨版本试验使用明确指定、输入版本更早的已验签内核预热，然后测量目标内核。 |
| `cache-size`、`cache-compression` | 比较 512M/1G/2G/3G 的已预热缓存，以及冷缓存 zstd 压缩级别 -1/1/3/6。记录本轮 ccache 命中、未命中及实际占用字节。 |
| `source`、`incremental` | 分别比较重新下载及使用已缓存源码归档的抓取、验签和解包时间，或相同 Kbuild 命令使用空对象目录及复用对象目录的时间。增量试验逐个比较对象的 inode、修改时间和大小，同时核对 `init/main.o` 的 SHA-256。 |
| `packaging` | 先构建真实内核 Debian 包，解包同一个镜像 DEB。在同一份文件树上比较 XZ、Zstandard、Gzip，分别测试 1/3/6/9 级压缩及 XZ、Zstandard 的 1/2/4 线程上限。记录时间、最终字节、哈希和实际压缩成员。 |
| `full-matrix` | 强制完整 `headers all` 和 `bindeb-pkg`。三项选择都设为 `all` 时，执行两个架构 × 两个配置 × 两种编译器 × 开关缓存，共 16 组，每组在同一台机器上重复三轮，最多同时运行两组。每组记录每轮包的真实大小。启用缓存组第一轮从空缓存开始，后续轮次复用。 |
| `confirm` | 提供同库默认分支成功的 jobs、demo、cache、cache-size 或 packaging 运行 ID。核对工作流、提交、架构、编译器、内核版本和 GitHub 工件 SHA-256 后读取建议值。使用正式构建入口，获得真实 generic DEB，实际检验包、QEMU 启动、两种发行版安装、模块编译与卸载。每一轮的生产设置与候选设置都在同一台原生运行器上构建、验证并保存记录和校验清单。不同轮分配独立作业，以适应 GitHub 的单作业时限。 |
| `cache-integrity` | 在私有临时目录编译极小 C 程序，检查缓存条目、损坏本地测试条目并验证可正常重编，再验证故意产生的编译错误仍然失败。 |

`workload=sample` 的编译目标是 `init/main.o` 和 `kernel/time/`，计时前完成相同的配置与 prepare。`workload=full` 编译 headers 和所有配置目标，随后生成并检查各个 Debian 包，分别记录编译与打包用时。打包、完整矩阵和最终确认阶段始终采用完整目标。GitHub 主机的 CPU、存储及可用内存会随作业变化，完整 generic 构建应按单个作业的 350 分钟时限分阶段运行。

每一组输出 `lab-report-build-<arch>-<profile>-<compiler>-<cache>` 工件，其中 `report.json` 含运行器、编译器、时间、设置、逐次测量与建议，压缩日志可独立下载。实验只在同台运行器、同一负载内产生建议，至少两轮都胜过第二名且中位耗时差达到 5% 才报告候选。从未触及最小容量的缓存测量会保留读数并跳过容量建议。最终确认在正式入口支持的建议中选取观测用时改善最大的单项，支持并行数、ccache 开关或容量以及 DEB 压缩档。实验产物与测量设置不自动发布或覆盖生产参数。

正式构建记录中，`compile_seconds` 对应 `headers all`，`package_seconds` 对应后续的 `bindeb-pkg`，`compression` 记录所选配置及软件包成员核验过的算法。缺少 `package_seconds` 的历史构建曾把 `bindeb-pkg` 整体计入 `compile_seconds`，比较跨修订数据时应采用相同口径。`ccache.json` 和 `build-info.json` 的精简缓存统计均来自该次构建的私有统计日志。

## Linux 7.3.6 双架构实验

2026 年 11 月 29 日，GitHub 原生 amd64 和 arm64 运行器各分配 4 个逻辑 CPU，使用 GCC 13.3.0、ccache 4.9.1 和 dpkg-deb 1.22.6。每项设置在同一运行器按相反顺序各测两次。表中时间为两次观测的中位数，单位为秒。124 次逐项观测包含运行器 CPU 型号、镜像版本、命中率、实际字节数、每轮日志名和 Actions 工件的 SHA-256。[原始测量 CSV](benchmarks/7.3.6-minimal-gcc.csv)

| Minimal 编译目标 | amd64 | arm64 |
| --- | ---: | ---: |
| 2 / 4 / 5 / 6 / 8 个并行任务 | 4.647 / 3.648 / 3.696 / 3.684 / 3.735 | 5.644 / 3.308 / 3.285 / 3.299 / 3.321 |
| 关闭 ccache | 3.197 | 3.464 |
| 空 ccache，命中率 0% | 4.439 | 5.035 |
| 已预热 ccache，命中率 100% | 0.687 | 0.706 |

编译目标为 `init/main.o` 和 `kernel/time/`。在这组目标上，4 个任务显著快于 2 个任务，两种架构在 4 至 8 之间的差异均未满足实验的推荐阈值。相同输入重复编译时，预热缓存缩短了用时；首次填充空缓存需要额外时间。[双架构初测](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221445227) · [并行数原始日志](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222281443) · [冷热缓存原始日志](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221882855)

| Minimal 镜像 DEB 重新打包 | amd64 时间 / 字节 | arm64 时间 / 字节 |
| --- | ---: | ---: |
| XZ | 2.641 / 6,631,416 | 1.999 / 4,714,496 |
| Zstandard | 0.065 / 6,888,478 | 0.056 / 4,851,730 |
| Gzip | 0.215 / 6,913,652 | 0.153 / 4,871,226 |

此轮先生成实际内核镜像包，再对同一份解包目录使用 6 级压缩、单线程重新打包。Zstandard 比 XZ 分别多占 257,062 和 137,234 字节，两个架构上打包耗时最短。选择通用内核参数时还需比较完整编译、打包及验证的总时间。[三种压缩格式、等级与线程原始日志](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222728810) · [Generic 完整构建对照](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230307157)

### Generic 完整构建确认

同一台原生运行器中，每对试验都使用相同配置和空的私有 ccache，将生产档 XZ 6 与候选 Zstandard 6 对照。第二对调换执行顺序。下表的构建用时截至生成 DEB，随后单独执行包校验、QEMU 启动和发行版安装验证。[8 条逐次测量及原始日志名](benchmarks/7.3.6-generic-gcc-confirm.csv)

| arm64 轮次 | XZ 6 构建 / 打包（秒） | Zstandard 6 构建 / 打包（秒） |
| --- | ---: | ---: |
| 第一对 | 2,120.25 / 54 | 2,086.01 / 23 |
| 第二对 | 2,217.45 / 49 | 2,122.32 / 29 |

四个 arm64 包组均通过 QEMU 和安装检查。每次的 DEB 合计大小分别为 XZ 44,670,092 字节、Zstandard 54,797,426 字节。两对的总构建用时分别缩短约 1.6% 和 4.3%，包总体积增加约 22.7%。以此数据选择压缩档时，可以根据构建时间或分发体积取舍。[arm64 第一对](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230307157/job/141244471425) · [arm64 第二对](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230307157/job/141244471483)

amd64 首轮两个独立配对各有一次 Ubuntu 基础仓库索引下载失败，未完成配对。通过的单项和失败日志均保存在原始记录中；该次运行只取得 arm64 的完整配对结果。[amd64 第一对](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230307157/job/141244471471) · [amd64 第二对](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46230307157/job/141244471477)

amd64 后续完成了两次独立配对。每对在同一运行器上使用相同配置，第二对调换先后顺序；四组包都通过 QEMU 启动和安装检查。包体积约增加 22.4%，打包环节分别节省 64 和 56 秒。整次构建分别节省 67.05 和 24.58 秒，各自约为 0.83% 和 0.46%。两台运行器的绝对编译用时差距较大，因此表内按同一运行器比较。[第一对](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275698962/job/141386432355) · [第二对](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275698962/job/141386432369)

| amd64 轮次 | XZ 6 构建 / 打包（秒） | Zstandard 6 构建 / 打包（秒） | XZ / Zstandard 包总字节 |
| --- | ---: | ---: | ---: |
| 第一对 | 8,073.60 / 154 | 8,006.55 / 90 | 94,848,924 / 116,060,400 |
| 第二对 | 5,310.83 / 114 | 5,286.25 / 58 | 94,834,912 / 116,058,842 |
