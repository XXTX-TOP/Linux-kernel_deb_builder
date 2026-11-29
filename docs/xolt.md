# XXTX Optimized Linux Toolchain

在常规 **Build kernel deb packages** 或下载中心的「在线构建」也可以选择 `kernel-clang`。这条入口在 amd64 和 arm64 安装已锁定并验签的 23.1.6，使用原有配置、编译、启动和发行版安装验证，工具链来源写入工件的 `toolchain-provenance.json`。
使用此选项构建的内核可能采用发行版自带旧版 Clang 不认识的编译选项。构建外部模块时，先下载构建工件中的 `toolchain-provenance.json`，按其中的版本安装同一份 kernel.org 工具链，再给 Kbuild 传入绝对路径。下例适用于这个仓库生成的内核头文件。

```bash
prefix="$HOME/.local/xxtx-llvm-$(jq -er .version toolchain-provenance.json)"
mkdir -p "$(dirname "$prefix")"
bash scripts/xolt/kernel-llvm.sh "$(jq -er .version toolchain-provenance.json)" "$prefix"
make -C "/lib/modules/$(uname -r)/build" M="$PWD" LLVM="$prefix/bin/" modules
```


在 GitHub Actions 的 **Compare native kernel toolchains** 选择 Linux 正式版本、配置和实验。每台原生 amd64 或 arm64 运行器顺序编译两次，构建源码每次验签，关闭编译缓存，构建 DEB 并在 QEMU 中读取实际内核标识。两次共用一个按摘要锁定的容器、同一份配置输入、四路并发和 zstd 等级 3。通过 `order=ba` 可对调顺序，检查文件系统缓存与运行次序带来的偏差。[运行实验](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/workflows/xolt-compare.yml)

| 选项 | 第一组 | 第二组 | 可回答的问题 |
| --- | --- | --- | --- |
| gcc | Ubuntu GCC 13 | Ubuntu GCC 14 | 两个 GCC 主版本的完整编译差异 |
| clang | Ubuntu Clang 18 | Ubuntu Clang 19 | 两个 LLVM 主版本的完整编译差异 |
| upstream | Ubuntu Clang 18 | kernel.org 签名的 PGO LLVM | 发行版工具链与内核专用工具链的端到端差异 |
| linker | Clang 18 + GNU ld.bfd | 同一 Clang + LLD | 最终 vmlinux、模块链接及完整构建耗时 |
| assembler | Clang 18 + GNU AS | 同一 Clang 的集成汇编器 | 汇编路径对完整构建的影响 |

每个 `lab-report-xolt-架构` 包含 CPU、编译器、链接器、最终配置、包摘要、串口日志和逐次链接时间。`report.json` 报告总墙钟时间、编译和 DEB 打包阶段时间、两次配置的逐项差异。模块链接时间为所有成功链接的累计值，其中多个任务可以并行。对比 PGO 时先查看真实编译器版本；即使使用相同版本，Ubuntu 的下游补丁及编译选项也可能影响结果。跨版本对比只能说明两套工具链在当前样本上的差异。

