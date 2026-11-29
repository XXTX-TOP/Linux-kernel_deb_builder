# 社区硬件测试记录

一条记录对应一次实际启动的内核、一台具体型号的机器和一次采集时间。报告会区分用户亲自声明的实体机、检测到虚拟化的系统，以及尚待说明的环境。[提交硬件测试](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/issues/new?template=hardware-report.yml)

1. 在目标机器的引导菜单中选择待测内核，登录后读取对应 Release 或 Actions 产物里的 `build-info.json` 或 `cross-info.json`。将其中的 `kernelrelease` 原样作为预期版本传入。
2. 在该机器上用普通用户运行下列命令，将 `RELEASE` 替换为实际包记录的值。只有亲自操作实体机并启动这个内核的测试者才能添加 `--attest-physical`。在虚拟机或容器中直接省略此参数。
3. 公布前逐项检查 JSON。提交表单时附上固定 Release/Actions 链接、镜像包文件名、公开型号和板卡版本。分别写明实际测试的启动、存储、网络、显示和外设操作，保留未测项和失败现象。[采集脚本](../scripts/hardware-report.py)

```sh
python3 scripts/hardware-report.py --expected-kernel RELEASE --attest-physical > hardware-report.json
```

采集器通过本机 Linux 接口读取当前内核版本、架构、UTC 时间、CPU 描述、主板或设备树型号、启动方式、运行时间和各总线已绑定的驱动名称。JSON 中每个总线只列驱动名，缺少的板卡字段保留为 `null`。程序仅向标准输出写 JSON，无需网络和管理员权限。它限定可读取的 DMI、设备树和 CPU 字段，排除序列号、UUID、主机名、网卡地址、内核命令行和逐字日志。若厂商在普通型号字段嵌入定制信息，提交前可删去该字段的内容并保留 `null`。[报告格式](../schemas/hardware-report.schema.json)

检测到虚拟机或容器时，报告为 `virtualized` 并拒绝实体机声明。普通采集默认为 `unconfirmed`。虚拟化探针的覆盖因平台和固件而异，`physical_self_reported` 表示提交者已明确声明在实体机操作。维护者核对来源、实际运行版本、型号、测试步骤和原始 Issue 后，才可将该条记录引用为社区真机结果；标注提交者和原始链接，结论仅覆盖所测机型、版本及具体项目。CI 的 QEMU 和容器结果继续按各自环境记录。检测到驱动绑定可以证明驱动已加载，设备功能需要在测试项中给出对应的实际操作和结果。
