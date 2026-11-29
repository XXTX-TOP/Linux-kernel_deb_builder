# 工程验收记录 · 2026-11-29

取数时间为北京时间 2026-11-29 13:42。表中流水线耗时从 Actions 开始到该次运行最后一次更新，包含任务间排队。展开任务明细可查看对应运行器实际执行耗时。失败的历史记录保留，修复后的验证另列。

| 功能 | 开始时间（北京） | 流水线耗时 | 结果 |
| --- | --- | --- | --- |
| [稳定内核编译、启动、签名和 APT](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804) | 11-29 00:27:52 | 95分43秒 | 通过 |
| [主线 RC 双架构 Clang 与 Minimal](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332) | 11-29 00:43:57 | 12分39秒 | 通过 |
| [已发布固定和滚动 APT 地址](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46173776400) | 11-29 02:03:37 | 1分29秒 | 通过 |
| [受控 QEMU 版本比较 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165716310) | 11-29 00:32:40 | 1分22秒 | 通过 |
| [受控 QEMU 版本比较 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165319209) | 11-29 00:28:17 | 0分50秒 | 通过 |
| [GCC / Clang 工具链与两种初始化方法](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307) | 11-29 11:33:29 | 2分27秒 | 通过 |
| [独立 KUnit UML](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220979396) | 11-29 11:34:28 | 2分21秒 | 通过 |
| [旧版头文件的发行版兼容基线](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220976090) | 11-29 11:34:25 | 2分21秒 | 失败 |
| [故障与恢复场景](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221480837) | 11-29 11:41:09 | 0分18秒 | 通过 |
| [双架构参数基准](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221445227) | 11-29 11:40:41 | 5分30秒 | 通过 |
| [Balanced 双架构及增量构建](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221483713) | 11-29 11:41:11 | 101分22秒 | 通过 |
| [GRUB 一次性启动与回退](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222185594) | 11-29 11:50:53 | 1分37秒 | 通过 |
| [独立运行器逐字节复现](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222956891) | 11-29 12:01:37 | 18分55秒 | 通过 |
| [L4 客户机与扩展分发测试](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222657885) | 11-29 11:57:38 | 17分30秒 | 通过 |
| [国产发行版 DEB 安装、DKMS 与卸载](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843) | 11-29 11:53:01 | 16分58秒 | 失败 |
| [LoongArch、RISC-V 交叉编译与启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222640355) | 11-29 11:57:22 | 12分47秒 | 失败 |
| [RPM / Pacman / TAR 构建与发行版安装](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686) | 11-29 12:05:50 | 30分31秒 | 通过 |
| [单独 RPM 仓库验收](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664) | 11-29 12:05:52 | 34分24秒 | 通过 |
| [Arch makepkg / pacman](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223286631) | 11-29 12:06:00 | 13分07秒 | 通过 |
| [OpenWrt x86/64 网络工程版](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223170042) | 11-29 12:04:32 | 9分39秒 | 失败 |
| [OpenWrt ARM64 虚拟化版](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223172882) | 11-29 12:04:34 | 10分25秒 | 失败 |
| [Redmi AX6000 stock 固件](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223175827) | 11-29 12:04:37 | 13分10秒 | 通过 |
| [OpenWrt SDK](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223179344) | 11-29 12:04:40 | 12分34秒 | 通过 |
| [OpenWrt 完整源码构建](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223183104) | 11-29 12:04:43 | 13分08秒 | 失败 |
| [国产 ISO · 厂商内核](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222381806) | 11-29 11:53:41 | 28分01秒 | 失败 |
| [国产 ISO · 项目内核](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222382229) | 11-29 11:53:42 | 72分10秒 | 失败 |
| [UKI / QCOW2 UEFI 启动](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229742916) | 11-29 13:34:36 | 2分31秒 | 通过 |
| [修复原生 ARM64 包名后的正式构建](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470) | 11-29 13:37:05 | 待结束 | 进行中 |

## 验收范围

编译与包格式验证以对应运行的文件和摘要为准。发行版容器验证安装、生成 initramfs、外部模块和卸载；QEMU 行记录客户机启动或虚拟网络测量。硬件无线、硬件 NAT、实际发热和路由器断电恢复仍需要具体机型的真机证据。公开分发以 [GitHub Releases](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/releases) 中已发布且有项目签名的资产为准。

## 每个任务的执行时间

