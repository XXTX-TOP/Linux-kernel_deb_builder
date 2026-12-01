# Alpine Linux 内核仓库

Alpine 3.23 的 apk-tools 3 可以在 x86_64 和 aarch64 上安装本项目的 Generic 内核、模块及开发头文件。订阅前请核对项目 RSA 公钥的 SHA-256 指纹。以下命令以 root 身份运行，需要 openssl 和 wget。

```sh
set -e
key=$(mktemp)
wget -O "$key" https://raw.githubusercontent.com/XXTX-TOP/Linux-kernel_deb_builder/triple/keys/xxtx-alpine.rsa.pub
fingerprint=$(openssl pkey -pubin -in "$key" -outform DER | sha256sum | cut -d' ' -f1)
test "$fingerprint" = 8b3e86308fe78c53d9f16dd9ea5da0e0330c6ed81af022787cfaaf74b1df6724
install -m 0644 "$key" /etc/apk/keys/xxtx-alpine.rsa.pub
rm -f "$key"
mkdir -p /etc/apk/repositories.d
echo 'v3 https://raw.githubusercontent.com/XXTX-TOP/Linux-kernel_deb_builder/alpine-feed' > /etc/apk/repositories.d/xxtx.list
apk update
apk add linux-xxtxtop
```

`apk upgrade` 随订阅源升级。安装后在 `/boot` 中核对新内核和对应的 initramfs，并通过本机使用的引导器创建启动项。单次版本可通过对应的不可变 `alpine-v<版本>-r<修订>` Release 安装，以 `ndx https://github.com/XXTX-TOP/Linux-kernel_deb_builder/releases/download/<标签>/Packages-<架构>.adb` 作为仓库地址。卸载元包使用 `apk del linux-xxtxtop`。

正式内核发布且镜像或头文件发生变化时，系统会触发两个原生架构的 Alpine 打包并启动签名发布。维护者也可用 `Publish and install the signed Alpine kernel feed` 指定双架构 Alpine 构建作业的 ID。发布作业核对签名内核、来源和工件摘要，使用环境 `kernel-release` 的 `ALPINE_RELEASE_RSA` 对包及索引签名，以项目 GPG 密钥签名目录。软件包保留两个架构各自原有的构建修订。两个原生 runner 从暂存仓库安装、生成 initramfs、实编外部模块并卸载后才发布 Release。固定地址安装都通过后，一次 Git 更新切换滚动仓库的两个索引，再从公开滚动地址重复测试。每套发行的 `feed.json` 给出原构建作业、摘要和内核标识。
