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
| Proxmox VE | amd64 进入下方的独立 Proxmox VE 主机测试，记录项目内核试启动及原厂回退。 |
| UOS、银河麒麟 | 待实测。当前没有具体商业版的已安装测试机或经核验的介质。下方给出了按实际产品和内核版本采集启动记录的方法。 |

只有对应报告中真实完成的测试才会标记 PASS。镜像架构、发行版身份、可用模块、来宾资源或外部软件缺失时，请结合该行的状态和原始日志判断。

## Proxmox VE 主机

在 **Boot installed Proxmox VE with a project kernel** 指定 amd64 Generic 正式发行标签。工作流从 Proxmox 的 trixie 软件源安装完整的 `proxmox-ve` 元包和原厂内核，用项目签名清单核对候选内核，在一块独立可写磁盘上依次启动原厂、候选和原厂内核。三次启动均检查独立的启动 ID、pmxcfs 挂载、pve-cluster、pvedaemon、pveproxy、本机节点状态及 HTTPS 登录域接口。保留软件包清单、安装日志、三个启动的串口输出和结果。测试范围为单节点、传统 BIOS 与 ext4；集群、ZFS、Ceph 和直通硬件需要独立环境验证。[Proxmox 软件源和签名密钥](https://pve.proxmox.com/pve-docs/pve-admin-guide.pdf)

2026-12-01 在已安装的 Proxmox VE 9.3.0（pve-manager 9.3.1）上实测通过。串口记录了三个不同启动 ID，顺序为原厂 `7.0.14-31-pve`、项目 `7.3.7-amd64-xxtxtop-desktop`、原厂 `7.0.14-31-pve`。三次均通过pmxcfs 挂载、三个 Proxmox 服务、节点状态与 TLS 接口检查。三次引导合计 72 秒，系统安装及检查 5 分 10 秒，整条工作流 5 分 58 秒。[原始作业及工件](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46660987126)

## 统信 UOS 和银河麒麟的本地验收

在持有相应商业版的测试机或独立虚拟机上保留原厂内核，安装对应架构的项目内核并从启动菜单选择它。把正式 Release 的 `SHA256SUMS`、`SHA256SUMS.sig`、本架构的 `build-info-架构.json` 和对应的 `linux-image-*.deb` 放入同一目录。运行以下命令收集该次启动的证据。银河麒麟使用参数 `kylin`，统信使用 `uos`。只读采集器检查本机发行版 ID、版本、根文件系统、运行内核和 dpkg 状态，将磁盘上的启动内核与签名清单所列包内的字节比对，输出 JSON。测试员复核后可随硬件报告附上结果。采集过程无需提交授权码、整盘镜像或机器标识。[统信官方介质入口](https://www.chinauos.com/resource/download-professional) · [银河麒麟官方试用入口](https://www.kylinos.cn/support/trial/download/)

```bash
python3 scripts/lab/vendor-installed.py uos kernel-v7.3.7-r1138 ./release > boot-receipt.json
```

回退验收另附同一测试机关机前后的引导菜单、原厂运行内核版本和发行版原生回退记录。实际机型、系统版本、测试日期和证据决定适用范围。

## 已安装桌面系统的项目内核回退

在 **Boot and roll back installed immutable desktop systems** 填入正式标签 `project_release`。工作流核验项目签名和软件包，安装并启动发行版，切换到项目内核，再恢复原厂部署。2026 年 12 月 1 日，两个 amd64 安装盘均启动了 `7.3.7-amd64-xxtxtop-desktop`。下表用时取自各阶段的 QEMU 运行计时，包含当次启动内执行的操作。

| 系统 | 原厂启动及准备更新 | 项目内核启动及准备回退 | 回退后的原厂启动 |
| --- | --- | --- | --- |
| [deepin 25](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46657065054/job/142676293708) | 6.18.56-amd64-desktop-rolling，162 秒 | 44 秒 | 6.18.56-amd64-desktop-rolling，19 秒 |
| [openKylin 2.0](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46657065054/job/142676294309) | 6.6.0-25-generic，152 秒 | 15 秒 | 6.6.0-25-generic，7 秒 |
