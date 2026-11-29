# RPM、Pacman 和 TAR 分发

在 **Package verified kernels** 选取签名的内核 Release 或可信构建运行。每个架构核对原始包、启动证据、用户空间安装记录和清单后，将同一组内核、模块和头文件用于该架构的所有格式。AMD64 支持 RPM、Pacman 和 TAR，ARM64 支持 RPM 和 TAR。UKI 与 QCOW2 有独立的 UEFI 构建和启动验证。[UEFI 镜像](boot-images.md)

| 格式 | 安装及检验 |
| --- | --- |
| RPM | 采用可并行安装的内核及 devel 包，安装后用 dracut 创建 initramfs。DNF 用临时本地仓库测试 openEuler、Anolis OS 和镜像可用的 OpenCloudOS 架构，检查文件归属、initramfs 内容、外部模块和清理。 |
| Pacman | 在官方 Arch Linux x86_64 用户空间用 makepkg 打包，实际执行 pacman 安装和卸载，检查 mkinitcpio 和外部模块。[Arch 说明](pacman.md) |
| TAR | 提供一致的归档顺序、时间、UID/GID，逐文件比较解包内容。版本化内核、模块和头文件可用于系统集成；启动器和 initramfs 由目标系统准备。 |

```bash
gh workflow run formats.yml -R XXTX-TOP/Linux-kernel_deb_builder --ref triple -f source_ref=kernel-v7.3.6-r1079 -f architecture=all -f profile=generic -f format=all
```

**Publish verified distribution formats** 对一个已完成的双架构全格式运行进行签发。RPM 包和 DNF repomd、Pacman 包与仓库数据库、总 SHA256SUMS 分别有项目签名。源码构建证据和每一架构的原始内核修订保存在发行资产的 input JSON 中。分发使用独立 `formats-v…` 标签，DEB 的滚动 APT 地址继续指向稳定内核发行。
