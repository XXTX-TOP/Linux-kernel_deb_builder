# Debian、Ubuntu 兼容性与内核对比测试

## 安装兼容性

每个架构在对应的原生运行器上使用 `debian:trixie-slim`（Debian 13）和 `ubuntu:24.04` 两个干净容器。日志记录容器镜像 ID。测试将本次构建目录以只读方式挂载到容器，依次执行以下操作。

1. 核对 SHA-256 清单、Debian 软件包版本、内核名称和目标架构。
2. 使用 APT 安装本次生成的内核镜像和头文件，核实两者的安装状态与版本。
3. 针对该版本生成或更新 initramfs，读取其内容并检查 `init`。
4. 使用该版本的头文件编译一个最小外部模块，核对模块版本标识 `vermagic`；随后卸载内核和头文件，检查镜像、initramfs 和头文件链接已清理。

容器共享运行器内核，此项验证的是目标发行版的软件包安装、卸载与模块编译流程。内核启动由构建作业的独立 QEMU 测试验证。实际主板、显卡、固件、启动管理器和 Secure Boot 的兼容性需要对应设备测试。

在带有 Docker 的 amd64 或 arm64 Debian 系统上，可针对同一架构的完整构建目录复测。该目录须包含内核镜像、头文件、构建信息和 SHA-256 清单。

```bash
bash scripts/compat-test.sh /path/to/kernel-build-bundle
```

外部模块构建使用内核标准的 `make -C /lib/modules/<版本>/build M=<模块目录> modules` 入口。[Linux 外部模块文档](https://docs.kernel.org/kbuild/modules.html)

## 在同一运行器比较两个内核

在 GitHub Actions 选择 **Compare signed kernels in QEMU → Run workflow**，填写本仓库两个不同的正式发布标签（格式为 `kernel-v<上游版本>-r<构建修订>`），选择 `amd64` 或 `arm64`。两个标签需要提供不同的内核镜像，且都须包含所选架构的元包、镜像、构建记录、`SHA256SUMS` 和分离签名 `SHA256SUMS.sig`。工作流使用仓库中的 `keys/release.asc` 验证签名，再核对元包、镜像和记录的哈希、版本与架构。增量发布时，以签名元包确认发布修订号，以该架构的签名构建记录确认实际内核包修订号。

两个内核在同一台原生架构的运行器上交替启动，统一使用 QEMU TCG、1 个虚拟 CPU、1024 MiB 内存、同一个静态 PID 1 和同一份 initramfs。每个内核先预热一次，然后各测五次，每轮交换执行顺序。每次记录三个来宾系统内的时长。

| 指标 | 测量内容 |
| --- | --- |
| 启动至 PID 1 | 测试程序第一处 `CLOCK_BOOTTIME` 时钟读数 |
| 系统调用 | 连续 200,000 次显式 `getpid` 系统调用的总耗时 |
| 管道往返 | 父子进程通过两个管道传递一个字节 5,000 次的总耗时，包含建管道、创建和回收子进程 |

运行摘要给出中位数、最小值、最大值，以及候选版本中位数相对基线的变化百分比，正值表示耗时增加。从 Artifacts 下载 `qemu-benchmark-<架构>`，可取得逐次纳秒读数 `samples.csv`、每次启动的串口日志、两个版本的构建记录和 `environment.txt`。第 0 轮的预热读数保留在 CSV 中，汇总只采用第 1 至 5 轮。宿主负载、发行包的内核配置和模拟器都会影响结果，解读时应同时查看样本范围。本测试覆盖 QEMU 来宾的微型工作负载，真机吞吐、外设和生产负载性能需单独测量。[QEMU 直接启动文档](https://www.qemu.org/docs/master/system/linuxboot.html)

## 签名 APT 仓库安装

正式发布前，amd64 和 arm64 作业各自在 Debian 13、Ubuntu 24.04 测试完整的签名仓库，共四组。运行器用仓库提交中的公钥验证 `InRelease` 和发布文件清单，再将同一公钥提供给容器中的 APT。四组测试都只向 APT 请求指定修订的 `linux-xxtxtop-desktop` 元包。先通过模拟安装核实求解器选中镜像、头文件和 `xkernel`，再实际安装，核对每个包的版本、架构、镜像和头文件路径，并执行 `xkernel list`、`xkernel check` 及卸载。

在带 Docker 的受支持原生 Linux 运行器上，可用 `bash packaging/test-apt.sh /path/to/signed-assets <元包版本>` 对已签名的发布目录复测。元包版本为包含构建修订的 Debian 版本，例如 `7.3.6-42`；增量发布中，镜像与头文件的预期版本取自签名构建记录。
