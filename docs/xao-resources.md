# 原生 Actions 并行、资源测量与缓存权限

内核编译作业在同一台原生 Runner 上并行执行工具链准备和源码归档恢复。编译器身份计算依赖工具链，就绪后才开始恢复对象缓存。验证作业并行下载指定制品和安装 QEMU 依赖，两项完成后再检查软件包与实际启动。CI 中工作流安全审计、Python 检查、Actions 和 Shell 检查也分别记录日志。[GitHub 工作流语法](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idstepsparallel)

编译开始时后台采样器每 5 秒采集主机 CPU 忙碌比例、内存使用量、工作区剩余容量、磁盘和网络吞吐、Linux CPU/内存/I/O 压力。样本为 Runner 整机观测，网络吞吐包含源码与制品传输。编译结束或出错时，工作流向本作业的采样器发送结束信号并等待文件落盘。每次尝试保留包含原始 CSV、SVG 曲线和 JSON 数据的独立附件，默认 30 天。Kernel Center 的实验室页面在“环境与证据”内可切换 CPU、内存与磁盘、磁盘吞吐、网络和 PSI 曲线。页面最多展示 120 个等间隔抽样点，峰值从全部采样计算。resource-benchmark.yml 使用两个真实项目测试套件，在相互等待进入运行状态后才继续，时间戳记录实际重叠区间。[后台步骤与等待](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idstepsbackground)

| 场景 | 缓存模式 | 执行方式 |
| --- | --- | --- |
| 默认分支的正式内核、工具链 | `write` | 原生构建额外核验编译器身份、源码签名及可信事件后保存对象 |
| CI、外部 Issue 构建 | `read` | 可复用工作流受调用者的缓存权限约束 |
| 独立冷缓存性能实验、签名及发布 | `none` | 实验中的进程本地缓存仍由该次实验控制 |
| 默认分支缓存预热 | `write-only` | 服务端拒绝恢复旧缓存，预热保存前核验 kernel.org 签名 |

仓库每周检查最新稳定版源码缓存。手动运行 `cache-prewarm.yml` 可指定准确版本，勾选 `objects` 会在两种原生架构分别编译和验证 Minimal 配置。若默认分支已有同一源码索引，则跳过重复下载。后续正常构建仍逐次核验上游签名。可信预热与待签软件包沿用不同的工作流权限。[GitHub 依赖缓存访问规则](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)

`cache-maintenance.yml` 每周生成按 ref 汇总的数量、容量、最近访问时间与候选 ID。默认和定时执行均只读取。维护者手动选择 `apply` 后，工作流仅处理本项目命名前缀下、7 天未访问、关联 PR 已关闭且该提交无活动作业的 PR 合并引用缓存。操作前复读缓存记录和 PR 状态，执行后保存实际删除 ID。默认分支、发布引用及其他工具的缓存始终排除。

## 运行记录

2026-11-29，原生并行验证记录了两个独立测试套件重叠 92.72 毫秒。服务端允许只写作业保存本次专用回执，随后只读作业恢复并核对了内容，缓存隔离作业确认工作区没有恢复该回执。后台采样并等待落盘的 CSV、SVG 与 JSON 可在运行附件中查看。[运行记录和工件](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46279111158)

同日只读盘点统计到 31 个索引，总计 11,107,914,407 字节，0 项符合清理条件。数字反映该次盘点时刻。[缓存盘点记录](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278827156)

Linux 7.3.4 的首次双架构 Minimal 预热完成了签名源码验证、原生编译、QEMU 启动和两发行版安装检查。AMD64 编译作业耗时 612 秒，记录 121 个样本，写入 53,359,590 字节对象缓存；ARM64 耗时 383 秒，记录 75 个样本，写入 42,703,536 字节对象缓存。两组曲线保留各自 Runner 的实际下载、编译和工件输出阶段。[双架构预热与资源曲线](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46278830855)

独立后台服务实验通过 QMP 观察到 QEMU 8.2.2 从预启动状态进入运行状态，向只在 Runner 回环接口监听的 HTTP 服务请求了 8 MiB 数据并核对 SHA-256。两个服务使用各自的步骤 ID 结束，随后再次确认端口与 QEMU 进程已经退出。本次传输耗时 19.31 毫秒，测量范围为本机回环。[后台服务运行与原始 JSON](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46281174194)
