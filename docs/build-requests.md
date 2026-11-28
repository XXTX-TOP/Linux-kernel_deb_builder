# 通过 Issue 申请构建

在下载中心选择参数并打开 GitHub 表单，核对后提交。也可以从仓库的 **New issue → Request a kernel build** 直接填写。

| 表单字段 | URL 参数 | 接受的值 |
| --- | --- | --- |
| Channel | `channel` | `stable` 最新正式版，`longterm` 维护中的 LTS，`mainline` 主线，`exact` 指定正式版 |
| Version | `version` | 仅 `exact` 必填，格式为 `X.Y` 或 `X.Y.Z`，如 `6.12.30` |
| LTS series | `lts_series` | 仅 `longterm` 可填，格式为 `X.Y`，如 `6.12` |
| Architecture | `arch` | `all` 双架构，或 `amd64`、`arm64` |
| Profile | `profile` | `generic` 或 `minimal` |
| Compiler | `compiler` | `gcc` 或 `clang` |
| Cache | `cache` | `true` 或 `false`，控制编译缓存和源码缓存 |

表单地址使用仓库的 `issues/new?template=kernel-build.yml`，在查询字符串中附加上表的字段即可预填。手动修改申请时保留原表单的标题和字段顺序。旧三字段表单继续使用 GCC 和缓存。

具有仓库写入权限的维护者核对申请后，可在该 Issue 添加 `build-approved` 标签，或单独评论 `/xkernel approve`。首次使用标签方式时，在仓库的 **Issues → Labels** 创建同名标签。Actions 查询批准人的当前权限，并核对申请编号、状态与字段；批准后更改参数，需要再次批准。

批准后，机器人会将进度链接发回同一条 Issue。每个选定架构都会编译、验证上游签名、做 QEMU 启动测试并运行软件包安装检查。成功后，在回复中点击对应架构的产物链接，登录 GitHub 下载；Actions 产物受仓库的保留期限约束。申请内容和批准状态保持有效时工作流会关闭已完成的 Issue。失败或暂时无法取得产物链接时，Issue 保持打开，回复附上该次运行记录。正式签名与公开分发由项目的发布工作流处理。