专用工具链先对照仓库中锁定的 SHA-256 校验压缩包，再用 kernel.org 维护者 Nathan Chancellor 的签名子钥及其主钥指纹验证未压缩的归档。发布选项需要两个架构分别完成基线及候选内核的编译和启动。镜像在 GHCR 使用版本及运行编号命名，发布日志包含 OCI 摘要。`/opt/kernel-llvm/provenance.json` 包含发布版本、上游提交和宿主架构。常规发行内核维持原有工具链选择。[官方工具链](https://kernel.org/pub/tools/llvm/) · [Kbuild 的 LLVM 参数](https://docs.kernel.org/kbuild/llvm.html)

**Validate and publish firmware and cross toolchains** 提供两个 amd64 宿主镜像。`openwrt` 用 OpenWrt 自己的目标 SDK 生成 CLI 与 LuCI 软件包，宿主编译器和固件中的 musl、目标 ABI 各自独立。`cross` 用 Debian 的 RISC-V 与 LoongArch 交叉工具链编译、检查 DEB 并启动两个目标内核。镜像均包含完整的已安装软件包版本表，只有对应测试通过后才会发布运行编号标签及摘要。[宿主工具链工作流](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/workflows/xolt-support.yml)

**Compare two qualified XOLT source builds** 按实际晋级的两次运行编号比较 GCC Standard / PGO / PGO+LTO 或同系列 Clang。比较前验证发布工作流身份、GitHub 工件 SHA-256、原生启动与安装记录，以及相同源提交为 OCI 镜像摘要签发的 GitHub provenance attestation。随后在同一运行器用两个已验证镜像编译同一内核，各自启动，在报告中绑定原始镜像摘要、运行链接、配置和耗时。调换两个运行编号可以复测运行顺序的影响。[晋级后对照工作流](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/workflows/xolt-pair.yml)

## 已发布的工具链镜像

GitHub Container Registry 支持匿名拉取。下表列出已核对的不可变摘要，用于复现实验。LLVM 索引包含原生 linux/amd64 和 linux/arm64，Docker 按宿主架构选择镜像。

| GHCR 仓库（前缀 `ghcr.io/xxtx-top/`） | 清单 SHA-256 | 实测 |
| --- | --- | --- |
| `linux-kernel_deb_builder-toolchain-clang-kernel` | `0419978351674af34596cc83ee0e37abdf909cd965f22056a76a42806ccd5673` | [LLVM 23.1.6 双架构构建和发布](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275667029) |
| `linux-kernel_deb_builder-toolchain-openwrt-host` | `0622e1e3b4ad52a72064ca41a0f0ef673593eaf7d5320bbf5af2709ae86a72b6` | [OpenWrt SDK 包验证](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232727115) |
| `linux-kernel_deb_builder-toolchain-cross` | `7fcd779b0dff19e7e74108ac733b2d0acba2cda0618d7e313b3a6d6604733fb0` | [RISC-V、LoongArch 编译与启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46275039211) |

```bash
docker pull ghcr.io/xxtx-top/linux-kernel_deb_builder-toolchain-clang-kernel@sha256:0419978351674af34596cc83ee0e37abdf909cd965f22056a76a42806ccd5673
```

## 2026-11-29 双架构实测

下表为 Linux 7.3.6 Minimal 的原生单轮配对，关闭编译缓存，每个成品均通过独立 QEMU 启动检查。时间为 Kbuild 编译阶段的墙钟秒数。每行取自同一运行器。不同日期、配置和宿主的收益需要重新测量。

| 实验 | 架构 | 第一种工具 | 编译秒 | 第二种工具 | 编译秒 |
| --- | --- | --- | ---: | --- | ---: |
| [T01 · GCC 13 与 14](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232439220/artifacts/15298638349) | amd64 | gcc-13 | 204 | gcc-14 | 204 |
| [T01 · GCC 13 与 14](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232439220/artifacts/15298108853) | arm64 | gcc-13 | 184 | gcc-14 | 192 |
| [T02 · Clang 18 与 19](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232442241/artifacts/15299555869) | amd64 | clang-18 | 277 | clang-19 | 280 |
| [T02 · Clang 18 与 19](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232442241/artifacts/15298983432) | arm64 | clang-18 | 320 | clang-19 | 330 |
| [T03 · Ubuntu 与 kernel.org LLVM 18.1.3](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232369758/artifacts/15299121297) | amd64 | clang-18 | 303 | kernel-clang | 188 |
| [T03 · Ubuntu 与 kernel.org LLVM 18.1.3](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232369758/artifacts/15298363091) | arm64 | clang-18 | 290 | kernel-clang | 172 |
| [T03 · Ubuntu 18.1.3 与 kernel.org 23.1.6](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232370394/artifacts/15298633457) | amd64 | clang-18 | 395 | kernel-clang | 220 |
| [T03 · Ubuntu 18.1.3 与 kernel.org 23.1.6](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232370394/artifacts/15299265684) | arm64 | clang-18 | 297 | kernel-clang | 163 |
| [T07 · GNU ld.bfd 与 LLD](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232371054/artifacts/15299590094) | amd64 | clang-bfd | 401 | clang-lld | 402 |
| [T07 · GNU ld.bfd 与 LLD](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232371054/artifacts/15298948003) | arm64 | clang-bfd | 325 | clang-lld | 331 |
| [T08 · 外置 GNU AS 与 Clang 集成汇编](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232445608/artifacts/15300135131) | amd64 | clang-gnu-as | 600 | clang-ias | 591 |
| [T08 · 外置 GNU AS 与 Clang 集成汇编](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46232445608/artifacts/15299620223) | arm64 | clang-gnu-as | 312 | clang-ias | 311 |

表内列顺序按工具名称排列，原始数据的 order 字段记录执行次序。首批 ARM64 运行在汇总阶段把最终链接输出名限定为 vmlinux，导致任务报错；两次实际构建与启动日志均已生成。此表重新核对原始 ZIP 的 GitHub SHA-256 并按 ARM64 实际的 vmlinux.unstripped 解析。JSON 同时保留原流水线结论、完整编译器版本、配置差异数量、包耗时、最终链接时间和镜像身份。[原始数据及证据链接](benchmarks/xolt-2026-11-29.json)
