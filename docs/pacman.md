# Arch Linux 软件包

在 **Package verified kernels** 工作流中选择已签名 Release 或已通过项目验证的 Actions 构建，选择 `pacman` 和 `amd64`。内核映像和匹配的头文件来自同一份构建。官方 Arch Linux x86_64 容器按镜像摘要固定，使用系统软件源和普通用户的 `makepkg` 生成两个带有 `.PKGINFO`、`.BUILDINFO`、`.MTREE` 的软件包。[构建工作流](../.github/workflows/formats.yml) · [Arch makepkg 手册](https://man.archlinux.org/man/makepkg.8.en)

工作流在一次性 Arch 容器内使用 `pacman -U` 安装两个包，检查 mkinitcpio 实际生成的 initramfs 和内核副本，编译外部模块并比对其 vermagic，最后卸载并检查相关文件。容器使用通用块设备和文件系统钩子，工作流日志保留每条命令的结果。[安装测试](../scripts/formats/test-pacman.sh)

工作流成功后解压对应架构的工件，在包含 `SHA256SUMS` 的目录内核验传输完整性。确认该工件的 Actions 来源、源构建和所需 ABI 后，可在 Arch x86_64 使用以下命令安装。生成的内核和 initramfs 以版本化软件包名命名；引导管理器需要为这对文件配置同一个引导项。流程保留已安装的 Arch 原有内核。Pacman 格式目前通过 Actions 工件分发。

```sh
sha256sum -c SHA256SUMS
sudo pacman -U ./pacman/*.pkg.tar.zst
```