<details><summary>稳定内核编译、启动、签名和 APT</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141041339400) | 00:27:56 | 0分34秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141041505558) | 00:28:32 | 0分07秒 | 通过 |
| [kernel / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141041548040) | 00:28:44 | 3分44秒 | 通过 |
| [kernel / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141041548050) | 00:28:42 | 90分27秒 | 通过 |
| [kernel / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141066522724) | 01:59:14 | 1分28秒 | 通过 |
| [kernel / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141066522779) | 01:59:13 | 1分58秒 | 通过 |
| [sign](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141067101089) | 02:01:16 | 0分31秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141067101345) | 02:01:14 | 0分09秒 | 通过 |
| [apt (ubuntu-24.04)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141067279686) | 02:01:50 | 1分16秒 | 通过 |
| [apt (ubuntu-24.04-arm)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141067279698) | 02:01:53 | 1分08秒 | 通过 |
| [publish](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165283804/job/141067649098) | 02:03:09 | 0分25秒 | 通过 |

</details>

<details><summary>主线 RC 双架构 Clang 与 Minimal</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332/job/141045758866) | 00:44:02 | 0分21秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332/job/141045868734) | 00:44:25 | 0分05秒 | 通过 |
| [kernel / Compile 7.4-rc4 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332/job/141045901906) | 00:44:33 | 10分12秒 | 通过 |
| [kernel / Compile 7.4-rc4 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332/job/141045901934) | 00:44:35 | 8分30秒 | 通过 |
| [kernel / Validate 7.4-rc4 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332/job/141048670628) | 00:54:49 | 1分38秒 | 通过 |
| [kernel / Validate 7.4-rc4 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332/job/141048670655) | 00:54:51 | 1分36秒 | 通过 |
| [snapshots](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46166712332/job/141049125639) | 00:56:30 | 0分05秒 | 通过 |

</details>

<details><summary>已发布固定和滚动 APT 地址</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [select](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46173776400/job/141067792070) | 02:03:39 | 0分06秒 | 通过 |
| [Public APT · arm64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46173776400/job/141067831367) | 02:03:50 | 1分13秒 | 通过 |
| [Public APT · amd64 · rolling](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46173776400/job/141067831392) | 02:03:48 | 1分16秒 | 通过 |
| [Public APT · arm64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46173776400/job/141067831435) | 02:03:50 | 1分13秒 | 通过 |
| [Public APT · amd64 · fixed](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46173776400/job/141067831445) | 02:03:49 | 1分17秒 | 通过 |

</details>

<details><summary>受控 QEMU 版本比较 · amd64</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [compare](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165716310/job/141042675489) | 00:32:44 | 1分17秒 | 通过 |

</details>

<details><summary>受控 QEMU 版本比较 · arm64</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [compare](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46165319209/job/141041451806) | 00:28:23 | 0分44秒 | 通过 |

</details>

<details><summary>GCC / Clang 工具链与两种初始化方法</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build (amd64, clang)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215142693) | 11:33:32 | 1分14秒 | 通过 |
| [build (arm64, clang)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215142909) | 11:33:34 | 1分05秒 | 通过 |
| [build (amd64, gcc)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215142914) | 11:33:32 | 0分59秒 | 通过 |
| [build (arm64, gcc)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215142922) | 11:33:34 | 0分50秒 | 通过 |
| [index](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215451933) | 11:34:48 | 0分07秒 | 通过 |
| [measure (arm64, clang)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215489096) | 11:35:01 | 0分54秒 | 通过 |
| [measure (amd64, clang)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215489104) | 11:34:57 | 0分29秒 | 通过 |
| [measure (amd64, gcc)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215489139) | 11:34:58 | 0分25秒 | 通过 |
| [measure (arm64, gcc)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220904307/job/141215489141) | 11:35:00 | 0分34秒 | 通过 |

</details>

<details><summary>独立 KUnit UML</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [kunit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220979396/job/141215382761) | 11:34:31 | 2分18秒 | 通过 |

</details>

