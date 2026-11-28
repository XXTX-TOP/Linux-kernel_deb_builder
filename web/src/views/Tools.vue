<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ArrowUpRight, BookOpen, Check, ChevronLeft, ChevronRight, Copy, FileCode2, Fingerprint, MessageSquare, Search, ShieldCheck, Terminal, Upload } from '@lucide/vue'
import { center, t, repoUrl, assetUrl, type Config as PublishedConfig, type Benchmark } from '../state'
import { fingerprint, installCommands } from './install-commands'
import { compareConfig, manifestDigest, parseConfig, sha256 } from './tool-data'

defineProps<{ section: string }>()
type Config = Omit<PublishedConfig, 'version' | 'url'> & { version?: string; url?: string }
type Metric = Benchmark['metrics'][number]
const repo = computed(() => repoUrl.replace(/\/$/, ''))
const releases = computed(() => center.releases)
const publishedConfigs = computed(() => center.configs)
const benches = computed(() => center.benchmarks)
const evidence = computed(() => center.compatibility)
const advisories = computed(() => center.security)
const safe = (url?: string) => url ? assetUrl(url) : undefined
function sourceLabel(kind: string) {
  const labels: Record<string, [string, string]> = {
    signed_release: ['签名发布', 'Signed release'], repository: ['仓库配置', 'Repository'],
    local: ['本地文件', 'Local file'], validated_artifact: ['已验证构建产物', 'Validated artifact'],
    recovery_job: ['恢复作业日志', 'Recovery job log']
  }
  return labels[kind] ? t(...labels[kind]) : t('构建记录', 'Build record')
}
const sectionTitles: Record<string, [string, string]> = {
  configs: ['配置中心', 'Configuration explorer'], security: ['安全验证', 'Security verification'],
  benchmarks: ['性能测试', 'Benchmarks'], compatibility: ['兼容性', 'Compatibility'],
  installation: ['安装指南', 'Installation guide'], docs: ['开发文档', 'Documentation'], community: ['社区与反馈', 'Community']
}
const searchHint = () => t('搜索配置项或值', 'Search symbols or values')

const hardwareId = ref('')
const hardwareConfigs = computed(() => center.configs.filter(c => c.scope === 'complete' && c.source_kind !== 'repository'))
const hardware = computed(() => hardwareConfigs.value.find(c => c.id === hardwareId.value) || hardwareConfigs.value[0])
const drivers = ['CONFIG_VIRTIO_NET', 'CONFIG_VIRTIO_BLK', 'CONFIG_BLK_DEV_NVME', 'CONFIG_SATA_AHCI', 'CONFIG_USB_XHCI_HCD', 'CONFIG_DRM_AMDGPU', 'CONFIG_DRM_I915', 'CONFIG_KVM', 'CONFIG_VFIO']
function driverValue(value?:string) {
  if(value==='y')return t('内置','Built in')
  if(value==='m')return t('模块','Module')
  if(value==='n')return t('关闭','Disabled')
  return value || t('未列出','Unlisted')
}

const local = ref<Config[]>([])
const configs = computed(() => [...local.value, ...publishedConfigs.value])
const aId = ref(''), bId = ref(''), search = ref(''), filter = ref('diff'), page = ref(1)
const configErrors = ref(['', ''])
const configTicket = [0, 0]
let nextLocalId = 0
const left = computed(() => configs.value.find(x => x.id === aId.value))
const right = computed(() => configs.value.find(x => x.id === bId.value))
watch(publishedConfigs, rows => {
  if (!aId.value && rows.length) aId.value = rows[0]!.id
  if (!bId.value && rows.length > 1) bId.value = rows.find(x => x.id !== aId.value)?.id || ''
}, { immediate: true })
async function readConfig(e: Event, side: number) {
  const el = e.target as HTMLInputElement, file = el.files?.[0]
  el.value = ''
  if (!file) return
  const ticket = ++configTicket[side]!
  configErrors.value[side] = ''
  try {
    const values = parseConfig(await file.text())
    if (ticket !== configTicket[side]) return
    if (!Object.keys(values).length) throw new Error('config')
    const id = 'local-' + ++nextLocalId
    local.value.push({ id, name: file.name, arch: '', profile: '', source_kind: 'local', values })
    if (side === 0) aId.value = id
    else bId.value = id
  } catch { if (ticket === configTicket[side]) configErrors.value[side] = 'invalid' }
}
const allRows = computed(() => compareConfig(left.value?.values || {}, right.value?.values || {}))
const visibleRows = computed(() => {
  const q = search.value.trim().toLowerCase()
  return allRows.value.filter(r => (filter.value === 'all' || (filter.value === 'diff' ? r.state !== 'same' : r.state === filter.value))
    && (!q || [r.key, r.left || '', r.right || ''].some(s => s.toLowerCase().includes(q))))
})
const lastPage = computed(() => Math.max(1, Math.ceil(visibleRows.value.length / 40)))
const slice = computed(() => visibleRows.value.slice((page.value - 1) * 40, page.value * 40))
watch([aId, bId, search, filter], () => page.value = 1)
const stateName = (s: 'same' | 'added' | 'removed' | 'changed') => ({ same: t('相同', 'Same'), added: t('新增', 'Added'), removed: t('移除', 'Removed'), changed: t('变更', 'Changed') })[s] || s

