# 原生编译工具链

手动运行 **Publish native kernel toolchains**，或将镜像定义、依赖清单或该工作流更新至默认分支。四个作业分别在原生 amd64 和 arm64 runner 构建 GCC 与 Clang 镜像，运行本机 C 程序和 fakeroot 测试。全部通过后，工作流按编译器生成含两种架构的 GHCR 索引，并在作业摘要记录不可变的 SHA-256。OCI 标签同时记录源仓库、提交和依赖脚本摘要。[镜像工作流](../.github/workflows/toolchains.yml)

要为构建选择镜像，可将对应索引摘要填入仓库 Actions 变量 `KERNEL_TOOLCHAIN_GCC_DIGEST` 或 `KERNEL_TOOLCHAIN_CLANG_DIGEST`。值形如 `sha256:<64 位小写十六进制>`。工具链入口由生产工作流的仓库名确定 GHCR 路径。对于私有包，编译作业还需获得读取该包的权限，并向 setup-kernel 传入具有 `packages: read` 权限的 `registry-token`。未配置或拉取失败、标签校验或本机试运行失败时，构建会在原生 runner 上通过 APT 安装同一份工具清单。撤销对应变量即可切回原生安装。编译容器只挂载当前检出目录和本作业的输出目录，以 runner 用户身份运行。[GHCR 的包读取权限](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)

四个独立的新 runner 分别记录 `docker pull` 实际用时和同一 runner 上的 APT 更新及安装用时，单位为毫秒。运行开始时本机没有完整目标镜像；宿主机自带的工具包与基础镜像层可能已经缓存。计时结果保存在对应作业摘要及 `lab-report-toolchain-setup-<compiler>-<arch>` 工件的 `report.json` 和原始毫秒计时 `timing.json` 中，附带 runner 镜像版本、提交、索引摘要和原始运行链接。结果描述这次依赖准备开销，内核实际编译耗时以构建记录为准。

## 在旧发行版编译外部模块

headers 包会提供 `scripts/mod/modpost`，还会根据内核配置提供 `tools/objtool/objtool` 和 `scripts/insert-sys-cert`。打包时静态链接这些面向安装系统的工具，并用 `readelf` 检查包内 ELF 导入的 glibc 符号，目标最低版本为 Ubuntu 22.04 的 glibc 2.35。每一版能否在某个发行版上成功安装、生成 initramfs、编译模块和卸载，以该版的原生兼容性报告为准。

对于启用了 `CONFIG_INIT_STACK_ALL_ZERO=y` 的 GCC 内核，Ubuntu 22.04 可从官方仓库安装 `gcc-12`，然后在模块目录执行以下命令。将 `KERNEL_RELEASE` 替换为所装 headers 的完整版本名称。[Ubuntu 的 gcc-12 软件包](https://packages.ubuntu.com/jammy/gcc-12)

```sh
sudo apt-get install build-essential gcc-12
make -C /lib/modules/KERNEL_RELEASE/build M="$PWD" CC=gcc-12 modules
```
