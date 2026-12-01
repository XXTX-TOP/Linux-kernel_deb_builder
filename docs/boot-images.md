# UKI 和 QCOW2

**Build and boot UEFI kernel and QCOW2 images** 接收已验证的构建 `run:ID` 或公开签名标签，支持 amd64 与 arm64 原生 Runner。工作流从经过核验的内核包生成两个文件。

- `.efi` 是 systemd-stub Unified Kernel Image，包含内核、initramfs、命令行、内核发行标识和系统信息。嵌入命令行会挂载带 `xxtx-root` 标签的 ext4 根分区。
- `.qcow2` 包含 GPT、EFI 系统分区及完整 Debian 13 根文件系统。UKI 位于 EFI 的架构回退路径。镜像内安装了同一个内核的 Debian 包、cloud-init、OpenSSH 及 QEMU guest agent。可向新 VM 提供 NoCloud 的 `user-data` 和 `meta-data`，为首次登录配置 SSH 公钥。每台 VM 在启动时建立自己的机器身份。镜像未预置登录凭据。

启动验证使用临时写入层，保留供下载的 QCOW2 初始状态。它从磁盘经 UEFI 实际加载 UKI，在已启动系统中读取完整 `uname -r`、架构、PID 1、根文件系统类型、EFI 目录及 dpkg 安装记录。通过后，两个文件连同 `SHA256SUMS` 上传为 Actions 产物。核对文件使用 `sha256sum -c SHA256SUMS`。默认使用普通 UEFI。勾选 `secure_boot` 后，工作流为这次虚拟机启动生成短期证书，签署 UKI 并向独立的固件变量盘注册公钥。启动后的 `guest.json` 必须包含 `SecureBoot = 1` 和 `SetupMode = 0`。下载产物附带公钥证书及摘要。物理设备部署使用该设备信任的证书。

Linux 7.3.7-r1138 的 Debian 虚拟机已分别读取固件的 `SecureBoot=1` 与 `SetupMode=0`。AMD64 镜像构建及验证用时 98 秒，ARM64 用时 104 秒。[AMD64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46656699640/job/142675016189) · [ARM64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46658617968/job/142681773083)
