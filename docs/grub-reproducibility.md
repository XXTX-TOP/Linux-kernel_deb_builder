# GRUB 试启动与独立构建复核

在 **Actions → Test one-time xkernel GRUB rollback** 中选择两份同架构、同配置的已验证内核。输入为正式标签或 `run:ID`，支持 amd64。工作流将两个内核包实际安装进临时 Debian 根文件系统，在 QEMU 内通过 BIOS GRUB 从可写 ext4 磁盘启动。验证顺序如下。

1. 启动候选内核，执行 `xkernel record-boot` 建立当前机器的启动证据。
2. 回到旧默认内核，记录其启动，然后通过真实终端执行 `xkernel rollback <候选内核> --apply` 并检查 GRUB 的 `next_entry`。
3. 重启后检查候选内核的 `uname -r` 以及已清空的一次性设置。
4. 再次重启，检查回到旧默认内核。检查四次启动各自的 boot ID，并保存串口日志。此项覆盖 BIOS 与直接 ext4 磁盘；其他存储布局应独立验证。

**Independent kernel reproducibility check** 接收精确版本、目标架构和配置。每次测试生成一份可按内容寻址的工具链容器镜像，两台独立的原生 Runner 各自校验同一上游签名、使用该镜像编译。源码提交、Debian 修订号、上游时间、构建用户与主机名保持一致。结果校验整个 DEB、其 control/data 中每个条目的内容和归档元数据，以及最终内核配置。`differences.jsonl` 列出存在差异的路径及两次构建的实测值。缺少任一端产物时，报告记为 ERROR。源码下载和构建可在各自的 Runner 日志中追溯。这些手动任务的正式结论以该次 `report.json` 与原始日志为准。

两个容器都将检出目录挂载到 `/src`，用 `KBUILD_REPRODUCIBLE_PATH=true` 创建独占工作目录，使头文件工具内的汇编路径及调试信息一致。其他构建继续分配各自的临时目录。Debian 打包阶段将上游生成 changelog 时使用的 RFC 日期固定到签名源码的时间。
