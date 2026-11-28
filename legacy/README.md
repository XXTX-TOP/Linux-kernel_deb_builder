# 旧版工具与兼容入口

仓库早期使用 Tk 桌面程序读取内核版本，C++ 原型负责本地下载和安装，另有定时脚本提交时间戳。这些历史实现保存在 [history/](history/)，本目录提供一个只读的桌面快照查看器。

| 原用途 | 当前入口 |
| --- | --- |
| 查询 kernel.org 最新正式版 | `python3 get-newest-version.py stable` 输出版本和源码 URL。将通道改为 `mainline` 或 `longterm` 可查询相应版本。 |
| 查看本地已有的三个版本快照 | 从仓库根目录运行 `python3 legacy/version_viewer.py`。它读取 `txt/`，同时显示本机内核标识；需要 Python 安装 Tk 支持。 |
| 使用已签名 APT 仓库查询和安装 | 安装项目提供的 `xkernel` 后执行 `xkernel list`、`xkernel install stable`。旧命令 `./install_kernel` 默认显示指引，显式提供的参数逐项传给已安装的 `/usr/sbin/xkernel`。[xkernel 用法](../docs/xkernel.md) |
| 本地编译内核 | 在受支持的原生 Linux 架构上执行 `bash build_action.sh`。[项目说明](../README.md) |
| 使用本地 GnuPG 密钥签署清单 | `bash auto_sign_deb.sh SIGNING_FINGERPRINT SHA256SUMS` 调用本机 GnuPG 代理。发行签名由受限的发布环境执行。 |

从提交 `2e66b58edd7eb6c37d9909f985d776c50f509c05` 归档时，逐项记录了原始 Git blob、字节数与 SHA-256。[归档清单](history/manifest.tsv)

历史源文件采用 `.txt` 后缀，每行增加一个 `# ` 前缀，可在文本编辑器中查看。两个文本快照按原样保存。旧的预编译 ELF 以 gzip 数据文件保存，已逐字节核对解压内容。需要研究原始实现时，可在该历史提交查看原文件。旧版编译安装、批量推送和循环执行功能已退役。
