# Linux kernel deb builder

在 GitHub Actions 上为 **amd64 和 arm64** 并行构建上游 Linux 内核的 Debian 软件包。两个架构使用同一次 kernel.org 查询返回的版本和源码，各自在对应架构的 Ubuntu 运行器上编译。

[XXTX Kernel Center](https://xxtx-top.github.io/Linux-kernel_deb_builder/) · [正式发行](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/releases) · [构建与重试](docs/github-actions.md) · [申请构建](docs/build-requests.md) · [自动调度与运行验收](docs/actions-orchestrator.md) · [逐项验收时间与原始日志](docs/acceptance-2026-11-29.md)

在 Kernel Center 可查看上游版本和构建日志、按架构下载软件包、申请自定义构建、比较配置和性能结果，以及在浏览器中核对文件 SHA-256。Codex 等 MCP 客户端可查询同一批实测记录、审查内核配置和生成构建申请。[Kernel MCP 接入](docs/kernel-mcp.md)

[OpenWrt 固件定制](https://xxtx-top.github.io/Linux-kernel_deb_builder/#/openwrt) 提供按设备选择的 ImageBuilder、SDK 与完整源码构建。[构建说明与网络实验](docs/openwrt.md)

## 最新版与历史版本

项目每六小时检查 kernel.org 的最新稳定版，同时维护[历史内核目录](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/tree/kernel-history)。目录按系列列出上游源码、补建结果，以及每个已发布修订的固定 Release 和签名 APT 入口。已发布的旧版可以随时下载。早期内核也可按版本发布上游原始源码包或补丁，如 Linux 0.01，目录中标有“归档发行”。历史主线 RC 可按标签验签后发布源码，随包提供标签和提交记录。

历史补建每六小时从新到旧挑选一个缺少双架构发行的版本。GitHub Actions 根据队列自动重试失败的构建，并在软件包或源码发布后刷新下载目录。也可以指定版本立即申请。进入 [Build kernel deb packages](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/workflows/build.yml)，选择 `exact`、输入版本号，保留双架构和默认配置，勾选启动测试与发布。历史版本完成签名及安装验证后获得独立标签。订阅滚动 APT 的用户继续跟随稳定版。[历史补建范围与命令](docs/actions-orchestrator.md#历史版本)

## 安装正式版

正式版同时提供 GitHub Release 和签名的 APT 仓库。滚动地址跟进最新正式版，指定标签的地址保留该次发布的版本。下面的命令适用于 Debian/Ubuntu 的 amd64 和 arm64 系统。首次使用时核对本项目发布公钥的主指纹。

```bash
curl -fsSL https://raw.githubusercontent.com/XXTX-TOP/Linux-kernel_deb_builder/triple/keys/release.asc -o xxtx-release.asc
gpg --show-keys --with-fingerprint xxtx-release.asc
# F80F A41A 60A3 8A65 F3FA  5C15 E2CA 2BED 04CC 7B7D
gpg --dearmor --output xxtx-linux-kernel.gpg xxtx-release.asc
sudo install -m 0644 -D xxtx-linux-kernel.gpg /etc/apt/keyrings/xxtx-linux-kernel.gpg
echo 'deb [signed-by=/etc/apt/keyrings/xxtx-linux-kernel.gpg] https://github.com/XXTX-TOP/Linux-kernel_deb_builder/releases/latest/download/ ./' | sudo tee /etc/apt/sources.list.d/xxtx-kernel.list
sudo apt update
sudo apt install linux-xxtxtop-desktop
```

`linux-xxtxtop-desktop` 依赖当前架构的精确版本镜像和头文件。安装后可使用 `xkernel check` 检查宿主条件，或用 `xkernel status` 查看本机内核状态。[内核管理与 GRUB 回退](docs/xkernel.md)

后续可随 `apt upgrade` 更新，发行版继续管理 `linux-libc-dev`。使用 Secure Boot 的机器还需单独配置固件认可的内核签名。保留一个已知可启动的旧内核，可在启动菜单中切换回去。

在 [Releases](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/releases) 可下载单个包、各架构实际配置、构建信息和启动日志。固定版本的 APT 地址为 `https://github.com/XXTX-TOP/Linux-kernel_deb_builder/releases/download/<标签>/`，suite 同样填写 `./`。下载资产到同一目录后，可用 `gpgv --keyring /etc/apt/keyrings/xxtx-linux-kernel.gpg SHA256SUMS.sig SHA256SUMS` 验签，再用 `sha256sum -c SHA256SUMS` 校验文件。

Alpine 3.23 用户可通过签名 APK 源安装 `linux-xxtxtop`，同时获得当前架构的内核、模块和开发头文件。[Alpine 公钥与订阅步骤](docs/alpine-feed.md)

## 构建与下载

1. 在 **Actions → Build kernel deb packages → Run workflow** 中选择发布通道和架构。默认的 `stable` 和 `all` 会构建两个架构的最新正式版。也可单选 `amd64` 或 `arm64`。[打开工作流](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/workflows/build.yml)
2. 在目标 Linux 系统运行 `dpkg --print-architecture` 查询所需架构。打开对应的运行记录，在 **Artifacts** 下载 `linux-<上游版本>-<架构>`。每个架构完成后独立上传。
3. 解压到单独的目录，在该目录运行 `sha256sum -c SHA256SUMS` 核对软件包及实际编译配置 `kernel.config`。需要安装时，在匹配架构的 Debian/Ubuntu 系统执行 `sudo apt install ./linux-image-*.deb ./linux-headers-*.deb`。使用 Secure Boot 的设备还需要内核签名受本机信任。

| 发布通道 | 选版依据 |
| --- | --- |
| `stable`（默认） | kernel.org 的 `latest_stable.version`，自动跟进新的主版本 |
| `exact` | 指定历史正式版，例如 `version=6.12.30` |
| `mainline` | 上游当前主线，可能包含 `-rc` 候选版本 |
| `longterm` | 可用 `lts_series` 锁定维护系列，留空取最高的受维护 LTS |

版本和源码地址均来自 [kernel.org 发布数据](https://www.kernel.org/releases.json)。

## 各架构使用的配置

| Debian 架构 | 原生运行器 | 配置来源 |
| --- | --- | --- |
| `amd64` | `ubuntu-24.04` | 仓库根目录的 [config](config)，沿用项目已有桌面配置 |
| `arm64` | `ubuntu-24.04-arm` | 所选内核的 `arm64 defconfig`，叠加 [desktop.config](config-x/arm64/desktop.config) |

表中是默认的 `generic` 配置。常见桌面和服务器可选 `balanced`，它在通用配置上精简部分外设驱动。使用 VirtIO 磁盘和网卡的虚拟机可选 `minimal`。已有整机配置可用 `config_path` 为单一架构构建。每个构建都附带最终生效的 `kernel.config` 和能力清单 `config-features.tsv`，可在更换内核前核对磁盘、网卡与文件系统驱动。[配置差异与自定义方法](docs/build-targets.md)

为 ARM 开发板定制时，先按板卡要求确认驱动、设备树及启动方式，再将所需选项写入配置片段。两个架构共用 `config_setup.sh` 的调试信息和证书设置，执行 `make olddefconfig` 补齐新版选项，再通过 `make bindeb-pkg` 打包。脚本检查内核镜像、对应头文件和软件包声明的架构。`patch.d/` 保留供参考的设备专用示例。

## 自动跟进新版

默认分支计划每六小时检查一次，计划触发时间为北京时间 **01:30、07:30、13:30 和 19:30**。工作流检查同一上游版本是否已有公开的签名发行包、两个架构的构建记录，以及构建和发布配置是否有变动。单独修改一个架构配置时，可复用前次签名发行中另一架构已验证的软件包，保留其包修订号；新发行元包精确依赖各自的内核修订号。手动触发会重新编译选中的架构，推送构建代码或配置的改动会触发双架构构建。

单个架构失败时，另一架构继续执行。成功产物可独立下载，在 Actions 中使用 **Re-run failed jobs** 可重试失败任务。默认分支在所需构建全部完成或已有有效产物时，更新旧版桌面工具使用的 `txt/` 版本及源码地址。Fork 后需先在自己的仓库启用 Actions。[GitHub 原生运行器说明](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)

## 本地构建

在 amd64 或 arm64 Ubuntu 24.04 上安装 [.github/actions/setup-kernel/action.yml](.github/actions/setup-kernel/action.yml) 所列编译依赖，再从仓库根目录执行以下命令。本地脚本为当前机器的架构编译。

```bash
python3 get-newest-version.py stable
bash build_action.sh
```

脚本在结束时打印本次输出目录 `artifact/<版本>/<架构>/<配置>/build-*/`。每次本地构建使用独立目录，便于比较配置和校验值。

## 验证与发布条件

构建脚本按 kernel.org 公布的维护者指纹验签。对于 CDN 正式版，先验证解压后的 TAR，再展开源码。主线快照使用 Torvalds 的签名 Git 标签生成源码。每个 CI 构建使用运行编号作为 Debian 修订号，并记录源码地址、签名者、编译器、提交和实际配置。[kernel.org 签名说明](https://www.kernel.org/signature.html)

CI 从实际生成的镜像包提取内核，在对应架构的 QEMU 虚拟机中启动到 initramfs 用户空间，核对客体的内核发行标识和机器架构。此测试覆盖通用虚拟硬件启动，两个发行版容器还会验证 initramfs、头文件外部模块的编译和包卸载；开发板、厂商驱动及生产负载需在具体设备上验证。本地设置 `BOOT_TEST=1` 可执行同一测试。构建失败时，可在该次运行下载已保留的诊断文件。

只有默认分支的正式版双架构构建可进入 `kernel-release` 发布环境。流水线验证两个软件包集、签署 APT 索引和资产清单、在两个原生架构的 Debian 13 和 Ubuntu 24.04 中从签名源实际安装元包、核对镜像与头文件，最后将完整草稿发布。单架构和候选版仍可从 Actions 下载。发行签名使用 `RELEASE_SIGNING_SUBKEY` 和 `RELEASE_SIGNING_PASSPHRASE` 环境 Secrets，公钥保存在 `keys/release.asc`。

## 项目维护

构建、测试和发布接口见 [GitHub Actions 使用说明](docs/github-actions.md)。早期 GUI、C++ 试验工具和原始材料的保留方式见 [历史归档](legacy/README.md)。贡献者请先阅读 [开发规范](CONTRIBUTING.md)。

# 本项目由JetBrains提供编程软件支持：

![JetBrains Logo (Main) logo](https://resources.jetbrains.com/storage/products/company/brand/logos/jb_beam.png)
Copyright © 2000-2023 JetBrains s.r.o. JetBrains and the JetBrains logo are registered trademarks of JetBrains s.r.o.

[内核构建与验证实验室](docs/testing-lab.md)提供五级验证、双架构性能实验、故障验证和原始记录的读法。

[XOLT 内核工具链实验室](docs/xolt.md)在原生 amd64 和 arm64 上对照编译并启动同一版本的 Linux，可比较 GCC、Clang、kernel.org 签名 PGO LLVM、链接器和汇编器。

Kernel Center 的 [LinuxKernelBuilder 项目目录](https://xxtx-top.github.io/Linux-kernel_deb_builder/#/organization) 和 Kernel MCP 的 platform_projects 工具使用同一目录。跨仓库调度由 [linux-orchestrator](https://github.com/LinuxKernelBuilder/linux-orchestrator) 承担。
