# ImmortalWrt x86/64

**Build and boot ImmortalWrt** 提供 `inspect`、`sdk`、`imagebuilder` 和 `all` 四种操作。当前固定官方稳定版 25.12.2 和 `x86/64/generic`。升级版本时需要一并核对上游签名者、设备清单和可用的 SDK 与 ImageBuilder。[官方稳定版](https://downloads.immortalwrt.org/) · [x86/64 下载目录](https://downloads.immortalwrt.org/releases/25.12.2/targets/x86/64/)

每个任务均用 ImmortalWrt 25.12 的 usign 公钥验证 `sha256sums.sig`，再依据该清单中的 SHA-256 验证 `profiles.json`、feeds、目标配置及构建工具。正式版源码固定了官方 keyring 的提交 `14e1f88b521f6466dfcc06b055646cfa25e8e02f`。该版本发布清单的实际签名者 ID 为 `467a35c14d7fbc5c`。[源码中的 keyring 版本](https://github.com/immortalwrt/immortalwrt/blob/v25.12.2/package/system/openwrt-keyring/Makefile) · [固定提交中的公钥](https://github.com/immortalwrt/keyring/blob/14e1f88b521f6466dfcc06b055646cfa25e8e02f/usign/467a35c14d7fbc5c)

- `inspect` 输出签名、发布元数据、设备和内核 ABI。
- `sdk` 在厂商 SDK 中编译 `xxtx-immortal-info` APK。命令读取已安装 ImmortalWrt 的系统和板卡资料。[软件包](../immortalwrt/package/xxtx-immortal-info/Makefile)
- `imagebuilder` 使用同一发布中的 ImageBuilder、软件源和内核 ABI 生成 x86/64 固件。独立 LAN、WAN 与串口用于运行网络检查，并读取实际启动的发行版名称、版本、target 和内核版本。
- `all` 并行运行 SDK 和 ImageBuilder。两个作业各自保留校验数据、生成物摘要与报告，可以分别从 Actions 下载。[工作流](../.github/workflows/immortalwrt.yml)

```sh
gh workflow run immortalwrt.yml --ref triple -f mode=all -f device=generic
```
