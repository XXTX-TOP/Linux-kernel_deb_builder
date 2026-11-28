# 下载中心与数据来源

GitHub Pages 托管前端和静态 API，内核包保存在 GitHub Releases 或对应 Actions 运行的 Artifacts 中。正式发行、验证通过的构建、维护中的配置片段分别保留各自的证据链接。

## API v1

在 Pages 项目路径下访问 `api/v1/<名称>.json`。八个接口均包含 UTC 生成时间 `generated_at`、主来源 `source` 和记录列表 `items`。

| 名称 | 数据口径 |
| --- | --- |
| `versions` | kernel.org 的 `releases.json`，包含分支、发布日期、EOL、源码地址及最新正式版标识。 |
| `releases` | 本仓库公开、已发布的正式内核标签和上传成功的资产，包含字节数、GitHub 下载计数及链接。最近十个发行版如具备签名清单，使用仓库公钥验证签名及用于分析的文件，再设置 `signature_verified`。 |
| `builds` | 默认分支本库来源的构建、恢复和基准运行，分别读取最近 18、4、6 条。作业提供 GitHub 结论、首个失败步骤 `failed_step`、执行器名称 `runner_name` 与标签 `labels`、起止时间、已完成作业耗时 `duration_seconds`、日志页面 `log_url`。工件提供过期状态和下载入口。只接收推送、计划或手动运行。 |
| `statistics` | 此次所列内核构建的成功、失败、取消、跳过和未完成数，以及正式发行数和所有列出资产的累计下载数，含公钥、清单等文件。`architectures` 按架构汇总编译作业的个数、结果、耗时中位数及总秒数。耗时采用 GitHub 作业起止时间，会包含复用已有包时的作业时间。取消、跳过的作业单独计数。`download_history` 保存最近 90 天内真实观测到的每日 UTC 累计下载数。 |
| `compatibility` | 对签名发布文件或默认分支验证产物中的真实日志逐发行版提取成功记录。也核对默认分支成功恢复作业的实际日志，每条需要平台标签和安装、initramfs、模块编译、卸载完成标识。 |
| `benchmarks` | 成功基准运行的数据，复核 GitHub 提供的 ZIP 摘要，并按实际 CSV 计算。每个架构、每个内核需要一轮预热和五轮测量，汇总使用五个有效读数。 |
| `security` | CISA 官方 KEV 数据库中 Linux Kernel 的最近 30 项公告，附 CVE 详情入口及录入日期。项目发行包的受影响范围需要依据具体版本另行核实。 |
| `configs` | 当前仓库的完整配置、配置片段，以及最近签名发行或已验证 Actions 构建的实际内核配置。比较时，`n` 代表配置中明确禁用；未出现的符号可能受架构、内核版本或片段范围影响。 |

解析历史 Actions 工件前先核对本仓库、默认分支、工作流、GitHub ZIP SHA-256 和各文件的清单哈希。优先使用小型 metadata 工件。旧版带 DEB 的历史工件按单个 40 MB、每次总计 140 MB 的预算采集；过期或超限的工件仍可出现在构建列表。配置去重以版本、架构和配置档为准，优先最新验证记录。无已观察结果的集合保留为空。签名、摘要或数据格式验证失败会阻止这一版页面发布。

下载历史取自同仓库上一次发布的 Pages 统计。首次部署收到 404 时从当日读数开始，同一天多次更新采用最后一次观测值。两次观测之间的日期留空。该总数会随发行资产的增加、删除和下载而变化。

`statistics.items[0].compile_records` 保留各架构经过验证的编译记录。`compile_seconds`、`parallel_jobs` 来自对应构建记录，`ccache_hit_percent` 是 ccache 命中次数占可缓存调用的百分比。`image_bytes` 和 `headers_bytes` 对应镜像和头文件 DEB 的完整文件字节数，`package_bytes` 为两者之和。旧完整工件通过逐包校验取得大小；轻量工件采用验证时写入构建记录的大小；公开发行资产使用匹配签名清单的 GitHub 资产数据。缺少测量值时返回 `null`。

## 生成与部署

在仓库 **Settings → Pages → Source** 选择 **GitHub Actions**，手动运行 **Deploy kernel download center** 可首次部署。代码推送、Release 变动、相关工作流完成或每六小时的定时任务会重建页面。Fork 使用不同默认分支时，应同步调整 Pages 工作流的分支过滤。

本地使用 Node.js 22、Python 3.12、GnuPG、已认证且能读取 Actions 的 GitHub CLI。生成正式数据时使用项目自己的公钥与仓库名。

```bash
npm ci --prefix web
npm run build --prefix web
python3 scripts/center-data.py --repository XXTX-TOP/Linux-kernel_deb_builder --output web/dist/api/v1
python3 -m http.server --directory web/dist 8080
```

[GitHub Actions 工件文档](https://docs.github.com/en/rest/actions/artifacts) · [kernel.org 发布数据](https://www.kernel.org/releases.json) · [CISA KEV 数据](https://github.com/cisagov/kev-data)

## 本地开发与浏览器验收

使用 Node.js 22.12 或更高版本。在 `web/` 执行 `npm ci`、`npm test` 和 `npm run build`，再用 `npm run dev` 打开本地开发服务器。开发时可用 `python3 scripts/center-data.py --repository XXTX-TOP/Linux-kernel_deb_builder --output web/public/api/v1` 写入真实快照；Git 忽略本地快照。首次执行 `npx playwright install chromium` 后可用 `npm run test:e2e` 验证桌面和移动端交互。

网页从八个 JSON 端点读取数据。构建监控页还可以直接向 GitHub 请求最新内核运行和指定作业，GitHub 限流时仍可查看快照及源日志。浏览器可将 Kernel Center 安装为 PWA。首次联网打开后，应用外壳与已缓存的快照可在离线时用于查询，页脚显示快照时间。本地上传的配置和用于计算 SHA-256 的文件仅由浏览器读取。
