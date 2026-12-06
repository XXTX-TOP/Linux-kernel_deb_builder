# XAO 任务调度与验收

每六小时向 kernel.org 查询最新 stable，计划在北京时间 01:30、07:30、13:30 和 19:30 触发。调度器对照已签名发布物，分别检查 amd64 和 arm64 的构建输入。两种架构都已覆盖时会记录检查结果。需要更新时，先记录准确版本，再等待运行器容量。真正开始编译前再核对一次上游版本，避免发布等待期间已被取代的候选。手动构建仍可从原有入口选择版本、配置、架构和编译器。[上游检查](../.github/workflows/upstream-monitor.yml) · [常规构建](../.github/workflows/build.yml)

## 查看任务从申请到结束的记录

[队列](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/blob/xao-state/queue.json) 逐项记录事件、申请运行、优先级、状态和下游运行链接。调度器用工作流、实际输入、来源身份和构建配方的摘要合并等价申请。状态保存在独立分支，通过只允许快进的 Git 引用更新。多个请求同时到达时，GitHub 将写入作业串行排队。仓库的其他普通构建可继续执行。

| 状态 | 查看什么 |
| --- | --- |
| `queued` | 申请已登记。查看优先级、所需运行器数与队列顺序。 |
| `dispatching` | 已预留容量并准备调用 GitHub。遇到响应中断，后续调度按请求标识核对官方工作流、分支和触发身份。 |
| `submitted` | GitHub 已返回运行编号，打开 `url` 查看具体任务。 |
| `completed` | 下游已结束，`conclusion` 记录成功、失败或其他实际结果。 |

调度器在每小时 UTC 第 17、47 分钟处理积压，也可手动运行 `drain`。项目预算为 14 个同时活动的运行器，另计已预留的任务容量，每轮最多发出两项。现有占用达到预算时请求继续排队。优先级从 P0 至 P7，分别覆盖已公开安全公告的静态检查、稳定版、LTS、用户定制、主线 RC、回归测量、大型工具链实验和历史补建。运行器预算是本项目配置，GitHub 的账户并发与服务排队仍会影响实际开始时间。[调度实现](../scripts/xao/schedule.py)

有本仓库权限的维护者可直接使用：

```bash
gh workflow run upstream-monitor.yml -R XXTX-TOP/Linux-kernel_deb_builder --ref triple
gh workflow run orchestrator.yml -R XXTX-TOP/Linux-kernel_deb_builder --ref triple -f event=drain
gh api repos/XXTX-TOP/Linux-kernel_deb_builder/dispatches --input - <<'JSON'
{"event_type":"custom-kernel","client_payload":{"version":"7.3.6","architecture":"arm64","profile":"balanced"}}
JSON
```

正常内核发布后，项目按生产运行编号定位固定标签，并核对标签提交。相邻修订的镜像或头文件摘要发生变化时，发行版矩阵从该标签的公开地址取包，先验签清单，再按架构验证镜像、头文件、元包及原始启动记录。未发布构建仍可用 `run:ID` 按原始工件验证。稳定版候选在预留前遇到默认分支更新时，会让出发布名额；新提交仍缺发行物时可再调度一次。工具链生产运行完成后，只有实际晋级或发布的镜像能进入按原生摘要复测的队列。[生产事件入口](../.github/workflows/producer-events.yml)

