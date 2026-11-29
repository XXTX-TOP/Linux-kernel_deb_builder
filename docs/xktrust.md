# XKTRUST 发布审计与软件物料清单

在 **Actions → Audit and attest public release inventories** 输入固定发布标签，例如 `kernel-v7.3.6-r1093`。该入口支持内核 DEB、RPM/Pacman/TAR、OpenWrt 固件及其 SDK 软件源。GitHub 在公开仓库提供基于短期 OIDC 身份的产物证明。工作流以只读 GitHub API 列出资产，以避免共享 runner 的匿名 API 配额限制。下载步骤没有凭据，每次审计重新匿名下载公开附件，核对 GitHub 的大小、摘要以及项目发布密钥签署的 SHA256SUMS；APT Release 和各渠道附加签名同时验证。报告中的 `github_release_immutable` 直接来自 GitHub Release API，反映平台对本条发布的实际设置。[GitHub 产物证明](https://docs.github.com/en/actions/concepts/security/artifact-attestations)

`release.spdx.json` 为 SPDX 2.3，`release.cdx.json` 为 CycloneDX 1.6。两份清单均记录本次发布可安装附件的 SHA-256。DEB、RPM 和 Pacman 包的版本和架构取自包内控制数据；OpenWrt 固件还列出签名的已解析软件包列表。审计单元是发布软件包与固件组件，历史发布无法提供的源文件许可证保留为 NOASSERTION。

审计成功后，工作流用当前 Actions 的 OIDC 身份分别对两个格式签名。每份证明关联所有可安装附件及发布时已有的 SHA256SUMS。随后以相同工作流身份检查新签发的 Sigstore bundle，同时逐一对照签名中的 predicate 与下载的物料清单。报告和可离线保存的 bundle 在运行的 `verified-release-sbom-bundles` 工件中，证明亦保存在 GitHub 仓库的 Artifact Attestations 中。使用 GITHUB_TOKEN 创建的发布可通过手动入口补做，原发布保持原字节。

下载发布 SHA256SUMS 和工件后，可针对任意一种格式独立核验。安装有 jq 和 GitHub CLI 的 Linux/macOS 可运行下列命令。GH CLI 在查询 GitHub 签名信任材料时可能需要账户，普通发布附件始终可直接匿名下载。

```bash
repo=XXTX-TOP/Linux-kernel_deb_builder
tag=kernel-v7.3.6-r1093
curl --fail --location -o SHA256SUMS "https://github.com/$repo/releases/download/$tag/SHA256SUMS"
for format in spdx cdx; do
  bundle="$format.sigstore.json"
  predicate=$(jq -r '.dsseEnvelope.payload | @base64d | fromjson | .predicateType' "$bundle")
  gh attestation verify SHA256SUMS --repo "$repo" --bundle "$bundle" \
    --signer-workflow "$repo/.github/workflows/xktrust.yml" --deny-self-hosted-runners --predicate-type "$predicate"
done
```

**Dependency review and SARIF** 检查 PR 基线和头提交引入的高危依赖。手动执行时比较当前提交及其父提交。Ruff 和 zizmor 读取锁定工具版本并生成 SARIF 2.1.0；公共仓库中同库 PR 与手动运行会把两个独立类别送交 Code Scanning，并等待服务器处理。来自 fork 的 PR 保留只读工件。项目 CI 继续执行原有阻断性静态检查。[依赖审查](https://github.com/actions/dependency-review-action) · [Code Scanning 支持的 SARIF](https://docs.github.com/en/code-security/code-scanning/integrating-with-code-scanning/sarif-support-for-code-scanning)

**Attest native toolchain package inventories** 接收一次已成功的正式构建运行、原生架构和编译器。标准渠道核对构建、OCI 索引和原生测量作业，下载并校验原生镜像摘要工件。XOLT 渠道复用正式资格审查，要求完整编译、引导、安装和发布证明通过。两种渠道均以实际单架构 manifest digest 拉取镜像，用固定 SHA-256 的 Syft 分析镜像文件系统，再把两份物料清单签给该 digest。镜像索引和单架构 manifest 的 digest 可各自独立验证。正式发布中的引导/兼容性日志及固件网络/升级测试，另用 release-audit/v1 证词记录本次匿名下载复核。

**Discover missing release attestations** 每天检查当前 DEB、多格式、固件目标和 APK/IPK 渠道。对于已有双格式证明的发布，只匿名下载小型 SHA256SUMS，以生产工作流身份分别复验证词。缺失的证明每轮最多补四条，并跳过正在运行的同标签审计。这也覆盖使用 GITHUB_TOKEN 发布且没有收到 GitHub release 事件的情况。

## 可复验记录

| 对象 | 已核对内容 | GitHub Actions |
| --- | --- | --- |
| Linux 7.3.6 r1093 | 25 个公开附件、7 个可安装 DEB。双格式证明绑定签名清单与每个包 | [DEB 审计](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278906903) |
| Linux 7.3.6 多格式 | 17 个公开附件，含 4 个 RPM、2 个 Pacman 包、2 个内核归档 | [RPM/Pacman/TAR 审计](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278907022) |
| OpenWrt 25.12.6 | x86 签名清单列出 9 个固件，软件物料清单共 212 个组件；ARM 列出 7 个固件，共 210 个组件 | [x86 固件](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279457874) · [ARM 固件](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278906954) |
| OpenWrt 发布源 | 验证 25.12.6 的两个 APK、24.10.8 的两个 IPK 并签发双格式证明 | [APK](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279457109) · [IPK](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278907934) |
| GHCR 标准工具链 | GCC amd64 的 SPDX 包条目数为 255，Clang arm64 为 273。Syft 对两个实际镜像输出 SPDX 2.3 和 CycloneDX 1.7 | [GCC amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279214466) · [Clang arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280849197) |
| 依赖与静态检查 | GitHub 成功处理两份 SARIF 并保留对应类别的结果，依赖图比较完成 | [依赖复查与 SARIF](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278907131) |

签名前使用官方、固定 SHA-256 的 JSON Schema 校验两个文件。外部引用通过已固定的同版 SPDX 许可证、JSF 及密码学定义在本地解析。[SPDX 2.3 Schema](https://github.com/spdx/spdx-spec/tree/v2.3/schemas) · [CycloneDX 1.6 Schema](https://github.com/CycloneDX/specification/tree/1.6/schema) · [CycloneDX 1.7 Schema](https://github.com/CycloneDX/specification/tree/1.7/schema)
