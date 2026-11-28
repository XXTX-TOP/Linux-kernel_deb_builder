# Linux kernel deb builder

使用 GitHub Actions 为 amd64 构建上游 Linux 内核的 Debian 软件包。默认使用 kernel.org 在 `latest_stable.version` 标出的最新正式版，从同一条发布记录取源码地址。上游升级到新的主版本后，工作流会自动跟进。[kernel.org 发布数据](https://www.kernel.org/releases.json)

## 运行构建

- **立即构建**　在 Actions 中打开 **Build kernel deb packages → Run workflow**，选择 `stable` 后运行。需要测试主线时选 `mainline`（可能是 RC），需要最新长期维护系列时选 `longterm`。[打开工作流](https://github.com/XXTX-TOP/Linux-kernel_deb_builder/actions/workflows/build.yml)
- **自动跟进**　默认分支每天北京时间 13:30（UTC 05:30）计划检查一次。如果本分支已有同版本、同构建配置且仍可下载的产物，就跳过编译。手动运行始终重新构建。推送构建脚本、内核配置或工作流的修改也会触发构建。
- **下载**　在成功运行的 **Artifacts** 区域下载 `linux-<上游版本>-amd64`。解压后可找到内核镜像 `linux-image-…`、对应的 `linux-headers-…` 以及内核生成的其他 Debian 包。安装到目标 amd64 Debian 系统时，在解压目录执行 `sudo apt install ./linux-image-*.deb ./linux-headers-*.deb`。
- **在 Fork 中使用**　在自己的仓库 Actions 页面启用工作流，手动运行一次即可验证。定时检查由默认分支的工作流执行。

## 配置与本地构建

构建沿用仓库根目录的 `config`。可从目标系统的 `/boot/config-*` 或本仓库 `config-x/` 选择适用的 amd64 配置。脚本执行 `config_setup.sh` 调整调试信息和证书路径，再运行 `make olddefconfig` 为新版内核新增的选项采用默认值。当前工作流直接编译上游源码。`patch.d/` 中的设备专用示例供按需参考。

在 amd64 Ubuntu 24.04 上安装工作流中 **Install build dependencies** 列出的依赖，再在仓库根目录运行以下命令。

```bash
# 查询当前正式版及源码地址
python3 get-newest-version.py stable

# 自动解析最新正式版，编译并检查 Debian 包
bash build_action.sh
```

本地输出目录为 `artifact/<上游版本>/`。工作流每次运行时直接向 kernel.org 查询版本。默认分支在构建成功或确认已有产物后，同步更新 `txt/` 下的版本和源码地址，供旧版桌面工具读取。

## 其他项目文件

`install_kernel.cpp` 是实验性本地安装工具，可用 `g++ -o install_kernel install_kernel.cpp -lstdc++fs -static-libstdc++` 编译，安装流程仍待验证。项目后续计划包括多架构构建、签名和 APT 源发布。

# 本项目由JetBrains提供编程软件支持：

![JetBrains Logo (Main) logo](https://resources.jetbrains.com/storage/products/company/brand/logos/jb_beam.png)
Copyright © 2000-2023 JetBrains s.r.o. JetBrains and the JetBrains logo are registered trademarks of JetBrains s.r.o.