const fileName = ref(''), hash = ref(''), hashing = ref(false), hashError = ref(false)
const sums = ref(''), sumsName = ref(''), sumsError = ref(false), expected = ref('')
let hashTicket = 0, manifestTicket = 0
async function checkFile(e: Event) {
  const el = e.target as HTMLInputElement, file = el.files?.[0]; el.value = ''
  if (!file) return
  const ticket = ++hashTicket
  fileName.value = file.name; hash.value = ''; hashError.value = false; hashing.value = true
  try { const value = await sha256(file); if (ticket === hashTicket) hash.value = value }
  catch { if (ticket === hashTicket) hashError.value = true }
  finally { if (ticket === hashTicket) hashing.value = false }
}
async function readManifest(e: Event) {
  const el = e.target as HTMLInputElement, file = el.files?.[0]; el.value = ''
  if (!file) return
  const ticket = ++manifestTicket
  sums.value = ''; sumsError.value = false; sumsName.value = file.name
  try { const text = await file.text(); if (ticket === manifestTicket) sums.value = text }
  catch { if (ticket === manifestTicket) sumsError.value = true }
}
const digestFromManifest = computed(() => manifestDigest(sums.value, fileName.value))
const compareResult = computed(() => {
  if (!hash.value) return ''
  const fromText = expected.value.trim().toLowerCase()
  if (sumsError.value || (sumsName.value && !digestFromManifest.value)) return 'absent'
  if (fromText && !/^[0-9a-f]{64}$/.test(fromText)) return 'invalid'
  const targets = [digestFromManifest.value, fromText].filter(Boolean)
  return targets.length === 0 ? '' : targets.every(v => v === hash.value) ? 'ok' : 'mismatch'
})
function clearManifest() {
  ++manifestTicket
  sums.value = ''; sumsName.value = ''; sumsError.value = false
}
const manifestAsset = computed(() => {
  const r = releases.value.find(x => x.latest)
  const asset = (name: string) => safe(r?.assets.find(a => a.name === name)?.url)
  return { manifest: asset('SHA256SUMS'), signature: asset('SHA256SUMS.sig') }
})
const digestMessage = computed(() => ({
  '': '',
  absent: t('清单中找不到唯一匹配该文件名的条目。', 'The manifest has no unique entry for this file name.'),
  invalid: t('预期摘要应为 64 个十六进制字符。', 'Enter a 64-digit hexadecimal digest.'),
  ok: t('SHA-256 一致', 'SHA-256 match'),
  mismatch: t('SHA-256 不一致', 'SHA-256 mismatch')
}[compareResult.value] || ''))
const cvQuery = ref('')
const cveRows = computed(() => advisories.value.filter(r => (r.id + ' ' + r.title).toLowerCase().includes(cvQuery.value.trim().toLowerCase())))
const compatArch = ref('all'), compatDistro = ref('all')
const distributions = computed(() => [...new Set(evidence.value.map(row => row.distribution))].sort())
const compatRows = computed(() => evidence.value.filter(row => (compatArch.value === 'all' || row.arch === compatArch.value) && (compatDistro.value === 'all' || row.distribution === compatDistro.value)))
const run = ref('')
const benchKey = (b: Benchmark) => b.run_id + '-' + b.arch
const selectedBench = computed(() => benches.value.find(x => benchKey(x) === run.value) || benches.value[0])
function metricLabel(name: string) {
  const labels: Record<string, string> = {'Boot to PID 1':'启动至 PID 1', '200,000 getpid':'200,000 次 getpid', '5,000 pipe round trips':'5,000 次管道往返'}
  return t(labels[name] || name, name)
}
const ms = (n: number) => n >= 1 ? n.toFixed(2) : n.toPrecision(3)
const width = (value: number, m: Metric) => (100 * value / Math.max(m.baseline_ms, m.candidate_ms, Number.EPSILON)) + '%'

