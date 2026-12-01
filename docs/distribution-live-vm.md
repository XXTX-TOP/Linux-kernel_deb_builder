# 在 QEMU 中验证国产发行版完整镜像

在 **Actions → Boot verified official distribution media** 中选择 amd64 镜像。选择 `vendor` 会测试该 ISO 自带的内核；选择 `project` 时填写可信构建 `run:ID` 或已签名 Release 标签，并选用与产物一致的配置。Generic 配置包含 Live 系统通常需要的光盘、压缩文件系统和图形驱动。

| 下载中心 ID | 完整 ISO | 发布者提供的校验值 |
| --- | --- | --- |
| deepin-25 | 25.3.0 桌面版 | [官方 SHA256](https://cdimage.deepin.com/releases/25.3.0/amd64/SHA256SUMS) |
| deepin-23 | 23.1 桌面版 | [官方 SHA256](https://cdimage.deepin.com/releases/23.1/amd64/SHA256SUMS) |
| openkylin-3 | 3.0 SP1 桌面版 | [官方 MD5](https://www.openkylin.top/downloads/os-cn.html) |
| openkylin-2 | 2.0 SP2 桌面版 | [官方 MD5](https://www.openkylin.top/downloads/os-cn.html) |

每个任务将实际下载的 ISO 与仓库锁定的发布者摘要对照，并额外记录本次文件的 SHA256。openKylin 官网公开的 MD5 用于核对传输完整性。openKylin 还会核对从独立 Runner 多次下载比对的固定 SHA256，该摘要的来源记录在仓库的 distro-observed.sha256。

QEMU 通过 OVMF 加载临时 UKI 中的内核，挂载原始只读 ISO，使用发行版自己的 initramfs 和 Live 根文件系统。诊断脚本与厂商 initramfs 的主体合并为单一压缩流，保留前部 CPU 微码。脚本在 Live 系统进入 systemd 后向串口输出 `/etc/os-release`、`uname -r`、根文件系统类型及活动用户会话。项目内核模式会从已验证 DEB 中带入启动所需的匹配模块，切换根目录后再提供该内核完整的运行时模块目录，供 udev 与桌面加载；同时核对运行内核的完整发行标识。

通过启动测试需要串口中的发行版 ID、主版本、从客体确认的 EFI 运行标记和完整结束标记一致。图形用户会话另行依据 loginctl 判断；只有登录界面时会保留为 greeter 记录。deepin 最多等待 180 秒，未出现桌面会一并保存 LightDM 与 logind 诊断。已安装系统启动、不可变系统更新与快照回滚、物理硬件各自单列为此次 Live 实验未覆盖。报告与串口日志在该次运行的 `lab-report-distro-vm-*` 产物中。

## 已安装系统的独立验证

在 [Boot and roll back installed immutable desktop systems](../.github/workflows/distro-installed.yml) 选择 deepin 25 或 openKylin 2。两者均从已核对摘要的 ISO 运行厂商安装器，在独立的临时虚拟磁盘上安装。取下安装介质后依次验证首次启动、离线标记包更新后的启动，以及恢复原版本后的启动。串口记录实际发行版、内核和部署状态，各阶段另存运行秒数。项目的 xkernel 安装许可由其发行版策略控制。

deepin 保存更新前的磐石快照，再按快照 ID 恢复。openKylin 走 OSTree 的提交、保留旧部署和选择原部署流程。每轮必须核对更新标记的出现与消失；下载 ISO、生成分区以及进入 Live 桌面的结果各自独立记录。[deepin 磐石说明](https://www.deepin.org/en/qa-deepin-25-qa-2/) · [磐石命令说明](https://faq.uniontech.com/desktopv25/f5d5/f957/bfb0)

### 已安装系统实测

两次实验都移除了安装介质，由厂商 UEFI 加载器启动同一块虚拟系统盘。先写入离线更新标记，在更新后的启动中读取标记，再恢复原部署并验证标记消失。时间为对应 QEMU 进程的墙钟耗时。

| amd64 安装介质 | 厂商内核 | 安装器 | 首次启动与提交更新 | 更新后启动与选择回退 | 回退后启动与核对 |
| --- | --- | ---: | ---: | ---: | ---: |
| [deepin 25.3](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46445426284) | 6.18.56-amd64-desktop-rolling | 4 分 23 秒 | 84 秒 | 124 秒 | 18 秒 |
| [openKylin 2.0 SP2](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46451909023) | 6.6.0-25-generic | 8 分 56 秒 | 53 秒 | 13 秒 | 7 秒 |

deepin 通过磐石快照 ID 回退，openKylin 核对回退后正在运行的 OSTree 操作系统名、提交摘要和部署序号。两次均使用厂商内核，物理机驱动兼容性和将项目内核接入厂商原子升级仍须独立验证。
