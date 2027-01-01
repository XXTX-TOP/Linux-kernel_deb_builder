# 用 MCP 查询内核和申请构建

Kernel MCP 通过本地标准输入输出连接 Codex 或其他 MCP 客户端。公开数据来自本项目的 Kernel Center，查询结果附带数据生成时间和来源。客户端可据此生成说明、比较实测结果或解释构建错误。

| 工具 | 输入与结果 |
| --- | --- |
| `kernel_evidence` | 查询上游通道、项目发布、实验、同宿主性能样本或 CISA 安全公告。支持按版本、架构和关键词筛选。安全公告保留来源，具体机器是否受影响仍需结合其内核修订判断。 |
| `kernel_release_notes` | 从已经核验的发行标签提取发布日期、软件包及摘要。指定上一次标签可得到新增、变化和移除的资产。 |
| `audit_kernel_config` | 输入已经解析的内核配置、架构、配置方案和目标机驱动名。输出启动必选项及驱动对应的 Kconfig 开关。无法识别的驱动标为 unknown。驱动名可由项目硬件采集工具获取。 |
| `diagnose_build_log` | 输入失败步骤名和经过脱敏的日志片段。使用实际 Actions Doctor 规则返回类别、处理建议和有来源行号的诊断。 |
| `review_patch_scope` | 输入统一 diff，列出涉及的文件、子系统、用户空间 ABI 与 Kconfig。实际应用和编译结果来自 XKDEV 工作流。 |
| `preview_build_request` | 复用仓库的申请解析器，生成 GitHub Issue 表单链接，支持稳定版、固定 LTS、主线与指定版本。 |

## 安装

在克隆的项目根目录使用 Python 3.11 或更新版本创建独立环境。依赖采用官方 MCP Python SDK 和带 SHA-256 的锁文件。

```bash
python3 -m venv .venv-kernel-mcp
.venv-kernel-mcp/bin/python -m pip install --only-binary=:all: --require-hashes -r scripts/kernel-mcp/requirements.txt
.venv-kernel-mcp/bin/python scripts/kernel-mcp/smoke.py --public
```

在客户端的 stdio MCP 设置中把 command 指向上述环境的 Python，args 填入仓库内 `scripts/kernel-mcp/server.py` 的绝对路径。Codex 可使用下列 TOML，将两个绝对路径替换为本机路径。

```toml
[mcp_servers.xxtx-kernel]
command = "/absolute/path/Linux-kernel_deb_builder/.venv-kernel-mcp/bin/python"
args = ["/absolute/path/Linux-kernel_deb_builder/scripts/kernel-mcp/server.py"]
```

查询与预览可匿名使用。希望客户端直接提交公开构建申请时，在 args 末尾追加 `--issue-requests`，并使用已登录的本机 GitHub CLI。这会注册 `submit_build_request`，用调用者的账号创建普通 Issue 并返回链接。仓库原有的维护者审批、源码验签和构建流程继续适用。[申请流程](build-requests.md) · [硬件采集](hardware-report.md) · [真实协议测试](../.github/workflows/kernel-mcp.yml)

平台索引工具 `platform_projects` 与 Kernel Center 的 LinuxKernelBuilder 页面共用 22 个仓库的目录。传入项目名或用途关键词，返回仓库及 Actions 链接。需要查询逐次运行的状态、提交和结论时，可接入 [linux-mcp](https://github.com/LinuxKernelBuilder/linux-mcp)。