<details><summary>旧版头文件的发行版兼容基线</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220976090/job/141215371913) | 11:34:31 | 1分13秒 | 通过 |
| [validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220976090/job/141215372202) | 11:34:29 | 1分22秒 | 通过 |
| [validate (arm64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220976090/job/141215372243) | 11:34:32 | 2分13秒 | 失败 |
| [validate (amd64, compatibility)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46220976090/job/141215372264) | 11:34:30 | 2分11秒 | 失败 |

</details>

<details><summary>故障与恢复场景</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [failures](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221480837/job/141216934090) | 11:41:13 | 0分14秒 | 通过 |

</details>

<details><summary>双架构参数基准</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221445227/job/141216826123) | 11:40:46 | 0分11秒 | 通过 |
| [Lab · arm64 · minimal · gcc · controlled](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221445227/job/141216882614) | 11:41:04 | 2分22秒 | 通过 |
| [Lab · amd64 · minimal · gcc · controlled](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221445227/job/141216882649) | 11:41:00 | 5分10秒 | 通过 |

</details>

<details><summary>Balanced 双架构及增量构建</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221483713/job/141216943439) | 11:41:15 | 0分30秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221483713/job/141217065796) | 11:41:47 | 0分08秒 | 通过 |
| [kernel / arm64 / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221483713/job/141217103015) | 11:42:03 | 36分34秒 | 通过 |
| [kernel / amd64 / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221483713/job/141217103050) | 11:41:57 | 98分28秒 | 通过 |
| [kernel / arm64 / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221483713/job/141225545649) | 12:18:44 | 1分46秒 | 通过 |
| [kernel / amd64 / Validate 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46221483713/job/141239478282) | 13:20:28 | 2分04秒 | 通过 |

</details>

<details><summary>GRUB 一次性启动与回退</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [trial](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222185594/job/141219163136) | 11:50:56 | 1分33秒 | 通过 |

</details>

<details><summary>独立运行器逐字节复现</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [lock](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222956891/job/141221548087) | 12:07:29 | 0分53秒 | 通过 |
| [build (a)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222956891/job/141223120030) | 12:15:28 | 4分10秒 | 通过 |
| [build (b)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222956891/job/141223120062) | 12:16:02 | 4分21秒 | 通过 |
| [compare](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222956891/job/141225954184) | 12:20:26 | 0分05秒 | 通过 |

</details>

