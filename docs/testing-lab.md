# 内核构建与验证实验室

[查看已记录的实验](https://xxtx-top.github.io/Linux-kernel_deb_builder/#/lab)。页面支持按架构、测试项目和结果筛选。每条结果保留来源链接。单个 GitHub Actions 工件有保留期限，正式包与签名保存在对应的 GitHub Release。

在测试项目中选择 `Public RPM and Pacman clients`，可查看固定发行标签在各发行版、架构上的签名源安装和卸载结果。版本来自验签后的构建记录，失败或中断保留各自状态。Linux 7.3.7 r1138 的六条记录分别关联原始作业及报告，计时从客户端开始下载到检查结束。[本次六客户端运行](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46606768059)

| 等级 | 执行时机 | 实际检查 |
| --- | --- | --- |
| L1 Quick | 代码推送、PR | 单元测试、Ruff、mypy、ShellCheck、actionlint、zizmor、凭据扫描和管理工具打包检查 |
| L2 Standard | 每次内核构建 | 原生架构检查、上游验签、镜像/头文件配对、QEMU、Debian 13 和 Ubuntu 24.04 中的安装与外部模块 |
| L3 Full | 新的正式候选签名前 | 双架构启动目标内核，运行指定上游 kselftest；在 Debian 12/13 与 Ubuntu 22.04/24.04/26.04 中安装并验证，签名后用 APT 再次安装 |
| L4 Deep | 每周、手动 | 对已有验证产物执行 QEMU 客体功能和压力测试，单独构建诊断 KUnit 内核；可选扩展发行版 |
| L5 Performance | 手动 | 同机配对、固定配置的构建参数筛选、完整编译矩阵和候选配置复核；双版本运行基准使用同一 QEMU 宿主 |

构建加速与运行时性能分别记录。构建数据来自编译 Runner；运行时指标来自目标内核所在的 guest。镜像还原、外部模块编译和软件包管理使用容器。实体显卡、主板固件和睡眠唤醒需要对应硬件的独立验证记录。

## 运行一次实验

```bash
gh workflow run build-benchmark.yml -f stage=demo -f workload=sample -f architecture=all -f profile=minimal -f compiler=gcc -f repetitions=2
gh workflow run kernel-selftest.yml -f source_ref=kernel-v7.3.6-r1079 -f architecture=all -f level=L3
gh workflow run kernel-kunit.yml -f version=7.3.6
gh workflow run fault-injection.yml
```

L3 的历史输入可以是签名 Release 或可信双架构构建 `run:ID`。输入必须匹配选择的配置和架构。历史产物在新增平台的验证失败会保留在报告中。[构建实验参数](build-performance.md)和[预构建工具链](toolchains.md)分别说明实验变量与镜像选择。

## 读懂结果

* `PASS` 表示该测试实际完成且断言通过。`FAIL` 表示断言不成立。`ERROR` 表示准备失败、超时、缺少完成证据或执行处于错误状态。`SKIP` 保留不适用或缺少前提的原因。
* 页面通过率为 PASS / (PASS + FAIL + ERROR)。数值为零的记录与尚无可比较数据分开展示。
* QEMU 的每个内核先预热一次，再交替测五对样本。时延中位数上升至少 5% 且至少四对候选样本比基线慢时标记回归。阈值用于筛选复测对象。宿主硬件指标、未配对的历史编译时长不参与该判定。
* 轻量级工件使用 `lab-report-*` 命名。顶层 `report.json` 记录 schema_version=1、suite、arch、version、profile、compiler、baseline、environment 以及 tests 或 experiments。每项记录名称、状态、耗时与日志说明。原始日志、配置或差异明细与报告一同上传。
* 正式候选开始构建时会预先固定 `kernel-v版本-r修订号` 标签，指向当次提交。只有完整门禁通过后才能公开 Release。下载中心只收录已发布并且通过签名验证的发行资产。