const mode = ref('apt'), releaseKey = ref('rolling'), architecture = ref('amd64')
const selectedRelease = computed(() => releaseKey.value === 'rolling' ? releases.value.find(r => r.latest) : releases.value.find(r => r.tag === releaseKey.value))
const baseKey = computed(() => 'https://raw.githubusercontent.com/' + new URL(repo.value).pathname.slice(1) + '/triple/keys/release.asc')
const commands = computed(() => installCommands(mode.value, architecture.value, selectedRelease.value, releaseKey.value === 'rolling', repo.value))
const copied = ref('')
watch([commands, mode], () => copied.value = '')
async function copyCommands() {
  try { await navigator.clipboard.writeText(commands.value); copied.value = 'ok' } catch { copied.value = 'failed' }
}
const docLinks = computed(() => [
  ['README.md', t('快速开始', 'Getting started'), t('构建、下载和安装第一个内核。', 'Build, download and install your first kernel.')],
  ['docs/build-targets.md', t('架构与配置', 'Architectures and profiles'), t('通用内核、精简内核和交叉版本配置。', 'Native build targets, generic and minimal configurations.')],
  ['docs/github-actions.md', t('自动化构建', 'Build automation'), t('从其他仓库复用工作流，管理运行与缓存。', 'Call the workflow from another repository and manage runs and caches.')],
  ['docs/compatibility.md', t('兼容性与基准', 'Compatibility and benchmarks'), t('核对原生安装测试和 QEMU 测量方法。', 'Check native installation tests and QEMU methodology.')],
  ['docs/xkernel.md', 'xkernel', t('查询、升级、试启动和清理本地内核。', 'Inspect, upgrade, trial boot and clean local kernels.')],
  ['docs/download-center.md', t('下载中心与 API', 'Download center and API'), t('接口数据来源、采集范围和校验方式。', 'Read about the source, coverage and verification of each API dataset.')],
  ['docs/recovery.md', t('恢复构建产物', 'Recover build artifacts'), t('核验并恢复已完成的软件包。', 'Verify and recover completed packages.')],
])
const communityLinks = computed(() => [
  [repo.value + '/issues/new?template=kernel-build.yml', t('申请构建', 'Request a build'), t('选择架构、配置和通道，提交给维护者审核。', 'Choose the architecture, profile and release channel for maintainer review.')],
  [repo.value + '/issues', t('问题追踪', 'Issue tracker'), t('附上目标架构、内核版本与 Actions 运行链接。', 'Include the architecture, kernel version and Actions run URL.')],
  [repo.value + '/pulls', t('代码贡献', 'Pull requests'), t('查看正在评审的代码和配置修改。', 'Follow code and configuration changes under review.')],
  [repo.value + '/blob/triple/CONTRIBUTING.md', t('贡献指南', 'Contributor guide'), t('在本地运行质量检查和测试。', 'Run the project checks and tests locally.')],
  [repo.value + '/security/advisories/new', t('私密报告漏洞', 'Report a vulnerability'), t('通过私密渠道联系项目维护者。', 'Contact the maintainers through private vulnerability reporting.')],
])
</script>

