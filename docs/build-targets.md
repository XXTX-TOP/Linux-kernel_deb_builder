# 发布通道和内核配置

默认选择 kernel.org 公布的最新正式版。手动构建可指定完整版本，或跟进仍在维护的 LTS 系列。以下命令显示解析出的版本和官方源码地址。

```bash
python3 get-newest-version.py stable
python3 get-newest-version.py exact --version 6.12.30
python3 get-newest-version.py longterm --lts-series 6.12
python3 get-newest-version.py mainline
```

精确版本接受正式版的 `X.Y` 或 `X.Y.Z`，将 `6.12.0` 归一化为上游标签 `6.12`。解析器先检查官方归档的签名文件是否存在，构建时再对 TAR 内容验签。旧版能否完成构建取决于该版本的 Kbuild、当前工具链和配置是否兼容。已经终止维护的版本可按完整版本构建。锁定的 LTS 系列结束维护后，按该系列发起的任务会停止并报告原因。主线候选版使用主线入口。

| 配置 | amd64 | arm64 | 主要用途 |
| --- | --- | --- | --- |
| Generic | 项目 `config` 或自选完整配置 | 上游 `defconfig` 加项目片段，或自选完整配置 | 通用硬件、原有系统配置迁移 |
| Balanced | amd64 Generic 加通用精简片段 | arm64 Generic 加同一片段 | 常见桌面、NVMe/SCSI 服务器及虚拟机；具体外设取舍见下文 |
| Minimal | Kconfig 默认值、公共虚拟机配置和 x86_64 片段 | Kconfig 默认值、公共虚拟机配置和 arm64 片段 | 使用 VirtIO 网卡和块设备的虚拟机 |

Minimal 内建 VirtIO 块设备、VirtIO SCSI、网络、EXT4、initramfs 和对应串口，保留模块支持。具体云平台还需结合磁盘总线、启动固件、引导器和 initramfs 验证。云厂商专有网卡或存储控制器应先核对驱动，再选用对应配置。Minimal 的内核发行标识带有 `-amd64-xxtxtop-minimal` 或 `-arm64-xxtxtop-minimal`，便于与通用版并存。

自定义完整配置先提交到目标分支的 `config-x/` 或 `configs/custom/` 下。配置需要包含 `CONFIG_X86_64=y` 或 `CONFIG_ARM64=y`，与选中的单一架构一致。每次构建按所检出提交读取文件，运行 `olddefconfig` 后会对启动必需的内核选项逐项检查。自定义版使用独立的 `-<架构>-xxtxtop-custom` 后缀。

`config-features.tsv` 记录 BBR、MGLRU、ZRAM、WireGuard、eBPF、KVM、文件系统和其他选项在最终配置里的结果。`y` 表示内置，`m` 表示模块，`n` 表示关闭，`absent` 表示最终配置没有写出该符号。选项的实际运行效果仍取决于用户空间和硬件，选择 `SCHED_CLASS_EXT` 等能力时也要检查对应内核版本是否提供该能力。

## 查询结果与源码验证

版本查询默认向标准输出写入一行，以制表符分隔版本与源码地址。脚本调用也可使用 `--format json` 获取 `version` 和 `source` 字段。旧通道编号 `0`、`1`、`2` 分别对应主线、正式版和长期支持版，保留原有的两行 `Version:`、`Url:` 输出。需要版本快照的调用方应明确提供可写目录，例如 `python3 get-newest-version.py --update-snapshots ./txt`。

解析器与下载器使用相同的官方源规则。正式 tarball 的协议、主机、主版本目录和完整文件名必须与版本严格对应。主线候选版本使用 Torvalds 的签名标签。在 GnuPG 验签成功后，构建还检查状态记录和发布者主指纹；过期、吊销、多重签名或未知发布者都会终止构建。

版本查询失败时，命令向标准错误写入 `[E2001]` 及原因。构建日志中的 `[E2003]` 指向上游签名验证，后续信息说明具体失败在获取密钥、获取签名、密码学验证还是发布者指纹检查。

### Balanced 与通用硬件

`balanced` 从对应架构的 Generic 配置生成，保留网络、图形、声音和安全配置，内置 NVMe、SCSI 磁盘、VirtIO 磁盘与网卡、EXT4。该配置取消模拟电视、数字电视、无线电、FireWire、InfiniBand、工业数据采集和 staging 驱动。使用这些设备时请选择 Generic。两个架构均使用独立的 `-xxtxtop-balanced` 后缀，构建工件附带最终配置和功能清单。版本与压缩选项见 [构建实验](build-performance.md)。


### 主线候选版的实际验证

Linux 7.4-rc5 的 Minimal 配置已用 Clang 在两个架构编译。amd64 编译 Job 用时 4 分 38 秒，arm64 用时 3 分 02 秒；两者随后均通过了包内工具的 glibc 基线检查、QEMU 启动和 Debian/Ubuntu 安装验证。7.4 把 `gen_init_cpio` 放进头文件包，项目对这个宿主程序使用静态链接，以便在 Ubuntu 22.04 上使用。主线产物可以从该次运行下载，稳定版的滚动 APT 单独跟踪正式发布。[双架构构建与验证](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46438302473)

### 锁定 LTS 系列的实际验证

锁定 `longterm`、`lts_series=6.12` 后，工作流在 2026-11-30 选中 6.12.120。Minimal 的 amd64 和 arm64 均完成原生编译、包内宿主程序 ABI 检查、QEMU 启动与安装验证。amd64 编译作业耗时 3 分 53 秒，arm64 为 1 分 25 秒；此次运行使用了编译缓存。两个架构的验证作业分别耗时 2 分 42 秒和 1 分 08 秒。[锁定 6.12 的完整运行](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46446995846)
