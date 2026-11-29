# XOLT 工具与构建环境实验

**XOLT native environment comparisons** 在一个原生 Runner 内比较 T09–T16。填写精确的正式内核版本，选择配置、架构和重复次数。每个新建容器使用同一份已验签内核源码、相同配置、工具镜像摘要、编译并行度与规范化构建标识。默认重复三次；成对变体交替顺序，缓存实验保留先冷后热的顺序。

| 实验 | 改变的因素 | 验证内容 |
| --- | --- | --- |
| T09 | Debian bookworm 与 trixie 的 GNU Make | 相同 Kbuild 样本与目标 ELF，实际 Make 版本须不同 |
| T10 | Ccache 与 Sccache，各含冷、热缓存 | 每次独立缓存，记录命中统计并核对目标文件 |
| T11 | Docker 可写层、宿主 bind、命名 volume、1 GiB tmpfs | 只切换 `O=` 写入目录的挂载方式，记录实际文件系统及对象摘要 |
| T12 | 两版 Pahole | 为同一带 DWARF 的真实 `init/main.o` 生成 BTF，计时范围仅含编码并验证 ELF 的 BTF 段 |
| T13 | 两版 GNU Binutils | 切换汇编、归档与链接工具，另用指定版本链接两份 Kbuild 对象并保存结果摘要 |
| T14 | 同源 Make 与 Kbuild 宿主工具的通用或本机 CPU 参数 | GCC 目标编译标志一致；核对两种宿主工具生成的目标代码 |
| T15 | GCC 13 预热后切换 GCC 14 | 与 GCC 14 独立冷缓存及自身热缓存交叉核对目标代码和命中数 |
| T16 | 两个全新容器分别从源码编译 Make，再编译内核样本 | 比较新建的 Make、内核 ELF 与反汇编的 SHA256。全内核 DEB 的独立双 Runner 比对由 `reproducibility.yml` 执行。 |

普通 Kbuild 样本沿用仓库原性能实验的 `init/main.o` 和 `kernel/time/`，每次先准备独立输出目录。中位数只代表所测样本。主机工具与目标编译器使用发行版签名软件仓库；两套基础镜像锁定到摘要，保存本次镜像 ID、工具包版本与 CPU 信息。T15 的编译器版本变化与原有 Lab 的不同 Linux 版本缓存复用试验可独立执行。

`diagnostic` 分别运行 `perf stat` 和 `strace -f -c`。硬件计数器被虚拟机或平台内核限制时，报告保存拒绝原因。两项的跟踪耗时均不进入正式时间表。每个变体保留 `build.log`、原始统计和生成物摘要，汇总见工作流附件中的 `report.json`。

## 已测数据

2026-11-29 的 Linux 7.3.6 Minimal 实验在两种原生架构上都完成了 T09–T16，每种设置在同一台 Runner 重复三次。CSV 含每次观测和中位数，计量单位为秒。独立 perf 和 strace 两项分别通过，未计入 CSV。两架构的工作量与 CPU 实例见原始报告。[下载原始计时 CSV](benchmarks/xolt-environment-7.3.6-minimal.csv) · [GitHub Actions 原始观测记录](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275854263)