<template>
  <div class="tools-view">
    <h1 v-if="sectionTitles[section]">{{ t(...sectionTitles[section]) }}</h1>
    <template v-if="section === 'configs'">
      <section class="panel">
        <div class="panel-head"><h2><FileCode2 />{{ t('对比内核配置', 'Compare kernel configurations') }}</h2></div>
        <p class="muted">{{ t('选择仓库配置、构建记录，或从本机载入 .config。A 为基准，B 为对照。', 'Choose repository or build configurations, or open a local .config. A is the baseline and B is the comparison.') }}</p>
        <div class="form-grid pair-grid">
          <div v-for="(side, i) in [left, right]" :key="i" class="input-box">
            <label class="field"><span>{{ i === 0 ? t('基准配置 A', 'Baseline A') : t('对照配置 B', 'Comparison B') }}</span>
              <select :value="i === 0 ? aId : bId" @change="i === 0 ? aId = ($event.target as HTMLSelectElement).value : bId = ($event.target as HTMLSelectElement).value">
                <option value="">{{ t('选择配置', 'Select configuration') }}</option>
                <option v-for="cfg in configs" :key="cfg.id" :value="cfg.id">{{ cfg.name }}{{ cfg.version ? ' · ' + cfg.version : '' }}{{ cfg.arch ? ' · ' + cfg.arch : '' }}</option>
              </select>
            </label>
            <div class="toolbar"><label class="button upload-control"><Upload :size="15"/>{{ t('打开本地配置', 'Open local config') }}<input type="file" @change="readConfig($event, i)" /></label>
              <a v-if="side?.url" :href="safe(side.url)" class="source">{{ sourceLabel(side.source_kind) }} <ArrowUpRight :size="14"/></a><span v-else-if="side" class="muted">{{ sourceLabel(side.source_kind) }}</span>
            </div>
            <small v-if="side" class="muted">{{ Object.keys(side.values).length }} {{ t('项', 'symbols') }} <span v-if="side.scope">· {{ side.scope === 'fragment' ? t('配置片段', 'Fragment') : side.scope === 'complete' ? t('完整配置', 'Complete config') : side.scope }}</span></small>
            <small v-if="configErrors[i]" role="alert">{{ t('文件未包含可读取的 CONFIG_ 配置项。', 'No readable CONFIG_ symbols found in this file.') }}</small>
          </div>
        </div>
      </section>
      <section class="panel">
        <div class="panel-head"><h2>{{ t('配置项差异', 'Symbol differences') }}</h2><span v-if="left && right" class="muted">{{ visibleRows.length }} {{ t('项', 'symbols') }}</span></div>
        <p class="muted">{{ t('n 表示明确禁用，— 表示配置或片段中未列出该符号。', 'n means explicitly disabled. A dash means the configuration or fragment did not list the symbol.') }}</p>
        <div class="toolbar">
          <label class="searchbox"><Search :size="16"/><input v-model="search" type="search" :aria-label="searchHint()" :placeholder="searchHint()" /></label>
          <select v-model="filter" :aria-label="t('筛选变更类型', 'Filter by change')">
            <option value="diff">{{ t('所有差异', 'All differences') }}</option>
            <option v-for="key in (['added','removed','changed','same'] as const)" :key="key" :value="key">{{ stateName(key) }}</option>
            <option value="all">{{ t('全部配置项', 'All symbols') }}</option>
          </select>
        </div>
        <p v-if="!left || !right" class="empty">{{ t('请选择两份配置后比较。', 'Choose two configurations to compare.') }}</p>
        <p v-else-if="!slice.length" class="empty">{{ t('没有符合当前筛选的配置项。', 'No symbols match the current filters.') }}</p>
        <template v-else>
          <div class="table-wrap"><table><thead><tr><th>{{ t('配置项', 'Symbol') }}</th><th>A</th><th>B</th><th>{{ t('变更', 'Change') }}</th></tr></thead>
            <tbody><tr v-for="row in slice" :key="row.key"><td><code>{{ row.key }}</code></td><td><code>{{ row.left ?? '—' }}</code></td><td><code>{{ row.right ?? '—' }}</code></td><td>{{ stateName(row.state) }}</td></tr></tbody></table></div>
          <div class="pagination"><button class="button" :disabled="page <= 1" :aria-label="t('上一页', 'Previous page')" @click="page--"><ChevronLeft :size="16"/></button><span>{{ page }} / {{ lastPage }}</span><button class="button" :disabled="page >= lastPage" :aria-label="t('下一页', 'Next page')" @click="page++"><ChevronRight :size="16"/></button></div>
        </template>
      </section>
    </template>

    <template v-else-if="section === 'security'">
      <section class="panel">
        <div class="panel-head"><h2><Fingerprint />{{ t('校验下载文件', 'Verify a download') }}</h2></div>
        <p class="muted">{{ t('在浏览器内计算 SHA-256。可载入已验签的 SHA256SUMS 按文件名比对，也可直接输入预期摘要。文件只在本机读取。', 'Compute SHA-256 in your browser. Compare by filename against a signature-verified SHA256SUMS file, or enter an expected digest. Files stay on your device.') }}</p>
        <div class="form-grid pair-grid">
          <div class="input-box"><strong>{{ t('下载文件', 'Downloaded file') }}</strong><label class="button upload-control"><Upload :size="15"/>{{ t('选择文件', 'Choose file') }}<input type="file" @change="checkFile" /></label><small class="muted">{{ fileName || t('尚未选择文件', 'No file selected') }}</small></div>
          <div class="input-box"><strong>SHA256SUMS</strong><div class="toolbar"><label class="button upload-control"><Upload :size="15"/>{{ t('选择清单', 'Choose manifest') }}<input type="file" @change="readManifest"/></label><button v-if="sumsName" class="button" @click="clearManifest">{{ t('清除', 'Clear') }}</button></div><small class="muted">{{ sumsName || t('可选', 'Optional') }}</small></div>
        </div>
        <label class="field digest-input"><span>{{ t('预期 SHA-256', 'Expected SHA-256') }}</span><input v-model="expected" type="text" :placeholder="t('64 位十六进制摘要（可选）','64 hexadecimal digits (optional)')" autocomplete="off" spellcheck="false"/></label>
        <div class="digest-result" aria-live="polite"><span v-if="hashing">{{ t('正在计算摘要…','Computing digest…') }}</span><span v-if="hashError" role="alert">{{ t('无法读取文件或计算摘要。', 'Could not read the file or compute the digest.') }}</span>
          <template v-if="hash"><small>SHA-256</small><code>{{ hash }}</code></template>
          <strong v-if="digestMessage" :class="compareResult === 'ok' ? 'success' : 'failure'">{{ digestMessage }}</strong></div>
        <p class="muted">{{ t('先核对项目公钥指纹，再用 GPG 验证发布清单的签名。', 'Check the project signing key fingerprint, then use GPG to authenticate the release manifest.') }}</p>
        <code class="fingerprint">{{ fingerprint }}</code>
        <pre><code>gpgv --keyring /etc/apt/keyrings/xxtx-linux-kernel.gpg SHA256SUMS.sig SHA256SUMS</code></pre>
        <div class="toolbar resource-links"><a :href="safe(baseKey)">{{ t('发布公钥', 'Release key') }} <ArrowUpRight/></a><a v-if="manifestAsset.manifest" :href="manifestAsset.manifest">SHA256SUMS <ArrowUpRight/></a><a v-if="manifestAsset.signature" :href="manifestAsset.signature">SHA256SUMS.sig <ArrowUpRight/></a><a href="https://www.kernel.org/signature.html">{{ t('上游 GPG 签名', 'Upstream GPG signatures') }} <ArrowUpRight/></a><a href="https://cli.github.com/manual/gh_attestation_verify">{{ t('GitHub 构建证明', 'GitHub attestations') }} <ArrowUpRight/></a></div>
      </section>
      <section class="panel">
        <div class="panel-head"><h2><ShieldCheck/>{{ t('Linux 内核安全公告', 'Linux kernel advisories') }}</h2><a href="https://docs.kernel.org/process/cve.html">{{ t('上游 CVE', 'Upstream CVEs') }} <ArrowUpRight :size="14"/></a></div>
        <p class="muted">{{ t('来自 CISA 已知在野利用漏洞目录。各发行包的受影响范围需按上游记录核实。', 'Records from the CISA Known Exploited Vulnerabilities Catalog. Consult the upstream record for affected package versions.') }}</p>
        <label class="searchbox"><Search :size="16"/><input v-model="cvQuery" type="search" :placeholder="t('搜索 CVE 或公告标题', 'Search CVE or title')" :aria-label="t('搜索安全公告','Search advisories')"/></label>
        <div v-if="cveRows.length" class="table-wrap"><table><thead><tr><th>CVE</th><th>{{ t('公告', 'Advisory') }}</th><th>{{ t('收录日期', 'Date added') }}</th></tr></thead><tbody><tr v-for="r in cveRows" :key="r.id"><td><a :href="safe(r.url)">{{ r.id }}</a></td><td>{{ r.title }}</td><td>{{ r.date }}</td></tr></tbody></table></div>
        <p v-else class="empty">{{ t('没有可显示的公告。', 'No matching advisories.') }}</p>
        <a class="source" href="https://www.cisa.gov/known-exploited-vulnerabilities-catalog">{{ t('查看 CISA 目录', 'View the CISA catalog') }} <ArrowUpRight :size="14"/></a>
      </section>
    </template>

    <section v-else-if="section === 'benchmarks'" class="panel">
      <div class="panel-head"><h2>{{ t('历史基准对比', 'Benchmark history') }}</h2><a :href="safe(repo + '/blob/triple/docs/compatibility.md')">{{ t('测试方法', 'Methodology') }} <ArrowUpRight :size="14"/></a></div>
      <p v-if="!selectedBench" class="empty">{{ t('暂无包含完整配对样本的基准记录。', 'No benchmark runs with complete paired samples are available.') }}</p>
      <template v-else>
        <label class="field"><span>{{ t('选择运行记录', 'Benchmark run') }}</span><select :value="benchKey(selectedBench)" @change="run = ($event.target as HTMLSelectElement).value"><option v-for="b in benches" :key="benchKey(b)" :value="benchKey(b)">#{{ b.run_id }} · {{ b.arch }} · {{ b.baseline }} → {{ b.candidate }}</option></select></label>
        <div class="bench-legend"><span><i class="baseline"/> {{ t('基准', 'Baseline') }} {{ selectedBench.baseline }}</span><span><i class="candidate"/> {{ t('候选', 'Candidate') }} {{ selectedBench.candidate }}</span></div>
        <p class="muted">{{ t('每项取五次测量的中位数，单位为毫秒。每组横条按本项目内较长的耗时缩放。', 'Median of five measured samples in milliseconds. Each pair of bars is scaled to the longer duration for that metric.') }}</p>
        <div v-for="m in selectedBench.metrics" :key="m.name" class="bench-metric"><strong>{{ metricLabel(m.name) }}</strong><div class="bars"><div v-for="(n,i) in [m.baseline_ms,m.candidate_ms]" :key="i" class="bar-row"><span aria-hidden="true" class="bar-track"><i :class="i === 0 ? 'baseline' : 'candidate'" :style="{width: width(n,m)}"/></span><span><span class="sr-only">{{ i === 0 ? t('基准', 'Baseline') : t('候选', 'Candidate') }}</span>{{ ms(n) }} ms</span></div></div><b>{{ m.change_pct > 0 ? '+' : '' }}{{ m.change_pct.toFixed(1) }}%</b></div>
        <a class="source" :href="safe(selectedBench.url)">{{ t('查看原始运行和样本', 'View source run and samples') }} #{{ selectedBench.run_id }} <ArrowUpRight :size="14"/></a>
      </template>
    </section>

    <section v-else-if="section === 'compatibility'" class="panel">
      <div class="panel-head"><h2>{{ t('发行版测试记录', 'Distribution test records') }}</h2><span class="muted">{{ compatRows.length }} {{ t('条记录','records') }}</span></div>
      <p class="muted">{{ t('每行链接到对应软件包的安装、initramfs、外部模块和清理测试。', 'Each row links to package installation, initramfs, external module and removal test evidence.') }}</p>
      <div class="toolbar"><label class="field"><span>{{ t('架构','Architecture') }}</span><select v-model="compatArch"><option value="all">{{ t('所有架构','All architectures') }}</option><option>amd64</option><option>arm64</option></select></label>
      <label class="field"><span>{{ t('发行版','Distribution') }}</span><select v-model="compatDistro"><option value="all">{{ t('所有发行版','All distributions') }}</option><option v-for="d in distributions" :key="d">{{ d }}</option></select></label></div>
      <div v-if="compatRows.length" class="table-wrap"><table><thead><tr><th>{{ t('内核版本','Kernel') }}</th><th>{{ t('架构 / 配置','Arch / profile') }}</th><th>{{ t('发行版','Distribution') }}</th><th>{{ t('结果','Result') }}</th><th>{{ t('证据','Evidence') }}</th></tr></thead><tbody><tr v-for="row in compatRows" :key="[row.url,row.distribution,row.arch,row.version,row.profile].join('|')"><td>{{ row.version }}</td><td>{{ row.arch }} / {{ row.profile }}</td><td>{{ row.distribution }}</td><td>{{ row.status === 'passed' ? t('通过','Passed') : row.status }}</td><td><a :href="safe(row.url)">{{ sourceLabel(row.source_kind) }} <ArrowUpRight :size="13"/></a></td></tr></tbody></table></div>
      <p v-else class="empty">{{ t('当前筛选下没有已核验的兼容性记录。', 'No verified compatibility records match these filters.') }}</p>
    </section>

    <section v-else-if="section === 'installation'" class="panel">
      <div class="panel-head"><h2><Terminal/>{{ t('安装与维护命令', 'Installation and maintenance') }}</h2><a :href="safe(repo + '/blob/triple/docs/xkernel.md')">{{ t('管理工具手册', 'CLI manual') }} <ArrowUpRight :size="14"/></a></div>
      <div class="toolbar method-tabs"><button v-for="m in ['apt','deb','upgrade','rollback']" :key="m" class="button" :aria-pressed="mode === m" @click="mode = m">{{ m === 'apt' ? 'APT' : m === 'deb' ? '.deb' : m === 'upgrade' ? t('升级','Upgrade') : t('回滚','Rollback') }}</button></div>
      <div v-if="mode === 'apt' || mode === 'deb'" class="form-grid pair-grid"><label class="field"><span>{{ t('正式版本', 'Release') }}</span><select v-model="releaseKey"><option value="rolling">{{ t('最新正式版','Latest stable release') }}</option><option v-for="r in releases" :key="r.tag" :value="r.tag">{{ r.tag }}</option></select></label><label class="field"><span>{{ t('目标架构','Target architecture') }}</span><select v-model="architecture"><option>amd64</option><option>arm64</option></select></label></div>
      <p v-if="mode === 'rollback'" class="muted">{{ t('在目标机终端核对已验证的备用内核，输入 rollback 确认一次 GRUB 试启动。重启由管理员安排。', 'Review the verified fallback kernel on the target machine. Type rollback locally to schedule a one-time GRUB boot. Reboot when ready.') }}</p>
      <p v-else-if="mode === 'upgrade'" class="muted">{{ t('适用于已安装 xkernel 和项目元包、已配置滚动 APT 源的 Debian 或 Ubuntu 主机。', 'For Debian or Ubuntu hosts with xkernel, the project metapackage and the rolling APT source configured.') }}</p>
      <p v-else class="muted">{{ t('在目标 Debian 或 Ubuntu 主机上执行。命令先核对项目公钥指纹。启用 Secure Boot 的设备还需要固件信任的内核签名。', 'Run on the target Debian or Ubuntu host. The commands check the project key fingerprint. Secure Boot also requires a kernel signature trusted by the firmware.') }}</p>
      <p v-if="mode === 'apt' && releaseKey === 'rolling' && !selectedRelease" class="muted">{{ t('当前快照尚未收录正式发布。以下命令会在改写 APT 源前检查滚动源并验签。', 'This snapshot has no current release. The commands check the rolling repository and verify its signature before configuring APT.') }}</p>
      <template v-if="commands"><div class="code-box"><pre><code>{{ commands }}</code></pre></div><div class="toolbar"><button class="button" @click="copyCommands"><Check v-if="copied === 'ok'" :size="15"/><Copy v-else :size="15"/>{{ copied === 'ok' ? t('已复制','Copied') : t('复制命令','Copy commands') }}</button><span v-if="copied === 'failed'" role="status">{{ t('请从上方选择并复制命令。', 'Select and copy the commands above.') }}</span></div></template>
      <p v-else class="empty">{{ t('所选版本和架构尚无完整的发布文件。', 'A complete set of release assets is not available for this selection.') }}</p>
    </section>

    <section v-else-if="section === 'docs' || section === 'community'" class="panel">
      <div class="panel-head"><h2><BookOpen v-if="section === 'docs'"/><MessageSquare v-else/>{{ section === 'docs' ? t('项目文档','Project documentation') : t('参与项目','Get involved') }}</h2></div>
      <div class="resource-grid"><a v-for="link in section === 'docs' ? docLinks : communityLinks" :key="link[0]" class="resource-card" :href="safe(section === 'docs' ? repo + '/blob/triple/' + link[0] : link[0])"><div><strong>{{ link[1] }}</strong><ArrowUpRight :size="16"/></div><span>{{ link[2] }}</span></a></div>
    </section>
    <section v-if="section==='benchmarks' && center.statistics[0]?.compile_records?.length" class="panel">
      <div class="panel-head"><h2>{{ t('实测编译记录','Measured builds') }}</h2></div>
      <div class="table-wrap"><table><thead><tr><th>Linux</th><th>{{t('架构 / 配置','Arch / profile')}}</th><th>{{t('耗时','Time')}}</th><th>{{t('并行数','Jobs')}}</th><th>ccache</th><th>{{t('镜像 + 头文件','Image + headers')}}</th></tr></thead>
      <tbody><tr v-for="r in center.statistics[0].compile_records" :key="r.url+r.arch"><td><a :href="safe(r.url)">{{r.version}} ↗</a></td><td>{{r.arch}} / {{r.profile}}</td><td>{{r.compile_seconds}} s</td><td>{{r.parallel_jobs}}</td><td>{{r.ccache_hit_percent==null?'—':r.ccache_hit_percent+'%'}}</td><td>{{r.package_bytes==null?'—':(r.package_bytes/1048576).toFixed(2)+' MiB'}}</td></tr></tbody></table></div>
    </section>
    <section v-if="section==='compatibility'" class="panel">
      <div class="panel-head"><h2>{{t('内核驱动配置','Kernel driver configuration')}}</h2></div>
      <p class="muted">{{t('从实际构建的完整 .config 读取。具体显卡、网卡和开发板的运行兼容性需要实机验证。','Read from the final build configuration. Individual boards and devices require hardware testing.')}}</p>
      <template v-if="hardware"><label class="field">{{t('选择已构建内核','Select a built kernel')}}<select :value="hardware.id" @change="hardwareId=($event.target as HTMLSelectElement).value"><option v-for="c in hardwareConfigs" :key="c.id" :value="c.id">{{c.version}} · {{c.arch}} · {{c.profile}}</option></select></label>
      <div class="table-wrap"><table><tbody><tr v-for="symbol in drivers" :key="symbol"><td><code>{{symbol}}</code></td><td>{{driverValue(hardware.values[symbol])}}</td></tr></tbody></table></div>
      <a class="source" :href="safe(hardware.url)">{{t('完整配置来源','Full configuration source')}} ↗</a></template><p v-else class="empty">{{t('等待已验证的完整配置','Awaiting a verified build configuration')}}</p>
    </section>
  </div>
