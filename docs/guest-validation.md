# 来宾验证与扩展发行版

`Kernel guest and distribution lab` 可直接读取已签名的正式发布标签，也可使用可信构建的 `run:ID`。每个作业先核对版本、架构、上游签名者和包摘要。运行中使用的完整 kernelrelease、配置、QEMU 版本、initramfs 校验和、串口输出与各项结果保存在对应的 `lab-report-` 工件中。

| 入口选择 | 执行内容 |
| --- | --- |
| `L3`、`scope=all` | 原生 amd64/arm64 上启动指定包的内核，在来宾执行上游 kselftest、SMP 和文件回读。另在五个原生发行版容器中安装包、生成 initramfs、构建外部模块并清理。 |
| `L4`、`scope=guest` | 复用指定内核，运行下表中的深测，另从同一上游源码编译 UML 诊断内核，执行 KUnit。 |
| `scope=distributions`、`extended=true` | 执行五个正式发行版与平台具有的扩展发行版检查。记录实际镜像标识、架构、摘要与原始日志。 |

### 深测范围

| 项目 | 如何测量 |
| --- | --- |
| 常规系统调用与调度 | 上游 LTP `getpid01`、lmbench `lat_syscall null`、sysbench CPU/内存/线程、hackbench、cyclictest、schbench、perf `bench sched pipe`、UnixBench 的 pipe 单项、will-it-scale 的双线程 dup 单项。 |
| 内存与 CPU | stress-ng、memtester、CoreMark 校验、STREAM 校验、CPU 亲和性、CPU1 下线再上线、cgroup v2、ZRAM 交换和显式 HugePages。MGLRU 记录启用状态并在此设置下执行一小段页面分配访问。 |
| 网络 | 私有回环中的 ping、iperf3 TCP/UDP、Netperf TCP 请求响应，独立命名空间、VLAN、BBR 套接字、WireGuard 设备与 NFTables 临时表。在来宾的 dummy 链路上加载只返回 XDP_PASS 的固定程序，分别检查 BPF 加载与 XDP 附加。 |
| 存储 | fio 使用来宾 tmpfs。独立 VirtIO 临时磁盘验证 EXT4/Btrfs/XFS/NTFS3 的写入、卸载及只读重新挂载，另建 OverlayFS、LVM 逻辑卷元数据及双盘 RAID1。每个持久化测试按磁盘序列号选择本作业创建的测试盘。 |
| 用户空间保护 | 普通进程安装始终放行的 seccomp 过滤器并读取模式；两个独立进程比较匿名映射地址，检查启用 ASLR 时的地址变化。 |

压测发生在 2 vCPU 的 QEMU TCG 来宾，L3 配置 768 MiB，L4 配置 2 GiB 内存；硬件性能对比需要单独的原生基线。源代码形式的基准固定到维护仓库的具体提交，提交记录随工件保存。UnixBench、lmbench、perf 和 will-it-scale 记录所选子测项。Phoronix Test Suite、systemd-analyze、硬件 KVM、需专门内核配置的检测器及缺少启动介质的项目，在本入口列为 SKIP 并附原因。

### 扩展发行版

| 系统 | 架构与镜像依据 |
| --- | --- |
| Linux Mint | amd64 使用 Linux Mint 项目 CI 采用的 `linuxmintd/mint22.3-amd64`。镜像用户空间须通过 `/etc/os-release` 的 `linuxmint` 身份检查。[维护者工作流](https://github.com/linuxmint/github-actions/blob/master/.github/workflows/do-builds.yml) |
| Deepin 25 | 按架构使用项目各自发布的 Crimson 标签，核对 `deepin` 用户空间身份。[镜像发布定义](https://github.com/deepin-community/deepin-docker/blob/master/.github/workflows/build-docker.yml) |
| Kali Linux | 两个架构使用项目维护的 `kalilinux/kali-rolling`，只安装执行普通 Debian 包验证所需的依赖。[官方容器文档](https://www.kali.org/docs/containers/using-kali-docker-images/) |
| Proxmox VE | SKIP。完整虚拟化宿主需要单独的安装介质和引导场景。 |
| UOS、银河麒麟 | SKIP。没有为这些商业版本选定可重新分发的测试基础镜像。 |

只有对应报告中真实完成的测试才会标记 PASS。镜像架构、发行版身份、可用模块、来宾资源或外部软件缺失时，请结合该行的状态和原始日志判断。