跨仓库调用方需要对目标仓库有相应的事件发送权限。公开下载、浏览成绩和提交表单可使用 [Kernel Center](https://xxtx-top.github.io/Linux-kernel_deb_builder/)。事件仅接受预定义字段和取值。涉及已有包、固件、提交或工件的任务会从 GitHub 查询原始身份，并在消费时核对签名或摘要。[事件路由](../.github/workflows/event-router.yml) · [GitHub 工作流调度 API](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event)

## 验证与故障处理

| 组件 | 产出与实测 |
| --- | --- |
| XAO 资源与缓存 | 同一运行器上并行执行独立步骤，后台记录资源曲线。只写、只读和禁止缓存模式已通过 GitHub 服务端验证。[资源实测](xao-resources.md) |
| XOLT 工具链 | 原生构建并测量指定编译器，保存完整版本、镜像摘要与顺序。成对测量的样本保留单次值。[工具链与实测](xolt.md) |
| XKDEV 补丁验证 | 从 PR 基准提交检出检查器，按 Git blob 身份提取补丁。在禁网、只读容器根文件系统检查风格、应用补丁并编译。手动样例为文档夹具，实际 PR 在独立运行中记录。[夹具编译记录](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280088663) |
| XKLAB 测试 | 真实 OpenWrt 客体经隔离测试网络访问原生 HTTP 服务。内核回归比较使用同一宿主和相同采样程序。[网络服务实测](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279490716) · [ARM64 发布间的受控比较](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279016158) |
| XKTRUST 分发 | XAO 从稳定版队列自动触发了 r1125，双架构通过原生验证后正式签名发布，公开不可变资产共 25 项。随后匿名客户端完成固定和滚动 APT 双架构安装验证。[调度触发的构建](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46284117961) · [正式发行](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/releases/tag/kernel-v7.3.6-r1125) · [APT 实测](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46288708861) · [供应链核验方法](xktrust.md) |

Actions Doctor 从失败任务的日志生成分类报告，用 Checks API 附在原始提交。编译、链接、Kbuild、补丁风格、TAP、QEMU、OpenWrt 均有日志匹配规则。允许自动重试的瞬时网络错误还须满足作业、来源及尝试次数限制。[故障诊断和恢复](actions-doctor.md)

每个验证包的来源记录关联原始运行、尝试、编译和验证 Job、工件编号、ZIP SHA-256、上游签名者及实际配置。每周归档任务从即将到期的报告中选择最多 12 项、每项上限 2 MiB 的原始证据，重新核对来源、完成状态和归档字节摘要，保存 90 天。磁盘较大的内核包按原工作流和正式 Release 保留策略处理。[双架构来源记录](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278799449) · [原始 sysupgrade 报告归档](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46280690545)

## 运行数据和账户设置

Kernel Center 展示采样窗口、运行器时间、排队时间、工件存储和请求去重等指标。样本数量随报告显示。自动恢复统计只读取近 30 天最多 50 份实际发出重试请求后的 Doctor 回执，核对原始提交、下一次尝试和 GitHub Actions 触发身份。页面单列成功、失败和待确认数量。普通重试同时保留自己的样本数。[在线运行分析](https://xxtx-top.github.io/Linux-kernel_deb_builder/#/analytics) · [逐项时间及证据](acceptance-2026-11-29.md)

本仓库启用了 GitHub Secret Scanning、推送保护和新 Release 的不可变设置。默认分支的活动规则集保护删除与强推，`xkdev/**` 的活动规则集要求 GitHub Actions 的 `check`。个人仓库现用 Required Status Checks 验证开发集成。组织 Merge Queue、付费自定义 Runner 镜像、ARC 集群和需许可证的 Agentic 引擎各有账户或基础设施前提，本项目当前在标准托管运行器上运行。[仓库规则集](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/rules) · [GitHub Merge Queue 条件](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)

## 历史版本

[历史目录](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/tree/kernel-history) 按系列索引 kernel.org 正式版本目录、Historic 中保留的源码以及 2.6 长期维护子目录。条目提供实际存档的源码包或补丁，JSON 可用于程序查询。目录还索引 Torvalds 主线的历史 RC 标签。手动指定 RC 时会核对标签对象和签名者，并随源码归档提供签名标签、源提交与摘要。厂商分支和上游未留存的源码不在清单内。源码归档每轮另选一个早期版本，核对 kernel.org 签名的目录校验清单及文件 SHA-256 后，以 `source-v<版本>` 发布原始压缩包或补丁。该 Release 可免登录下载。也可以用 `gh workflow run kernel-history.yml --ref triple -f source_version=0.01` 指定任一收录版本。早期发行的架构、工具链、签名和打包方式各异。目录收录可追溯源码，当前 dual-arch 构建入口尝试同时具备 arm64 上游支持、标准版本号以及已归档 xz 源码和签名的版本。单个版本能否用当前工具链构建，以其实际运行结果为准。

上游索引短暂滞后或移除文件时，目录保留此前收录的版本和来源，标记为“此前上游记录”。每六小时刷新目录，有空位时从新到旧选取一个待补建或到期重试的版本，最新 stable 由独立的上游监控优先处理。历史构建通过相同的双架构编译、启动、发行测试、签名和安装验证后公开。同一构建配方下，历史版本失败后间隔至少六小时自动重试，总计最多三次；等待重试或达到上限时，队列继续其他版本。构建配方修复后，仍缺少的发行可重新入队。签名 DEB 或源码 Release 公开后，Actions 自动刷新目录链接。刷新任务只更新目录，独立的六小时扫描继续发现版本及安排补建。历史补建运行不修改 GitHub Latest，固定版本 APT 源使用该标签的 `releases/download/<tag>/`。

```bash
gh workflow run kernel-history.yml --ref triple
gh workflow run kernel-history.yml --ref triple -f catalog_only=true
gh workflow run build.yml --ref triple -f channel=exact -f version=7.3.5 -f architecture=all -f boot_test=true -f publish=true
```

`historical-kernel` 事件为标准双架构 generic 请求启用正式发布，指定单架构或其他配置继续生成测试产物。稳定版仍缺少发布物时，同一配方、同一提交的失败任务间隔至少六小时重试，每个提交最多三次；活动请求会合并，后续修复提交可重新申请。
