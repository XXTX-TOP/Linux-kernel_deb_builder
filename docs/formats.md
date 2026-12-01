# RPM、Pacman 和 TAR 分发

在 **Package verified kernels** 选取签名的内核 Release 或可信构建运行。每个架构核对原始包、启动证据、用户空间安装记录和清单后，将同一组内核、模块和头文件用于该架构的所有格式。AMD64 支持 RPM、Pacman 和 TAR，ARM64 支持 RPM 和 TAR。UKI 与 QCOW2 有独立的 UEFI 构建和启动验证。[UEFI 镜像](boot-images.md)

| 格式 | 安装及检验 |
| --- | --- |
| RPM | 采用可并行安装的内核及 devel 包，安装后用 dracut 创建 initramfs。DNF 用临时本地仓库测试 openEuler、Anolis OS 和镜像可用的 OpenCloudOS 架构，检查文件归属、initramfs 内容、外部模块和清理。 |
| Pacman | 在官方 Arch Linux x86_64 用户空间用 makepkg 打包，实际执行 pacman 安装和卸载，检查 mkinitcpio 和外部模块。[Arch 说明](pacman.md) |
| TAR | 提供一致的归档顺序、时间、UID/GID，逐文件比较解包内容。版本化内核、模块和头文件可用于系统集成；启动器和 initramfs 由目标系统准备。 |

```bash
gh workflow run formats.yml -R XXTX-TOP/Linux-kernel_deb_builder --ref triple -f source_ref=kernel-v7.3.7-r1138 -f architecture=all -f profile=generic -f format=all
```

**Publish verified distribution formats** 对一个已完成的双架构全格式运行进行签发。签发前逐个下载并核对目标发行版的原生安装报告，检查镜像摘要、内核版本及外部模块和卸载测试的完成记录。旧作业缺少完成记录时，需要先重新运行打包与安装验证。RPM 包和 DNF repomd、Pacman 包与仓库数据库、总 SHA256SUMS 分别有项目签名。源码构建证据和每一架构的原始内核修订保存在发行资产的 input JSON 中。分发使用独立 `formats-v…` 标签，DEB 的滚动 APT 地址继续指向稳定内核发行。

