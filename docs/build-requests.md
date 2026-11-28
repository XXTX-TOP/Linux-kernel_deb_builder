# 通过 Issue 申请构建

在仓库的 **New issue → Request a kernel build** 表单中选择架构、配置和内核通道。架构可选 `all`、`amd64`、`arm64`，配置可选 `generic`、`minimal`，通道可选 `stable`、`longterm`、`mainline`。需要重新填写时保留表单原有的三个标题和各自的一项值。

具有仓库写入权限的维护者核对请求后，可在该 Issue 添加 `build-approved` 标签，或单独评论 `/xkernel approve`。首次使用标签方式，仓库管理员需先在 **Issues → Labels** 创建同名标签。Actions 会查询实际添加标签或发表评论者当前的协作者权限，核对批准时与当前 Issue 的参数，再调用仓库默认分支中的内核构建工作流。批准者无需配置个人令牌。申请表单只接受预设值，构建任务使用只读令牌。

构建成功后，机器人回复该次 Actions 运行链接，在 **Artifacts** 中下载产物。若申请内容保持一致，且采用标签批准时该标签仍在，机器人将关闭 Issue。构建失败时保留 Issue，维护者可核对 Actions 日志，再重试失败作业或批准修订后的请求。正式签名与公开发布由项目的发布工作流处理。
