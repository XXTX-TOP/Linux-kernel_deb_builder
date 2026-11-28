# 参与开发

提交变更时请写清受影响的架构、内核通道、配置和验证方法。若改动涉及打包或工具兼容性，请说明既有安装、已发布的旧修订号，以及本次修改怎样影响后续升级。

## 提交前检查

在 Ubuntu 24.04 x86_64 上准备 Python 3.12、`python3-venv` 和 `python3-apt`。下面的检查适用于日常 Python 改动。质量工具使用独立环境，锁文件记录 Linux x86_64/Python 3.12 和 macOS arm64/Python 3.14 对应的轮子哈希。

```bash
python3 -m venv /tmp/xkernel-quality-venv
/tmp/xkernel-quality-venv/bin/python -m pip install --only-binary=:all: --require-hashes -r .github/quality/requirements.txt
/tmp/xkernel-quality-venv/bin/ruff check .
/tmp/xkernel-quality-venv/bin/mypy
python3 -m unittest discover -v -s tests
```

`pyproject.toml` 定义了以下范围。

- Ruff 检查运行中的 Python 代码，包括构建工具、包管理 CLI 和测试。规则覆盖语法错误、未定义名称、未使用的导入和错误的导入结构。
- mypy 对 `src/kernel_builder/`、Issue 申请解析和 Kconfig 审计接口进行严格类型检查。新增同类模块时应随功能补充类型与测试。
- `legacy/history/` 作为字节级归档保留。提交时沿用原文件排版，避免把无关的全文件改写混入功能差异。

## PR 与构建门禁

`Project checks` 用只读仓库权限执行。提交 PR 与主构建工作流复用同一份检查定义。可从 Actions 手动运行。[质量工作流](.github/workflows/ci.yml)

| 检查 | 阻止继续构建的条件 |
| --- | --- |
| Actions 与 Shell | actionlint 报错，或维护中的构建、打包和维护脚本触发 ShellCheck warning 及以上问题 |
| Python | Ruff、所列严格类型检查或单元测试失败 |
| 工作流安全 | zizmor 离线审计报告 High 级别问题、外部 Action 使用未固定的提交，或输入无法解析 |
| 凭据 | Gitleaks 在检出树或 PR 新提交中发现匹配项。日志使用脱敏输出 |
| Debian 管理包 | 在 Linux 上打包失败，或包字段、管理命令、服务文件、维护脚本与文档核验失败 |

工作流安全审计会列出其它严重度的发现供评审。Issue 评论触发构建与 Pages 接收构建完成事件各自保留了精确到事件行的说明。更改这些入口时，一并审查身份验证、检出来源、数据来源和令牌权限。敏感路径的评审负责人见 [CODEOWNERS](.github/CODEOWNERS)。

更新质量工具版本时，请从官方发布渠道核对新版本、SHA-256、平台轮子及传递依赖，再更新工作流或锁文件。修改构建行为后，请在 PR 记录中附上对应运行与产物链接，并注明已验证的条件。[构建入口与复用方式](docs/github-actions.md)
