# 构建故障诊断

默认分支上的内核、交叉编译、OpenWrt、XOLT、测试和项目检查结束后，失败或取消的运行会触发 [Actions failure diagnosis](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/workflows/actions-doctor.yml)。手动输入同仓库默认分支已完成的运行编号也可重新分析，默认仅诊断。运行摘要和提交对应的 `XAO diagnosis / <工作流文件>` Check 可以追溯到原始尝试。诊断 Check 使用 neutral，真正的合并门禁使用 Project checks 的 `check`。

`actions-doctor-<源运行>-<源尝试>-<诊断运行>-<诊断尝试>/report.json` 记录源提交、运行地址、失败步骤、判定类型、建议及有限条结构化诊断。获取日志时按失败步骤的起止时间限定范围，每个任务最多读取 64 MiB，分析窗口保留最后 2,400 行，最多检查 12 个失败任务。超限、过期或无法访问时记录 evidence 并保留任务链接。支持 GCC、Clang、GNU ld、LLD、Kbuild、Checkpatch、TAP/KTAP、QEMU 和 OpenWrt 包构建的常见输出。编译文件与行号对应实际构建的上游源码，提交中的文件链接取决于 GitHub 能否定位该工作区路径。

只有本仓默认分支由 push 或手动触发的首次尝试，出现单个已完成的失败任务，且失败步骤属于下表、日志可识别为网络错误时，才会自动请求一次原任务重试。诊断会复核历史工作流定义与当前版本相同，再次获取任务状态。取消、运行中、签名校验、磁盘、内存、编译、测试和发布问题均保留证据。签名发布及工具链晋级流程交由各自的恢复和验证入口处理。

| 工作流 | 可以重试的步骤 |
| --- | --- |
| Project checks | 下载固定版本工具，安装 Python 分析环境 |
| Cross-build Linux | 安装 Debian 交叉编译与模拟器依赖 |
| Lab build performance | 安装 Generic 独立验证工具 |

PR 与合并队列的临时提交均会执行相同的 Project checks，并扫描相应提交区间。实际启用 required checks 或 merge queue 取决于仓库所有者在 GitHub 的分支规则与账号功能。单任务重试会重新运行其依赖后继，这里的白名单仅包含独立的叶子任务。[GitHub 事件说明](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#merge_group) · [单任务重试](https://docs.github.com/en/rest/actions/workflow-runs#re-run-a-job-from-a-workflow-run) · [Checks API](https://docs.github.com/en/rest/checks/runs#create-a-check-run)