<details><summary>L4 客户机与扩展分发测试</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [validate (amd64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222657885/job/141220644093) | 12:03:49 | 3分31秒 | 通过 |
| [validate (arm64, kernel-selftest)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222657885/job/141220644441) | 11:58:17 | 3分29秒 | 通过 |
| [kunit / kunit](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222657885/job/141222877023) | 12:12:43 | 2分24秒 | 通过 |

</details>

<details><summary>国产发行版 DEB 安装、DKMS 与卸载</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219638867) | 11:53:04 | 0分10秒 | 通过 |
| [verify (openkylin-2, arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219681146) | 11:53:20 | 1分33秒 | 失败 |
| [verify (openkylin-2, amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219681156) | 11:53:16 | 1分41秒 | 失败 |
| [verify (deepin-23, amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219681158) | 12:08:13 | 1分45秒 | 通过 |
| [verify (deepin-25, amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219681160) | 12:00:42 | 1分28秒 | 通过 |
| [verify (deepin-25, arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219681197) | 12:02:13 | 1分22秒 | 通过 |
| [verify (openkylin-3, amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219681200) | 11:53:16 | 11分45秒 | 通过 |
| [verify (openkylin-3, arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222335843/job/141219681209) | 11:58:27 | 3分32秒 | 通过 |

</details>

<details><summary>LoongArch、RISC-V 交叉编译与启动</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222640355/job/141220587031) | 11:58:31 | 0分07秒 | 通过 |
| [Cross compile, inspect and boot · riscv64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222640355/job/141220849662) | 12:05:04 | 5分04秒 | 通过 |
| [Cross compile, inspect and boot · loong64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222640355/job/141220849687) | 12:04:18 | 3分17秒 | 失败 |

</details>

<details><summary>RPM / Pacman / TAR 构建与发行版安装</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141222532107) | 12:13:36 | 0分04秒 | 通过 |
| [build (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141224372160) | 12:17:03 | 4分08秒 | 通过 |
| [build (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141224372213) | 12:13:51 | 1分36秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, amd64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141226133432) | 12:21:13 | 10分46秒 | 通过 |
| [rpm-install (Anolis-23, amd64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141226133435) | 12:21:14 | 1分17秒 | 通过 |
| [rpm-install (Anolis-23, arm64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141226133445) | 12:21:16 | 0分46秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, arm64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141226133458) | 12:21:15 | 15分05秒 | 通过 |
| [rpm-install (OpenCloudOS-9, amd64, opencloudos/opencloudos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223274686/job/141226133507) | 12:21:14 | 1分43秒 | 通过 |

</details>

<details><summary>单独 RPM 仓库验收</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141222542196) | 12:13:42 | 0分04秒 | 通过 |
| [build (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141224398902) | 12:17:06 | 2分51秒 | 通过 |
| [build (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141224398933) | 12:17:12 | 1分38秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, amd64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141225849236) | 12:20:00 | 12分57秒 | 通过 |
| [rpm-install (OpenCloudOS-9, amd64, opencloudos/opencloudos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141225849238) | 12:20:00 | 1分21秒 | 通过 |
| [rpm-install (Anolis-23, amd64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141225849293) | 12:20:00 | 1分26秒 | 通过 |
| [rpm-install (Anolis-23, arm64, openanolis/anolisos](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141225849339) | 12:20:02 | 1分03秒 | 通过 |
| [rpm-install (openEuler-24.03-LTS-SP3, arm64, openeuler/openeuler](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223277664/job/141225849370) | 12:20:02 | 20分13秒 | 通过 |

</details>

<details><summary>Arch makepkg / pacman</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [plan](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223286631/job/141222570064) | 12:15:49 | 0分06秒 | 通过 |
| [build (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223286631/job/141224908339) | 12:17:42 | 1分24秒 | 通过 |

</details>

<details><summary>OpenWrt x86/64 网络工程版</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223170042/job/141222223044) | 12:11:05 | 3分06秒 | 失败 |

</details>

<details><summary>OpenWrt ARM64 虚拟化版</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223172882/job/141222230867) | 12:11:50 | 3分09秒 | 失败 |

</details>

<details><summary>Redmi AX6000 stock 固件</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223175827/job/141222240417) | 12:15:01 | 2分46秒 | 通过 |

</details>

<details><summary>OpenWrt SDK</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223179344/job/141222250766) | 12:15:30 | 1分43秒 | 通过 |

</details>

<details><summary>OpenWrt 完整源码构建</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [build](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46223183104/job/141222262216) | 12:15:46 | 2分05秒 | 失败 |

</details>

<details><summary>国产 ISO · 厂商内核</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [boot (deepin-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222381806/job/141219785297) | 11:53:58 | 18分40秒 | 失败 |
| [boot (openkylin-2)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222381806/job/141219785463) | 11:53:45 | 22分02秒 | 失败 |
| [boot (openkylin-3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222381806/job/141219785464) | 11:54:29 | 27分13秒 | 失败 |
| [boot (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222381806/job/141219785469) | 11:53:45 | 18分02秒 | 失败 |

</details>

<details><summary>国产 ISO · 项目内核</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [boot (openkylin-3)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222382229/job/141219786884) | 11:55:39 | 28分56秒 | 失败 |
| [boot (openkylin-2)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222382229/job/141219786996) | 11:55:33 | 70分18秒 | 取消 |
| [boot (deepin-25)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222382229/job/141219787014) | 11:56:18 | 19分25秒 | 失败 |
| [boot (deepin-23)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46222382229/job/141219787042) | 11:55:00 | 18分07秒 | 失败 |

</details>

<details><summary>UKI / QCOW2 UEFI 启动</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [images (amd64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229742916/job/141242671216) | 13:34:39 | 2分17秒 | 通过 |
| [images (arm64)](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229742916/job/141242671411) | 13:34:42 | 2分25秒 | 通过 |

</details>

<details><summary>修复原生 ARM64 包名后的正式构建</summary>

| 实际任务 | 开始时间 | 任务耗时 | 结果 |
| --- | --- | --- | --- |
| [quality / check](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141243220137) | 13:37:09 | 0分35秒 | 通过 |
| [candidate](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141243360661) | 13:37:47 | 0分07秒 | 通过 |
| [kernel / resolve](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141243396059) | 13:37:57 | 0分13秒 | 通过 |
| [kernel / arm64 / Compile 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141243450034) | 13:38:14 | 3分57秒 | 通过 |
| [kernel / amd64 / Compile 7.3.6 · amd64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141243450089) | 13:38:13 | 待结束 | 进行中 |
| [kernel / arm64 / Validate 7.3.6 · arm64](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/runs/46229923470/job/141244321700) | 13:42:18 | 待结束 | 进行中 |

</details>
