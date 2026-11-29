# 使用 GitHub 原生构建服务

每天北京时间 13:30 自动检查最新版 stable，调度器分别核对两个架构是否已有相符的签名包。[XAO 任务队列、自动恢复与运行分析](actions-orchestrator.md)

Kernel Center 每次采集前记录时间与检出提交。排队的构建完成通知若已包含在同一提交的线上数据快照中，会在运行摘要里标明并跳过重复部署。手动部署仍可刷新公开页面。

## 从其他仓库调用

下面的工作流在调用方的 GitHub Actions 运行器上执行。构建代码从被调用工作流所在的仓库和提交检出，产物归调用方。正式发布环境与签名密钥由本项目的发布工作流独立管理。可将 `@triple` 替换成已验证的完整提交 SHA。

```yaml
name: Build a kernel
on: workflow_dispatch
permissions:
  contents: read
  actions: read
jobs:
  kernel:
    uses: XXTX-TOP/Linux-kernel_deb_builder/.github/workflows/kernel.yml@triple
    with:
      channel: longterm
      lts_series: '6.12'
      architecture: arm64
      profile: minimal
      compiler: gcc
      cache: true
      boot_test: true
```

## 从 Mac 触发、查询和重试

```bash
repo=XXTX-TOP/Linux-kernel_deb_builder
gh workflow run build.yml -R "$repo" --ref triple -f channel=exact -f version=6.12.30 -f architecture=amd64 -f profile=minimal
gh run list -R "$repo" --workflow build.yml
gh run view RUN_ID -R "$repo"
gh run download RUN_ID -R "$repo" -p 'linux-*-amd64-minimal'
gh run rerun RUN_ID -R "$repo" --failed
```

`compile` 上传七天保留期的原始包。独立的 `validate` 下载这些包，在原生运行器上执行校验、QEMU 和发行版容器安装测试。测试或发布阶段失败，可重跑相应任务。若旧提交的校验逻辑有缺陷，可用新版恢复工作流核验旧产物。[恢复流程](recovery.md)

缓存以架构、编译器和配置类型区分。下载缓存中的上游 TAR 每次重新验签。编译缓存的实际命中情况记录在 `ccache.txt` 和运行摘要。正式版更新时，可从同一上游版本的签名 Release 恢复构建输入一致的另一架构，并重新验签和测试，两种架构各自保留原始构建提交及 Debian 修订号。

每天默认跟进 stable。还可在仓库 Actions Variables 中创建 `KERNEL_TRACKS`，例如 `["6.12","mainline"]`。额外通道在北京时间 14:45 单独检查，按版本及架构补建测试包，保留 stable 作为滚动 APT 来源。GitHub 实际调度时间可能晚于计划时间。

## 核验来源

下载的正式软件包可分别使用项目公钥和 GitHub 提供的构建来源证明核验。

```bash
gh attestation verify ./实际的内核包名.deb --repo XXTX-TOP/Linux-kernel_deb_builder
```

构建报告使用软件包实际大小、编译实际用时和测试结果。基准工作流在同一台宿主上运行两组不同标签的签名内核，输出每次采样的数据和环境。[兼容性与性能测试](compatibility.md)
