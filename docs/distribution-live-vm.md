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
