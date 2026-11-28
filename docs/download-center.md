# 下载中心

GitHub Pages 提供静态下载索引，软件包由 GitHub Releases 托管。页面按实际资产列出镜像、头文件、配置、校验和签名文件。APT 安装说明随已提供签名索引、公钥和软件包索引的版本展示。构建中的 Actions 产物、预发布和草稿不会进入正式版本列表。

在 GitHub **Settings → Pages → Source** 选择 **GitHub Actions**，在 **Actions → Deploy kernel download center** 手动运行可进行首次部署。之后工作流在发布状态或页面代码变化、默认分支内核构建结束时刷新。使用发布时 GitHub 指定的 latest 标签作为首选，其余公开版本按发布时间排列。Fork 如更改默认分支，应同步更新 `pages.yml` 中的分支触发条件。

可在本地用相同的公开元数据生成页面。

```bash
gh api --paginate --slurp 'repos/XXTX-TOP/Linux-kernel_deb_builder/releases?per_page=100' > /tmp/kernel-releases.json
python3 scripts/render-downloads.py --repository XXTX-TOP/Linux-kernel_deb_builder \
  --releases /tmp/kernel-releases.json --output /tmp/kernel-site/index.html
```

元数据查询失败会令本次部署失败，已部署页面继续使用上次成功生成的索引。
