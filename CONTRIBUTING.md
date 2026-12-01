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
| Debian 管理包 | 在 Linux 上打包失败，或包字段、管理命令、服务文件、维护脚本、文档、文件摘要核验失败，或 Lintian 报告 error |

工作流安全审计会列出其它严重度的发现供评审。Issue 评论触发构建与 Pages 接收构建完成事件各自保留了精确到事件行的说明。更改这些入口时，一并审查身份验证、检出来源、数据来源和令牌权限。敏感路径的评审负责人见 [CODEOWNERS](.github/CODEOWNERS)。

更新质量工具版本时，请从官方发布渠道核对新版本、SHA-256、平台轮子及传递依赖，再更新工作流或锁文件。修改构建行为后，请在 PR 记录中附上对应运行与产物链接，并注明已验证的条件。[构建入口与复用方式](docs/github-actions.md)

## 验签与验证记录

构建源码时，用项目认可的维护者密钥核对 kernel.org 归档签名或签名标签。使用 Actions 工件时，核对本仓库、生产工作流、默认分支、提交和 GitHub 提供的 ZIP SHA-256，再验证内部文件。发布前核对项目公钥指纹、签名清单和签名 APT 索引。涉及这些环节的修改应附上成功与拒绝无效输入的测试。

在 PR 中按架构记录实际通过的步骤，并提供 Actions 运行、日志或已签名的发布标签。启动证据须能对应内核标识和架构，安装测试须记录实际发行版，基准图表须能追溯到原始样本。正在运行、因工件过期无法核实、仅用本地夹具验证的项目，分别注明状态。不得编造测试通过、签名、安装成功或性能数据，也不得把旧架构的结果直接记到新修订上。

修改管理包时可在 Debian 或 Ubuntu 单独检查，不需要编译内核。

```bash
sudo apt-get install lintian dpkg-dev
stage=$(mktemp -d)
bash packaging/build-xkernel.sh "$stage" 1.0-1
lintian --profile debian --fail-on error "$stage/xkernel_1.0-1_all.deb"
```

独立运行 Actions 中的 **Project checks** 也会生成真实 `.deb`，核对文档、文件摘要和维护脚本后运行 Lintian。Lintian 的 error 级别发现及工具自身执行失败都会使门禁失败，warning 保留在日志中供评审。[Debian 文档打包规范](https://www.debian.org/doc/debian-policy/ch-docs.html) · [Lintian 手册](https://manpages.debian.org/testing/lintian/lintian.1.en.html)

## 提交约定

使用 Conventional Commits 1.0.0。选择能够表达变动目的的类型和可选范围，例如 `fix(packaging): preserve the installed fallback kernel` 或 `ci: validate the signed APT repository`。新增功能用 `feat`，问题修复用 `fix`。修改现有调用契约时，在类型或范围后加 `!`，或添加 `BREAKING CHANGE:` 页脚，并给出迁移方法。[Conventional Commits 规范](https://www.conventionalcommits.org/en/v1.0.0/)

## Python 覆盖率与圈复杂度

独立的 **Python coverage and complexity** 工作流在 PR、默认分支代码推送和手动运行时执行。它使用 Coverage.py 记录单元测试、故障恢复夹具、MCP 本地协议测试及 Python 子进程的语句覆盖率，以各文件实际执行语句数加权计算。Git 跟踪的每个 Python 源文件及无扩展名的 Python 命令都进入分母，包括未导入的脚本。测试本身和字节归档 `legacy/history/` 不属于业务源码。

通过条件为 `src/kernel_builder/` 语句覆盖率至少 90%、全部维护中的 Python 语句覆盖率至少 80%、每个 Python 函数的 McCabe 复杂度至多 10。可信发布和内核构建继续执行原有的 Project checks。独立工作流有任何一项未达标就返回失败，附件保留逐文件语句结果和 Ruff C901 函数位置。静态语句覆盖率由自动测试测量，外部环境的启动及硬件验证仍按实际作业记录。

在 Ubuntu 安装 `ccache`、`qemu-system-x86`、`apt-utils`、`signify-openbsd`，进入贡献指南所列虚拟环境后执行以下命令，生成与 Actions 相同的两份 JSON。

```bash
python -m pip install --require-hashes --only-binary=:all: -r .github/quality/coverage-requirements.txt -r scripts/kernel-mcp/requirements.txt
quality_output=$(mktemp -d)
export COVERAGE_FILE="$quality_output/.coverage" COVERAGE_RCFILE="$PWD/.coveragerc"
coverage run -m unittest discover -v -s tests
coverage run scripts/kernel-mcp/smoke.py --server-coverage "$COVERAGE_FILE"
coverage run scripts/lab/faults.py "$quality_output/faults"
coverage combine
python .github/quality/python_metrics.py "$quality_output"
```