openEuler 24.03 LTS SP3 的安装测试只读取提供所需二进制依赖的 OS 和 update 仓库。DNF 可以在 Berkeley OCF、xTom Düsseldorf 和上游仓库之间重试，并用发行版镜像配置的公钥校验 RPM。公开客户端还会用项目公钥校验内核包和仓库索引。[openEuler 镜像目录](https://www.openeuler.org/en/mirror/list/)

Linux 7.3.7 r1138 的两个架构沿用了已发布 DEB 的同一修订号。签发前，openEuler 和 Anolis 的两个架构以及 OpenCloudOS AMD64 均完成 initramfs 检查、外部模块编译和卸载。包含 17 个文件的签名发行版公开后，五个 DNF 客户端和一个 Arch Linux Pacman 客户端在 2 分 58 秒内完成了公开软件源的签名验证及安装和卸载。[正式发行](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/releases/tag/formats-v7.3.7-r46601251242) · [预发布验证](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46601251242) · [公开客户端](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46605410541)

## 公开客户端实测

2026-12-01 对签名发布的 Linux 7.3.7 r1138 完成了 20 项原生客户端检查。各任务从公开软件源解析并安装软件包，RPM 客户端核对软件包文件、dracut initramfs、外部模块编译及 vermagic，并检查卸载后的文件。下表为每个 GitHub Job 从开始到完成的实际时间，包含拉取基础镜像和安装依赖。[完整运行](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029)

| 客户端 | AMD64 | ARM64 |
| --- | --- | --- |
| AlmaLinux-10 | [1 分 08 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686852236) | [0 分 50 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686852253) |
| Anolis-23 | [0 分 59 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686851763) | [0 分 59 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686851863) |
| CentOS-Stream-10 | [0 分 53 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686851275) | [0 分 44 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686852423) |
| Fedora-44 | [1 分 00 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686852049) | [0 分 50 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686851731) |
| OpenCloudOS-9 | [1 分 07 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686851648) | — |
| Oracle-Linux-10 | [1 分 05 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686852100) | [0 分 49 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686852105) |
| Red-Hat-UBI-10 | [0 分 59 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686852082) | [0 分 54 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686851859) |
| Rocky-10 | [1 分 01 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686852064) | [0 分 51 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686852215) |
| openEuler-24.03-LTS-SP3 | [3 分 28 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686851540) | [1 分 32 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686852303) |
| openSUSE-Leap-16.0 | [0 分 49 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686852538) | [0 分 51 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686852112) |
| pacman | [0 分 37 秒](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660049029/job/142686851973) | — |

Red Hat UBI 10 使用官方可公开分发的 RHEL 用户空间子集。完整订阅版 RHEL 的启动、原厂二进制驱动及 kABI 需要单独验证。[Red Hat UBI 范围](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/html-single/building_running_and_managing_containers/index)

## 公开软件源

[发行版与硬件页面](https://xxtx-top.github.io/Linux-kernel_deb_builder/#/platforms) 提供每次已发布版本的独立 DNF .repo、Pacman 仓库段和软件包下载。Pages 部署时重新检查项目签名与仓库元数据；软件包从对应的固定 Release 下载。使用 DNF 时按照本机架构选择 .repo，保持 `gpgcheck=1` 和 `repo_gpgcheck=1`。Pacman 用户先导入并核对项目公钥指纹，再信任该公钥和启用仓库段中的包与数据库签名检查。

openSUSE Leap 16 的 Zypper 可以读取签名索引。软件包实际存放在 GitHub Release，Leap 的下载器会按 Pages 域名解析包路径。首次安装时先把对应架构的两个 RPM 放到 Zypper 的项目缓存目录，再从该仓库安装。以下示例在已检出项目的 openSUSE 主机运行；`TAG` 选择公开的格式发行，项目公钥指纹为 `F80FA41A60A38A65F3FA5C15E2CA2BED04CC7B7D`。

```bash
set -euo pipefail
TAG=formats-v7.3.7-r46601251242
case "$(uname -m)" in x86_64) arch=amd64 ;; aarch64) arch=arm64 ;; *) exit 1 ;; esac
base="https://github.com/XXTX-TOP/Linux-kernel_deb_builder/releases/download/$TAG"
site="https://xxtx-top.github.io/Linux-kernel_deb_builder/repos/$TAG"
key=$(realpath keys/release.asc)
work=$(mktemp -d)
cd "$work"
curl --fail --location --remote-name "$base/SHA256SUMS" --remote-name "$base/SHA256SUMS.sig"
gpg --batch --dearmor -o key.gpg "$key"
gpgv --keyring ./key.gpg SHA256SUMS.sig SHA256SUMS
sudo rpm --import "$key"
curl -fsSLo project.repo "$site/xxtx-$arch.repo"
printf 'pkg_gpgcheck=1\nkeeppackages=1\n' >> project.repo
sudo install -m 0644 project.repo "/etc/zypp/repos.d/xxtx-$arch.repo"
sudo zypper refresh "xxtx-$arch"
cache="/var/cache/zypp/packages/xxtx-$arch"
sudo install -d "$cache"
while read -r digest file; do
    [[ $file == kernel-xxtxtop-*."$(uname -m)".rpm && $file =~ ^[a-zA-Z0-9._+~-]+\.rpm$ ]] || continue
    curl -fsSLo "$file" "$base/$file"
    printf '%s  %s\n' "$digest" "$file" | sha256sum --strict -c -
    sudo install -m 0644 "$file" "$cache/$file"
done < SHA256SUMS
mapfile -t names < <(rpm -qp --queryformat '%{NAME}\n' ./*.rpm)
[[ ${#names[@]} == 2 ]]
sudo zypper install --from "xxtx-$arch" "${names[@]}"
```

每次新签发格式 Release 后，签发作业留下包含固定标签的发布记录。下载中心确认该版本的软件源上线后，自动启动一次公开客户端矩阵。部署重试会查看同一标签的既有运行，手工复测可从 **Verify public signed RPM and Pacman repositories** 指定标签启动。