</template>

<style scoped>
.tools-view{display:grid;gap:1.25rem;min-width:0}
.tools-view>.panel+.panel{margin-top:0}
.tools-view .panel{padding:0 clamp(15px,2vw,23px) 18px}
.tools-view .panel-head{margin:0 calc(-1 * clamp(15px,2vw,23px)) 1rem}
.tools-view .toolbar{padding:.5rem 0;border:0}.tools-view .panel>p{margin:.65rem 0}.tools-view .empty{padding:12px 0}
.tools-view .panel-head h2,.tools-view .panel-head a,.source,.resource-links a,.upload-control,.method-tabs .button{display:inline-flex;align-items:center;gap:.45rem}
.tools-view .panel-head h2 svg{width:20px;height:20px}
.tools-view .panel-head a,.source,.resource-links a{font-size:.85rem}
.tools-view .toolbar{display:flex;flex-wrap:wrap;align-items:center;gap:.65rem}
.tools-view .field{display:grid;gap:.4rem;min-width:0}
.pair-grid,.resource-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem}
.input-box,.resource-card{padding:1rem;border:1px solid var(--line,#8895a83b);border-radius:8px;min-width:0}
.input-box{display:flex;flex-direction:column;align-items:flex-start;gap:.75rem}
.input-box .field{width:100%}.input-box small,.fingerprint,.digest-result code{overflow-wrap:anywhere}
.upload-control{position:relative;overflow:hidden;cursor:pointer}.upload-control:focus-within{outline:2px solid currentColor;outline-offset:2px}
.upload-control input{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer}
.tools-view p{line-height:1.6}.tools-view .muted{font-size:.9rem}
.searchbox{display:inline-flex;align-items:center;gap:.45rem;max-width:100%}.searchbox svg{flex-shrink:0}
.tools-view :is(input[type="text"],input[type="search"],select){max-width:100%;min-width:0}
.tools-view :is(table,pre){font-size:.85rem}.tools-view .table-wrap{max-width:100%;overflow:auto;margin:.9rem 0}
.tools-view table{border-collapse:collapse;width:100%}.tools-view :is(th,td){text-align:start;padding:.65rem;border-bottom:1px solid var(--line,#8895a83b)}
.tools-view table code{overflow-wrap:anywhere}.tools-view :is(th,td):first-child{padding-inline-start:0}
.pagination,.bench-legend,.bench-legend span,.bar-row,.resource-card>div{display:flex;align-items:center;gap:.6rem}
.pagination{justify-content:flex-end}.digest-input,.digest-result,.bench-legend,.method-tabs,.code-box{margin-block:1rem}
.digest-result{display:grid;gap:.4rem}.digest-result:empty{display:none}.failure{color:var(--danger,#b53627)}.success{color:var(--success,#16794c)}
.tools-view pre{padding:1rem;overflow:auto;border-radius:8px;background:var(--surface-2,#80889514);line-height:1.6}
.resource-links{margin-top:.8rem}.resource-links svg{width:14px;height:14px}
.resource-card{text-decoration:none;color:inherit;display:grid;gap:.6rem}.resource-card:focus-visible,.resource-card:hover{border-color:currentColor}
.resource-card>div{justify-content:space-between}.resource-card>span{font-size:.9rem;line-height:1.55;color:var(--muted,inherit)}
.bench-legend{gap:1rem;flex-wrap:wrap}.bench-legend i{display:block;width:.75rem;height:.75rem;border-radius:2px}
.baseline{background:#8593aa}.candidate{background:#366be3}.bench-metric{padding:.85rem 0;border-top:1px solid var(--line,#8895a83b);display:grid;align-items:center;gap:1rem;grid-template-columns:minmax(7rem,1fr) minmax(10rem,2fr) 5rem}
.bar-row{margin:.3rem 0;font: .82rem ui-monospace,monospace;white-space:nowrap}.bar-row>span:last-child{text-align:end;min-width:6rem}.bar-track{flex:1;min-width:0}.bar-track i{display:block;height:7px;border-radius:2px}
.bench-metric b{justify-self:end}.tools-view .method-tabs [aria-pressed="true"]{box-shadow:inset 0 0 0 1px currentColor}
.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
@media(max-width:680px){.pair-grid,.resource-grid{grid-template-columns:1fr}.bench-metric{grid-template-columns:1fr auto;gap:.5rem}.bars{grid-row:2;grid-column:1/-1}.tools-view .panel-head{flex-wrap:wrap}.tools-view :is(th,td){padding:.5rem}.searchbox{flex:1}}
</style>
