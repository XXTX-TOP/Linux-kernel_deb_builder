# 使用发行版原生内核

在 Actions 选择 **Inspect or rebuild the distribution's native kernel**。可选目标为 `openkylin-2`、`openkylin-3`、`deepin-25` 和 `deepin-23`，架构可以是 `amd64`、`arm64` 或 `all`。`all` 根据项目已固定的官方镜像清单决定具体作业，每个作业运行在相同架构的 Linux runner 上。[工作流](../.github/workflows/vendor-kernel.yml) · [发行版镜像清单](../configs/distributions/targets.json)

| 操作 | 输出与条件 |
| --- | --- |
| `inspect` | 验证厂商 APT 索引，提取官方二进制包的名称、版本、ABI、SHA-256 及 `/boot/config-<ABI>`。记录发行版原生源码包及其精确修订号。签名 Sources 索引包含相应源码时一并核对并保存原始 `.dsc`。若厂商仅提供二进制索引，保留可验证的信息，并在 `source_status` 中记录缺项。 |
| `build` | 要求签名索引完整列出该修订号的 `.dsc` 和源文件。逐个核对大小和 SHA-256，按厂商声明安装构建依赖，在普通用户下使用 `dpkg-buildpackage -B` 执行厂商原生 `debian/rules`。输出的内核包必须与选定包名、架构和版本匹配，工件还包含 `.changes`、`.buildinfo` 以及重新构建的包摘要。 |

openKylin 2 / 3 分别选择厂商签名仓库中的 6.6 / 7.0 Generic 系列；deepin 读取本架构 `linux-image-deepin-<架构>` 元包所指定的实际内核。源码必须匹配其二进制包记录中的 Source 和源版本，即使仓库中另外存在名为 `linux` 的源码包，也不会用它替代 `linux-upstream`。上报的 `userland_version` 来自固定 OCI 镜像的 `/etc/os-release`；`target_release` 是项目的适配目标，完整桌面安装与 SP 识别另有验证入口。[openKylin 原生源码档案](https://build.openkylin.top/openkylin/+source/linux) · [deepin 官方 APT 源](https://www.deepin.org/en/mirrors/packages/)

结果工件名为 `vendor-<发行版>-<架构>-<操作>`。其中 `vendor.json` 描述实际来源与状态，`releases/` 保存验过签名的 InRelease，`archive-signers.log` 记录 GPG 签名身份。各厂商渠道独立运行；本工作流的令牌只有读取权限，生成的包留在 Actions 工件中。通用内核滚动 APT 与正式签名发布仍使用原项目的发布和引导门禁。

openKylin 的编译依赖额外使用厂商构建服务在同版官方内核构建日志中列出的原生仓库。Huanghe 使用 repack7，Nile 使用 repack6，Nile amd64 另有 stage0。这些仓库仅在原生源码通过认证之后加入，单独检查签名者 `09FFC10EA273DD29A986B1108B313CEAFF592D96`、发行版归档标识及安装依赖。普通镜像缺少已建索引的源文件时，程序从厂商构建服务下载同一修订，用已验签 Sources 的 SHA-256 逐件验证字节。[openKylin 3 官方原生构建及日志](https://build.openkylin.top/openkylin/+source/linux/7.0.0-4.0ok1/+build/486462) · [openKylin 2 官方源文件](https://build.openkylin.top/openkylin/+source/linux/6.6.0-27.0ok3)

仓库保存了七份从厂商签名仓库二进制包逐字节提取的配置。索引为每份配置列出内核 ABI、软件包版本和 SHA-256、签名者、原始 Actions 工件 ID 和下载摘要。读取某份配置时可先用 `sha256sum` 对照索引中的 `sha256`。deepin 23 当前只有 amd64 配置。[配置索引](../configs/distributions/vendor-snapshots/index.json)

## openKylin 原生源码包构建记录

这四个任务均在对应架构的运行器执行厂商的 Debian 打包规则，并校验所得软件包的版本和架构。时间取自构建 Job，完整桌面装盘和回退由独立实验记录。

| 厂商内核 | amd64 | arm64 |
| --- | --- | --- |
| openKylin 2 · Linux 6.6 系列 | [1 小时 57 分 42 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279457120) | [1 小时 03 分 50 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298938288) |
| openKylin 3 · Linux 7.0 系列 | [1 小时 40 分 49 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46298938401) | [3 小时 55 分 26 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46276080614) |
