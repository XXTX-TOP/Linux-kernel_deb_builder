# Alpine、Nix、Gentoo 与 bootc

在 Actions 中选择 **Install kernels with Alpine, Nix, Gentoo and bootc**，填入已经通过测试的默认分支 `run:ID` 或签名 Release 标签，选原产物的架构与配置。每个任务先验证来源和包摘要，通过本生态的安装或构建检查后上传单独的 `kernel-<生态>-<架构>-<配置>`。在下载目录先执行 `sha256sum -c SHA256SUMS`。具体内核发行标识和来源在 `input.json`。

| 生态 | 下载内容 | 安装或验证方式 |
| --- | --- | --- |
| Alpine | 原生 APK、开发包、仓库索引和本次构建公钥 | 内核和模块取自验证过的成品。开发包中的主机程序从同一份已验签源码在 Alpine musl 上重建。CI 经签名索引安装两个包，生成 initramfs，编译外部模块并核对 vermagic，最后卸载。 |
| Nix | `default.nix`、本地源码输入归档、Nix store 导出文件 | 在原生 Nix 中构建运行时内核包，检查 store 路径并在新的离线容器导入。该产物提供内核镜像及模块。安装盘上的 generation 切换见下方独立试验。 |
| Gentoo | 带 Manifest 的 Portage overlay 和对应架构的 distfile | 由 Portage 合并内核镜像和模块，检查包数据库、depmod 生成结果及卸载。建立 initramfs 和引导菜单需使用目标系统自己的 Gentoo 引导配置。 |
| bootc | 基于 Fedora 44 bootc 的 OCI archive | 镜像包含替换后的内核、模块和 dracut initramfs。CI 运行 bootc 容器校验并从导出归档核对架构。主机切换和回退由独立的已安装系统工作流验证。 |

Linux 7.3.7 r1138 在 amd64 和 arm64 上分别验收了四种格式。Nix 完成构建、导出和离线导入，Gentoo 完成合并及卸载。Alpine 修复了 initramfs 检查工具后，两个架构都实际编译了外部模块并完成卸载。Fedora 44 bootc 换用仍在官方仓库提供的双架构镜像摘要，两个派生镜像均通过容器检查和 OCI 导出验证。[Nix 与 Gentoo 作业](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601744233) · [Alpine 复验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46602431283) · [Fedora bootc 复验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46602122583)

**Alpine 安装。** 在可信渠道核对整套产物的来源后，可将本次构建的 `.rsa.pub` 放到 `/etc/apk/keys/`，再执行 `apk add ./*.apk`。启动菜单指向 `/boot/vmlinuz-<发行标识>` 与 `/boot/initramfs-<发行标识>`。测试仓库每次生成临时 RSA 签名密钥，包与索引使用同一公钥。正式订阅源使用专用持久公钥与双架构签名索引。[订阅及复核方式](alpine-feed.md)

**Nix 安装。** 保持下载目录中文件在一起，运行 `nix-build default.nix`，或运行 `nix-store --import < kernel.nix-export` 后对输出路径执行 `nix-store --verify-path`。输出中可找到 `boot/vmlinuz-<发行标识>` 与 `lib/modules/<发行标识>`。用于复核 derivation 的 nixpkgs 提交记录在 `nixpkgs-revision`。

**NixOS 原生内核。** 单独选择 `nixos` 可用 Nix 工具链从已验证的 kernel.org 源码与项目配置重新构建，耗时随配置而变。常规 `all` 只运行四种成品交付检验。在 NixOS 配置中可设置 `boot.kernelPackages = import ./nixos-packages.nix { inherit pkgs; };`。同目录的 `verified-source.json` 记录完整压缩包 SHA256 与上游签名人，发行标识额外带 `-nix` 以区分模块 ABI。

**Gentoo 安装。** 将 `overlay` 放入 `/var/db/repos/xxtx`，在 `/etc/portage/repos.conf/xxtx.conf` 中注册该仓库。把 `distfiles/` 中的归档放入 `portageq envvar DISTDIR` 指定的下载目录。为实际版本接受对应的测试关键字，然后执行 `emerge --ask sys-kernel/xxtx-kernel-bin::xxtx`。

**bootc 归档。** 可用 `skopeo inspect oci-archive:kernel-bootc.oci.tar` 检查元数据。使用前可将验证过的归档导入本地仓库，例如 `skopeo copy oci-archive:kernel-bootc.oci.tar containers-storage:localhost/xxtx/kernel:tested`。覆盖当前主机的引导部署需要另行安排。

## 已安装系统的切换与回退

在 Actions 选择 **Reboot and roll back installed NixOS and Fedora bootc**，填入已签发的正式标签，选择系统或 `all`。两项使用独立的 amd64 持久化测试盘和 UEFI 引导，从同一磁盘依次启动原厂、项目和回退部署。下载中心报告同时核对运行内核和部署标识。原始串口记录保存在本次作业的工件中。

NixOS 使用 `nix-env` 建立系统 generation，通过 `switch-to-configuration boot` 写入引导配置，再回退到原 generation。Linux 7.3.7-r1138 的实测从 6.18.65 切换至项目内核，回到 6.18.65 时完整 Nix store 路径也与首次启动一致。构建安装盘、切换及回退共 146 秒。[三次启动记录](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46663304211/job/142698410811)

Fedora 44 bootc 从独立磁盘读取已校验的 OCI 镜像，在本机容器存储中按摘要切换部署，随后运行 `bootc rollback`。原厂 `7.3.6-200.fc44.x86_64`、项目 `7.3.7-amd64-xxtxtop-desktop` 和回退原厂三次启动均记录了运行内核及镜像摘要。首次与末次均为 `sha256:56cf972c…f956fcc8`，项目部署为 `sha256:091a2a6e…be2c724b`。安装、切换和回退共 308 秒。[Fedora 已安装主机实测](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46665108063/job/142704813029)
