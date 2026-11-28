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
| Minimal | Kconfig 默认值、公共虚拟机配置和 x86_64 片段 | Kconfig 默认值、公共虚拟机配置和 arm64 片段 | 使用 VirtIO 网卡和块设备的虚拟机 |

Minimal 内建 VirtIO 块设备、VirtIO SCSI、网络、EXT4、initramfs 和对应串口，保留模块支持。具体云平台还需结合磁盘总线、启动固件、引导器和 initramfs 验证。云厂商专有网卡或存储控制器应先核对驱动，再选用对应配置。Minimal 的内核发行标识带有 `-amd64-xxtxtop-minimal` 或 `-arm64-xxtxtop-minimal`，便于与通用版并存。

自定义完整配置先提交到目标分支的 `config-x/` 或 `configs/custom/` 下。配置需要包含 `CONFIG_X86_64=y` 或 `CONFIG_ARM64=y`，与选中的单一架构一致。每次构建按所检出提交读取文件，运行 `olddefconfig` 后会对启动必需的内核选项逐项检查。自定义版使用独立的 `-<架构>-xxtxtop-custom` 后缀。

`config-features.tsv` 记录 BBR、MGLRU、ZRAM、WireGuard、eBPF、KVM、文件系统和其他选项在最终配置里的结果。`y` 表示内置，`m` 表示模块，`n` 表示关闭，`absent` 表示最终配置没有写出该符号。选项的实际运行效果仍取决于用户空间和硬件，选择 `SCHED_CLASS_EXT` 等能力时也要检查对应内核版本是否提供该能力。
