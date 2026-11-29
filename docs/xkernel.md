# xkernel 内核管理工具

在 Debian 或 Ubuntu 的 amd64、arm64 主机上，配置项目 README 中的签名 APT 源并执行 `sudo apt update`。可先安装独立管理工具 `sudo apt install xkernel`，也可随 `linux-xxtxtop-desktop` 元包一起安装。程序路径为 `/usr/sbin/xkernel`。

| 命令 | 用途 |
| --- | --- |
| `xkernel list` | 列出当前 APT 索引可获取的项目版本、内核标识及架构。 |
| `xkernel installed` | 显示正在运行的内核及本机架构已安装的镜像包。 |
| `xkernel check` | 比较已安装的项目元包与当前索引可取得的最高正式版。 |
| `sudo xkernel install stable` | 安装最新正式版项目元包及其精确匹配的镜像和头文件。 |
| `sudo xkernel install 7.3.6` | 安装指定上游版本，在本机已配置的源中选取最高 Debian 修订。也可输入 `xkernel list` 显示的完整包版本。 |
| `sudo xkernel upgrade` | 升级已安装的项目元包。安装完成后，选择合适时机自行重启。 |
| `xkernel status` | 查看正在运行的内核、已安装的元包和本机验证过的备用内核。 |
| `xkernel rollback [内核标识]` | 预览下一次启动的 GRUB 菜单项，默认选最近一次实际启动过的备用内核。 |
| `xkernel clean` | 预览可以清理的旧项目镜像及其配套头文件。 |

`list`、`check` 和安装命令读取本机 APT 索引。检查新版前运行 `sudo apt update`。滚动源通常只保留最新版本。需要安装旧版时，把相应已签名 Release 标签的固定地址添加到 APT 源，再更新索引。项目元包、镜像与头文件必须来自 APT 信任且标记为 `Origin: XXTX` 和 `Label: XXTX-Linux-Kernel` 的软件源。配置源时使用项目公钥的 `signed-by` 选项。安装过程交给 APT 处理依赖和确认。

## 怎样确认本机有可用的备用内核

在 systemd 主机上，`xkernel-boot.timer` 在开机约两分钟后触发一次记录，服务会等待系统到达多用户目标。可运行 `systemctl status xkernel-boot.service` 查看记录结果。也可在已完成启动的本机执行 `sudo xkernel record-boot`。

记录使用运行中的内核标识、当前机器标识、启动 ID、已安装镜像的 Debian 版本，以及本机内核镜像和 initramfs 的 SHA-256。要求启动参数中的 `BOOT_IMAGE`、镜像包、引导文件和模块目录能够对应，且引导文件自开机后没有被替换。证据保存在 `/var/lib/xkernel/`。第一次启用工具后，实际引导旧内核一次并完成记录，再返回日常使用的内核，即可在 `status` 中查看该备用项。更新 initramfs 或重装同名内核后，需要重新启动该版本来更新证据。容器、chroot 或无法对应本地引导文件的系统会跳过记录并报告原因。

## 试启动与清理

先执行 `xkernel rollback`，核对给出的完整 GRUB 项目，再在目标机的交互终端执行 `sudo xkernel rollback --apply` 并输入 `rollback`。工具检查 Debian/Ubuntu 生成的普通高级菜单项和 GRUB 环境块，调用 `grub-reboot` 写入一次启动项并读回核对。实际重启时间由管理员决定。对于已有待执行启动项、菜单项不唯一或 GRUB 环境块写入条件不明确的机器，可直接在引导菜单选择备用内核。启动后运行 `uname -r` 和 `xkernel status` 核对结果。

先执行 `xkernel clean`。工具保留正在运行的内核、最近实际引导且引导文件完整并有 GRUB 菜单项的备用内核、当前元包依赖的内核，以及尚未完成启动验证的版本。可清理项须同时具有项目管理记录、本机成功启动记录、相同软件包版本与引导文件摘要，且比正在运行的软件包旧。发行版自带的内核不属于清理范围。确认预览后执行 `sudo xkernel clean --apply` 并输入 `clean`。工具再次检查方案，用 dpkg 对列明的软件包执行移除，服从正常的软件包依赖检查。

### 发行版与不可变系统

`xkernel platform` 读取本机 os-release、挂载属性和系统部署管理器标志。输出包含发行版实际版本、安装适配器与限制原因。只读挂载、已识别的不可变部署，或尚未验证整机更新及快照回退的 deepin、openKylin、UOS、银河麒麟，使用 `inspect-only`。在这些系统上可查询状态和预览计划；写入软件包、清理和应用 GRUB 回退前会终止。磐石升级和恢复应遵循对应发行版的部署流程。
